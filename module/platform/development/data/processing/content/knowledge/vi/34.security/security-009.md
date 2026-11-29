# Quản lý thời hạn lưu dữ liệu trung gian cùng kết quả

## 1. Vì sao thời hạn lưu dữ liệu là vấn đề bảo mật?

Trong hệ thống **DATA_PROCESSING**, dữ liệu hiếm khi chỉ tồn tại ở nguồn và kết quả cuối. Một pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp có thể tạo thêm file tạm, bảng staging, cache, trạng thái cửa sổ thời gian, checkpoint, dữ liệu bị lỗi, thông điệp chờ retry và nhiều phiên bản kết quả.

Nếu các bản sao này tồn tại lâu hơn mục đích xử lý, dữ liệu nhạy cảm tiếp tục có thể bị đọc, bị rò rỉ hoặc bị sử dụng sai mục đích. Ngược lại, xóa quá sớm có thể làm mất khả năng khôi phục, kiểm tra lineage, phát lại batch hoặc hoàn tất cửa sổ xử lý streaming.

**Quản lý thời hạn lưu dữ liệu (retention management)** là đặt ra và thực thi quy tắc: dữ liệu nào được giữ, ở đâu, vì mục đích gì, từ khi nào đến khi nào, ai được truy cập, khi hết hạn phải xử lý thế nào và bằng chứng nào cho thấy thao tác đã hoàn tất.

Mục tiêu của bài:

- Phân biệt dữ liệu trung gian, kết quả, dữ liệu phục hồi và bản sao phụ trợ trong một pipeline.
- Định nghĩa thời hạn lưu, thời điểm hết hạn, khoảng chờ xóa và điều kiện tạm dừng xóa.
- Liên kết retention với batch, streaming, state, watermark, checkpoint, retry và kết quả đã công bố.
- Thiết kế cơ chế xóa có kiểm soát, có thể chạy lại, đo được và không làm gián đoạn xử lý.
- Viết và kiểm tra quy tắc hết hạn bằng Java 17 với `java.time` và một đồng hồ điều khiển được.

### Retention không đồng nghĩa với TTL

**TTL (time to live)** thường là thời lượng trước khi một object hoặc record bị coi là hết hạn. TTL chỉ là **một phần** của retention. Cần tách ít nhất ba mốc:

1. **Thời điểm hết quyền sử dụng:** hệ thống không cho phép xử lý hoặc trả dữ liệu đã quá hạn, trừ một ngoại lệ có thẩm quyền.
2. **Thời điểm yêu cầu xóa:** object đủ điều kiện đưa vào hàng đợi dọn dẹp; hệ thống có thể cần thời gian để thực hiện xóa trên nhiều nơi.
3. **Thời điểm xóa hoàn tất:** dữ liệu đã biến mất khỏi các vị trí thuộc phạm vi xóa, kể cả các phiên bản, bản sao và bản lưu theo chính sách áp dụng.

Một cấu hình `TTL = 24 giờ` **không tự chứng minh** mọi bản sao vật lý sẽ bị xóa đúng sau 24 giờ. Đặc biệt, cache hết hạn, xóa trong database, lifecycle của object storage và hết hạn thông điệp trong broker có ngữ nghĩa khác nhau.

## 2. Kiểm kê tất cả nơi dữ liệu có thể tồn tại

Trước khi đặt TTL, cần lập bản đồ vòng đời dữ liệu từ nguồn đến kết quả:

~~~mermaid
flowchart TD
    S["Nguồn: file / API / DB / event"] --> P["Pipeline: normalize, filter, map,<br/>join, group, aggregate"]
    P --> I["Trung gian: spill, staging,<br/>shuffle, cache"]
    P --> ST["State: window, dedup,<br/>checkpoint"]
    P --> E["Lỗi: retry / DLQ / quarantine"]
    P --> O["Kết quả: bảng, file,<br/>topic, materialized view"]
    I --> X["Kiểm soát retention và xóa"]
    ST --> X
    E --> X
    O --> X
    X --> A["Audit, metric và xác nhận"]
~~~

| Loại dữ liệu | Ví dụ trong DATA_PROCESSING | Rủi ro nếu giữ quá lâu | Lưu ý khi đặt retention |
|---|---|---|---|
| Input copy / snapshot | Bản chụp để tái xử lý batch | Tăng số bản sao chứa dữ liệu gốc | Căn theo nhu cầu replay, hợp đồng dữ liệu và phạm vi cho phép |
| File tạm / spill / shuffle | File sort, hash join, dữ liệu phân vùng | Dữ liệu nằm trên disk worker sau khi job kết thúc | Dọn khi job hoàn tất hoặc thất bại; quét cả file mồ côi |
| Staging | Bảng tạm trước bước publish | Record chưa kiểm tra hoặc chưa được công bố bị tồn đọng | Gắn với run ID, deadline và trạng thái commit |
| Cache | Kết quả chuẩn hóa, lookup, join cache | Dữ liệu đã bị sửa/xóa ở nguồn vẫn hiện trong cache | TTL, invalidation và xóa theo yêu cầu phải nhất quán |
| State và checkpoint | Dedup set, cửa sổ thời gian, offset, snapshot trạng thái | Có thể chứa khóa hay giá trị nhạy cảm | Liên hệ watermark, allowed lateness và thời gian khôi phục |
| Retry / dead-letter / quarantine | Payload lỗi, bản ghi không hợp lệ | Thường chứa dữ liệu thô và thông tin lỗi | Hạn lưu riêng; kiểm soát quyền truy cập và tránh ghi payload ra log |
| Output đã công bố | Tổng hợp theo khách hàng, báo cáo, bảng đích | Kết quả có thể tái nhận dạng hoặc dùng quá mục đích | Retention tính theo mục đích sử dụng, chính sách phiên bản và chia sẻ |
| Bản sao phụ trợ | Replica, backup, snapshot, log, trace | Hết hạn ở nguồn chính nhưng vẫn tồn tại ở hệ khác | Có lịch vòng đời riêng và cơ chế xử lý ngoại lệ |

Đối với mỗi nhóm, ghi nhận **owner**, loại dữ liệu, mức độ nhạy cảm, vị trí lưu, tenant/scope, mục đích, thời điểm tạo, mốc hết hạn, cơ chế xóa và khả năng truy xuất bằng chứng. Một pipeline chạy Java Collections hay Stream API trong một tiến trình cũng có thể tạo file tạm và log chứa dữ liệu cần quản lý; việc không dùng hệ thống phân tán không loại bỏ yêu cầu này.

## 3. Thiết kế hợp đồng retention cho từng loại dữ liệu

### 3.1. Một bản ghi chính sách cần những gì?

Hãy biểu diễn policy rõ ràng thay vì rải các hằng số TTL trong code:

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `dataClass` | Nhóm dữ liệu áp dụng | `INTERMEDIATE`, `CHECKPOINT`, `RESULT` |
| `purpose` | Mục đích được phép lưu | Khôi phục job, phân tích kết quả |
| `startAt` | Mốc bắt đầu tính hạn | Thời điểm tạo phiên bản kết quả |
| `retentionUntil` | Thời điểm hết quyền sử dụng | Instant UTC được tính từ policy |
| `purgeDeadline` | Hạn cuối hoàn thành xóa theo cam kết nội bộ | Hết hạn + cửa sổ dọn dẹp cho phép |
| `policyVersion` | Phiên bản quy tắc đã áp dụng | `retention-v3` |
| `owner / tenant / runId` | Chủ sở hữu và phạm vi dữ liệu | Dùng kiểm tra quyền, định vị bản sao |
| `legalHold` | Tạm giữ theo yêu cầu có thẩm quyền | Không xóa khi còn hiệu lực; phải có kiểm soát và audit |
| `storageLocations` | Vị trí dữ liệu và bản sao đã biết | Bucket, table, topic, backup class |
| `deleteMethod` | Hành động khi hết hạn | Delete row, drop partition, expire object |

Các thời lượng trong tài liệu là **ví dụ để thiết kế**, không phải thời hạn mặc định bắt buộc hay lời khuyên pháp lý. Thời hạn thực tế phải dựa vào mục đích xử lý, hợp đồng, yêu cầu pháp lý, chính sách tổ chức và khả năng phục hồi đã được thống nhất.

Đừng tính lại `retentionUntil` theo mỗi lần đọc nếu mục tiêu là giới hạn thời gian tồn tại tính từ khi tạo. Làm vậy vô tình biến hạn cố định thành **sliding TTL**, cho phép truy cập thường xuyên kéo dài thời gian lưu vô hạn. Chỉ gia hạn khi có chính sách và quyền phê duyệt rõ ràng.

### 3.2. Chọn đúng thời điểm bắt đầu

Cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nghiệp vụ.
- **Ingestion time:** thời điểm hệ thống tiếp nhận sự kiện.
- **Processing time:** thời điểm worker xử lý hoặc tạo object.
- **Publication time:** thời điểm kết quả được commit/công bố.

Ví dụ, một sự kiện có `eventTime` từ tuần trước nhưng hôm nay mới được ingest. Nếu TTL của staging tính theo event time, dữ liệu có thể bị coi là quá hạn ngay khi đến. Với kết quả báo cáo, thời hạn có thể bắt đầu ở publication time. Với dữ liệu cá nhân có giới hạn theo sự kiện nghiệp vụ, mốc hợp lệ có thể lại là event time hoặc mốc khác được quy định. **Chọn mốc theo hợp đồng, không tự suy từ tên timestamp.**

Đối với pipeline trải qua nhiều node, lưu mốc thời gian dưới dạng `Instant` UTC và dùng clock đáng tin cậy. Trong xử lý streaming, watermark là tiến độ xử lý **event time**, không thể thay thế trực tiếp cho đồng hồ kiểm soát retention vật lý.

### 3.3. Quy tắc bảo vệ dữ liệu quan trọng

- **Giảm dữ liệu cần lưu:** không copy những field không dùng; cân nhắc tổng hợp hoặc loại bỏ thông tin định danh sớm nếu vẫn đáp ứng mục đích.
- **Phân loại và giới hạn quyền:** bảo đảm worker xử lý, job dọn dẹp và người xem log chỉ có quyền tối thiểu cần thiết.
- **Mã hóa và quản lý khóa:** bảo vệ dữ liệu khi lưu/truyền; mã hóa **không thay thế** việc xóa khi hết hạn.
- **Lineage:** biết một kết quả được tạo từ nguồn và bước xử lý nào để đánh giá tác động khi nguồn thay đổi hoặc bị yêu cầu xóa.
- **Legal hold:** ngoại lệ có thẩm quyền, có thời hạn xem xét, lý do và audit; không để flag không kiểm soát kéo dài vô thời hạn.
- **Dữ liệu dẫn xuất:** đầu ra đã tổng hợp vẫn có thể nhạy cảm nếu nhóm quá nhỏ hoặc có khả năng tái nhận dạng; cần phân loại riêng thay vì mặc định vô hại.

## 4. Vòng đời dữ liệu: từ tạo đến xóa có xác nhận

Một vòng đời điển hình:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Tạo và gắn policy
    ACTIVE --> EXPIRED: Tới retentionUntil
    EXPIRED --> PURGE_PENDING: Đưa vào lịch dọn
    PURGE_PENDING --> DELETING: Worker nhận việc
    DELETING --> DELETED: Xác nhận xóa
    DELETING --> PURGE_PENDING: Lỗi, retry có giới hạn
    ACTIVE --> HELD: Hold có thẩm quyền
    EXPIRED --> HELD: Hold có thẩm quyền
    PURGE_PENDING --> HELD: Hold trước khi xóa
    HELD --> EXPIRED: Gỡ hold và đã quá hạn
    HELD --> ACTIVE: Gỡ hold, chưa hết hạn
    DELETED --> [*]
~~~

**Điểm phân biệt cần thiết:** sau `retentionUntil`, việc đọc dữ liệu có thể phải bị chặn ngay dù quá trình xóa vật lý còn đang chạy. Nếu deadline dọn dẹp là sau thời điểm hết quyền sử dụng, cần đặt một **cửa sổ hoàn thành xóa** rõ ràng và theo dõi vi phạm.

Ở hệ phân tán, quá trình này không nhất thiết là một transaction duy nhất:

1. Ghi metadata thời hạn và định vị artifact theo policy.
2. Bộ quét chọn các artifact quá hạn, loại trừ hold có thẩm quyền.
3. Kiểm tra lại điều kiện ngay trước xóa; giành quyền xử lý bằng lease hoặc compare-and-set để tránh hai worker cùng thao tác xung đột.
4. Xóa dữ liệu ở nơi lưu thực tế theo thao tác **idempotent**: chạy lại không làm hỏng trạng thái.
5. Chỉ xác nhận `DELETED` sau khi nơi lưu trả điều kiện thành công phù hợp với hợp đồng; retry khi lỗi tạm thời.
6. Ghi audit/metric và tiếp tục kiểm tra replica, bản ghi versioned, snapshot, backup hoặc hệ thống phụ thuộc theo chính sách riêng.

Nếu job bị tắt giữa bước xóa dữ liệu và cập nhật metadata, lần chạy sau cần tự phục hồi. Có thể dùng bảng công việc bền vững/outbox hoặc state machine có thể chạy lại. Không mặc định delete trên object storage và update trên database tạo thành một transaction nguyên tử.

### Xử lý cạnh tranh và ngoại lệ

Một artifact có thể vừa được worker ghi bổ sung, vừa bị cleanup đánh dấu hết hạn. Hợp đồng phải xác định artifact có được cập nhật sau khi công bố hay không; đối với kết quả versioned, an toàn hơn là tạo phiên bản mới và có retention riêng.

Khi `legalHold` thay đổi trong lúc job xóa đang chọn dữ liệu, phải có cơ chế đồng bộ trạng thái và kiểm tra thẩm quyền. Kiểm tra hold một lần ở đầu batch chưa đủ để khẳng định không có race. Ngay cả với check lần cuối, cần thiết kế transaction/lease phù hợp nếu yêu cầu hold có hiệu lực tức thời.

## 5. Retention trong batch, streaming và xử lý phân tán

### 5.1. Batch: staging và kết quả công bố

Pipeline batch thường chạy theo chu kỳ: đọc nguồn → chuẩn hóa → lọc → join/group → ghi staging → kiểm tra chất lượng → publish.

- Gắn `runId` và thời điểm tạo cho mọi file/bảng staging, kể cả run thất bại.
- Khi publish thành công, đánh dấu kết quả có version và policy riêng; có thể dọn staging sau khi xác nhận việc công bố và khả năng rollback/khôi phục cần thiết.
- Nếu có retry hoặc resume, không xóa dữ liệu trung gian trước khi hết thời gian được phép tiếp tục job.
- Khi xóa theo partition, phải xác minh partition đó không chứa dữ liệu cần giữ của run hoặc tenant khác.
- Không đặt thời hạn kết quả bằng thời hạn staging một cách máy móc: bản tổng hợp được công bố có thể cần vòng đời khác.

### 5.2. Streaming: state, window và watermark

Trong streaming, trạng thái giữ dữ liệu qua nhiều sự kiện và phải tồn tại đủ lâu cho các bản ghi đến muộn. Ví dụ cửa sổ event time `[10:00, 10:05)` với allowed lateness 2 phút có thể cần tiếp nhận điều chỉnh kết quả cho đến mốc event time đã được watermark vượt qua `10:07`, theo ngữ nghĩa framework và trigger.

Không thể áp một TTL 5 phút tính từ lúc tạo state rồi mặc định đúng: dữ liệu có thể đến muộn, watermark dừng, hoặc job cần khôi phục. Hãy xác định rõ:

1. Mốc window kết thúc và điều kiện framework cho phép giải phóng state.
2. `allowedLateness` và cách xử lý late event (loại, cập nhật kết quả hay chuyển nhánh).
3. Tuổi của checkpoint/savepoint cần giữ để khôi phục và replay.
4. Phạm vi dedup: event ID phải còn trong state đủ lâu để ngăn bản phát lại theo bảo đảm mong muốn.
5. Cách dọn lỗi, retry queue, dead-letter và output topic độc lập với TTL state.

Nếu yêu cầu phục hồi cần state sống lâu hơn giới hạn được phép lưu dữ liệu thô, đó là **xung đột thiết kế phải giải quyết**, ví dụ giảm dữ liệu nhạy cảm trong state, thay key bằng token phù hợp, rút ngắn replay horizon hoặc điều chỉnh kiến trúc. Không bỏ qua retention chỉ vì framework tự lưu checkpoint.

### 5.3. Phân tán: nhiều nơi giữ bản sao

Một phép join lớn có thể tạo **shuffle files** trên nhiều worker; broker có bản sao giữa các node; database có replica; object storage có versioning và snapshots. Gửi lệnh xóa ở một node chưa đủ để khẳng định mọi bản sao liên quan đã biến mất.

Thiết kế cần ghi rõ trách nhiệm của từng lớp: local temp cleanup khi job kết thúc, quota và cleanup định kỳ cho worker chết đột ngột, TTL/state backend, lifecycle của topic/bucket, chính sách snapshot/backup và thời hạn riêng cho kết quả phân phối tới consumer. Với dữ liệu được chia sẻ xuống hệ thống khác, cần giao thức thông báo xóa hoặc hợp đồng quản trị dữ liệu với bên nhận.

## 6. Ví dụ Java 17: quyết định đối tượng nào đến hạn xóa

Đoạn code bên dưới **chỉ thực hiện logic lựa chọn artifact đủ điều kiện dọn**; không xóa file hoặc kết nối đến storage. Điều này giúp kiểm thử chính sách retention một cách xác định bằng `Clock.fixed`. Cơ chế xóa thật cần adapter riêng với phân quyền, idempotency, retry và audit như phần trước.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

public class RetentionDecisionDemo {
    enum DataClass { INTERMEDIATE, RESULT }

    record RetentionPolicy(Duration intermediateTtl, Duration resultTtl) {
        RetentionPolicy {
            if (intermediateTtl.isZero() || intermediateTtl.isNegative()
                    || resultTtl.isZero() || resultTtl.isNegative()) {
                throw new IllegalArgumentException("TTL must be positive");
            }
        }

        Duration ttlFor(DataClass dataClass) {
            return switch (dataClass) {
                case INTERMEDIATE -> intermediateTtl;
                case RESULT -> resultTtl;
            };
        }
    }

    record Artifact(
            String id,
            DataClass dataClass,
            Instant createdAt,
            Instant retentionUntil,
            boolean legalHold
    ) {}

    static Artifact register(String id, DataClass dataClass,
                             RetentionPolicy policy, Clock clock) {
        Instant createdAt = clock.instant();
        // Giữ mốc hết hạn cố định trong metadata khi tạo artifact.
        Instant retentionUntil = createdAt.plus(policy.ttlFor(dataClass));
        return new Artifact(id, dataClass, createdAt, retentionUntil, false);
    }

    static boolean canPurge(Artifact artifact, Instant now) {
        // Đúng tại retentionUntil cũng được xem là đã hết hạn.
        return !artifact.legalHold()
                && !now.isBefore(artifact.retentionUntil());
    }

    static List<String> expiredIds(List<Artifact> artifacts, Clock clock) {
        Instant now = clock.instant(); // Cùng một mốc cho toàn lượt chọn.
        return artifacts.stream()
                .filter(a -> canPurge(a, now))
                .map(Artifact::id)
                .sorted()
                .toList();
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-01-01T00:00:00Z");
        Clock creationClock = Clock.fixed(start, ZoneOffset.UTC);
        RetentionPolicy policy = new RetentionPolicy(
                Duration.ofHours(6),
                Duration.ofDays(30));

        Artifact temp = register(
                "temp-job-1", DataClass.INTERMEDIATE, policy, creationClock);
        Artifact result = register(
                "result-v1", DataClass.RESULT, policy, creationClock);
        Artifact heldTemp = new Artifact(
                "temp-on-hold",
                DataClass.INTERMEDIATE,
                temp.createdAt(),
                temp.retentionUntil(),
                true);
        List<Artifact> artifacts = List.of(temp, result, heldTemp);

        Clock afterSevenHours = Clock.fixed(
                start.plus(Duration.ofHours(7)), ZoneOffset.UTC);
        List<String> due = expiredIds(artifacts, afterSevenHours);
        if (!due.equals(List.of("temp-job-1"))) {
            throw new AssertionError("Unexpected cleanup candidates: " + due);
        }

        System.out.println("Eligible for purge: " + due);
        // Kết quả: [temp-job-1]. RESULT chưa hết hạn, heldTemp bị giữ.
    }
}
~~~

Điểm quan trọng của ví dụ:

- `retentionUntil` được xác định một lần ở thời điểm tạo và được lưu cùng artifact; bản ghi mới không tự động dùng hạn lưu của bản ghi cũ.
- Dùng `Instant` thay cho `LocalDateTime` để tránh phụ thuộc múi giờ của worker khi so sánh.
- Tại đúng thời điểm hết hạn, `!now.isBefore(retentionUntil)` trả `true`.
- `legalHold` chặn lựa chọn dọn, kể cả artifact đã quá hạn.
- `Clock.fixed` khiến ca kiểm thử không phụ thuộc giờ thực và không phải dùng `Thread.sleep`.
- `sorted()` giúp danh sách ứng viên có thứ tự ổn định phục vụ log/kiểm thử; thứ tự đó không quyết định mức ưu tiên xóa trong production.

Đây là **quyết định logic**, chưa chứng minh dữ liệu đã bị xóa. Adapter production phải xác minh artifact thuộc đúng tenant, quyền xóa, policy version và trạng thái hold **tại thời điểm thực hiện**; hạn chế quyền truy cập vào metadata có thể làm lộ vị trí dữ liệu.

### Gợi ý kiểm thử ranh giới bằng JUnit 5

Các ca dưới đây có thể đặt trong lớp test của `RetentionDecisionDemo` hoặc diễn đạt bằng assertion tương đương:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;

class RetentionDecisionTest {
    @Test
    void expiryBoundaryAndHold() {
        Instant expiry = Instant.parse("2026-01-01T06:00:00Z");
        var eligible = new RetentionDecisionDemo.Artifact(
                "a", RetentionDecisionDemo.DataClass.INTERMEDIATE,
                Instant.parse("2026-01-01T00:00:00Z"),
                expiry, false);
        var held = new RetentionDecisionDemo.Artifact(
                "b", RetentionDecisionDemo.DataClass.INTERMEDIATE,
                eligible.createdAt(), expiry, true);

        assertFalse(RetentionDecisionDemo.canPurge(
                eligible, expiry.minusNanos(1)));
        assertTrue(RetentionDecisionDemo.canPurge(eligible, expiry));
        assertFalse(RetentionDecisionDemo.canPurge(held, expiry));
    }
}
~~~

Nên bổ sung test cho chính sách không hợp lệ, clock tiến về trước/sau, cleanup hai worker chạy cùng lúc, lệnh xóa lỗi rồi retry, giữ/xóa bản sao có version và tình huống thay đổi legal hold trong quá trình xử lý. Những ca cuối cần kiểm thử tích hợp với storage thật trong môi trường cô lập.

## 7. Hiện thực việc xóa an toàn và có thể khôi phục

### 7.1. Tách policy engine, scheduler và storage adapter

Một thiết kế dễ mở rộng:

~~~text
Policy registry / metadata
          |
          v
Expiry selector (đồng hồ, policy, legal hold)
          |
          v
Durable cleanup queue / lease / CAS
          |
          v
Storage adapter (file, DB, object store, broker, state store)
          |
          v
Verification + audit + metrics
~~~

Scheduler thường chạy theo chu kỳ, chọn **batch giới hạn kích thước** rồi xử lý với số worker được điều tiết. Với bảng lớn, dùng partition/range theo thời gian và index phù hợp, tránh quét toàn bộ object mỗi lần. Tách tenant hoặc nhóm dữ liệu để tránh một luồng cleanup lớn gây nghẽn I/O của pipeline chính.

**Yêu cầu cho worker xóa:**

1. Chỉ chấp nhận artifact được quản lý bởi hệ thống và nằm trong namespace/tenant cho phép; không dựng đường dẫn tuyệt đối hoặc tên bucket bằng dữ liệu không tin cậy.
2. Dùng lease/compare-and-set để một worker nhận một công việc tại một thời điểm; có cơ chế tiếp quản khi lease hết hạn.
3. Xác minh lại thời hạn, policy version, trạng thái publish và hold trong phạm vi đồng bộ phù hợp trước thao tác.
4. Xóa theo API adapter có hành vi idempotent; ghi mã lỗi và retry có backoff, giới hạn tốc độ.
5. Chỉ đánh dấu hoàn tất khi đã đáp ứng điều kiện xác nhận của adapter; phân biệt xóa logic, hết hạn truy cập và xóa vật lý.
6. Ghi audit tối thiểu: ID không nhạy cảm, policy version, thời điểm, đối tượng lưu, kết quả và request ID; **không ghi lại payload**.
7. Báo động khi có backlog quá hạn, xóa thất bại liên tục hoặc nguy cơ vi phạm purge deadline.

Nếu dùng đường dẫn file, cần chống path traversal, symbolic link và race giữa kiểm tra đường dẫn với thời điểm xóa. Nếu object storage có versioning, một delete marker có thể **không xóa các phiên bản trước**; phải dùng API/lifecycle phù hợp để xử lý các version theo policy. Nếu dùng database soft delete, bản ghi vẫn tồn tại trên storage; cần có quy trình purge và xem xét bản sao/backup.

### 7.2. Retention trong backup, log và khóa mã hóa

Backup phục vụ khôi phục và thường không thể xóa từng record tức thời như bảng chính. Chính sách cần nêu thời hạn của snapshot, cơ chế hết hạn phiên bản và biện pháp ngăn khôi phục dữ liệu đã hết hạn trở lại môi trường đang hoạt động. Nếu restore từ backup cũ, job cần áp lại policy và các yêu cầu xóa đã phát sinh.

Log, trace và metrics cũng có thể chứa khóa khách hàng, dữ liệu nguồn, truy vấn, exception hoặc payload lỗi. Thiết lập retention riêng và **giảm dữ liệu nhạy cảm tại nơi ghi**, thay vì chỉ trông chờ vào cleanup.

**Crypto-erasure** có thể hỗ trợ xóa dữ liệu đã mã hóa bằng cách hủy khóa độc lập tương ứng, nhưng chỉ hiệu quả nếu các bản sao thực sự phụ thuộc vào khóa bị hủy và không còn đường giải mã khác. Không xem việc đổi một khóa dùng chung hoặc xóa một bản key reference là chứng cứ dữ liệu đã bị xóa hoàn toàn.

### 7.3. Kiểm soát khả năng xóa theo yêu cầu

Ngoài TTL định kỳ, hệ thống có thể cần xóa theo yêu cầu nghiệp vụ hoặc chính sách bảo vệ dữ liệu. Khi đó:

- Xác định danh tính/tenant và phạm vi dữ liệu liên quan; áp chính sách truy cập trước khi nhận yêu cầu.
- Truy theo lineage để tìm bản sao, output dẫn xuất, cache, checkpoint và nguồn phụ trợ có liên quan.
- Phân biệt dữ liệu có thể xóa trực tiếp với kết quả tổng hợp có chính sách riêng.
- Tôn trọng ngoại lệ hợp lệ như hold hoặc nghĩa vụ lưu trữ bắt buộc; không cho một tác nhân tùy ý đặt hay gỡ hold.
- Theo dõi tiến độ, deadline, lỗi và bằng chứng xác nhận; thông báo cho các hệ thống downstream theo hợp đồng.

## 8. Đo lường và cảnh báo hiệu lực retention

Chỉ cấu hình TTL là chưa đủ. Cần kiểm chứng dữ liệu thực tế có được xử lý đúng hạn hay không.

| Metric / bằng chứng | Ý nghĩa vận hành | Ví dụ hành động |
|---|---|---|
| `expired_objects_pending` | Số artifact hết hạn chưa xử lý | Phát hiện backlog và tăng tốc cleanup có kiểm soát |
| `oldest_pending_age_seconds` | Độ trễ lớn nhất của hàng đợi dọn | Cảnh báo nguy cơ vượt purge deadline |
| `purge_success_total` / `purge_failure_total` | Số thao tác thành công và thất bại | Xác định lỗi quyền, kết nối, khóa, rate limit |
| `purge_duration_seconds` | Thời gian xóa theo loại storage | Điều chỉnh batch/concurrency mà không nghẽn hệ thống |
| `held_objects_total` | Số artifact đang có hold | Kiểm tra hold có quyền hạn và kỳ rà soát |
| `expired_bytes_remaining` | Dung lượng quá hạn còn tồn đọng | Đánh giá hiệu quả dọn file, bảng và object |
| `orphan_temp_files_total` | File/bản ghi không còn job sở hữu | Phát hiện cleanup bị bỏ lỡ sau crash |
| Audit trạng thái / confirmation | Bằng chứng đã thực hiện theo policy | Đối chiếu metadata với dữ liệu còn trong storage |

Thiết lập SLO hoặc mục tiêu vận hành, ví dụ *“95% artifact đủ điều kiện được purge trong khoảng thời gian đã công bố, 100% artifact không thuộc hold không được vượt deadline chính sách”* **chỉ khi hệ thống thật có khả năng và nghĩa vụ đáp ứng các mốc đó**. Các tỷ lệ này là minh họa, không phải chuẩn bắt buộc. Đừng chỉ thống kê “đã gửi yêu cầu delete”; cần đo xác nhận kết quả và trường hợp retry quá hạn.

Với hệ đa tenant, phân quyền metric và log phù hợp; thống kê chi tiết ID hoặc số lượng nhỏ đôi khi cũng có thể làm lộ thông tin.

## 9. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Gán một TTL cho staging, checkpoint và output | Xóa sớm khả năng phục hồi hoặc giữ kết quả quá lâu | Policy riêng theo mục đích và loại dữ liệu |
| Cho rằng cache TTL đồng nghĩa dữ liệu đã xóa | Bản sao còn trong memory, replica, log hoặc backup | Kiểm kê toàn bộ lớp lưu trữ và kiểm chứng |
| Tính lại `retentionUntil` sau mỗi lần đọc | Kéo dài thời hạn ngoài dự kiến | Lưu mốc tuyệt đối bất biến hoặc quy định sliding TTL công khai |
| Dùng event time làm deadline vật lý không kiểm tra | Dữ liệu đến muộn bị xóa ngay hoặc state thiếu | Chọn mốc theo hợp đồng; dùng watermark theo ngữ nghĩa streaming |
| Chỉ dọn khi job thành công | Job chết để lại file tạm và staging | Cleanup qua scheduler độc lập và xử lý orphan |
| Xóa tất cả record quá hạn dù có hold | Vi phạm ngoại lệ bắt buộc giữ | Kiểm soát hold, quyền và race khi thao tác |
| Soft delete rồi coi là xóa vật lý | Payload còn tồn tại lâu dài | Có purge và chính sách backup/version |
| Không giới hạn tốc độ cleanup | Cleanup chiếm CPU, disk, network của pipeline | Batch nhỏ, throttle, ưu tiên theo deadline |
| Log toàn bộ payload để kiểm tra xóa | Tạo thêm một bản sao dữ liệu nhạy cảm | Ghi metadata tối thiểu và giữ log theo policy |

## 10. Bài tập vận dụng

Một hệ DATA_PROCESSING gồm batch mỗi đêm, luồng streaming cập nhật tổng doanh thu theo cửa sổ thời gian và API cung cấp kết quả. Batch tạo file staging; streaming giữ dedup state, checkpoint và DLQ; các kết quả được version hóa trên object storage.

1. Lập danh sách tất cả loại artifact và vị trí lưu, bao gồm log, replica và backup. Với mỗi loại, nêu owner, mục đích, dữ liệu nhạy cảm và điều kiện xóa.
2. Đề xuất chính sách retention cho staging, checkpoint, dedup state, DLQ và versioned output. Giải thích **lý do nghiệp vụ** và quan hệ với retry, allowed lateness, replay.
3. Vẽ state machine khi artifact đi từ `ACTIVE` tới `DELETED`; đưa thêm đường xử lý khi delete lỗi và legal hold xuất hiện.
4. Dùng `Clock.fixed` viết test ở thời điểm ngay trước, đúng và sau `retentionUntil`. Kiểm tra artifact có hold không bị chọn.
5. Giả lập hai cleanup worker nhận cùng một công việc. Thiết kế lease/CAS và retry để không đánh dấu sai trạng thái.
6. Đưa ra cách xác minh một output có version và bản backup liên quan đã được xử lý đúng policy, đồng thời giữ audit không chứa payload.

## 11. Checklist trước khi vận hành

- [ ] Có danh mục dữ liệu trung gian, state, checkpoint, retry, DLQ, output, log, backup và bản sao.
- [ ] Mỗi nhóm có owner, mục đích, phân loại bảo mật, policy version, mốc bắt đầu và deadline xóa.
- [ ] Phân biệt hết quyền truy cập với xóa hoàn tất; có trạng thái và bằng chứng kiểm chứng.
- [ ] TTL của window, dedup và checkpoint tương thích với allowed lateness, replay và recovery.
- [ ] Quy tắc xóa xét legal hold, tenant và quyền; xử lý được race và retry.
- [ ] Cleanup chạy độc lập, idempotent, giới hạn tốc độ và phát hiện artifact mồ côi.
- [ ] Lifecycle xử lý được versioning, replica, backup, restore và dữ liệu downstream theo hợp đồng.
- [ ] Không đưa payload nhạy cảm vào audit/log; giám sát backlog và deadline.
- [ ] Có test ranh giới thời gian, thất bại, restart, giữ lại và xác nhận xóa.

Quản lý thời hạn lưu dữ liệu trung gian và kết quả là một phần của **thiết kế pipeline an toàn**, không chỉ là thao tác dọn ổ đĩa. Khi retention gắn với mục đích, trạng thái xử lý, thời gian nghiệp vụ và khả năng khôi phục, hệ thống vừa hạn chế các bản sao tồn đọng vừa duy trì được tính đúng đắn của chuẩn hóa, lọc, join, tổng hợp và công bố dữ liệu.
