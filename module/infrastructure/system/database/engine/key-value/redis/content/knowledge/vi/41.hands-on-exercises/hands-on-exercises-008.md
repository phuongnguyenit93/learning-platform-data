# Xây hàng đợi Streams có xác nhận và xử lý lại

## Mục tiêu bài tập

Trong chương **Bài tập tổng hợp**, bạn sẽ xây một hàng đợi công việc bằng Redis Streams, có consumer group, xác nhận sau xử lý và thu hồi công việc bị bỏ dở.

Bài không dừng ở việc đọc được message. Bạn cần chứng minh:

- Message đã giao nhưng chưa hoàn tất vẫn có thể được tìm lại.
- Worker khác có thể xử lý công việc của worker đã dừng.
- Crash sau tác động nghiệp vụ nhưng trước ACK không làm tác động bị nhân đôi trong mô hình lab.
- Message lỗi không bị ACK như thành công.
- Retry, dead-letter và retention có policy rõ ràng.

Ví dụ dùng Redis Open Source 7.2 làm mốc; XAUTOCLAIM có từ 6.2 và response có phần deleted IDs từ Redis 7. Phần Java dùng Java 17, Spring Data Redis 3.5 và StringRedisTemplate đã cấu hình cho Redis lab.

Toàn bộ ID, report và timestamp là dữ liệu giả. Dùng instance/namespace riêng; các lệnh seed/reset không áp dụng lên queue đang có dữ liệu thật.

## 1. Chọn hợp đồng giao nhận

Hàng đợi của bài xử lý job build_report. Mỗi job có business ID ổn định, có thể được giao lại nhiều lần.

Mô hình mục tiêu là **xử lý có thể lặp, tác động phải được kiểm soát**:

```text
producer ghi message
    -> worker nhận trong consumer group
    -> message nằm trong pending entries list
    -> tác động nghiệp vụ được commit hoặc xác minh đã commit
    -> worker XACK
```

Nếu worker chết trước ACK, công việc có thể được giao lại. Vì vậy, đây không phải lời hứa rằng handler chỉ chạy đúng một lần.

### 1.1. Tác động nghiệp vụ của lab

Để có thể kiểm chứng hoàn chỉnh trên Redis, tác động lab được định nghĩa rất nhỏ: tạo một bản kết quả có khóa job_id trong một Hash kết quả.

```text
job-001 -> report:r-001
```

HSETNX tạo đúng một field theo job_id; field kết quả **chính là tác động lab**, không phải một cờ done được đặt trước một tác động khác.

Khi xử lý lại, worker kiểm tra kết quả đã có có cùng ý nghĩa hay không rồi mới ACK. Với render file, gửi email hoặc gọi dịch vụ bên ngoài, cần cơ chế idempotency/transaction của hệ đích; mẫu Hash này không tự bao phủ các tác động đó.

### 1.2. Những điều không được gộp

| Khái niệm | Ý nghĩa |
|---|---|
| Stream entry ID | Định danh một entry trong log Redis |
| job_id | Định danh công việc nghiệp vụ/idempotency |
| Consumer group | Theo dõi giao nhận cho một nhóm xử lý |
| Consumer name | Danh tính một worker trong group |
| PEL | Những entry đã giao nhưng chưa ACK |
| XACK | Xóa entry khỏi PEL của group, không chứng minh tác động ngoài Redis |
| Retention | Quyết định giữ/xóa payload trong Stream |

Hai entry khác nhau có thể cùng job_id nếu producer retry. Một job có thể được handler chạy nhiều lần, nhưng tác động lab chỉ được tạo một lần.

## 2. Thiết kế key và message

### 2.1. Namespace

```text
lab:jobs:{reports}:main       Stream chính
lab:jobs:{reports}:effects    Hash kết quả lab
lab:jobs:{reports}:dlq        Stream dead-letter khi mở rộng
```

Tag {reports} giúp các key liên quan cùng slot nếu triển khai thao tác nhiều key trên Cluster. Nó cũng đặt queue này trên một slot; không tự chia tải toàn bộ công việc.

Consumer group:

```text
report-workers
```

Hai worker lab:

```text
worker-a
worker-b
```

Trong triển khai thật, consumer name nên phân biệt các instance đang chạy đồng thời, chẳng hạn kèm instance ID. Dùng cùng tên cho nhiều process làm khó quan sát ownership và phục hồi.

### 2.2. Schema message

| Field | Hợp đồng |
|---|---|
| schema_version | Text 1 cho schema của bài |
| job_id | ID nghiệp vụ ổn định, không đổi khi retry cùng job |
| job_type | build_report |
| report_id | ID báo cáo giả cần tạo |
| created_at_ms | Unix milliseconds dạng text |

Ví dụ:

```text
schema_version 1
job_id job-001
job_type build_report
report_id r-001
created_at_ms 1795900000000
```

Không dùng Stream entry ID làm khóa idempotency nếu producer có thể tạo lại một entry cho cùng công việc. Nếu cùng job_id nhưng report_id khác, đó là collision/hợp đồng sai, không được coi là duplicate thành công.

## 3. Khởi tạo group đúng điểm bắt đầu

Trên Redis lab trống:

```text
XGROUP CREATE lab:jobs:{reports}:main report-workers 0-0 MKSTREAM
```

0-0 có nghĩa group sẽ nhận cả các entry có sẵn sau mốc đó. MKSTREAM tạo Stream rỗng khi chưa có key.

Nếu dùng $, group bắt đầu tại cuối Stream hiện tại; các entry đã tồn tại trước lúc tạo group không tự trở thành backlog của group mới. Đó là lựa chọn có chủ đích, không phải default vô hại. Xem [XGROUP CREATE](https://redis.io/docs/latest/commands/xgroup-create/).

Nếu group đã tồn tại, xác minh đúng môi trường và cấu hình. Không DESTROY rồi tạo lại chỉ để bỏ lỗi BUSYGROUP; thao tác đó làm thay đổi trạng thái giao nhận.

### 3.1. Seed có ID cố định để dễ theo dõi

Chỉ dùng các ID dưới đây trên fixture Stream mới:

```text
XADD lab:jobs:{reports}:main 1000-0 schema_version 1 job_id job-001 job_type build_report report_id r-001 created_at_ms 1795900000000
XADD lab:jobs:{reports}:main 1001-0 schema_version 1 job_id job-002 job_type build_report report_id r-002 created_at_ms 1795900001000
XADD lab:jobs:{reports}:main 1002-0 schema_version 1 job_id job-003 job_type build_report report_id r-003 created_at_ms 1795900002000
XLEN lab:jobs:{reports}:main
```

XLEN trả 3. ID 1000-0 trong lab là ID chủ động để transcript dễ đọc, không đại diện thời gian hiện tại. Không tính tuổi công việc thật từ các ID giả này.

Producer bình thường có thể dùng * và giữ ID server trả về:

```text
XADD lab:jobs:{reports}:main * schema_version 1 job_id job-004 job_type build_report report_id r-004 created_at_ms 1795900003000
```

Không cần chạy dòng job-004 trong transcript ba job cơ bản. XADD append một entry; timeout khi ghi có thể để kết quả chưa rõ. Với mốc Redis 7.2, retry XADD * có thể tạo entry khác cho cùng job_id. Xem [XADD](https://redis.io/docs/latest/commands/xadd/).

## 4. Nhận, xử lý và ACK một job

### 4.1. Nhận việc mới

Worker A:

```text
XREADGROUP GROUP report-workers worker-a COUNT 1 STREAMS lab:jobs:{reports}:main >
```

Kỳ vọng nhận 1000-0. Dấu > yêu cầu những entry chưa được giao cho group, không phải mọi entry chưa ACK.

Sau khi nhận:

```text
XPENDING lab:jobs:{reports}:main report-workers
XPENDING lab:jobs:{reports}:main report-workers - + 10
```

1000-0 đang pending, thuộc worker-a. Chưa ACK không có nghĩa message bị xóa khỏi Stream.

### 4.2. Thực hiện tác động lab

```text
HSETNX lab:jobs:{reports}:effects job-001 report:r-001
HGET lab:jobs:{reports}:effects job-001
```

Lần đầu HSETNX trả 1. Nếu trả 0, phải đọc field đang có và xác minh nó đúng bằng kết quả mong muốn của cùng công việc.

Chỉ sau khi tác động đã tồn tại đúng hợp đồng:

```text
XACK lab:jobs:{reports}:main report-workers 1000-0
XPENDING lab:jobs:{reports}:main report-workers
XLEN lab:jobs:{reports}:main
```

Kỳ vọng pending về 0, nhưng XLEN vẫn 3. ACK không xóa payload Stream. XACK trả số entry đã bỏ khỏi PEL; gọi lại cùng ID có thể trả 0 vì không còn pending. Xem [XACK](https://redis.io/docs/latest/commands/xack/).

### 4.3. Không dùng NOACK cho hợp đồng này

NOACK bỏ theo dõi pending cho entry nhận được. Nếu handler chết, bạn mất đường phục hồi dựa trên PEL như bài đang thiết kế.

Không chọn NOACK hoặc một API auto-ack chỉ để giảm thao tác rồi vẫn hứa xử lý lại khi worker chết. Xem [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

## 5. Tái hiện worker dừng trước tác động

Worker A nhận job tiếp:

```text
XREADGROUP GROUP report-workers worker-a COUNT 1 STREAMS lab:jobs:{reports}:main >
```

Kỳ vọng nhận 1001-0. Bây giờ dừng A hoặc chủ động không xử lý/không ACK trong lab.

Worker B đọc việc mới:

```text
XREADGROUP GROUP report-workers worker-b COUNT 1 STREAMS lab:jobs:{reports}:main >
```

B nhận 1002-0, không tự nhận 1001-0 đang pending của A. B hoàn tất job-003:

```text
HSETNX lab:jobs:{reports}:effects job-003 report:r-003
XACK lab:jobs:{reports}:main report-workers 1002-0
XPENDING lab:jobs:{reports}:main report-workers - + 10
```

Kỳ vọng còn 1001-0 ở PEL của A.

Đây là lỗi thiết kế thường gặp: worker chỉ liên tục XREADGROUP với >, còn pending cũ không bao giờ được thu hồi. Queue vẫn nhận job mới nhưng job của worker chết bị treo.

## 6. Đọc lại pending của chính consumer

Nếu A khởi động lại với cùng consumer name và có policy tiếp tục pending của mình:

```text
XREADGROUP GROUP report-workers worker-a COUNT 10 STREAMS lab:jobs:{reports}:main 0-0
```

Dùng ID lịch sử thay > để đọc các pending entry của **consumer đó**. Nó không tự lấy pending của mọi consumer trong group.

Đọc lại có thể làm thay đổi idle/delivery metadata. Nếu chạy bước quan sát này trước bài claim tiếp theo, hãy tính thời gian idle lại từ lần giao/đọc gần nhất.

### 6.1. Đừng lặp vô hạn trên message lỗi đầu tiên

Nếu luôn đọc từ 0-0, gặp một entry lỗi và không ACK, rồi quay lại ngay từ 0-0, worker có thể xử lý nóng cùng entry đó.

Một vòng đọc lịch sử cần cursor/progress theo lượt, giới hạn batch và policy retry. Khi hoàn tất một lượt, có thể quay lại sau khoảng thời gian thích hợp. Đừng để recovery chặn hoàn toàn việc mới hoặc để việc mới làm recovery bị bỏ quên.

Đối với worker mới có tên mới, dùng claim để nhận pending từ consumer cũ thay vì giả định đổi tên là tự kế thừa PEL.

## 7. Thu hồi bằng XAUTOCLAIM

### 7.1. Claim job của A về B

Trong lab, chọn min-idle-time là 1000 milliseconds. Sau khi 1001-0 đã idle ít nhất thời gian đó:

```text
XAUTOCLAIM lab:jobs:{reports}:main report-workers worker-b 1000 0-0 COUNT 10
```

Với fixture còn một pending hợp lệ, response ở Redis 7.x có ba phần:

```text
next cursor
claimed entries với ID và field/value
deleted IDs đã bị loại khỏi PEL vì payload không còn
```

Kỳ vọng claimed entries có 1001-0, owner chuyển sang worker-b. Nếu chưa đủ idle, danh sách claimed có thể rỗng.

Xử lý tác động rồi ACK:

```text
HSETNX lab:jobs:{reports}:effects job-002 report:r-002
HGET lab:jobs:{reports}:effects job-002
XACK lab:jobs:{reports}:main report-workers 1001-0
XPENDING lab:jobs:{reports}:main report-workers
HLEN lab:jobs:{reports}:effects
```

Sau khi cả ba job hoàn tất: pending=0 và HLEN effects=3.

### 7.2. Cursor không phải trang kết quả có kích thước cố định

Vòng reaper phải dùng cursor server trả làm start cho lần tiếp. Danh sách claim rỗng chưa đồng nghĩa đã quét hết nếu cursor còn khác 0-0.

Khi cursor về 0-0, lượt quét đã hết. Vẫn cần bắt đầu lượt mới sau khoảng chờ vì các entry chưa đủ idle lúc trước có thể đủ điều kiện sau đó.

COUNT là ngân sách claim/scan theo semantics command, không hứa luôn trả đủ số lượng. Đặt batch nhỏ, giới hạn công việc mỗi lượt và tránh busy-loop. Xem [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

### 7.3. Deleted IDs là tín hiệu mất payload

Ở Redis 7+, XAUTOCLAIM có thể gặp ID còn trong PEL nhưng payload đã bị XDEL/trim. Nó dọn tham chiếu PEL đó và trả ID trong phần deleted.

Đừng đếm những ID này như job xử lý thành công. Bạn không còn payload để chạy lại từ Stream; cần cảnh báo, đối soát nguồn và sửa retention.

Nếu dùng Redis 6.2 hoặc client adapter khác, response shape có thể khác; parser phải theo phiên bản, không hard-code ba phần cho mọi server.

### 7.4. XCLAIM khi đã có danh sách ID

Một cách khác là XPENDING có phân trang/chọn idle rồi XCLAIM:

```text
XPENDING lab:jobs:{reports}:main report-workers IDLE 1000 - + 10
XCLAIM lab:jobs:{reports}:main report-workers worker-b 1000 1001-0
```

XCLAIM kiểm tra điều kiện idle tại thời điểm claim. Danh sách XPENDING thu trước đó không phải khóa giữ công việc.

Không dùng FORCE như cách mặc định để “lấy cho được” một entry, vì nó thay đổi điều kiện thông thường của giao thức. Xem [XCLAIM](https://redis.io/docs/latest/commands/xclaim/).

## 8. min-idle-time không phải khóa thực thi

Claim thay ownership trong PEL; nó không giết thread cũ hoặc hủy RPC mà worker A đã gửi.

Timeline có thể xảy ra:

```text
A nhận job, bắt đầu tác động chậm
idle vượt ngưỡng
B claim cùng job
A và B đều tiếp tục chạy
```

Nếu tác động không idempotent hoặc không có cơ chế kiểm soát cạnh tranh ở hệ đích, hai worker vẫn có thể tạo hai tác động.

XACK cũng không nhận consumer name như điều kiện owner. Một worker cũ có thể gửi ACK cho entry của group; không coi ownership PEL là fencing token nghiệp vụ.

### 8.1. Chọn ngưỡng có tính tới công việc đang chờ

min-idle phải xét:

- Thời gian xử lý và timeout nghiệp vụ.
- Thời gian một entry nằm trong batch đã được giao nhưng chưa bắt đầu.
- Network pause, GC pause và thời gian shutdown.
- Tần suất reaper và giới hạn tài nguyên.

COUNT lớn cộng xử lý tuần tự có thể làm entry cuối batch trông “idle lâu” dù worker chưa chết. Không chọn ngưỡng chỉ dựa trên thời gian xử lý một job ngắn.

Ngưỡng 1 giây của lab chỉ để quan sát nhanh, không phải khuyến nghị production.

### 8.2. Tác động ngoài Redis

Các cách có thể phù hợp tùy hệ đích:

| Hệ đích | Cơ chế cần xem |
|---|---|
| Database nghiệp vụ | Transaction chứa thay đổi và khóa unique theo job_id |
| API bên ngoài | Idempotency key và cách truy vấn kết quả request chưa rõ |
| Object/file output | Tên/version có kiểm soát, commit/replace và đối soát |
| Tài nguyên có lease | Fencing/version được hệ đích thực sự kiểm tra |

Mẫu “SET NX done trước, sau đó gọi API” có khoảng crash làm mất tác động. Mẫu “gọi API xong rồi SET done” có khoảng crash làm lặp tác động. Không dùng một cờ Redis đơn giản để tuyên bố exactly-once cho hệ thống ngoài.

## 9. Crash sau tác động nhưng trước ACK

Dùng một job lab mới hoặc reset fixture riêng. Worker thực hiện:

```text
HSETNX lab:jobs:{reports}:effects job-002 report:r-002
```

Sau đó dừng trước XACK. Reaper claim và gọi lại cùng tác động.

HSETNX lần sau trả 0; HGET trả đúng report:r-002. Handler coi tác động đã có đúng nghĩa rồi ACK. HLEN không tăng cho job đó.

Nếu field đã có report:r-other, handler phải báo idempotency conflict, không ACK như thành công. Business ID tái sử dụng với nội dung khác cần được điều tra.

### 9.1. Duplicate từ producer cũng cần cùng quy tắc

Producer có thể XADD hai entry khác ID nhưng cùng job_id/report_id. Cả hai entry vẫn cần được xử lý/ACK theo group, trong khi kết quả nghiệp vụ chỉ có một.

Nếu muốn ngăn duplicate ngay ở đường xuất bản, cần giao thức dedup/outbox phù hợp với nguồn dữ liệu. Có consumer idempotent không tự bảo đảm producer không bỏ mất một job trước XADD.

### 9.2. Giữ dữ liệu idempotency đủ lâu

Nếu xóa kết quả/marker idempotency trước cửa sổ có thể replay, một job cũ có thể tạo tác động lần nữa.

Retention của kết quả, backup, redrive DLQ và tuổi replay phải được thiết kế cùng nhau. Không đặt TTL tùy tiện lên cả effects Hash rồi vẫn hứa chống trùng lâu dài.

## 10. Java worker có ACK thủ công

Ví dụ sau hiện thực tác động nhỏ của lab. Group phải được khởi tạo trước. Consumer name do ứng dụng truyền vào và phải riêng cho worker đang chạy.

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.connection.stream.StreamReadOptions;
import org.springframework.data.redis.core.HashOperations;
import org.springframework.data.redis.core.StreamOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ReportWorker {
    private static final String STREAM = "lab:jobs:{reports}:main";
    private static final String GROUP = "report-workers";
    private static final String EFFECTS = "lab:jobs:{reports}:effects";
    private static final Pattern TOKEN =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final StreamOperations<String, String, String> streams;
    private final HashOperations<String, String, String> effects;
    private final String consumerName;
    private final FailureSink failures;

    public ReportWorker(
            StringRedisTemplate redis,
            String consumerName,
            FailureSink failures) {
        Objects.requireNonNull(redis);
        requireToken(consumerName);
        this.consumerName = consumerName;
        this.failures = Objects.requireNonNull(failures);
        this.streams = redis.opsForStream();
        this.effects = redis.opsForHash();
    }

    public int pollNewOnce() {
        List<MapRecord<String, String, String>> records = streams.read(
            Consumer.from(GROUP, consumerName),
            StreamReadOptions.empty().count(1).block(Duration.ofSeconds(2)),
            StreamOffset.create(STREAM, ReadOffset.lastConsumed()));

        if (records == null || records.isEmpty()) {
            return 0;
        }
        processBatch(records);
        return records.size();
    }

    public int recoverSelectedOnce(
            Duration minIdle, RecordId... recordIds) {
        Objects.requireNonNull(minIdle);
        if (minIdle.isNegative() || minIdle.isZero()
                || recordIds == null || recordIds.length == 0) {
            throw new IllegalArgumentException("Invalid recovery request");
        }
        List<MapRecord<String, String, String>> records = streams.claim(
            STREAM, GROUP, consumerName, minIdle, recordIds);
        if (records == null) {
            throw new IllegalStateException("Missing claim result");
        }
        processBatch(records);
        return records.size();
    }

    private void processBatch(
            List<MapRecord<String, String, String>> records) {
        for (MapRecord<String, String, String> record : records) {
            try {
                processAndAck(record);
            } catch (RuntimeException failure) {
                failures.failed(record.getId().getValue(), failure);
            }
        }
    }

    public Outcome processAndAck(MapRecord<String, String, String> record) {
        Map<String, String> body = record.getValue();
        if (!"1".equals(body.get("schema_version"))
                || !"build_report".equals(body.get("job_type"))) {
            throw new IllegalArgumentException("Unsupported job contract");
        }

        String jobId = body.get("job_id");
        String reportId = body.get("report_id");
        requireToken(jobId);
        requireToken(reportId);
        long createdAt = Long.parseLong(body.get("created_at_ms"));
        if (createdAt <= 0) {
            throw new IllegalArgumentException("Invalid creation time");
        }

        String expectedEffect = "report:" + reportId;
        Boolean inserted = effects.putIfAbsent(EFFECTS, jobId, expectedEffect);
        if (inserted == null) {
            throw new IllegalStateException("Missing effect result");
        }
        if (!inserted) {
            String existing = effects.get(EFFECTS, jobId);
            if (!expectedEffect.equals(existing)) {
                throw new IllegalStateException("Idempotency conflict");
            }
        }

        Long acknowledged = streams.acknowledge(STREAM, GROUP, record.getId());
        if (acknowledged == null) {
            throw new IllegalStateException("Missing ACK result");
        }
        return new Outcome(inserted, acknowledged);
    }

    private static void requireToken(String value) {
        if (value == null || !TOKEN.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid job identity");
        }
    }

    public record Outcome(boolean effectCreated, long acknowledged) {}

    public interface FailureSink {
        void failed(String streamId, RuntimeException failure);
    }
}
```

### 10.1. Những điều đoạn code bảo đảm trong lab

- Validate hợp đồng trước tác động.
- Cùng job_id/report_id không tạo thêm field kết quả.
- Kết quả đã có phải đúng nghĩa trước ACK.
- Không ACK khi validation/tác động ném lỗi trước bước ACK.
- Entry được claim dùng lại cùng handler, không có một handler recovery bỏ qua kiểm tra.

FailureSink phải ghi nhận lỗi với correlation phù hợp, không chỉ bỏ qua. Nó không phải kho retry bền và không tự chuyển DLQ. Không log payload nhạy cảm hoặc credential.

Nếu ACK ném lỗi do mất phản hồi, trạng thái ACK có thể chưa rõ; tác động đã có và lần xử lý lại vẫn dùng cùng giao thức idempotency. ACK trả 0 cũng cần được quan sát trong bối cảnh đã ACK/không còn pending, không tự suy tác động thất bại.

### 10.2. Phạm vi recovery của Java ví dụ

recoverSelectedOnce dùng XCLAIM cho danh sách ID do reaper chọn. Nó không tự quét toàn bộ PEL. Triển khai reaper cần XPENDING có phân trang/chọn idle hoặc adapter XAUTOCLAIM theo driver đang dùng.

Không chỉ lấy một trang đầu cố định mãi, vì các pending phía sau có thể bị bỏ đói. CLI ở phần trước cung cấp quy trình XAUTOCLAIM hoàn chỉnh theo cursor.

Các API Java được mô tả tại [StreamOperations 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.x/api/org/springframework/data/redis/core/StreamOperations.html). Không suy ra rằng mọi wrapper Spring/driver đều có cùng một method auto-claim.

### 10.3. Quản lý vòng poll và connection

Ví dụ dùng count 1 để hạn chế số entry đã giao nhưng chưa bắt đầu. Ứng dụng có thể tăng batch sau khi đo và điều chỉnh idle threshold.

BLOCK có timeout hữu hạn giúp worker kiểm tra shutdown giữa các lượt. Không chia sẻ tùy tiện một connection đang block với các tác vụ cần phản hồi ngay; cấu hình connection/thread theo client và tải thực.

Nếu dùng listener container, chọn chế độ ACK thủ công và gọi ACK sau kết quả nghiệp vụ. Đọc tài liệu để phân biệt receive với receiveAutoAck; không mặc định tên listener đồng nghĩa xử lý an toàn. Xem [Spring Data Redis Streams](https://docs.spring.io/spring-data/redis/reference/3.5/redis/redis-streams.html).

## 11. Retry, backoff và poison message

### 11.1. Phân loại lỗi

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| Tạm thời | Hệ đích timeout, tài nguyên tạm thiếu | Giữ pending, thử lại theo policy |
| Vĩnh viễn theo payload | Schema không hỗ trợ, thiếu ID | Quarantine/DLQ có bằng chứng |
| Kết quả chưa rõ | Mất phản hồi sau commit | Truy vấn/idempotency, không đoán chưa chạy |
| Lỗi hạ tầng queue | Redis mất kết nối, NOGROUP, WRONGTYPE | Điều tra cấu hình/trạng thái; không ACK giả |

Không retry nóng một payload sai schema. Không ACK mọi exception để PEL đẹp hơn.

### 11.2. Delivery count không bằng số lần nghiệp vụ thất bại

XPENDING extended cho biết owner, idle và số lần giao. Đọc lại pending/claim có thể tăng delivery count; XAUTOCLAIM JUSTID lại có semantics counter khác.

Vì vậy, delivery count là tín hiệu quan sát, không phải sổ đếm chính xác của mọi lần gọi hệ đích thất bại. Nếu policy cần “tối đa 5 lần xử lý thực sự”, phải có attempt state được định nghĩa và lưu phù hợp. Xem [XPENDING](https://redis.io/docs/latest/commands/xpending/).

### 11.3. Backoff cần trạng thái hoặc lịch

min-idle-time cố định giúp tránh claim ngay, nhưng không tự tạo exponential backoff theo từng job.

Một thiết kế mở rộng có thể giữ next_retry_at và attempt metadata, hoặc dùng cấu trúc scheduling riêng. Khi reaper chưa tới hạn, nó không nên liên tục claim rồi bỏ qua, vì claim lại đổi idle/ownership và gây nhiễu.

Cần ngân sách cho việc mới và việc retry, giới hạn concurrency và cách xử lý downstream outage. Không tăng số worker vô hạn khi hệ đích đang lỗi.

## 12. Dead-letter và xử lý lại có chủ đích

DLQ là nơi giữ những job cần phân tích hoặc can thiệp, không phải thùng rác để bỏ lỗi.

Một entry DLQ nên chứa:

```text
source_stream
source_group
source_entry_id
job_id nếu đọc được
schema_version và payload gốc được bảo toàn
error_code có kiểm soát
attempt metadata theo policy
thời điểm chuyển và correlation
```

### 12.1. Thứ tự quyết định quan trọng

Không ACK nguồn rồi mới thử ghi DLQ: crash ở giữa làm mất cả đường retry lẫn bằng chứng.

Ghi DLQ trước rồi ACK nguồn tránh khoảng mất đó nhưng có khoảng tạo DLQ trùng nếu crash trước ACK. Cần dedup/handoff protocol theo source_stream + group + entry ID.

Nếu gom vào Lua hoặc transaction, phải xử lý type, group/pending, payload và các lỗi có thể xảy ra. Redis không có rollback chung cho mọi runtime error. Đừng coi XADD DLQ; XACK trong MULTI là bằng chứng tự động không thể mất/trùng dưới mọi loại lỗi.

Một giao thức tham khảo cho bài mở rộng:

```text
kiểm tra key/type và entry đang pending theo policy
    -> kiểm tra bản handoff đã có
    -> ghi DLQ có định danh/dedup rõ
    -> lưu quyết định handoff
    -> ACK nguồn
    -> trả kết quả có thể đối soát khi retry
```

Các key tham gia cần đúng slot trong Cluster. Nếu kiểm tra owner để tránh worker cũ chuyển DLQ, việc kiểm tra và handoff phải được bảo vệ; một XPENDING trước đó không giữ owner cố định.

### 12.2. Redrive không chỉ copy rồi quên

Khi lỗi đã được sửa:

1. Chọn đúng phạm vi DLQ và lưu quyết định xử lý.
2. Giữ business job_id nếu vẫn là cùng tác động cần hoàn tất.
3. Có thể tạo Stream entry ID mới cho lần redrive.
4. Bảo toàn liên kết tới entry lỗi trước đó.
5. Kiểm tra idempotency ở hệ đích.
6. Theo dõi thành công/thất bại và cập nhật trạng thái DLQ theo giao thức.

Đổi job_id tùy ý khi redrive có thể làm mất bảo vệ chống trùng. Giữ job_id nhưng đổi ý nghĩa payload cũng không an toàn; cần một nghiệp vụ/version mới được định nghĩa rõ.

## 13. Retention, payload và PEL

### 13.1. ACK không làm Stream nhỏ đi

XLEN đếm entry còn giữ trong Stream, gồm cả entry đã ACK. PEL chỉ là trạng thái giao nhận của một group.

Không dùng XLEN làm số job chưa xử lý. Cũng không dùng pending=0 để kết luận queue hết việc; có thể còn các entry mới chưa giao cho group.

### 13.2. Trim không được thiết kế chỉ theo kích thước đẹp

Với mốc Redis 7.2, MAXLEN/MINID thông thường không tự biết mọi tác động của mọi group đã hoàn tất. Trim payload đang pending làm recovery không còn dữ liệu.

Retention cần đủ cho:

- Thời gian ngừng worker/reaper.
- Retry/backoff và thời gian điều tra.
- Các group khác đang tiêu thụ cùng Stream.
- Khả năng replay/redrive theo cam kết.

MAXLEN xấp xỉ cũng không phải giới hạn bộ nhớ byte tuyệt đối; số entry và kích thước payload đều quan trọng. Xem [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

Nếu payload đã bị xóa nhưng ID còn pending, deleted IDs khi claim là cảnh báo mất khả năng phục hồi, không phải công cụ hoàn tất job.

### 13.3. Không xóa consumer còn pending để làm sạch danh sách

XGROUP DELCONSUMER có thể ảnh hưởng đường xử lý các pending thuộc consumer đó. Trước khi dọn consumer, phải chuyển/xử lý pending theo quy trình. Xem [XGROUP DELCONSUMER](https://redis.io/docs/latest/commands/xgroup-delconsumer/).

Không destroy group hoặc SETID tùy ý để bỏ backlog trong incident; đó là thay đổi semantics replay/giao nhận cần được đánh giá riêng.

### 13.4. Queue cần sống qua sự cố node

Stream, group và PEL vẫn phụ thuộc persistence/replication/failover của Redis. ACK hoặc XADD thành công không tự là cam kết không mất dữ liệu dưới mọi sự cố.

Nếu queue giữ công việc không tái tạo được, cần policy bộ nhớ không âm thầm eviction, persistence/backup và RPO/RTO phù hợp. Không đặt TTL ngắn lên cả main Stream để dọn message đã xử lý.

## 14. Quan sát và điều phối vận hành

Các command có mục tiêu:

```text
XINFO STREAM lab:jobs:{reports}:main
XINFO GROUPS lab:jobs:{reports}:main
XINFO CONSUMERS lab:jobs:{reports}:main report-workers
XPENDING lab:jobs:{reports}:main report-workers
XPENDING lab:jobs:{reports}:main report-workers IDLE 30000 - + 20
```

Theo dõi:

| Chỉ số | Câu hỏi |
|---|---|
| Group lag khi có nghĩa | Có nhiều entry mới chưa được giao không? |
| Pending count | Có nhiều công việc đã giao chưa hoàn tất không? |
| Pending age/idle | Có job bị bỏ lâu hoặc threshold không phù hợp không? |
| Delivery/claim count | Có retry loop hoặc worker thường chết không? |
| Processing latency | Job thực tế mất bao lâu, kể cả downstream? |
| Effect dedup hit/conflict | Duplicate bình thường hay collision business ID? |
| ACK result/error | Có mất phản hồi hoặc ACK không còn pending không? |
| Deleted pending IDs | Retention có làm mất payload cần retry không? |
| DLQ rate/age | Lỗi có được xử lý hay đang tích tụ? |

Lag và pending là hai phần khác nhau; last-delivered-id không phải mốc “đã xử lý xong”. Một số trạng thái có thể làm lag không xác định, cần đọc theo tài liệu/version. Xem [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/) và [XINFO CONSUMERS](https://redis.io/docs/latest/commands/xinfo-consumers/).

Không log toàn payload để làm metric. Dùng ID/correlation trong log có kiểm soát, không đưa từng job_id thành label metric cardinality cao.

Worker cần graceful shutdown: dừng nhận mới, cho công việc đang chạy thời gian hoàn tất trong deadline, ACK những tác động đã xác nhận, để phần chưa rõ còn có đường đối soát/retry.

## 15. Kiểm tra thứ tự và khả năng mở rộng

Trong một group, các worker chia việc; không phải mỗi worker đều nhận mọi entry. Muốn một nhóm độc lập khác nhận cùng log, dùng group khác với trạng thái ACK riêng.

Nhiều worker và retry không bảo đảm thứ tự hoàn tất theo Stream ID. Job 1002-0 có thể hoàn tất trước 1001-0 như transcript.

Nếu cần thứ tự theo report/account/entity, phải có partition/sequence guard phù hợp ở hệ đích. Một Stream toàn cục với nhiều worker không tự cho FIFO hoàn tất của từng nghiệp vụ.

Một Stream key thuộc một slot. Khi chia nhiều Stream để tăng tải, cần thiết kế routing, số group/consumer, reaper và metric theo partition. Không chỉ thêm consumer rồi suy mọi bottleneck sẽ giảm.

## 16. Bộ kiểm tra nghiệm thu

### 16.1. Các ca bắt buộc

| Ca | Điều cần chứng minh |
|---|---|
| Nhận job mới | Entry vào PEL đúng group/consumer |
| Xử lý rồi ACK | Tác động có trước ACK; pending giảm |
| ACK lặp | Không tạo lại tác động |
| Worker chết trước tác động | Reaper claim và hoàn tất được |
| Worker chết sau tác động, trước ACK | Replay không tạo thêm tác động lab |
| Hai entry cùng job_id/report_id | Cả hai được giải quyết, một kết quả nghiệp vụ |
| Cùng job_id khác report_id | Báo collision, không ACK giả thành công |
| Schema/payload sai | Không tạo tác động hoặc ACK như thành công |
| Claim quá sớm | Entry chưa đủ idle không bị lấy theo đường bình thường |
| Worker cũ tiếp tục sau claim | Hệ đích vẫn chống trùng; không dựa vào owner như khóa |
| Cursor có trang claim rỗng | Không kết luận hết nếu cursor còn tiếp |
| Payload đã trim nhưng PEL còn | Báo mất payload, không đếm thành công |
| DLQ write lỗi | Không làm mất đường xử lý nguồn |
| Downstream lỗi kéo dài | Backoff/budget, không retry nóng vô hạn |

Dùng fault injection hoặc điểm dừng có chủ đích giữa các bước. Không chỉ kill ngẫu nhiên rồi suy rằng không gặp duplicate nghĩa là thiết kế đúng.

Kiểm tra riêng số lần handler chạy và số tác động commit. Hai con số có thể khác nhau một cách hợp lệ.

### 16.2. Transcript kết thúc lab cơ bản

Với ba job ban đầu, sau khi A/B và recovery hoàn tất:

```text
XPENDING lab:jobs:{reports}:main report-workers
HLEN lab:jobs:{reports}:effects
HGETALL lab:jobs:{reports}:effects
XLEN lab:jobs:{reports}:main
```

Kỳ vọng:

```text
pending = 0
effects có job-001, job-002, job-003 với đúng report tương ứng
HLEN effects = 3
XLEN main = 3 nếu chưa trim/xóa
```

Nếu đã chạy phần producer duplicate/job-004, phải điều chỉnh fixture và kỳ vọng theo những entry đã thêm; không so mù với con số của transcript ba job.

### 16.3. Bài nộp

Người học cung cấp:

- Key/message schema và hợp đồng ACK.
- Transcript PEL, claim, replay và trạng thái cuối.
- Java handler/worker với ACK thủ công.
- Bằng chứng crash trước/sau tác động không làm mất hoặc nhân đôi tác động lab.
- Policy min-idle, retry, DLQ, retention và idempotency.
- Phân tích giới hạn đối với tác động ngoài Redis và sự cố persistence/failover.

Các câu hỏi tự kiểm tra:

1. Vì sao chỉ XREADGROUP với > không phục hồi job của worker chết?
2. PEL khác payload Stream như thế nào?
3. Claim có ngăn worker cũ tiếp tục tác động không?
4. Vì sao không đặt done trước khi gọi dịch vụ ngoài?
5. Delivery count có bằng số lần xử lý nghiệp vụ lỗi không?
6. Vì sao ACK rồi mới ghi DLQ nguy hiểm?
7. Khi nào trim làm mất khả năng retry?
8. Vì sao group lag bằng 0 vẫn có thể còn việc chưa hoàn tất?

Bài đạt yêu cầu phải chứng minh được vòng đời công việc qua những điểm ngắt, cùng cách phân biệt giao lại với tác động trùng. Đọc được message và gửi ACK mới chỉ là phần dễ của hàng đợi.
