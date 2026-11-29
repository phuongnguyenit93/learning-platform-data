# Phân biệt tiếp nhận dữ liệu với đã xử lý và đã công bố

> **Chương:** Bảo đảm kết quả  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một pipeline nhận 10.000 sự kiện thanh toán từ broker. Log ghi `received=10000` và `processed=10000`, nhưng bảng doanh thu bên ngoài chỉ có 9.950 giao dịch. Liệu 50 sự kiện đã mất? Không thể kết luận nếu chưa biết **received** được tăng lúc `poll`, **processed** được tăng sau khi parse hay sau khi ghi, và hệ thống chỉ coi dữ liệu là **published** khi transaction/manifest hoàn tất hay ngay khi `sendAsync` được gọi.

Một tình huống nguy hiểm khác xảy ra khi worker ghi kết quả vào cơ sở dữ liệu thành công, rồi mất kết nối trước khi nhận phản hồi. Worker không biết giao dịch đã commit hay chưa. Nếu nó coi timeout là chắc chắn thất bại và ghi cộng thêm lần nữa, kết quả có thể bị nhân đôi. Nếu nó coi lời gọi bất đồng bộ vừa được xếp hàng là đã công bố, người dùng có thể nhìn thấy báo cáo thiếu dữ liệu.

Trong DATA_PROCESSING, tính đúng đắn của pipeline không dừng ở việc đọc, chuẩn hóa, lọc, join hay aggregate chính xác. Nó còn phụ thuộc **ranh giới nhận trách nhiệm**, **bằng chứng xử lý**, **giao thức công bố**, **vị trí nguồn đã xác nhận**, và cách hệ thống khôi phục sau lỗi.

**Nguyên tắc trọng tâm:** *đã tiếp nhận* không đồng nghĩa *đã xử lý*, *đã xử lý* không đồng nghĩa *đã công bố*, và *đã công bố* cũng không tự đồng nghĩa *nguồn đã được xác nhận tiến độ*. Mỗi mốc cần định nghĩa rõ **ai xác nhận, bằng chứng gì, bền vững đến đâu, phạm vi nào, và điều gì xảy ra khi retry**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `fetched/observed`, `admitted/accepted`, `processed/classified`, `staged`, `sink committed/published` và `source acknowledged`.
2. Xác định **điểm cam kết trách nhiệm** đối với nguồn HTTP, file/batch, broker hoặc queue; không dùng một counter `received` mơ hồ.
3. Thiết kế trạng thái của từng bản ghi và trạng thái toàn job, phân biệt lỗi từng record với job chưa hoàn tất.
4. Giải thích crash windows: lỗi trước xử lý, sau xử lý, sau ghi sink nhưng trước acknowledgment, và sau checkpoint.
5. Dùng Java 17 mô phỏng source, decision ledger, sink idempotent, checkpoint và replay mà không cộng trùng kết quả.
6. Phân biệt *at-most-once*, *at-least-once* và *exactly-once* theo phạm vi được bảo đảm từ source đến sink.
7. Đối chiếu kết quả qua filter/dedup/join/group/window, tránh nhầm input records với output rows hay lượt retry.
8. Phối hợp batch staging, streaming checkpoint, window state, backpressure, transaction, retry và phân tán.
9. Thiết kế metric, audit trail, kiểm thử lỗi và recovery để chứng minh **kết quả người đọc nhìn thấy** phản ánh đúng dữ liệu đã cam kết.

## 2. Sáu mốc tiến độ cần gọi đúng tên

Một đường xử lý đơn giản có thể được mô tả như sau:

```mermaid
flowchart LR
    S["Nguồn: file, broker, HTTP"] --> F["FETCHED / OBSERVED"]
    F --> A["ADMITTED: nhận trách nhiệm"]
    A --> P["PROCESSED: quyết định / biến đổi"]
    P --> T["STAGED: kết quả tạm"]
    T --> C["COMMITTED / PUBLISHED"]
    C --> K["ACK / CHECKPOINT nguồn"]
    P --> Q["REJECT / QUARANTINE có reason"]
    Q --> C
```

Sơ đồ thể hiện **một thứ tự an toàn phổ biến** cho hệ thống ưu tiên không bỏ sót: ghi bền tác động cần thiết trước khi xác nhận nguồn. Giao thức exactly-once của một engine có thể phối hợp source-state-sink theo transaction/checkpoint và không dùng từng lời gọi theo đúng sơ đồ tuyến tính này.

| Mốc | Ý nghĩa chính | Điều **chưa** thể suy ra |
| --- | --- | --- |
| **FETCHED / OBSERVED** | Client đã thấy/đọc dữ liệu từ nguồn | Ứng dụng đã có trách nhiệm lưu hoặc xử lý bền vững |
| **ADMITTED / ACCEPTED** | Hệ thống nhận trách nhiệm theo hợp đồng ở một ranh giới cụ thể | Xử lý nghiệp vụ đã xong |
| **PROCESSED / CLASSIFIED** | Đã chạy logic và có quyết định hoặc kết quả tính toán | Output/decision đã tồn tại bền vững bên ngoài |
| **STAGED** | Đã viết dữ liệu vào khu vực tạm chưa công bố | Consumer nhìn thấy kết quả cuối hợp lệ |
| **COMMITTED / PUBLISHED** | Đã hoàn tất giao thức ghi và công bố theo policy | Nguồn chắc chắn đã ghi nhận checkpoint mới |
| **ACKNOWLEDGED / CHECKPOINTED** | Nguồn/engine ghi nhận vị trí có thể tiếp tục | Không còn replay hoặc side effect trùng ở mọi thành phần |

Định nghĩa này là **khung thiết kế**, không phải các enum/thuật ngữ bắt buộc của Java hay mọi broker. Một ứng dụng có thể gộp một số bước nếu có transaction đúng phạm vi; ứng dụng khác cần thêm trạng thái như `PROCESSING`, `RETRYING`, `QUARANTINED`, `COMMIT_UNKNOWN` và `CANCELLED`.

### Ví dụ từ một request

Người dùng gửi yêu cầu tạo báo cáo. Server trả phản hồi “đã tiếp nhận” sau khi thêm một job vào durable queue. Đó có thể là **accepted**, nhưng chưa phải báo cáo được tính hoặc xuất hiện trên trang tải xuống.

Sau đó worker đọc job, chạy normalize → filter → join → group, ghi kết quả vào staging. Đây là **processed/staged**, chưa phải published. Chỉ khi manifest/transaction công bố phiên bản báo cáo hợp lệ thì server mới có căn cứ báo **COMPLETED** theo hợp đồng.

Một câu “đã nhận yêu cầu” phải có ngữ nghĩa rõ: chỉ nhận bytes vào RAM, hay đã ghi bền vào hàng đợi? Hai trường hợp có mức bảo đảm phục hồi rất khác nhau.

## 3. Tách **đã thấy** và **đã nhận trách nhiệm**

Không nên dùng `receivedCount++` ở bất cứ nơi nào có callback tới, rồi coi nó là bằng chứng rằng dữ liệu đã được nhận an toàn.

### 3.1. Khi đọc từ file

`BufferedReader.readLine()` trả về một dòng không có nghĩa dòng ấy đã parse thành một logical record hợp lệ. Với CSV nhiều dòng trong một ô, số physical lines có thể khác số records. Nếu file bị lỗi giữa chừng, số dòng đã đọc cũng không chứng minh đã xử lý hết input snapshot.

Một batch cần biết:

- File/manifest/source version nào là nguồn chính thức.
- Số logical record đã parse, đang chờ, đã có quyết định.
- Phạm vi chunk/offset nào được commit.
- File output chính thức đã publish hay mới nằm ở staging.

Khi quy tắc cho phép retry toàn batch, trạng thái “đã đọc đến dòng 50.000” trong RAM không thể dùng làm checkpoint bền vững sau khi process crash.

### 3.2. Khi đọc từ broker

Broker có thể trả về hàng trăm message qua một lời gọi `poll`. Client đã **fetched** các message, nhưng các worker mới bắt đầu xử lý một phần. Nếu commit offset tương ứng với bản cuối đã fetch, những message còn lại trong buffer có thể bị bỏ qua khi consumer restart.

Với checkpoint biểu diễn **offset kế tiếp cần đọc**, một partition có các offset 100, 101, 102:

```text
Fetched:          100, 101, 102
Sink committed:   100, 101
Processing:       102 đang chạy

Safe checkpoint: nextOffset = 102
KHÔNG phải:       nextOffset = 103
```

Đây là ví dụ trên nguồn có offset nguyên liên tiếp. Các nguồn có thể có offset bỏ trống, cursor opaque hoặc quy tắc acknowledgment khác. Không tự chuyển mọi loại cursor thành phép cộng 1.

### 3.3. Khi nhận qua HTTP

Server trả `202 Accepted` thường có ý nghĩa yêu cầu đã được nhận để xử lý nhưng chưa hoàn tất, **nếu API thực hiện hợp đồng đó**. Tuy nhiên mã HTTP tự nó không chứng minh dữ liệu đã được ghi bền vào queue: ứng dụng phải thiết kế ranh giới nhận trách nhiệm và lưu bằng chứng.

Một API tốt có thể trả:

```json
{
  "jobId": "job-2026-011",
  "state": "ACCEPTED",
  "statusUrl": "/jobs/job-2026-011"
}
```

Client tra trạng thái sau đó, thay vì xem `ACCEPTED` là “báo cáo đã có”. Với xử lý đồng bộ, HTTP 200/201 có thể thể hiện một kết quả theo API contract khác; **không dùng riêng HTTP code để suy ra mọi side effect trong hệ phân tán đều atomic hoặc durable**.

### Ranh giới admission an toàn

Khi đầu vào không được phép mất, server không nên xác nhận đã tiếp nhận bền vững chỉ vì dữ liệu được đặt vào một queue RAM có thể mất khi crash. Một lựa chọn là:

1. Validate tối thiểu để xác định message có thể nhận.
2. Ghi vào durable log/queue hoặc transaction với commit rõ.
3. Chỉ sau khi storage xác nhận mới trả phản hồi accepted.
4. Khi quá tải/quota đầy, **từ chối nhận** hoặc yêu cầu upstream retry thay vì báo accepted rồi xóa.

Phải định nghĩa lúc nào trách nhiệm chuyển từ caller/source sang service. Nếu có **idempotency key** cho request, retry cùng yêu cầu phải trả về cùng job/ghi nhận logic, không tạo nhiều job độc lập.

## 4. “Đã xử lý” là trạng thái thuật toán hay trạng thái bền vững?

Một pipeline có thể có nhiều mức hoàn thành nội bộ:

```text
read
  → parse
  → normalize
  → validate
  → dedup
  → enrich / join
  → filter
  → group / aggregate
  → build decision/result
```

Khi code tạo xong một `Result` trong RAM, ta có thể nói **đã tính toán xong**. Nhưng nếu JVM chết ngay sau đó, result có thể biến mất. Do đó dùng tên metric có phạm vi rõ:

- `transformed_attempts_total`: số lượt hoàn thành transform, kể cả những lần retry.
- `classified_records_total`: số bản ghi có quyết định xử lý ở một phạm vi attempt.
- `decision_committed_total`: số quyết định đã được ghi bền vào ledger theo nguồn/epoch.
- `result_published_total`: số kết quả **đã công bố**, theo đơn vị output đã xác định.

**Processed không có một định nghĩa duy nhất được mọi framework dùng chung.** Một hệ thống có thể chỉ tăng `processed` khi side effect đã commit; hệ thống khác tăng sau transform. Người thiết kế phải ghi rõ định nghĩa thay vì suy đoán ý nghĩa từ tên metric.

### Filter không phải thất lạc

Một bản ghi có thể được đọc, parse thành công, nhưng bị loại theo policy: ví dụ giao dịch `CANCELLED` không được tính vào doanh thu `PAID`. Nó có thể là **processed = true**, **business accepted = false**, nhưng vẫn cần lưu quyết định `REJECTED/NOT_PAID` nếu hợp đồng yêu cầu audit.

### Lỗi dữ liệu khác chưa xử lý

Một record có `amount="oops"` có thể nhận quyết định `FAILED/BAD_AMOUNT` và được đưa vào quarantine. Nếu việc ghi quarantine đã commit, record có thể coi là **đã được giải quyết theo chính sách**, dù không được cộng vào doanh thu.

Ngược lại, một record còn đang retry vì DB timeout **chưa có quyết định terminal**. Không được biến nó thành FAILED cuối chỉ vì muốn tăng bộ đếm “đã xử lý”.

## 5. “Đã công bố” là gì nếu có nhiều sink?

*Published* hoặc *committed* cần gắn với **một đối tượng và một phạm vi**.

| Đầu ra | Bằng chứng công bố thường cần | Lưu ý |
| --- | --- | --- |
| File báo cáo đơn | File staging được kiểm chứng, được publish theo giao thức filesystem/storage | Đóng writer chưa phải công bố; atomic rename phụ thuộc storage |
| Tập nhiều file | Manifest/version chính thức trỏ đủ part đã chuẩn bị | Rename từng part không tạo atomic commit cho toàn tập |
| Bảng DB | Transaction commit hoặc bản ghi upsert có version được xác nhận | Commit timeout có thể cho trạng thái chưa biết |
| Queue/topic downstream | Broker xác nhận theo durability/transaction policy | `sendAsync` hoặc enqueue vào client buffer chưa chắc đủ |
| Object store | Object data và pointer/manifest được công bố theo consistency contract | Upload hoàn tất không tự có atomicity cho nhiều object |
| Dashboard materialized view | Phiên bản/trạng thái đủ điều kiện để reader nhìn thấy | Cache/CDN/replica có thể còn độ trễ hiển thị |
| Dead-letter/quarantine | Bản lỗi đã được lưu bền để tra cứu/replay | `logger.error` không thay durable quarantine |

Nếu pipeline ghi **hai sink độc lập**, chẳng hạn bảng doanh thu và audit ledger, cần xác định trạng thái `COMMITTED` ám chỉ cả hai đã đủ hay chỉ một sink. Khi một sink đã commit còn sink kia lỗi, không được tự tuyên bố cả pipeline thành công nếu hợp đồng yêu cầu tính nhất quán.

### Công bố không đồng nghĩa “mọi người lập tức nhìn thấy”

Một transaction có thể đã commit tại primary, nhưng replica/cache tìm kiếm còn có độ trễ. Đó là khác biệt giữa **durable commit/visibility theo consistency model** và **nhận biết của một client cụ thể**. Báo cáo trạng thái nên chỉ rõ điều gì được bảo đảm: dữ liệu đã được commit ở đâu, đã có phiên bản nào, và reader được phép nhìn thấy ở thời điểm nào.

### Chỉ công bố kết quả hoàn chỉnh

Một report batch có 20 partition có thể đã ghi 19 part vào staging. Nếu user thấy manifest `COMPLETED` quá sớm, họ có thể sử dụng một báo cáo thiếu dữ liệu.

Một giao thức phổ biến:

```text
NEW
  → RUNNING
  → STAGING (20 part được ghi)
  → VALIDATING (counts/amount/schema/version)
  → COMMITTING (publish manifest hoặc transaction)
  → PUBLISHED
```

Nếu bất kỳ bước nào thất bại, job phải có trạng thái khác như `FAILED`, `INCOMPLETE` hoặc `COMMIT_UNKNOWN`, và dữ liệu staging không bị trình bày như báo cáo final.

## 6. Một record có trạng thái xử lý; một job cũng có trạng thái riêng

Không nên dùng một enum duy nhất mô tả cả bản ghi và toàn batch.

### 6.1. Trạng thái của từng bản ghi

Một mô hình:

```mermaid
stateDiagram-v2
    [*] --> FETCHED
    FETCHED --> ADMITTED: chấp nhận trách nhiệm
    ADMITTED --> PROCESSING: worker bắt đầu
    PROCESSING --> DECIDED: success / reject / error có policy
    PROCESSING --> RETRY_PENDING: lỗi tạm thời
    RETRY_PENDING --> PROCESSING: attempt mới
    DECIDED --> STAGED: ghi kết quả / quyết định
    STAGED --> COMMITTED: sink xác nhận
    COMMITTED --> ACK_ELIGIBLE: đủ điều kiện tiến nguồn
    ACK_ELIGIBLE --> [*]
```

`DECIDED` có thể chứa `SUCCESS`, `REJECTED` hoặc `FAILED_QUARANTINED`; đó là **disposition nghiệp vụ**, không phải trạng thái commit. Một record có thể “phân loại FAILED” nhưng **quarantine được publish thành công**.

Nếu lỗi bất ngờ khiến worker dừng trước khi ra quyết định, trạng thái là `RETRY_PENDING`/`ABORTED`, không phải `FAILED_QUARANTINED` mặc định.

### 6.2. Trạng thái của job

| Trạng thái | Ý nghĩa | Có được báo output final đã có? |
| --- | --- | --- |
| `ACCEPTED` | Đã nhận trách nhiệm theo admission contract | Không |
| `RUNNING` | Công việc đang xử lý | Không |
| `DRAINING` | Ngừng nhận mới, còn in-flight | Không |
| `VALIDATED` | Bản ghi/aggregate đạt kiểm chứng | Chưa; còn commit |
| `COMMITTING` | Đang thực hiện công bố | Không tự suy đã hoàn tất |
| `PUBLISHED` | Giao thức công bố hoàn tất theo hợp đồng | Có, với phạm vi đã cam kết |
| `PUBLISHED_WITH_RECORD_ERRORS` | Kết quả được công bố, một số record lỗi đã quarantine theo policy | Có, nhưng cần nêu giới hạn chất lượng |
| `FAILED` | Không đủ điều kiện hoàn thành; output không final | Không |
| `CANCELLED` | Được yêu cầu hủy và đã ngừng theo policy | Không nếu chưa commit một phiên bản hợp lệ |
| `COMMIT_UNKNOWN` | Không rõ commit đã xảy ra sau timeout/disconnect | Chưa; cần xác minh trạng thái |

Nếu một job đã publish thành công rồi service mất kết nối khi ghi trạng thái UI, không được giả định kết quả biến mất. Cần **reconcile** với transaction ID/manifest/sink key để phục hồi trạng thái công bố.

## 7. Ranh giới dễ phát sinh lỗi nhất: sau sink commit, trước nguồn ack

Xét một consumer xử lý thanh toán `eventId=pay-42, amount=100`:

```text
1. source trả event offset 42
2. parse/normalize thành công
3. ghi vào sink
4. sink COMMIT thành công
5. worker crash TRƯỚC khi ack nextOffset=43
6. worker mới restart theo checkpoint cũ (42)
7. nguồn giao lại event offset 42
```

Đây là hành vi có thể xảy ra với **at-least-once**. Nếu sink dùng lệnh `UPDATE revenue = revenue + 100` và thực hiện lần hai, doanh thu sai thành 200.

Nếu sink dùng idempotency theo một định danh logic ổn định như `(tenantId,eventId,revision)`, retry có thể được nhận diện là **cùng đóng góp**. Tuy nhiên, nếu cùng ID mà payload khác, phải có policy conflict hoặc version resolution; **không đơn giản bỏ qua mọi dữ liệu có ID trùng**.

### Bốn khoảng lỗi điển hình

| Thời điểm crash | Nguồn đã ack? | Sink đã commit? | Hành vi cần có khi recovery |
| --- | --- | --- | --- |
| Trước khi xử lý | Chưa | Chưa | Đọc lại và xử lý |
| Sau khi tính trong RAM, trước ghi sink | Chưa | Chưa | Đọc lại; không phụ thuộc accumulator RAM bị mất |
| Sau khi sink commit, trước ack | Chưa | Rồi | Replay có thể xảy ra; sink idempotent/transactional |
| Sau khi ack an toàn | Rồi | Theo hợp đồng đã commit | Resume sau offset; state/sink phải nhất quán |

Một trường hợp thứ năm đặc biệt quan trọng là **commit response timeout**. Worker không biết sink đã commit hay chưa. Không thể gán chắc chắn “thất bại” hoặc “thành công” chỉ dựa vào timeout; phải dùng idempotent retry, transaction status, commit marker hoặc reconciliation theo khóa nghiệp vụ.

### Vì sao “ack trước rồi ghi” nguy hiểm?

Nếu nguồn được ack trước khi ghi bền và process chết giữa chừng, nguồn có thể **không giao lại** sự kiện, khiến kết quả bị mất. Đây là mặt trái của **at-most-once** khi không có một kênh phục hồi khác.

Không có thứ tự hai lời gọi riêng lẻ nào tự giải quyết tất cả crash windows. Cần cơ chế idempotency/dedup, giao thức transaction/checkpoint phối hợp hoặc mô hình nguồn có thể replay và kết quả có thể tái lập.

## 8. Java 17: mô phỏng processed, sink committed và checkpoint khác nhau

Chương trình dưới đây dùng **một partition có offset nguyên liên tiếp** và năm bản ghi, gồm thanh toán hợp lệ, bản bị loại theo policy và bản lỗi số tiền. Nó mô phỏng ba lượt chạy:

1. Xử lý, commit và ack hai record rồi **dừng có kiểm soát**.
2. Tiếp tục từ offset 2; commit offset 2, sau đó ghi decision offset 3 nhưng **cố tình crash trước checkpoint 4**.
3. Tiếp tục từ offset 3; record 3 được xử lý lại, sink nhận ra cùng quyết định nên không nhân đôi, rồi xử lý offset 4.

Trong demo, `SimulatedSink` và `Checkpoint` đều là object **trong RAM và được giữ nguyên giữa ba lần gọi**. Chúng được đặt tên “simulated” có chủ đích: chương trình minh họa **thứ tự các mốc và idempotency**, **không chứng minh dữ liệu bền khi JVM/OS thực sự crash**. Trong production, thay bằng sink và checkpoint/transaction có durability cùng consistency contract tương ứng.

Các quyết định:

- `SUCCESS`: giao dịch `PAID`, amount hợp lệ, được đưa vào tổng.
- `REJECTED`: `CANCELLED` hợp lệ, không đóng góp doanh thu.
- `FAILED`: dữ liệu không hợp lệ; demo lưu **decision lỗi** vào cùng simulated sink để có bằng chứng. Ứng dụng thực có thể dùng durable quarantine riêng.
- Mỗi bản ghi đầu vào được phân loại **một kết quả terminal** theo quy tắc trước khi commit.

Lưu thành `ReceiptProcessingPublicationDemo.java` và chạy bằng Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class ReceiptProcessingPublicationDemo {
    enum Disposition { SUCCESS, REJECTED, FAILED }

    record RawEvent(
        long offset,
        String eventId,
        String status,
        String region,
        String amountText
    ) {
        RawEvent {
            if (offset < 0) {
                throw new IllegalArgumentException("Negative offset");
            }
            Objects.requireNonNull(eventId, "eventId");
        }
    }

    record Decision(
        long offset,
        String eventId,
        Disposition disposition,
        String reason,
        String region,
        BigDecimal amount
    ) {}

    static Decision failed(RawEvent raw, String reason) {
        return new Decision(
            raw.offset(), raw.eventId(),
            Disposition.FAILED, reason, null, null
        );
    }

    static Decision classify(RawEvent raw) {
        String id = raw.eventId().strip();
        if (!id.matches("[A-Za-z0-9-]{1,32}")) {
            return failed(raw, "BAD_ID");
        }

        String status = raw.status() == null
            ? "" : raw.status().strip()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            return failed(raw, "BAD_STATUS");
        }

        String region = raw.region() == null
            ? "" : raw.region().strip()
                .toUpperCase(Locale.ROOT);

        if (!Set.of("HCM", "HN").contains(region)) {
            return failed(raw, "BAD_REGION");
        }

        String value = raw.amountText() == null
            ? "" : raw.amountText().strip();

        if (!value.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            return failed(raw, "BAD_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(value)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (status.equals("CANCELLED")) {
            return new Decision(
                raw.offset(), raw.eventId(),
                Disposition.REJECTED, "NOT_PAID", null, null
            );
        }

        return new Decision(
            raw.offset(), raw.eventId(),
            Disposition.SUCCESS, "ACCEPTED",
            region, amount
        );
    }

    // Mô phỏng sink đã commit: giữ mỗi offset đúng
    // một decision terminal. KHÔNG phải durable store.
    static final class SimulatedSink {
        private final Map<Long, Decision> committed =
            new HashMap<>();

        void commit(Decision decision) {
            Decision previous = committed.putIfAbsent(
                decision.offset(), decision);

            if (previous != null &&
                    !previous.equals(decision)) {
                throw new IllegalStateException(
                    "Conflicting replay at offset "
                    + decision.offset()
                );
            }
            // Cùng offset và cùng decision: no-op idempotent.
        }

        int uniqueCommitted() {
            return committed.size();
        }

        Map<Disposition, Long> counts() {
            return committed.values().stream()
                .collect(Collectors.groupingBy(
                    Decision::disposition,
                    Collectors.counting()
                ));
        }

        Map<String, BigDecimal> revenue() {
            return committed.values().stream()
                .filter(d -> d.disposition()
                    == Disposition.SUCCESS)
                .collect(Collectors.toMap(
                    Decision::region,
                    Decision::amount,
                    BigDecimal::add
                ));
        }
    }

    // Mô phỏng source checkpoint: lưu offset KẾ TIẾP.
    // Chỉ đúng cho một partition có offset liên tiếp.
    static final class Checkpoint {
        private long nextOffset = 0;

        long nextOffset() {
            return nextOffset;
        }

        void advance(long expectedCurrent) {
            if (nextOffset != expectedCurrent) {
                throw new IllegalStateException(
                    "Checkpoint gap/concurrent change");
            }
            nextOffset = Math.addExact(
                expectedCurrent, 1L);
        }
    }

    // maxAcknowledged: số record tối đa được ack trong run.
    // failureOffset: ném lỗi sau sink commit, trước ack.
    static int consume(
        List<RawEvent> source,
        SimulatedSink sink,
        Checkpoint checkpoint,
        int maxAcknowledged,
        Long failureOffset
    ) {
        Objects.requireNonNull(source, "source");
        if (maxAcknowledged < 0) {
            throw new IllegalArgumentException("Negative limit");
        }

        long expected = checkpoint.nextOffset();
        int acknowledged = 0;

        for (RawEvent raw : source) {
            if (acknowledged >= maxAcknowledged) {
                break; // Ngừng nhận thêm record cho run.
            }

            if (raw.offset() < expected) {
                continue; // Đã ack trong checkpoint trước.
            }
            if (raw.offset() != expected) {
                throw new IllegalStateException(
                    "Unexpected/gap offset " + raw.offset());
            }

            // PROCESS: chỉ tạo quyết định trong RAM.
            Decision decision = classify(raw);

            // PUBLISH mô phỏng: lưu decision vào sink.
            sink.commit(decision);

            // Giả lập khoảng nguy hiểm sau commit,
            // trước khi checkpoint nguồn tiến.
            if (failureOffset != null
                    && raw.offset() ==
                        failureOffset.longValue()) {
                throw new IllegalStateException(
                    "Injected failure after sink commit");
            }

            // ACK: chỉ tiến khi sink.commit đã thành công.
            checkpoint.advance(expected);
            expected++;
            acknowledged++;
        }
        return acknowledged;
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<RawEvent> source = List.of(
            new RawEvent(0, "pay-01",
                "PAID", "HCM", "100.00"),
            new RawEvent(1, "pay-02",
                "CANCELLED", "HN", "50.00"),
            new RawEvent(2, "pay-03",
                "PAID", "HCM", "40.00"),
            new RawEvent(3, "pay-04",
                "PAID", "HN", "oops"),
            new RawEvent(4, "pay-05",
                "PAID", "HN", "20.00")
        );

        SimulatedSink sink = new SimulatedSink();
        Checkpoint checkpoint = new Checkpoint();

        // Run 1: dừng sau hai record đã commit/ack.
        int first = consume(
            source, sink, checkpoint, 2, null);
        check(first == 2, "Wrong first-run count");
        check(checkpoint.nextOffset() == 2,
            "Checkpoint after first run");
        check(sink.uniqueCommitted() == 2,
            "Sink after first run");

        // Run 2: xử lý offset 2 và 3; crash sau
        // sink commit offset 3 nhưng chưa ack offset 3.
        boolean injected = false;
        try {
            consume(source, sink, checkpoint,
                Integer.MAX_VALUE, 3L);
        } catch (IllegalStateException error) {
            if (!"Injected failure after sink commit"
                    .equals(error.getMessage())) {
                throw error;
            }
            injected = true;
        }

        check(injected, "Fault injection not triggered");
        check(checkpoint.nextOffset() == 3,
            "Offset 3 must remain unacknowledged");
        check(sink.uniqueCommitted() == 4,
            "Sink should contain offset 3 already");

        // Run 3: đọc lại offset 3, sink no-op cùng
        // decision rồi xử lý/commit offset 4.
        int third = consume(
            source, sink, checkpoint,
            Integer.MAX_VALUE, null);

        check(third == 2, "Wrong replay count");
        check(checkpoint.nextOffset() == 5,
            "All five offsets must be acknowledged");
        check(sink.uniqueCommitted() == 5,
            "No duplicate published decision");

        Map<Disposition, Long> counts = sink.counts();
        check(counts.get(Disposition.SUCCESS) == 3L,
            "Wrong success");
        check(counts.get(Disposition.REJECTED) == 1L,
            "Wrong rejected");
        check(counts.get(Disposition.FAILED) == 1L,
            "Wrong failed");

        Map<String, BigDecimal> totals = sink.revenue();
        check(totals.get("HCM").compareTo(
            new BigDecimal("140.00")) == 0,
            "Wrong HCM revenue");
        check(totals.get("HN").compareTo(
            new BigDecimal("20.00")) == 0,
            "Wrong HN revenue");

        System.out.println("After first run: next=2, sink=2");
        System.out.println("After failure: next=3, sink=4");
        System.out.println("After replay: next=5, sink=5");
        System.out.println(
            "Decisions: 3 SUCCESS, 1 REJECTED, 1 FAILED");
        System.out.println("Revenue HCM=140.00 HN=20.00");
        System.out.println("Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
After first run: next=2, sink=2
After failure: next=3, sink=4
After replay: next=5, sink=5
Decisions: 3 SUCCESS, 1 REJECTED, 1 FAILED
Revenue HCM=140.00 HN=20.00
Reconciliation: PASS
```

### Diễn tiến cần hiểu chính xác

| Thời điểm | Processing đã đi tới | Sink có decision theo offset | Checkpoint `nextOffset` |
| --- | --- | --- | ---: |
| Bắt đầu | Chưa | Không có | 0 |
| Run 1 kết thúc | 0–1 | 0–1 | 2 |
| Run 2 xử lý 2 | 0–2 | 0–2 | 3 |
| Run 2 crash sau sink của 3 | 0–3 | 0–3 | **3** |
| Run 3 replay 3 | 0–3 | 0–3 (no-op) | 4 |
| Run 3 xử lý 4 | 0–4 | 0–4 | 5 |

Ở điểm crash, sink chứa **4 decision**, nhưng nguồn chỉ đã xác nhận **3 offset**. Không được giải thích sự chênh lệch này là thất thoát hay làm cho checkpoint nhảy tới 4 mà chưa qua giao thức. Khi replay từ 3, cùng quyết định đã ghi được kiểm tra và no-op, sau đó checkpoint mới tiến.

Số **lượt xử lý** trong ba attempt có thể lớn hơn số logical record vì offset 3 được classify lại. Số logical decision được commit cuối cùng vẫn là 5. Hai metric có phạm vi khác nhau đều có thể đúng.

### Giới hạn mô phỏng và điều không được suy ra

1. `SimulatedSink` và `Checkpoint` chỉ là RAM trong **cùng JVM**. Lỗi được mô phỏng bằng exception; chúng không sống qua kill process hoặc mất điện. Hệ thống thật cần storage bền và giao thức phối hợp.
2. `Map<Long,Decision>` chặn duplicate theo **offset** của một partition. Trong thực tế, cùng `eventId` có thể xuất hiện ở offset khác hoặc partition khác; muốn chống trùng nghiệp vụ cần định danh `(tenantId,eventId,revision)` và resolver conflict/version.
3. `SimulatedSink.commit` chạy đồng bộ và trả sau khi map cập nhật. RPC bất đồng bộ với sink thật có thể timeout trước/sau commit; code production cần xử lý **COMMIT_UNKNOWN**.
4. Demo xử lý tuần tự một partition có offset 0–4 liên tiếp. Khi nhiều partition hoặc offset không liên tục, dùng checkpoint/ack protocol của source, không dùng một biến số chung.
5. Demo giữ một record lỗi `FAILED/BAD_AMOUNT` như một decision đã được “publish” trong sink giả lập. Production cần bảo đảm **quarantine/decision ledger** được lưu bền nếu muốn ack qua record lỗi.
6. Không có transaction đa sink, watermark, keyed state, concurrency hay backpressure. Đây là ví dụ chứng minh **các mốc khác nhau**, không phải một hệ thống streaming production hoàn chỉnh.
7. `classify` validate amount trước policy `CANCELLED`. Hệ thống khác có thể chọn thứ tự khác, nhưng cần công bố một rule nhất quán để tránh một record vừa rejected vừa failed.
8. `BigDecimal` dùng hai chữ số thập phân trong ví dụ; doanh thu theo nhiều currency phải tách khóa hoặc chuyển đổi theo chính sách riêng, không cộng mù.

## 9. Đếm đúng: input, accepted, processed, published và acknowledged

Một dashboard có thể hiển thị:

```text
source_fetched_attempts = 1,200
logical_input_unique    = 1,000
processing_attempts     = 1,080
classified_terminal     = 1,000
sink_committed_decisions= 1,000
source_acknowledged     = 1,000
```

Đây là **ví dụ về các đơn vị khác nhau**, không phải sáu tập con của cùng một phép cộng. Có thể có nhiều fetch/processing attempt do replay; một input logical đã được xử lý lại nhưng không tạo decision mới ở sink.

### Ranh giới cho mỗi bộ đếm

| Metric | Đếm cái gì? | Có thể tăng do retry? |
| --- | --- | --- |
| `fetched_attempts_total` | Lượt message được source/client giao trong attempt | Có |
| `admitted_unique_total` | Logical request/record được service nhận trách nhiệm | Không nếu idempotency đúng phạm vi |
| `processing_attempts_total` | Số lần thực thi xử lý | Có |
| `classified_records_total` | Logical record có một quyết định cuối trong snapshot được xét | Không khi chỉ xét một committed version |
| `staged_output_rows` | Dòng/artifact đang chờ commit | Có thể có bản thừa từ attempt fail |
| `published_output_rows` | Dòng/artifact đã công bố theo phiên bản | Tùy upsert/correction, không cộng attempt mù |
| `acknowledged_source_records` | Logical source positions được xác nhận trong phạm vi | Không nên cộng lại sau restart |
| `replayed_total` | Lượt phát lại hoặc xử lý lại được phát hiện | Có |
| `quarantined_committed_total` | Record lỗi đã lưu bền theo policy | Không nên nhân logical record |
| `commit_unknown_total` | Lần commit chưa xác định kết quả | Có thể cần reconcile |

**Không gán `processed = input` làm bằng chứng report đã xuất hiện.** Tính đúng của thuật toán và tính đúng của công bố là hai điều kiện riêng.

### Phương trình đối soát theo giai đoạn

Với một batch đã phân loại hết và mỗi record nhận đúng một disposition:

\[
N_{\text{input}}
=N_{\text{success}}+N_{\text{rejected}}+N_{\text{failed}}.
\]

Nếu còn bản chưa xử lý vì job dừng:

\[
N_{\text{expected}}
=N_{\text{attempted unique}}+N_{\text{unprocessed}},
\]

**chỉ khi** manifest/snapshot nguồn cho `N_expected` tin cậy và hai nhóm được định nghĩa không chồng lấp. Không đổi `unprocessed` thành `failed`.

Khi công bố, còn phải kiểm tra **conservation giữa quyết định và sink**:

\[
N_{\text{committed decisions}}
=N_{\text{success published}}
+N_{\text{rejected audited}}
+N_{\text{failed quarantined}},
\]

nếu hệ thống yêu cầu ghi bền cả ba nhóm và mỗi nhóm lưu một decision duy nhất. Nếu một SUCCESS sinh nhiều dòng sau join/fan-out hoặc một aggregate group đại diện cho nhiều event, **số output rows** không còn bằng số input records; dùng thêm lineage và số contribution.

## 10. Cardinality: xử lý một record không nhất thiết công bố một dòng

Một pipeline có thể biến N input thành K output bằng những phép hợp lệ:

| Stage | Quan hệ số lượng | Cách đối chiếu |
| --- | --- | --- |
| `map` một-một | Một input → một output nếu thành công | Count trước/sau, có đường lỗi riêng |
| `filter` | Một input → 0 hoặc 1 output | `pass + reject = eligible input` |
| Dedup | Một message → accepted hoặc duplicate/conflict | Tách messages khỏi unique event IDs |
| `flatMap` | Một input → 0..n output | `Σ fanout(i)`, không ép output=input |
| Inner join many-to-one | Một input → 0 hoặc 1 match | `matched + unmatched = candidate input` |
| Join one-to-many | Một input → nhiều match | Kiểm tra uniqueness/reference cardinality |
| Group/aggregate | N accepted contributions → K nhóm | `Σ groupCount = N accepted contributions` |
| Top-K | Chỉ giữ một số ứng viên | Ghi candidate count và selection policy |
| Window sliding | Một event → nhiều window contributions | Đếm số assignment, không chỉ raw record |
| Correction | Một event mới có thể thay hiệu lực event cũ | Ghi delta/upsert/retraction, không cộng hai snapshot |

Ví dụ 1.000 đơn hàng được group theo region thành 12 dòng báo cáo. `published_rows=12` là đúng nếu tổng `groupCount` bằng số sự kiện được chấp nhận theo policy. Không được nói 988 bản “chưa xử lý” chỉ vì output không còn một dòng cho mỗi order.

### Đối chiếu số tiền độc lập với số lượng

Ngay cả khi mọi record đều có decision, doanh thu có thể sai do:

- Nhân dòng trong join một-nhiều.
- Gộp các currency khác nhau.
- Cộng cả revision cũ và revision mới.
- Retry tạo đóng góp trùng.
- Làm tròn sai ở local/global aggregate.
- Gán sai event-time window.

Với một tập đóng góp cuối đã xác định và cùng đơn vị:

\[
\sum_{\text{accepted logical events}}\mathrm{amount}
=
\sum_{\text{committed groups}}\mathrm{amountTotal},
\]

khi mỗi accepted event đóng góp đúng một lần vào đúng một nhóm. Với sliding windows hoặc correction, phải so theo **tập đóng góp và luật cập nhật** tương ứng.

## 11. At-most-once, at-least-once và exactly-once theo phạm vi

Ba thuật ngữ này mô tả **bảo đảm xử lý/giao nhận trong một ranh giới đã định**, không phải nhãn chất lượng áp dụng tự động cho toàn sản phẩm.

| Mô hình | Cách thường thấy | Rủi ro/điều kiện |
| --- | --- | --- |
| **At-most-once** | Ack/commit nguồn trước khi side effect chắc chắn bền | Có thể bỏ sót kết quả nếu crash sau ack |
| **At-least-once** | Commit tác động trước, rồi ack nguồn | Có thể replay; cần idempotency/dedup cho hiệu ứng không nhân |
| **Exactly-once effects** | Phối hợp source position, state và sink qua transaction/checkpoint hoặc idempotent protocol có chứng minh | Phải xét **mọi thành phần** và giới hạn retention/ID/version |
| **Best effort** | Không rõ commit, retry/cleanup tùy tình huống | Không thể hứa đúng số lượng hoặc tính bền vững |

**Đừng nhầm exactly-once processing attempt với exactly-once effect.** Một event có thể được xử lý hai lần trong RAM do replay, nhưng chỉ tạo một kết quả nghiệp vụ đã commit nhờ idempotent sink. Ngược lại, mỗi worker chỉ chạy một lần không chứng minh side effect sẽ xuất hiện đúng một lần nếu transaction hoặc acknowledgment lỗi.

### Idempotency được đặt ở đâu?

- **Source admission:** cùng request/idempotency key không tạo hai job.
- **Record processing:** cùng logical event/revision không tạo hai quyết định nghiệp vụ cuối.
- **Partial aggregate:** cùng logical source range không bị merge hai lần khi worker retry.
- **Sink:** cùng contribution ID/upsert version không cộng hai lần.
- **Output publication:** reader chỉ nhìn thấy một phiên bản báo cáo đã commit.

Idempotency ở một tầng không tự bảo vệ các tầng khác. Ví dụ sink ngăn trùng theo `sourceOffset` của partition 0 nhưng duplicate lại xuất hiện ở partition 1 với offset khác: phải có identity nghiệp vụ chung nếu hợp đồng đòi duy nhất theo event ID.

## 12. Khi commit timeout: phải có trạng thái “chưa biết”

Một RPC `commit()` có thể xảy ra:

1. Client gửi request.
2. Server áp dụng transaction.
3. Server gửi response.
4. Mạng đứt trước khi response tới client.

Từ phía client, timeout **không chứng minh** transaction thất bại. Nếu retry lệnh `total = total + 100`, hiệu ứng có thể được cộng thêm lần nữa.

Một protocol an toàn có thể:

- Gắn `operationId` hoặc logical contribution ID bền vững với lệnh.
- Cho phép client tra cứu `operationId` đã commit chưa.
- Dùng upsert có version/fencing hoặc unique constraint trong transaction.
- Retry **cùng operation ID** với ngữ nghĩa idempotent.
- Nếu vẫn không thể phân giải, ghi `COMMIT_UNKNOWN` và chặn công bố trạng thái chắc chắn cho tới khi reconcile.

### Vì sao thao tác “SET” và “ADD” khác nhau?

Lệnh `SET total = 100` theo khóa/version có thể idempotent khi replay cùng version, nhưng còn vấn đề bản cũ ghi đè bản mới. Lệnh `ADD total += 100` không idempotent nếu chạy hai lần. Tuy vậy, chỉ thay `ADD` bằng `SET` cũng không đủ khi các partial từ nhiều nguồn phải hợp nhất; cần thiết kế trạng thái, contribution ID và thứ tự/version.

### Outbox, inbox và transactional sink

Một số hệ thống dùng **transactional outbox**: trong cùng transaction DB, ghi cả thay đổi nghiệp vụ lẫn bản outbox cần publish. Một publisher đọc outbox và gửi tới broker; consumer tiếp tục phải xử lý duplicate theo hợp đồng, bởi bước gửi/ack broker vẫn có thể retry. **Outbox giảm một khoảng không nhất quán**, không tự tạo exactly-once end-to-end với mọi hệ bên ngoài.

**Transactional inbox/idempotency table** có thể ghi “đã áp dụng operation ID” trong cùng transaction với cập nhật tổng. Khi retry, hệ thống tra khóa đó và không áp dụng lại. Khóa phải sống đủ lâu theo retention/replay và giải quyết payload conflict; xóa sớm có thể cho duplicate lọt qua.

## 13. Batch: “xử lý hết file” không phải “xuất bản báo cáo”

Trong batch hữu hạn, công bố thường được thiết kế theo ba khu vực:

1. **Input snapshot/manifest:** mô tả toàn bộ phạm vi nguồn của run.
2. **Staging:** các part/intermediate result được ghi trước công bố.
3. **Published version:** một transaction/manifest chính thức trỏ đến kết quả đạt kiểm chứng.

```mermaid
flowchart TD
    A["Input manifest / source version"] --> B["Parse - Validate - Normalize"]
    B --> C["Filter / Dedup / Join / Group"]
    C --> D["Staging partition outputs"]
    D --> E{"Count, amount, schema, checksum PASS?"}
    E -->|Không| F["FAILED / cleanup hoặc giữ staging theo policy"]
    E -->|Có| G["Commit manifest / transaction"]
    G --> H{"Commit xác nhận?"}
    H -->|Có| I["PUBLISHED: reader được xem version"]
    H -->|Không rõ| J["COMMIT_UNKNOWN: reconcile"]
```

### Tránh xuất file nửa chừng

Nếu ghi thẳng vào tên `daily-report.csv` mà consumer đang đọc, reader có thể thấy file chưa đủ. Có thể ghi một staging file, đóng/kiểm chứng rồi publish bằng atomic move **nếu filesystem và đường đi hỗ trợ**. Với nhiều file, cần manifest/transaction phù hợp; không thể chỉ rename từng part rồi gọi toàn bộ tập là atomic.

### Retry một partition trong batch

Giả sử 20 partition, worker A đã tạo part của partition 7 rồi crash trước khi coordinator chọn attempt commit. Worker B chạy lại cùng partition. Nếu final report liệt kê cả hai part, số tiền bị nhân đôi.

Cần định danh `jobId`, `sourcePartition`, `inputRange`, `attemptId` và commit authority: **mỗi logical partition range chỉ được chọn một kết quả hợp lệ** hoặc hợp nhất idempotent theo protocol. Artifact của attempt cũ không được tự công bố chỉ vì đã ghi xong.

### Kiểm chứng trạng thái toàn batch

Nếu có 1 triệu input và 995.000 classified, 5.000 chưa đọc do job fail, không được báo `COMPLETED_WITH_RECORD_ERRORS` như thể tất cả đã được xử lý. Record lỗi đã được quyết định/quarantine khác với record chưa được xử lý. Đối soát `expected = classified + unprocessed` và kiểm tra toàn bộ staging trước khi chuyển sang PUBLISHED.

## 14. Streaming: fetched offset, processed state và checkpoint

Streaming không giới hạn không có “điểm cuối toàn lịch sử”. Hệ thống đối chiếu theo **offset range**, **micro-batch**, **checkpoint epoch** hoặc **cửa sổ event time** theo policy.

Với một partition:

```text
Source offsets:
100, 101, 102, 103, 104

Fetched:     100,101,102,103,104
Processed:   100,101,102,104
Sink commit: 100,101,102,104
Pending:     103

Safe nextOffset: 103
```

Offset 104 đã có tác động không cho phép bỏ qua 103. Cần **tiền tố liên tục các vị trí đủ điều kiện ack**; không dùng `maxCompletedOffset+1`. Với nhiều partition, mỗi partition có checkpoint riêng; không dùng một offset chung cho toàn consumer group.

### Trạng thái theo key/window phải cùng checkpoint

Một pipeline tổng hợp `(region, windowStart)` có state doanh thu, dedup ID và watermark. Nếu checkpoint offset được lưu đến 105 nhưng keyed state snapshot chỉ phản ánh tới 100, restart từ 105 có thể mất đóng góp 101–104.

Ngược lại, nếu state đã tính 101–104 nhưng offset vẫn cũ, replay có thể nhân kết quả khi thiếu dedup. Framework checkpoint cần giữ **source progress và operator state nhất quán**, còn sink phải có ngữ nghĩa commit tương ứng.

### Watermark không tự là công bố thành công

Watermark event time cho biết tiến độ thời gian tương ứng, giúp trigger window. Nó **không chứng minh** mọi window result đã được sink commit hoặc downstream đã nhìn thấy.

Một partition idle có thể làm watermark tổng hợp đứng yên; nếu đánh dấu idle và watermark tiến nhanh, nhiều window có thể phát. Nhưng một sự kiện cũ đến muộn có thể cần correction, upsert hoặc side output. Do đó cần phân biệt:

- **Window computed:** accumulator đã tính ra snapshot.
- **Window fired:** operator đã tạo bản output theo trigger.
- **Window published:** sink đã chấp nhận bản output theo version/commit.
- **Window final theo policy:** không còn nhận late correction, hoặc đã qua retention/allowed lateness theo hợp đồng.

Không dùng processing time sau restart để gán sự kiện vào window mới; giữ `Instant eventTime` và version/late policy.

## 15. Xử lý phân tán: đồng nhất trạng thái qua worker và attempt

Một hệ thống nhiều worker có thể có các trạng thái hoàn thành khác nhau của **cùng một logical task**.

```text
jobId=report-7, partition=2, range=[100,200)

attempt A:
  fetched 100..199
  processed 100..179
  staged partial
  crash

attempt B:
  fetched 100..199
  processed 100..199
  committed partial
```

Nếu dashboard cộng `processed` của hai attempt và báo logical processed = 180 + 100 = 280, nó sai đơn vị. Đó là **processing attempts**, không phải số record unique của logical range.

### Ba định danh không được trộn

| ID | Vai trò |
| --- | --- |
| `jobId/runId` | Phạm vi xử lý hoặc phiên bản báo cáo |
| `logicalTaskId/sourceRange` | Phạm vi đóng góp nghiệp vụ, có thể được retry |
| `attemptId` | Lượt thực thi cụ thể của logical task |
| `ownerEpoch/fencingToken` | Quyền cập nhật khi rebalance/speculative execution |
| `eventId/revision` | Định danh nghiệp vụ để dedup/correction |
| `outputVersion/commitId` | Bản kết quả được sink công bố |

**Attempt ID không thay thế logical contribution ID.** Hai attempt của cùng một task không phải hai nguồn tiền độc lập. Khi retry, cần chọn một attempt commit hợp lệ hoặc nhận diện partial trùng để không merge hai lần.

### Fencing khi worker cũ chưa chết hẳn

Worker A có thể bị coordinator đánh dấu timeout, nhưng vẫn chạy và gửi callback. Worker B đã được cấp quyền mới và ghi output. Nếu không có fencing, A có thể ghi đè hoặc cộng thêm partial sau B.

Cần một giao thức owner epoch, compare-and-set/version hoặc transactional sink để từ chối output của owner cũ và giữ đúng kết quả cuối. Không nên coi việc A đã bị cancel là bảo đảm side effect của A chắc chắn không thể xảy ra.

## 16. Điều tiết tải: “đã nhận” phải có quota và trách nhiệm

Backpressure, bounded queues và spill ảnh hưởng trực tiếp định nghĩa accepted.

| Tình huống | Có thể nói gì chắc chắn? | Không nên nói gì? |
| --- | --- | --- |
| Consumer đã fetch message vào RAM | Source đã giao message cho attempt | “Đã xử lý/công bố” |
| Producer `offer` vào queue RAM thành công | Item đang trong hàng đợi cục bộ | “Đã ghi bền qua crash” |
| Queue đầy, `offer` trả false | Item **chưa** được nhận vào queue đó | “Đã xử lý lỗi” hoặc “accepted” |
| Đã ghi vào durable broker theo commit policy | Hệ thống queue nhận trách nhiệm theo contract | “Tác động downstream đã hoàn tất” |
| File spill local được close | Có một artifact tạm đã đóng handle | “Đã có durable spool/transaction khôi phục” |
| Worker đã gọi `sendAsync` | Đã đặt yêu cầu gửi | “Sink đã commit” |
| Sink nhận bản idempotent và xác nhận commit | Tác động được ghi theo sink contract | “Source đã ack” |

Với nguồn không thể bị pause, phải chọn giữa durable buffering, admission rejection hoặc một **loss policy được công bố**. Không thể vừa hứa “mọi message đã được nhận an toàn”, vừa drop thầm khi RAM đầy.

### Drop/coalesce cũng cần disposition rõ

Nếu policy cho phép bỏ log debug khi quá tải, có thể ghi `DROPPED_BY_POLICY` với số lượng và nguyên nhân. Với snapshot trạng thái, có thể gộp nhiều bản cập nhật theo `key+revision`; nhưng đó chỉ bảo toàn **trạng thái cuối theo hợp đồng**, không bảo toàn lịch sử.

Không gộp các lệnh thanh toán `+100, -50, +30` thành “giữ update sau cùng” nếu tổng tiền phải phản ánh cả ba. Một phép tổng hợp chỉ hợp lệ khi summary có đủ thông tin và danh tính đóng góp, kể cả retry/correction.

### “Đã nhận” có thể kéo theo nghĩa vụ pháp lý/nghiệp vụ

Với hệ thống có SLA hoặc audit, thông báo accepted là một lời cam kết về trách nhiệm. Khi không có storage bền và quota còn đủ, **từ chối tiếp nhận với khả năng retry** có thể trung thực và an toàn hơn việc trả success rồi để dữ liệu biến mất khi process chết.

## 17. Đối chiếu nhiều sink và công bố một snapshot nhất quán

Giả sử một event `PAID` cần ghi:

- Transaction history để audit.
- Doanh thu theo khu vực.
- Event thông báo downstream.

Nếu cả ba được cập nhật qua ba hệ độc lập, một lỗi giữa chừng có thể dẫn tới trạng thái:

```text
history committed   = yes
revenue committed   = yes
notification publish= unknown
```

Không có atomic transaction tự động bao phủ ba hệ. Phải chọn giao thức:

1. Một nguồn sự thật/transaction nội bộ làm ranh giới commit.
2. Outbox/changelog để tái phát side effect còn thiếu.
3. Idempotency key và version ở downstream.
4. Reconciliation giữa các hệ theo commitId/eventId.
5. Một trạng thái tổng hợp cho biết side effect nào pending, cái nào đã hoàn tất.

Nếu người dùng yêu cầu “báo cáo đã công bố” nghĩa là **trang báo cáo tải được**, không nhất thiết phải đợi notification email; email có thể có trạng thái riêng. Nhưng nếu hợp đồng yêu cầu cả audit và số dư phải nhất quán trước khi trả thành công, không thể tuyên bố PUBLISHED khi chỉ một trong hai đã commit.

### Tên trạng thái nên tránh gây hiểu lầm

- `ACCEPTED`: đã nhận trách nhiệm.
- `PROCESSING`: đang thực thi.
- `COMPUTED`: đã tính trong RAM.
- `STAGED`: artifact tạm tồn tại.
- `VALIDATED`: vượt kiểm chứng.
- `PUBLISHED`: reader có kết quả theo commit protocol.
- `NOTIFICATION_PENDING`: công việc phụ còn chờ, không đánh đồng với publish.
- `COMMIT_UNKNOWN`: cần reconciliation.

Đừng chỉ dùng `DONE` hoặc `OK` trong log cho toàn bộ quá trình; các từ ấy không nói mốc nào đã hoàn tất.

## 18. Bằng chứng, lineage và khả năng kiểm toán

Để trả lời “sự kiện e42 đã đi đâu?”, một decision/audit ledger hữu ích nên có:

| Trường | Công dụng |
| --- | --- |
| `sourceId`, partition, offset/file row | Truy lại nguồn dữ liệu |
| `eventId`, `revision`, tenant | Danh tính logic và phiên bản |
| `runId`, `attemptId`, `ownerEpoch` | Phân biệt xử lý lại và quyền worker |
| `schemaVersion`, `ruleVersion` | Tái lập quyết định parse/filter |
| `referenceVersion` | Tái lập join/enrichment |
| `disposition`, `reasonCode` | SUCCESS/REJECTED/FAILED và lý do |
| `processedAt` và `eventTime` | Phân biệt thời gian xử lý với thời gian sự kiện |
| `stagingRef`, `outputVersion` | Liên hệ với artifact đã ghi |
| `commitId`, `sinkStatus` | Bằng chứng publication và tình trạng không chắc |
| `checkpointEpoch` hoặc source cursor | Xác định điểm resume an toàn |
| `checksum/fingerprint` nếu cần | Kiểm tra consistency, phát hiện payload conflict |

Không cần log toàn bộ payload cá nhân/nhạy cảm vào dashboard. Có thể dùng ID/fingerprint và một nguồn gốc được quản lý quyền truy cập, retention, encryption và audit. Dữ liệu tạm bị xóa sau commit không có nghĩa được phép xóa decision ledger/checkpoint cần để chứng minh kết quả.

### Cùng ID nhưng payload khác

Một request idempotency key hoặc event ID có thể bị tái sử dụng với dữ liệu khác. Không được âm thầm coi là duplicate an toàn. Có thể từ chối `CONFLICT`, dùng revision/authority để chọn winner hoặc đưa vào quarantine theo policy. Một sink chỉ lưu `idSeen=true` mà không kiểm tra version/fingerprint có thể che mất dữ liệu mâu thuẫn.

## 19. Kiểm thử đúng các ranh giới, không chỉ đường thành công

Bộ test nên chèn lỗi ở từng khoảng giữa những thao tác quan trọng, sau đó khôi phục từ **trạng thái bền tương ứng**, không chỉ từ biến RAM.

| Tình huống | Cách tạo lỗi | Kết quả cần có |
| --- | --- | --- |
| Fetch nhưng chưa admission | Crash sau poll | Nguồn có thể giao lại; không công bố accepted bền nếu chưa có |
| Admission durable nhưng chưa process | Dừng worker sau queue commit | Job vẫn có thể được xử lý sau restart |
| Process xong RAM nhưng chưa stage | Crash trước write | Tính lại, không coi là PUBLISHED |
| Stage chưa hoàn tất | File/output part viết dở | Reader không thấy kết quả final |
| Validate thất bại | Sum/count/schema sai | Không commit manifest |
| Sink commit success, source ack chưa có | Inject crash | Replay không nhân đóng góp |
| Sink commit timeout | Ngắt response | COMMIT_UNKNOWN / tra idempotency |
| Ack trước sink (mô phỏng sai) | Crash sau ack | Test phát hiện khả năng mất output |
| Duplicate cùng offset | Gửi lại cùng decision | Một committed logical decision |
| Duplicate cùng ID ở offset khác | Source replay/repartition | Chống trùng nghiệp vụ theo identity |
| Cùng ID, payload khác | Event conflict | Không bỏ qua mâu thuẫn một cách im lặng |
| Bản bị filter | `CANCELLED` hợp lệ | REJECTED có reason; không đóng góp tiền |
| Bản lỗi schema | Amount sai | FAILED/quarantine nếu policy cho phép |
| Quarantine bị lỗi | DLQ unavailable | Không ack record nếu chưa có durable decision bắt buộc |
| Batch chưa đọc hết | Chỉ xử lý 40/100 | INCOMPLETE; 60 là unprocessed, không phải failed |
| Retry partition | A crash, B commit | Không cộng counters/partials của cả hai attempt vào final |
| Join one-to-many | Một input tạo 3 output | Đối chiếu theo fan-out, không báo mất record giả |
| Group thành ít dòng | 1.000 events thành 12 groups | `Σ groupCount` đối chiếu accepted |
| Event đến muộn | Window đã on-time fire | Correction/drop theo policy, phiên bản rõ |
| Rebalance khi worker cũ còn ghi | Owner A/B đua nhau | Fencing ngăn stale commit |
| State/offset mismatch | Snapshot state cũ, offset mới | Test phát hiện mất/nhân tổng |
| Spill/disk đầy | Không thể stage/queue thêm | Backpressure/fail rõ, không accepted giả |
| Chạy lại cùng input | Cùng snapshot và policy | Output version nghiệp vụ tương đương |
| Hai sink một bên lỗi | Audit commit, aggregate fail | Không tuyên bố cả hai thành công |
| Reader nhìn staging | Mô phỏng upload partial | Không có PUBLISHED trước manifest/commit |
| Crash khi cleanup | File tạm còn | Orphan reaper xử lý theo owner/retention; output vẫn an toàn |

### Bất biến 1 — Không chuyển trách nhiệm trước khi đủ bằng chứng

Nếu một API đã hứa **accepted durable**, phải tìm được một log/transaction/record bền để tiếp tục xử lý hoặc báo cáo trạng thái. Một entry trong RAM không đủ cho lời hứa ấy.

### Bất biến 2 — Chỉ công bố khi điều kiện đã thỏa

Một output version có trạng thái `PUBLISHED` phải tương ứng một commit/manifest hợp lệ, đi qua các bước validation và ownership cần thiết. Không đặt published bằng việc tăng `processedCount`.

### Bất biến 3 — Source ack không vượt quyết định bền vững

Với một partition dùng checkpoint theo tiền tố, mọi record nguồn trước `nextOffset` đã có tác động/decision bắt buộc được commit hoặc có protocol bảo đảm phục hồi tương ứng. Không ack qua một record còn pending.

### Bất biến 4 — Replay không đổi kết quả nghiệp vụ

Với cùng logical contribution ID, xử lý lại không tạo một đóng góp mới vào doanh thu. Có thể tăng `processing_attempts` nhưng không tăng `committed_unique_contributions`.

### Bất biến 5 — Xử lý đủ mới gọi hoàn tất

Với input snapshot hữu hạn, tổng logical records được phân loại cuối cộng số còn chưa xử lý phải bằng phạm vi dự kiến, nếu snapshot/manifest đáng tin. Không dùng số lượng output sau group làm mẫu số trực tiếp.

### Bất biến 6 — Phân biệt ý nghĩa của “có mặt”

Tồn tại staging object, pending transaction, DB primary commit và kết quả hiển thị qua replica là những trạng thái có phạm vi khác nhau. Test phải khớp điều client thực sự được phép kỳ vọng theo consistency contract.

## 20. Tài nguyên, hiệu năng và đánh đổi của bảo đảm kết quả

Bảo đảm mạnh hơn thường cần thêm state/IO:

| Cơ chế | Chi phí | Lợi ích |
| --- | --- | --- |
| Durable admission | Ghi log/queue trước ack | Không nhận trách nhiệm khi chưa có nơi phục hồi |
| Decision ledger | Lưu reason/lineage theo bản ghi | Audit và đối chiếu thiếu/đúp |
| Idempotency table | Tra/ghi key và version | Chống tác động nhân đôi khi retry |
| Sink transaction | Commit/rollback và lock/IO tùy hệ | Trạng thái atomic trong phạm vi transaction |
| Checkpoint state | Snapshot/changelog, CPU/đĩa | Restore nhất quán offset và state |
| Staging + manifest | Dung lượng tạm, validation/commit | Không để reader thấy báo cáo nửa chừng |
| Quarantine/DLQ | Ghi thêm side output, retention | Bằng chứng và đường sửa dữ liệu |
| Fencing/versioning | Metadata/coordination | Ngăn stale attempt ghi sau rebalance |
| Reconciliation | Đọc đối chiếu, compute, monitoring | Phát hiện/sửa trạng thái không chắc chắn |

### Không đánh đồng throughput với kết quả đã commit

Một worker có thể `map` 100.000 record/s nhưng sink chỉ commit 20.000 record/s. Nếu dashboard hiển thị **processed throughput** làm throughput toàn pipeline, người vận hành có thể không nhận ra backlog đang tăng.

Đo:

- `input_fetched_rate`, `admission_committed_rate`.
- `processing_attempt_rate` và `classification_terminal_rate`.
- `sink_committed_rate` và `publication_latency`.
- `source_checkpoint_lag`, `queued_inflight_count`.
- `commit_unknown_count`, `replay_rate`.
- `reconciliation_gap` theo phạm vi/phiên bản.

### Budget cho idempotency và retention

Một bảng lưu toàn bộ event ID mãi mãi có thể vô hạn. Nhưng xóa ID trước khi source còn khả năng replay làm mất chống trùng. Cần chọn retention theo **max replay horizon, backfill policy, trạng thái correction** và yêu cầu kiểm toán, không đơn giản đặt TTL nhỏ để giảm disk.

### Backpressure có thể bảo vệ nghĩa vụ tiếp nhận

Khi downstream chậm, producer/consumer phải chờ, từ chối ở admission boundary hoặc đưa dữ liệu vào durable buffer có giới hạn. Đừng tăng số worker/queue không giới hạn chỉ để làm `receivedCount` tăng nhanh. Hệ thống phục vụ tốt khi **đơn vị công việc có bằng chứng đi qua từng mốc**, không phải khi chỉ ghi log nhanh.

## 21. Checklist thiết kế một pipeline mới

Trước khi triển khai, hãy trả lời:

1. **Đơn vị dữ liệu là gì?** HTTP request, broker message, logical event, transaction, aggregate contribution hay output row?
2. **Ranh giới tiếp nhận nằm ở đâu?** Đã đọc, đã enqueue RAM, đã ghi log bền, hay một transaction được xác nhận?
3. **Processed nghĩa là gì?** Parse xong, phân loại xong, cập nhật keyed state hay đã sink commit?
4. **Published nghĩa là gì?** File manifest, transaction DB, event downstream hoặc màn hình người dùng nhìn thấy?
5. **Ai sở hữu trạng thái?** Run, partition, task attempt, owner epoch hay framework?
6. **Checkpoint biểu diễn gì?** Offset kế tiếp, cursor opaque, manifest chunk đã commit; phạm vi từng partition?
7. **Khi crash ở từng bước thì sao?** Replay từ đâu, thứ gì có thể trùng, thứ gì có thể mất?
8. **Có idempotency key không?** Xung đột payload/version được phát hiện thế nào? Retention bao lâu?
9. **Nếu sink timeout, ai xác nhận commit?** Có operation ID, status lookup hoặc quy trình reconciliation không?
10. **Nếu record bị loại/lỗi, có side output bền không?** Khi nào được phép ack qua nó?
11. **Join/group/window đổi số dòng thế nào?** Có bất biến count/amount theo đúng đơn vị không?
12. **Nhiều sink cần tính nhất quán nào?** Cái nào là nguồn sự thật, cái nào được xử lý hậu kỳ?
13. **Khi dừng hoặc rebalance?** In-flight được drain, checkpoint an toàn, owner cũ bị fencing không?
14. **Khi upstream quá nhanh?** Backpressure, admission rejection, durable spill/quota được thiết kế chưa?
15. **Bằng chứng audit ở đâu?** Source/version/decision/output commit liên kết ra sao?
16. **Test nào chứng minh kết quả?** Có crash trước/sau sink, missing ack, duplicate, conflict, partial report và recovery thật không?

Nếu không trả lời được ranh giới công bố, việc đặt tên state `SUCCESS` có thể tạo một lời hứa sai đối với người sử dụng dữ liệu.

## 22. Bài tập vận dụng

Một hệ thống bán hàng xử lý đồng thời:

- **Batch cuối ngày:** 30 file, mỗi file nhiều triệu đơn hàng. Kết quả gồm doanh thu theo `(region, businessDay, currency)` và bảng quyết định record.
- **Streaming trực tuyến:** ba partition sự kiện thanh toán, join bảng tham chiếu có phiên bản, group theo event-time window 5 phút và cập nhật dashboard.
- **API tạo báo cáo:** HTTP request trả jobId, worker chạy bất đồng bộ, kết quả cuối được lưu dưới một manifest version.

Hệ thống gặp các tình huống:

1. API trả “accepted” khi vừa đặt job vào RAM; server crash trước khi queue ghi bền.
2. Batch đọc đủ 30 file nhưng một worker ghi part cuối chưa xong.
3. Một event thanh toán đã cập nhật DB, sau đó consumer crash trước checkpoint.
4. Event cùng ID xuất hiện ở một partition khác sau rebalance với revision mới.
5. Một cửa sổ đã on-time fire nhưng late event hợp lệ tới sau và cần update.
6. Audit sink đã commit, dashboard sink bị timeout nên trạng thái toàn job chưa chắc.
7. Source bị quá tải, queue RAM đầy và disk spool sắp hết quota.
8. Worker cũ A vẫn gửi callback dù worker B đã nhận owner epoch mới.

Yêu cầu:

1. Xác định với từng kênh **fetched/received**, **admitted durable**, **processed**, **staged**, **published** và **acknowledged**. Chỉ rõ hành động làm chuyển từng trạng thái.
2. Thiết kế `jobId`, `eventId`, `revision`, `sourcePosition`, `attemptId` và `commitId`; giải thích vì sao mỗi ID có phạm vi khác nhau.
3. Sửa API để chỉ trả `ACCEPTED` khi có bằng chứng bền hoặc dùng phản hồi từ chối/retry phù hợp khi chưa nhận trách nhiệm.
4. Vẽ state machine job gồm `ACCEPTED → RUNNING → VALIDATED → COMMITTING → PUBLISHED`, thêm `FAILED/CANCELLED/COMMIT_UNKNOWN`.
5. Thiết kế staging + manifest cho 30 file để reader không thấy báo cáo thiếu part; nêu cách xử lý một part bị retry.
6. Chỉ ra checkpoint an toàn nếu streaming đã fetch 100–110 nhưng 106 đang retry, 107–110 đã có tác động sink. Vì sao không commit ngay 111?
7. Thiết kế idempotent sink cho event thanh toán, xử lý duplicate cùng payload và conflict/revision hợp lệ khác payload.
8. Thiết kế một transaction/operation ID giúp khôi phục sau timeout của DB commit; nêu cách xử lý khi commit status vẫn không chắc chắn.
9. Phân biệt bản ghi `FAILED/BAD_AMOUNT` đã quarantine và bản chưa được xử lý do crash; công thức đối soát count tương ứng là gì?
10. Giải thích vì sao một triệu input tạo 20 dòng `groupingBy` không có nghĩa 999.980 bản ghi bị mất. Đề xuất bất biến count/amount theo currency.
11. Đề xuất checkpoint cho source offset, dedup state, keyed-window aggregate, rule/reference version và watermark.
12. Thiết kế owner epoch/fencing để callback muộn của worker A không công bố output sai sau khi B bắt đầu.
13. Chọn chính sách backpressure/admission khi queue RAM đầy, disk spool hết quota và broker retention gần hết; không trả accepted giả.
14. Xây một dashboard gồm fetched attempts, admitted unique, processed attempts, classified terminal, committed decisions, published versions, acknowledged positions, in-flight, replay và commit unknown.
15. Viết ít nhất 12 ca fault injection tại các khoảng trước/sau admission, classification, staging, sink commit, checkpoint, rebalance và reader visibility.
16. Viết một *runbook* ngắn: khi UI báo “đã xử lý” nhưng không thấy báo cáo, kiểm tra thứ tự nào, làm sao xác định output đã publish, và không tạo double count khi retry?

**Tiêu chí hoàn thành:** reviewer có thể trả lời **một bản ghi cụ thể đang ở mốc nào, tại sao mốc đó được xác nhận, khi nào người đọc được dùng kết quả, retry có thể tạo side effect gì và bằng chứng nào chứng minh không mất/nhân dữ liệu**.

## Ghi nhớ

**Tiếp nhận, xử lý và công bố là ba lời khẳng định khác nhau về cùng một pipeline.** Đã fetch/read không chứng minh service nhận trách nhiệm bền; đã parse/normalize/group trong RAM không chứng minh sink đã commit; đã staged không chứng minh reader nhìn thấy output hoàn chỉnh. Ngay cả sau khi sink commit, nguồn vẫn có thể chưa ack, nên retry có thể phát lại sự kiện.

Trong DATA_PROCESSING, hãy định nghĩa ranh giới admission, decision terminal, staging/validation, commit/publish và acknowledgment/checkpoint theo **đơn vị dữ liệu và phạm vi rõ ràng**. Phối hợp idempotency, transaction hoặc manifest, owner fencing, keyed/window state, backpressure và audit ledger. **Một hệ thống đáng tin không chỉ cho biết đã đọc bao nhiêu hoặc xử lý bao nhiêu, mà phải chứng minh kết quả nào đã công bố, kết quả nào còn chờ, lỗi nào chưa được phân giải và sẽ khôi phục thế nào mà không làm mất hoặc nhân đóng góp nghiệp vụ.**

