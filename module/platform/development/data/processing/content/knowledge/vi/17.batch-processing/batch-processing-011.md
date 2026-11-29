# Quản lý lịch chạy, công việc chồng lấn và dữ liệu đến muộn

## 1. Một batch chạy đúng giờ chưa chắc tạo ra kết quả đúng

Trong module **DATA_PROCESSING**, pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc một hệ thống batch/phân tán. Khi vận hành theo lô, ngoài thuật toán tính toán, cần thiết kế **khi nào job được kích hoạt**, **điều gì xảy ra khi lần chạy cũ chưa kết thúc**, và **dữ liệu đến sau thời điểm dự kiến có được đưa vào kết quả hay không**.

Giả sử báo cáo doanh thu theo vùng được lên lịch lúc **00:30 mỗi ngày**, cho dữ liệu của ngày trước đó theo múi giờ `Asia/Ho_Chi_Minh`. Ngày 30/11/2026, job bắt đầu tính ngày 29/11:

- Đến **00:30**, dữ liệu đơn hàng của ngày 29/11 chưa chắc đã nhận đủ.
- Lúc **01:15**, một đơn phát sinh lúc **23:55 ngày 29/11** mới được đẩy đến nguồn tổng hợp.
- Lúc **02:00**, job của lần chạy trước còn đang làm dở do kho đích chậm.
- Lúc **03:15**, một bản ghi khác của ngày 29/11 tiếp tục đến muộn.
- Nếu job được chạy lại sau lỗi hoặc được scheduler kích hoạt trùng, hai worker có thể cùng ghi đè một bảng báo cáo.

Chỉ đặt cron thành `30 0 * * *` không giải quyết được các tình huống trên. Thiết kế phải trả lời rõ:

1. **Lịch chạy** tính theo múi giờ nào, có quan hệ gì với ngày nghiệp vụ?
2. Mỗi lần kích hoạt ứng với **logical run** và **input snapshot/source cut** nào?
3. Nếu một run còn chạy, scheduler **bỏ qua, xếp hàng, chờ, hay cho chạy song song** theo điều kiện gì?
4. Nếu scheduler bị dừng trong giờ cần kích hoạt, có **chạy bù (catch-up)** không?
5. Dữ liệu có `eventTime` thuộc kỳ cũ nhưng `ingestionTime` đến sau cut được xử lý bằng **grace period, bản điều chỉnh hay backfill**?
6. Nếu hai attempt cùng chạy, ai được quyền **commit/publish** kết quả và làm sao ngăn kết quả cũ ghi đè mới?

Mục tiêu bài học là xây được **hợp đồng vận hành và tính đúng** cho lịch batch, không chỉ biết cú pháp cron.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Schedule/trigger** | Khi nào thử khởi động công việc? | 00:30 hằng ngày theo múi giờ Việt Nam |
| **Business interval** | Kỳ nghiệp vụ nào được tính? | `[29/11 00:00, 30/11 00:00)` giờ Việt Nam |
| **Logical run và attempt** | Công việc logic nào, có bao nhiêu lần thử? | `daily-sales/2026-11-29/cut-A`; attempt 1 và 2 |
| **Input snapshot/source cut** | Tập dữ liệu nào đã được chốt để chạy? | Snapshot sự kiện quan sát được đến `30/11 00:30` |

**Schedule time không phải event time**. Một job bắt đầu ngày 30/11 có thể báo cáo ngày 29/11. **Trigger time cũng không phải input cut**, trừ khi hợp đồng chọn cut bằng thời điểm đó và nguồn thật sự hỗ trợ một lát cắt nhất quán tương ứng.

**Logical run khác attempt:** retry kỹ thuật cùng snapshot và rule version có thể là attempt mới của cùng run. Đọc thêm dữ liệu đến muộn bằng snapshot mới thường tạo **kết quả phiên bản mới hoặc run điều chỉnh**, không âm thầm thay input của attempt trước.

Ví dụ bộ metadata:

~~~yaml
job: daily-sales-by-region
rule_version: sales-v3
business_date: "2026-11-29"
business_zone: Asia/Ho_Chi_Minh
business_interval:
  start_inclusive: "2026-11-28T17:00:00Z"
  end_exclusive: "2026-11-29T17:00:00Z"
scheduled_trigger: "2026-11-30T00:30:00+07:00"
input_snapshot_id: sales-2026-11-29-cut-0030
source_cut: "2026-11-30T00:30:00+07:00"
logical_run_id: sales/2026-11-29/cut-0030/v3
attempt_id: attempt-1
publication_status: PRELIMINARY
~~~

Đây là metadata **minh họa**, không phải cấu hình chuẩn của một scheduler cụ thể. Những giá trị có thể dùng để đối soát chỉ khi nguồn thật sự tạo/giữ được snapshot tại `source_cut`; đặt timestamp vào YAML không biến một truy vấn nguồn thay đổi liên tục thành snapshot bất biến.

## 3. Lịch chạy: xác định chính xác thời điểm kích hoạt

### 3.1. Cron, khoảng thời gian và sự kiện kích hoạt

Có ít nhất ba kiểu lịch:

- **Theo lịch tường (wall-clock):** mỗi ngày lúc 00:30 trong một `ZoneId`, phù hợp báo cáo ngày nghiệp vụ.
- **Theo chu kỳ thời lượng:** chạy mỗi 15 phút kể từ mốc đã chốt; có thể khác “mỗi giờ ở phút 00” khi xử lý lâu hoặc đổi giờ.
- **Theo sự kiện/điều kiện:** chạy khi manifest ngày trước đã sẵn sàng, khi source cut được công bố, hoặc khi upstream hoàn thành.

Một số hệ thống phân biệt `fixed rate` và `fixed delay`. Với **fixed rate**, lịch dựa trên một chuỗi thời điểm dự kiến; với **fixed delay**, lịch tiếp theo thường tính từ lúc lần trước hoàn tất. Hai cách tạo hành vi khác nhau khi job kéo dài 50 phút nhưng chu kỳ mong muốn là 30 phút.

**Không thể dùng cron để chứng minh dữ liệu đã đủ.** Nếu upstream chậm, job vẫn được kích hoạt đúng giờ mà nguồn chưa hoàn tất. Một thiết kế thường kết hợp **lịch dự kiến** với **readiness check** của manifest/snapshot, hoặc tạo kết quả tạm nếu chính sách cho phép.

### 3.2. Múi giờ, ngày nghiệp vụ và ranh giới nửa mở

Với `businessDate = 2026-11-29`, `ZoneId = Asia/Ho_Chi_Minh`:

~~~text
business start: 2026-11-29T00:00:00+07:00
business end:   2026-11-30T00:00:00+07:00

UTC interval:   [2026-11-28T17:00:00Z,
                 2026-11-29T17:00:00Z)
~~~

Dùng khoảng **nửa mở** `[start, end)`: sự kiện đúng `end` thuộc ngày kế tiếp, không được tính vào cả hai ngày. Trong Java, có thể dùng `LocalDate.atStartOfDay(zone).toInstant()` để lấy đầu ngày của vùng, rồi lấy đầu ngày tiếp theo làm end.

Không nên mặc định một ngày ở mọi vùng luôn dài chính xác **24 giờ**. Với múi giờ có đổi giờ mùa hè (DST), có ngày dài 23 hoặc 25 giờ; **lấy ngày theo lịch ở ZoneId**, không chỉ cộng `Duration.ofHours(24)` vào đầu ngày. Ví dụ `Asia/Ho_Chi_Minh` hiện không có cơ chế DST thông thường như nhiều vùng khác, nhưng thiết kế tổng quát vẫn phải xác định múi giờ.

### 3.3. Giờ địa phương không tồn tại hoặc xuất hiện hai lần

Với vùng có DST, một giờ địa phương có thể:

- **Không tồn tại** khi đồng hồ chuyển tiến.
- **Lặp lại hai lần** khi đồng hồ chuyển lùi.

Nếu lịch chạy đặt lúc 02:30 địa phương, phải biết scheduler giải quyết khoảng trống/trùng giờ ra sao: bỏ, dời sang thời điểm hợp lệ, hay kích hoạt một hoặc hai lần. Không suy đoán mọi scheduler có cùng hành vi cron/DST. Việc bắt **logical run ID theo ngày nghiệp vụ và nguồn** thay vì chỉ theo timestamp kích hoạt giúp phát hiện trigger trùng.

### 3.4. Kế hoạch lịch và thời điểm thực tế

Lưu ít nhất ba thời điểm:

| Trường | Ý nghĩa |
| --- | --- |
| `scheduledFor` | Thời điểm job **được lên lịch** chạy |
| `startedAt` | Thời điểm attempt **thực sự bắt đầu** |
| `finishedAt` | Thời điểm attempt hoàn thành/không thành công |

Nếu scheduler quá tải, job được lên lịch 00:30 có thể chỉ bắt đầu 00:47. **Kỳ nghiệp vụ và source cut không được mặc nhiên trôi theo thời điểm khởi chạy**. Nếu cut cần chính xác 00:30, nguồn phải hỗ trợ snapshot/cursor tương ứng; nếu chỉ có thể chốt lúc 00:47, logical run phải ghi cut thực tế và đánh giá tác động đến báo cáo.

## 4. Định nghĩa một lịch batch có thể kiểm chứng

Một hợp đồng lịch chạy nên quy định:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Tên công việc | `daily-sales-by-region` | Định danh lịch và logic |
| Trigger | 00:30 mỗi ngày | Thời điểm yêu cầu chạy |
| Business zone | `Asia/Ho_Chi_Minh` | Xác định ngày và ranh giới |
| Business interval | Ngày trước, `[start,end)` | Xác định đối tượng thống kê |
| Source readiness | Manifest/nguyên liệu sẵn sàng, có checksum | Không đọc dữ liệu nửa chừng |
| Input cut | Snapshot/cursor có thể truy lại | Tái lập kết quả khi retry |
| Overlap policy | `QUEUE` theo kỳ hoặc `SERIALIZE` | Tránh hai run va chạm |
| Timeout/lease | Thời gian thuê quyền ghi và heartbeat | Phát hiện worker chết |
| Retry | Số lần, backoff, phân loại lỗi | Không retry vô hạn |
| Missed triggers | Giới hạn chạy bù | Tránh bỏ kỳ hoặc tạo bão công việc |
| Late-data policy | Tạm → chốt → đính chính theo version | Xử lý dữ liệu đến sau cut |
| Publication | Staging và atomic commit/pointer | Không phơi bày báo cáo dở |
| Observability | Lag, lateness, attempt, missed runs | Theo dõi chất lượng và tiến độ |

Đây là **hợp đồng cấp hệ thống**, không thể thay thế bằng một câu lệnh `scheduleAtFixedRate` đơn lẻ trong JVM. Scheduler có thể đảm nhiệm phát trigger, nhưng ứng dụng phải bảo vệ tính duy nhất run, tính đúng input và tính an toàn của sink.

## 5. Công việc chồng lấn: xác định phạm vi tranh chấp

**Overlap** xảy ra khi một lần chạy chưa kết thúc mà một trigger mới hoặc retry đã đến. Không phải mọi overlap đều nguy hiểm như nhau:

1. **Cùng logical run, cùng input/rule:** ví dụ scheduler gửi lặp trigger hoặc retry đồng thời. Rủi ro ghi trùng và attempt cũ ghi đè.
2. **Hai logical run khác kỳ:** ví dụ kỳ 29/11 vẫn chạy khi đến lịch kỳ 30/11. Có thể chạy song song nếu không tranh chấp tài nguyên hoặc bảng công bố.
3. **Hai run cùng kỳ nhưng khác snapshot/rule:** ví dụ backfill v2 chạy trong khi preliminary v1 chưa xong. Cần quy tắc công bố phiên bản, không để kết quả cũ thành “mới nhất” trở lại.
4. **Cùng nguồn nhưng khác job:** hai job nặng cùng quét database có thể không sửa chung kết quả, nhưng vẫn tranh CPU, I/O, snapshot retention và rate limit.

**Phạm vi khóa điều phối** có thể là `jobName`, `(jobName,businessDate)`, `logicalRunId`, một partition, hay một tài nguyên chung như `targetTable`. Chọn phạm vi **quá rộng** làm nghẽn các kỳ độc lập; chọn phạm vi **quá hẹp** cho phép hai run sửa cùng vùng dữ liệu.

### 5.1. Các chính sách overlap

| Chính sách | Khi trigger mới đến lúc run cũ đang chạy | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **SKIP** | Bỏ trigger mới | Không sinh backlog | Có thể **mất kỳ báo cáo** nếu trigger khác kỳ |
| **QUEUE** | Ghi run vào hàng chờ bền vững | Không bỏ kỳ, dễ giới hạn concurrency | Backlog tăng, có thể tính dữ liệu đã lỗi thời |
| **SERIALIZE/WAIT** | Chỉ cho một run trong phạm vi khóa chạy | Giảm tranh chấp công bố/state | Độ trễ tăng khi job kéo dài |
| **COALESCE** | Hợp nhất nhiều trigger tương đương thành một | Hữu ích cho tác vụ chỉ cần trạng thái mới nhất | Không được gộp các kỳ lịch sử cần xuất riêng |
| **REPLACE/CANCEL** | Yêu cầu hủy run cũ để chạy mới | Có ích với bản tính tạm không cần giữ | Hủy phải có fencing/rollback; không tự “undo” sink |
| **PARALLEL** | Cho các run cùng tồn tại | Tăng throughput khi độc lập | Cần cô lập input, output, resource và quyền publish |

**Không có chính sách tốt nhất cho mọi tác vụ.** Với báo cáo doanh thu **mỗi ngày phải có một kết quả**, `SKIP` vô điều kiện khi kỳ trước chưa xong là không phù hợp: nó có thể bỏ mất ngày sau. `QUEUE` hoặc chạy song song theo businessDate cùng giới hạn tài nguyên thường hợp lý hơn.

Với công việc làm mới **một cache toàn cục mà chỉ giá trị mới nhất có ý nghĩa**, coalesce các trigger liên tiếp có thể hợp lệ, nếu không làm mất sự kiện hoặc nghĩa vụ xử lý.

### 5.2. Xếp hàng bền vững và giới hạn song song

Một queue trong RAM của scheduler không bảo đảm giữ lịch chờ sau restart. Với công việc quan trọng, cần lưu **run registry** hoặc hàng công việc bền vững, gồm định danh logical run và trạng thái. Có thể đặt:

- `maxConcurrentRunsPerJob = 1` cho batch dùng một vùng staging chung.
- `maxConcurrentRunsGlobal = 4` để không ép database xử lý 20 job nặng cùng lúc.
- `maxQueuedRuns` và chính sách cảnh báo khi backlog vượt giới hạn.
- Trần số retry và backoff có jitter để tránh mọi worker cùng khởi động lại ngay.

Đừng dùng `attemptId` làm khóa độc nhất của công việc cần chạy: retry sẽ sinh một entry mới và có thể cùng commit. Định danh tương đương phải dựa trên **logical job, kỳ, snapshot/cut và rule version**.

## 6. Không thể chỉ dùng boolean “đang chạy”

Một bảng đơn giản `job_running = true/false` có thể bị kẹt khi worker chết trước khi reset. Tệ hơn, khi lock hết hạn hoặc scheduler khởi động lại, **hai worker có thể cùng nghĩ mình sở hữu run**.

### 6.1. Lease và heartbeat

Một cơ chế thường dùng:

1. Worker **claim** logical run bằng phép cập nhật nguyên tử trong kho bền vững.
2. Kho cấp **lease** có thời hạn và **fencing token** tăng dần.
3. Worker gia hạn lease khi còn xử lý; nếu mất quyền/timeout, phải dừng phát side effect.
4. Khi commit, sink kiểm tra token vẫn hợp lệ và quy tắc output version, từ chối attempt cũ.
5. Scheduler có thể cấp lease mới cho worker khác sau khi lease cũ hết hạn và xử lý an toàn những công việc còn dang dở.

**Lease expiration không tự ngăn worker cũ tiếp tục chạy.** Một tiến trình có thể bị dừng lâu do GC pause, sau đó tiếp tục dù lease đã được trao cho worker khác. Vì thế cần **fencing** ở điểm có side effect (state store, commit/publish, resource liên quan), không chỉ kiểm tra lock trước khi đọc nguồn.

~~~text
T0: Worker A nhận lease cho logical run, token=41
T1: Worker A bị dừng rất lâu (pause/network partition)
T2: Lease A hết hạn; Worker B nhận token=42
T3: Worker B hoàn thành và publish kết quả
T4: Worker A tiếp tục, cố ghi bằng token=41
T5: Sink từ chối token=41 -> không ghi đè token=42
~~~

Nếu sink không thể thực thi fencing token, phải xây lớp commit có kiểm tra phiên bản/conditional write phù hợp hoặc bảo đảm các attempt ghi vào staging riêng và chỉ một attempt được quyền cập nhật **con trỏ bản công bố**.

### 6.2. Trạng thái và khóa đồng thời

Một mô hình run registry:

| Trường | Ý nghĩa |
| --- | --- |
| `logicalRunId` | Định danh mục tiêu xử lý duy nhất |
| `attemptId` | Lần thực thi cụ thể |
| `state` | PLANNED, QUEUED, RUNNING, VALIDATING, COMMITTED, FAILED... |
| `ownerId` | Worker đang giữ quyền |
| `leaseUntil` | Hết hạn thuê |
| `fencingToken` | Số hiệu sở hữu tăng dần |
| `snapshotId` / `ruleVersion` | Input và logic không được đổi trong retry |
| `outputCommitId` | Đầu ra đã chốt |
| `startedAt` / `heartbeatAt` | Theo dõi và phát hiện kẹt |
| `retryCount` / `nextRetryAt` | Điều khiển lịch retry |

Nếu hai worker cùng thử claim, cơ chế giao dịch hoặc **compare-and-set** phải làm cho **tối đa một claim thành công** trong cùng thời điểm sở hữu. Một `HashMap` cục bộ hoặc biến `boolean` đơn giản không đủ trong hệ thống nhiều JVM.

### 6.3. Idempotency khác điều phối

**Điều phối không chồng lấn** giảm khả năng hai worker cùng làm, nhưng không loại bỏ hoàn toàn retry sau crash. Ví dụ sink đã ghi xong nhưng worker chết trước khi cập nhật trạng thái COMMITTED; scheduler sẽ thử lại.

Do đó vẫn cần:

- **Input snapshot và rule version cố định** cho một logical run.
- **Staging theo attempt** để tránh trộn đầu ra dở dang.
- **Khóa output idempotent** như `(jobName, businessDate, resultVersion, region)` hoặc `(logicalRunId, region)` theo hợp đồng.
- **Commit/publish có điều kiện** để một lần chạy cũ không ghi đè bản mới.
- Khả năng xác minh lần commit trước đã hoàn thành hay chưa.

Không suy ra exactly-once end-to-end chỉ vì scheduler chạy tối đa một attempt tại một thời điểm.

## 7. Missed trigger, misfire và chạy bù

Một scheduler có thể không phát trigger khi đang tắt, bị lỗi mạng, bị overload hoặc chưa giữ vai trò leader. Khi khởi động lại, phải định nghĩa **misfire/catch-up policy**.

Ví dụ hệ thống tắt ba ngày, lịch 00:30 mỗi ngày. Có ba kỳ đáng lẽ được tạo nhưng chưa có run:

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| **Catch up all** | Tạo từng logical run bị lỡ | Mỗi kỳ phải được công bố, nguồn còn giữ lịch sử |
| **Catch up bounded** | Tạo tối đa N run/đợt, phần còn lại tiếp tục xếp hàng | Tránh quá tải, vẫn không bỏ nghĩa vụ |
| **Catch up latest** | Chỉ làm kỳ gần nhất | Chỉ hợp lệ nếu các kỳ cũ không cần kết quả |
| **Manual approval** | Đưa run quá hạn vào hàng cần duyệt | Kỳ cũ có rủi ro thay đổi luật/nguồn |
| **Skip and alert** | Ghi nhận trigger bị bỏ và cảnh báo | Chỉ khi bỏ kỳ được nghiệp vụ cho phép |

Không được âm thầm chọn “chạy kỳ gần nhất” cho báo cáo tài chính theo ngày: làm vậy có thể mất dữ liệu nhiều ngày. Ngay cả với catch-up all, nếu **source retention không còn giữ snapshot/khoảng log** của các kỳ cũ, phải báo không thể tái lập và kích hoạt quy trình phục hồi/backfill, thay vì giả vờ xử lý đủ.

### 7.1. Lịch tạo run khác hàng đợi thực thi

Có thể cho scheduler **tạo mọi logical run đúng kỳ** rồi worker pool xử lý theo giới hạn tài nguyên. Khi hệ thống tắt, một quá trình reconciliation so **các kỳ phải có** với run registry để bổ sung run thiếu. Điều này tốt hơn chỉ dựa vào số lần callback cron đã được kích hoạt, bởi callback có thể bị bỏ lỡ hoặc gửi hai lần.

Một run nên có khóa độc nhất như `(jobName, businessDate, sourceCutId, ruleVersion, runPurpose)` để hệ thống idempotent khi chạy lại quá trình reconciliation.

## 8. Dữ liệu đến muộn: ba thời gian khác nhau

**Late data** là dữ liệu được hệ thống quan sát hoặc xử lý sau một mốc dự kiến, trong khi **thời gian nghiệp vụ của dữ liệu** thuộc khoảng đã qua. Cần phân biệt:

| Thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Sự kiện thực sự xảy ra | Đơn tạo lúc 29/11 23:55 |
| **Ingestion time** | Nguồn phân tích nhận được sự kiện | Đơn đến lúc 30/11 01:15 |
| **Processing time** | Job đang xử lý sự kiện | Job tổng hợp lúc 30/11 02:20 |

**Thời điểm job bắt đầu** không định nghĩa event time và cũng không bảo đảm data đã hoàn chỉnh. Khi đọc một nguồn có watermark hoặc CDC, phải hiểu mốc nào là **source progress** và mốc nào là **event-time completeness estimate**.

### 8.1. Kỳ nghiệp vụ, source cut và grace period

Giả sử ngày nghiệp vụ 29/11 kết thúc lúc **30/11 00:00** theo giờ Việt Nam. Chọn lịch:

- **00:30 ngày 30/11:** chạy báo cáo **PRELIMINARY** với input cut `00:30`.
- **02:15 ngày 30/11:** chạy **FINAL theo chính sách chờ 2 giờ** sau cuối ngày; input cut `02:15`.
- **Sau 02:15:** dữ liệu vẫn có thể đến; phát **CORRECTION/BACKFILL** nếu nghiệp vụ cho phép.

Ở đây “grace period 2 giờ” là **quy định thời gian chờ/chấp nhận**, không phải bằng chứng vật lý rằng mọi sự kiện đã tới sau 2 giờ. Có hệ thống chọn độ trễ chốt dựa trên số liệu thực nghiệm và SLA upstream; hệ thống tài chính có thể cần cửa sổ đính chính dài hơn nhiều.

~~~mermaid
flowchart TD
    A["Event time thuộc ngày 29/11"] --> B{"Ingest trước cut 00:30?"}
    B -- "Có" --> C["PRELIMINARY cut-0030"]
    B -- "Không" --> D{"Ingest trước cut 02:15?"}
    D -- "Có" --> E["FINAL cut-0215"]
    D -- "Không" --> F["Late beyond grace -> correction/backfill"]
    C --> G["Công bố có version"]
    E --> G
    F --> G
~~~

Điều kiện này là **chính sách minh họa theo ingestion cut**, không thay thế quy tắc watermark của một streaming engine. Với source có commit timestamp/offset, phải có khả năng chốt một lát cắt nguồn nhất quán đúng với phiên bản input tương ứng.

### 8.2. Ví dụ mốc thời gian

| Sự kiện | Event time theo giờ VN | Ingestion time theo giờ VN | PRELIMINARY 00:30 | FINAL 02:15 |
| --- | --- | --- | --- | --- |
| `E01` | 29/11 10:00 | 29/11 10:01 | Có | Có |
| `E02` | 29/11 23:55 | 30/11 01:15 | Không | Có |
| `E03` | 29/11 22:20 | 30/11 03:15 | Không | Không; cần correction |
| `E04` | 30/11 00:10 | 30/11 00:11 | Không | Không; thuộc ngày 30/11 |

Có thể có sự kiện đến đúng mốc 00:30 hoặc 02:15. Hợp đồng **phải xác định cận bao gồm hay loại trừ** của source cut. Ví dụ chọn `ingestedAt <= sourceCut` cho snapshot mô phỏng; hệ thống log thực nên dựa vào **vị trí commit cao nhất đã chốt** và định nghĩa tương ứng của reader, thay vì so timestamp thiếu bảo đảm về thứ tự commit.

### 8.3. Không trộn thời gian nhận với thời gian sự kiện

Nếu lọc `WHERE ingestion_date = '2026-11-29'` cho báo cáo **đơn phát sinh ngày 29/11**, đơn E02 và E03 sẽ bị bỏ vì chúng đến ngày 30/11. Ngược lại, nếu lọc `eventDate = 29/11` trên toàn nguồn **đang thay đổi** mà không chốt cut, lần retry có thể thêm E02/E03 vào đầu vào ban đầu, khiến kết quả đổi dù vẫn cùng logical run.

Cần phối hợp hai điều kiện riêng:

1. **Thuộc kỳ:** `eventTime ∈ [businessStart, businessEnd)`.
2. **Được quan sát trước cut:** `source position/cut` của snapshot cho phép bản ghi xuất hiện trong đợt tính.

Một event có event time cũ nhưng source position mới có thể cần **công bố bản đính chính**, chứ không âm thầm được đưa vào attempt kỹ thuật của bản báo cáo cũ.

## 9. Late data khác thay đổi trạng thái và duplicate

Không phải mọi bản ghi đến sau là “một đơn mới”:

- **Bản mới có event time thuộc kỳ cũ:** bổ sung một đơn đã xảy ra nhưng chưa được biết tại cut trước.
- **Sự kiện sửa đổi:** phiên bản mới của một đơn đã tính, có thể thay giá trị tiền, vùng hoặc trạng thái.
- **Tombstone/hủy:** yêu cầu loại hoặc rút đóng góp cũ theo chỉ số.
- **Bản gửi lại:** cùng `eventId`, payload và version, do retry; không được cộng thêm.
- **Xung đột:** cùng khóa/version nhưng payload khác, cần quarantine hoặc phân xử.

Ví dụ báo cáo trạng thái hiện hành đã tính DH01 số tiền 100.00 VND ở HCM. Một cập nhật có thẩm quyền sửa thành 130.00 VND đến sau cut:

\[
S_{\mathrm{HCM,new}}=S_{\mathrm{HCM,old}}-100.00+130.00
\]

Nếu đơn được chuyển từ HCM sang HN, cần **rút đóng góp từ HCM** và **áp vào HN**; nếu hủy thì giảm cả tổng và số lượng theo điều kiện chỉ số. Nếu đây là log sự kiện bất biến và câu hỏi là “số sự kiện”, cách xử lý khác: giữ từng event hợp lệ, chỉ chống bản gửi lại. **Mốc đến muộn chỉ nói về thời gian quan sát, không quyết định grain hay chiến lược cập nhật.**

Một quy trình backfill đáng tin phải chốt cùng **rule version, schema, phiên bản tham chiếu và phạm vi nguồn**, rồi đối soát các chênh lệch thay vì cộng output v2 vào output v1. Nếu hai bản công bố cùng đại diện ngày 29/11, consumer phải biết **bản nào thay thế bản nào**.

## 10. PRELIMINARY, FINAL và CORRECTION phải có ý nghĩa công bố

Một chính sách có thể định nghĩa:

| Trạng thái bản báo cáo | Khi công bố | Cách dùng |
| --- | --- | --- |
| **PRELIMINARY** | Đã xử lý đủ input đến một cut ban đầu | Cho phép hiển thị sớm; ghi rõ chưa chốt |
| **FINAL** | Đã đến cut/snapshot và quality gates theo SLA | Bản chính thức tại thời điểm cut, có thể bị đính chính theo chính sách |
| **CORRECTION/REVISED** | Có backfill, late data hoặc thay đổi rule được chấp thuận | Bản mới thay bản cũ, có lineage và delta |
| **FAILED/BLOCKED** | Input thiếu hoặc kiểm tra chất lượng thất bại | Không công bố như kết quả hợp lệ |

Không sử dụng từ `FINAL` để tuyên bố nguồn không bao giờ thay đổi nữa nếu doanh nghiệp vẫn cho phép điều chỉnh. **FINAL** ở đây nghĩa là **đã chốt theo chính sách và version tại cut**, không phải chân lý vĩnh viễn.

Có thể lưu:

~~~yaml
report:
  job: daily-sales-by-region
  business_date: "2026-11-29"
  result_version: 3
  status: REVISED
  rule_version: sales-v3
  snapshot_id: sales-2026-11-29-cut-0400
  supersedes_result_version: 2
  publication_commit_id: commit-2026-11-30-0400
  published_at: "2026-11-30T04:10:00+07:00"
~~~

Giá trị là ví dụ. Khi cần báo cáo tổng số tiền, **chỉ lấy version chính thức**, hoặc hiển thị version cũ và phần chênh lệch có chủ đích. Không cộng v1 + v2 + v3 cho cùng một ngày.

### 10.1. Thứ tự publish khi run chồng lấn

Giả sử run tính FINAL v2 bắt đầu trước, nhưng chạy lâu; run CORRECTION v3 bắt đầu sau và xong trước. Nếu v2 publish muộn và **ghi đè con trỏ latest**, người dùng sẽ thấy kết quả cũ.

Một hợp đồng an toàn có thể:

1. Mọi attempt ghi vào **staging theo logicalRunId/attemptId**.
2. Khi PASS, tạo bản output **bất biến theo resultVersion**.
3. Chỉ cập nhật `latestPublishedVersion` bằng phép ghi có điều kiện, **không cho giảm version**.
4. Dùng fencing token để ngăn một attempt đã mất quyền commit.
5. Lưu quan hệ `supersedes` và metadata nguồn/rule.

Version phải được cấp bởi hệ thống có thẩm quyền; không dùng thời điểm hoàn tất attempt làm tiêu chí duy nhất để xác định dữ liệu “mới hơn”.

## 11. Ví dụ Java 17: chốt kỳ, cut và chạy lại xác định

Ví dụ mô phỏng một nguồn sự kiện **bán hàng bất biến**, mỗi `eventId` duy nhất theo ý nghĩa nghiệp vụ. Một `SaleEvent` có:

- `occurredAt`: thời gian nghiệp vụ.
- `ingestedAt`: thời gian đã được ghi nhận bởi nguồn phân tích trong mô hình.
- `region`, `amountCents`: dữ liệu đã chuẩn hóa và hợp lệ.
- `eventId`: chống trùng bản gửi lại.

Mỗi báo cáo chọn sự kiện **thuộc đúng ngày nghiệp vụ** và đã được quan sát đến `sourceCut`. Ví dụ dùng `List` cố định làm **mô phỏng nguồn versioned/snapshot**, không phải cơ chế chụp ảnh một database thật.

Một **logical run** được phân biệt bằng `businessDate`, `snapshotId` và `ruleVersion`. Attempt mới của cùng run trả kết quả tương đương; thay snapshot cut tạo một bản kết quả khác để đính chính dữ liệu đến muộn.

~~~java
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class ScheduledBatchLateDataExample {
    private ScheduledBatchLateDataExample() {}

    public record SaleEvent(
            String eventId,
            Instant occurredAt,
            Instant ingestedAt,
            String region,
            long amountCents) {}

    public record Snapshot(
            String snapshotId,
            Instant sourceCut,
            List<SaleEvent> source) {
        public Snapshot {
            if (snapshotId == null || snapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank snapshot ID");
            }
            Objects.requireNonNull(sourceCut, "sourceCut");
            source = List.copyOf(Objects.requireNonNull(source, "source"));
        }
    }

    public record JobRun(
            LocalDate businessDate,
            ZoneId businessZone,
            String ruleVersion,
            String snapshotId,
            int attemptNumber) {
        public JobRun {
            Objects.requireNonNull(businessDate, "businessDate");
            Objects.requireNonNull(businessZone, "businessZone");
            if (ruleVersion == null || ruleVersion.isBlank()
                    || snapshotId == null || snapshotId.isBlank()
                    || attemptNumber <= 0) {
                throw new IllegalArgumentException("Invalid run");
            }
        }
    }

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    // Không chứa attemptNumber: retry cùng snapshot/rule
    // phải tạo cùng giá trị báo cáo nghiệp vụ.
    public record Report(
            LocalDate businessDate,
            String ruleVersion,
            String snapshotId,
            SortedMap<String, Totals> byRegion) {}

    public static Report calculate(JobRun run, Snapshot snapshot) {
        Objects.requireNonNull(run, "run");
        Objects.requireNonNull(snapshot, "snapshot");

        if (!run.snapshotId().equals(snapshot.snapshotId())) {
            throw new IllegalArgumentException(
                    "Snapshot does not belong to this run");
        }

        Instant start = run.businessDate()
                .atStartOfDay(run.businessZone()).toInstant();
        Instant end = run.businessDate()
                .plusDays(1)
                .atStartOfDay(run.businessZone()).toInstant();

        // Tập đủ điều kiện: thuộc kỳ và nằm trong source cut.
        // HashMap chỉ chống trùng eventId trong snapshot mô phỏng.
        Map<String, SaleEvent> accepted = new HashMap<>();
        for (SaleEvent e : snapshot.source()) {
            Objects.requireNonNull(e, "event");
            if (e.eventId() == null || e.eventId().isBlank()
                    || e.occurredAt() == null
                    || e.ingestedAt() == null
                    || e.region() == null || e.region().isBlank()
                    || e.amountCents() < 0) {
                throw new IllegalArgumentException("Invalid event: " + e);
            }

            boolean inBusinessDay =
                    !e.occurredAt().isBefore(start)
                    && e.occurredAt().isBefore(end);
            boolean visibleAtCut =
                    !e.ingestedAt().isAfter(snapshot.sourceCut());

            if (!inBusinessDay || !visibleAtCut) continue;

            SaleEvent earlier = accepted.putIfAbsent(e.eventId(), e);
            if (earlier != null && !earlier.equals(e)) {
                throw new IllegalStateException(
                        "Conflicting eventId: " + e.eventId());
            }
        }

        SortedMap<String, Totals> groups =
                accepted.values().stream()
                .collect(Collectors.groupingBy(
                        SaleEvent::region,
                        TreeMap::new,
                        Collectors.reducing(
                                new Totals(0L, 0L),
                                e -> new Totals(e.amountCents(), 1L),
                                Totals::plus)));

        return new Report(
                run.businessDate(),
                run.ruleVersion(),
                snapshot.snapshotId(),
                Collections.unmodifiableSortedMap(groups));
    }

    // Giờ VN trong ví dụ; thực tế dùng ZonedDateTime/ZoneId
    // của hợp đồng nguồn, không giả định timezone máy chủ.
    private static Instant vn(int day, int hour, int minute) {
        return LocalDateTime.of(2026, 11, day, hour, minute)
                .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toInstant();
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 29);
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        String rule = "sales-v3";

        List<SaleEvent> source = List.of(
                new SaleEvent(
                        "E01", vn(29, 10, 0),
                        vn(29, 10, 1), "HCM", 10_000),
                new SaleEvent(
                        "E02", vn(29, 23, 55),
                        vn(30, 1, 15), "HCM", 20_000),
                new SaleEvent(
                        "E03", vn(29, 22, 20),
                        vn(30, 3, 15), "HN", 7_000),
                new SaleEvent(
                        "E04", vn(30, 0, 10),
                        vn(30, 0, 11), "HN", 5_000),
                // Bản gửi lại E01 có cùng eventId và nội dung.
                new SaleEvent(
                        "E01", vn(29, 10, 0),
                        vn(29, 10, 1), "HCM", 10_000));

        Snapshot preliminary = new Snapshot(
                "cut-0030", vn(30, 0, 30), source);
        Snapshot finalCut = new Snapshot(
                "cut-0215", vn(30, 2, 15), source);
        Snapshot correction = new Snapshot(
                "cut-0400", vn(30, 4, 0), source);

        JobRun first = new JobRun(
                day, zone, rule, preliminary.snapshotId(), 1);
        JobRun retry = new JobRun(
                day, zone, rule, preliminary.snapshotId(), 2);
        Report r1 = calculate(first, preliminary);
        Report r1Retry = calculate(retry, preliminary);
        Report r2 = calculate(new JobRun(
                day, zone, rule, finalCut.snapshotId(), 1), finalCut);
        Report r3 = calculate(new JobRun(
                day, zone, rule, correction.snapshotId(), 1), correction);

        System.out.println(r1.equals(r1Retry)); // true
        System.out.println(r1.byRegion());
        // {HCM=Totals[sumCents=10000, count=1]}
        System.out.println(r2.byRegion());
        // {HCM=Totals[sumCents=30000, count=2]}
        System.out.println(r3.byRegion());
        // {HCM=Totals[sumCents=30000, count=2],
        //  HN=Totals[sumCents=7000, count=1]}
    }
}
~~~

### 11.1. Cách đọc kết quả

- **PRELIMINARY cut-0030:** có E01; E02/E03 chưa được quan sát, E04 thuộc ngày kế tiếp. Tổng HCM = 10.000 cents, count = 1.
- **FINAL cut-0215:** thêm E02 (event time vẫn thuộc ngày 29/11); HCM = 30.000 cents, count = 2.
- **CORRECTION cut-0400:** thêm E03; HN = 7.000 cents, count = 1.
- Bản gửi lại E01 không làm tăng tổng và số lượng vì `eventId`, `occurredAt`, `ingestedAt` và payload trùng trong mô hình.
- Cùng `snapshotId` và `ruleVersion`, attempt 1 và attempt 2 cho `Report.equals` là `true`; `attemptNumber` không được đưa vào giá trị báo cáo nghiệp vụ.

**Giới hạn của ví dụ:** một `List` chứa cả sự kiện “tương lai” rồi lọc theo `ingestedAt` chỉ là cách **mô phỏng dữ liệu đã hiện diện tại cut**. Trong hệ thống thực, không được dựa vào đồng hồ `ingestedAt` do nhiều nguồn tự gán nếu timestamp có thể đến sai thứ tự. Cần một **snapshot/version hoặc source position** mà nguồn bảo đảm tính nhất quán. Nếu snapshot không thể truy lại, `calculate` không thể chứng minh retry thấy cùng input chỉ bằng tên `snapshotId`.

Code minh họa xử lý **các giao dịch bất biến**; nó không cài đặt trạng thái đơn hàng nhiều revision, xóa, CDC, sink transaction, scheduler thực, lock/lease hay checkpoint. Những trường hợp đó cần hợp đồng bổ sung như các phần trước và sau.

## 12. Quản lý overlap trong Java: điều gì thuộc scheduler, điều gì thuộc sink?

Trong Java có thể dùng `ScheduledExecutorService` cho một dịch vụ nhỏ, nhưng lịch trình thật của hệ thống thường do orchestrator có lưu trạng thái bền vững quản lý. Phải hiểu:

- `ScheduledExecutorService` trong một JVM **không tự tạo distributed lock**.
- Scheduler chỉ bảo đảm gì trong tiến trình của nó; nếu triển khai hai instance, hai instance có thể cùng phát trigger.
- Callback `scheduleAtFixedRate` không có nghĩa nguồn đã sẵn sàng và output đã commit.
- Không được dùng thời gian callback thực tế làm duy nhất khóa của một logical run.
- Thay số thread trong pool không tự đảm bảo hai kỳ cập nhật cùng bảng kết quả một cách nhất quán.

### 12.1. Ví dụ bộ quyết định overlap dạng thuần

Một mô hình nhỏ giúp xác định **quy tắc**, chưa phải cài đặt scheduler phân tán:

~~~java
import java.time.LocalDate;
import java.util.Set;

public final class OverlapDecisionExample {
    private OverlapDecisionExample() {}

enum OverlapPolicy {
    SKIP_SAME_LOGICAL_RUN,
    QUEUE_SAME_JOB,
    PARALLEL_DIFFERENT_DATES
}

record RunIdentity(
        String jobName, LocalDate businessDate,
        String snapshotId, String ruleVersion) {}

static boolean mayStart(
        RunIdentity requested,
        Set<RunIdentity> running,
        OverlapPolicy policy) {

    boolean sameRun = running.contains(requested);
    boolean sameJob = running.stream().anyMatch(
            r -> r.jobName().equals(requested.jobName()));
    boolean sameDate = running.stream().anyMatch(
            r -> r.jobName().equals(requested.jobName())
                    && r.businessDate().equals(requested.businessDate()));

    return switch (policy) {
        case SKIP_SAME_LOGICAL_RUN -> !sameRun;
        case QUEUE_SAME_JOB -> !sameJob;
        case PARALLEL_DIFFERENT_DATES -> !sameDate;
    };
}
}
~~~

Trong ví dụ, `mayStart` chỉ **ra quyết định cục bộ trên ảnh `running`**; `false` nghĩa là “không bắt đầu lúc này”, **không** tự xác định run phải bị bỏ hay được xếp hàng. Với `QUEUE_SAME_JOB`, scheduler phải lưu yêu cầu ở queue bền vững và thử lại khi slot trống. Với `SKIP_SAME_LOGICAL_RUN`, chỉ nên coalesce trigger trùng logical run, không bỏ mọi kỳ mới.

**Không dùng `Set<RunIdentity>` trong RAM làm lock production**. Hai tiến trình cùng đọc `running` có thể đồng thời nhận `true`. Cần cơ chế claim nguyên tử có lease/fencing và giới hạn tài nguyên như đã phân tích ở phần 6.

### 12.2. Tách hai tầng điều khiển

**Scheduler/run registry** quyết định kỳ nào đến hạn, có xếp hàng hay không, attempt nào được phép chạy, worker nào sở hữu lease. **Sink/publication layer** bảo vệ dữ liệu khỏi commit trùng hoặc ghi đè cũ ngay cả khi điều phối gặp lỗi. Khi cần bảo đảm kết quả, phải kiểm thử **cả hai tầng**, không chỉ kiểm tra scheduler đang chạy một thread.

## 13. Batch, streaming và phân tán liên quan thế nào?

### 13.1. Batch truyền thống

Batch có thể chạy theo ngày/giờ, mỗi đợt có **manifest bất biến**, kỳ nghiệp vụ và source cut đã chốt. Mỗi part được xử lý trong một attempt, có thể ghi staging rồi tổng hợp khi đủ part. Khi chạy chồng, cần tách staging theo run/attempt; nếu yêu cầu báo cáo một phiên bản, chỉ publish khi mọi part hoàn thành và quality gates PASS.

Nếu job chưa xong trước lịch hôm sau, không nên ngầm bỏ kỳ hôm sau; cần **queue, tăng tài nguyên có kiểm soát hoặc thay đổi lịch**. Nếu nguồn không còn snapshot của kỳ cũ, phải ghi blocker và kích hoạt backfill từ nguồn đáng tin cậy.

### 13.2. Micro-batch và streaming

Streaming có thể được triển khai dưới dạng **micro-batch**: xử lý khoảng nguồn mới theo offset mỗi vài giây/phút. Nhưng `micro-batch execution time` khác `event time`, và checkpoint nguồn khác **watermark**.

- **Offset/commit sequence:** cho biết vị trí nguồn sẽ đọc tiếp và khả năng replay.
- **Watermark:** biểu diễn tiến độ ước lượng theo event time để quyết định đóng cửa sổ/nhận late event.
- **Checkpoint state:** liên kết vị trí nguồn và trạng thái aggregate/join/dedup theo phạm vi engine hỗ trợ.

Một watermark không thay thế source offset; một offset lớn không chứng minh mọi sự kiện có event time cũ đã tới. Late event có thể có offset mới nhưng event time thuộc cửa sổ trước. Nếu policy cho phép, pipeline phải cập nhật state và phát bản điều chỉnh; nếu không, phải ghi nhận loại trừ một cách kiểm toán được.

### 13.3. Xử lý phân tán

Khi chạy nhiều worker/partition, overlap có ít nhất hai phạm vi:

1. **Overlap của run:** hai attempt cùng tính một logical result.
2. **Overlap của task/partition:** hai worker cùng nghĩ mình sở hữu cùng partition hoặc key sau rebalance.

Cần ownership/fencing cho **cả kết quả công bố và state/partition**, checkpoint nhất quán khi tái phân chia công việc, và cắt đầu vào đúng mỗi partition. Mỗi partition có thể xử lý xong ở thời điểm khác nhau; một run toàn cục chỉ COMMITTED khi tập part bắt buộc đã hoàn tất và được kiểm chứng.

Nếu partition A đã xử lý đến offset 120, partition B đến 75, không được gộp hai offset thành một số duy nhất để skip dữ liệu. Với tổng hợp event time giữa nhiều nguồn, watermark có thể bị chi phối bởi nguồn/partition chậm theo cấu hình engine, nhưng đó **không** là lý do tự nâng checkpoint cho nguồn chậm.

### 13.4. Tài nguyên và backpressure

Khi run bị dồn sau downtime, catch-up all có thể tạo nhiều tác vụ chờ. Không nên mở vô hạn worker để “đuổi kịp” nếu database hoặc sink chỉ có throughput hữu hạn. Cần bounded concurrency, queue có giới hạn, retry backoff, đánh giá source retention và thứ tự ưu tiên.

Chọn thứ tự chạy bù phải bám nghiệp vụ: một số báo cáo yêu cầu **ngày cũ trước ngày mới** để tính số dư lũy kế; báo cáo độc lập theo ngày có thể chạy song song nếu tài nguyên và versioned publication cho phép.

## 14. Những tình huống lỗi cần thiết kế trước

### 14.1. Trigger bị gửi hai lần

Hai scheduler instance cùng kích hoạt ngày 29/11. Nếu cả hai tạo logical run với ID ngẫu nhiên khác nhau, chúng có thể cùng ghi báo cáo. Cần một **khóa idempotency ổn định** theo kỳ/snapshot/rule, run registry có ràng buộc duy nhất và một cơ chế claim.

### 14.2. Attempt cũ sống lại sau timeout

Worker A mất lease, worker B nhận token mới và commit. Worker A tiếp tục sau pause. Nếu sink không có fencing hoặc điều kiện version, A có thể ghi đè bản B. **Không chỉ xóa lock ở scheduler rồi coi là xong.**

### 14.3. Job chạy xong nhưng chưa publish

Nếu worker xử lý 100% dòng nhưng lỗi trong bước kiểm tra đầu ra, logical run phải ở trạng thái chưa COMMITTED. Staging không được đưa cho consumer như báo cáo chính thức. Retry có thể dùng lại các part đã commit nếu checkpoint/manifest cho phép và không trộn kết quả từ nhiều snapshot.

### 14.4. Late event vượt grace

Một sự kiện thuộc kỳ cũ xuất hiện sau FINAL cut. Không nhét vào attempt retry của FINAL với input đã chốt. Phát yêu cầu **recompute/correction** theo version, hoặc ghi loại trừ theo chính sách có kiểm toán. Nếu dữ liệu quan trọng cho chỉ số tài chính, cần kênh đối soát đầy đủ.

### 14.5. Lịch chạy bị bỏ khi dịch vụ tắt

Nếu đã bỏ lỡ hai ngày, không chạy chỉ ngày mới nhất trừ khi được nghiệp vụ cho phép. Một quá trình reconciliation cần tạo lại **những logical run còn thiếu**, kiểm tra source retention và giới hạn tài nguyên catch-up.

### 14.6. Giờ chạy thay đổi vì DST hoặc clock skew

Nếu scheduler, database và upstream dùng múi giờ/đồng hồ khác nhau, cut/interval có thể sai. Lưu `Instant` cho mốc tuyệt đối, `ZoneId` cho lịch ngày nghiệp vụ, định nghĩa cách xử lý DST và không dùng đồng hồ worker để suy ra “mọi dữ liệu đã commit đến đây”.

## 15. Quan sát vận hành: metric và lineage

Những metric nên được gắn với `jobName`, `logicalRunId`, `attemptId`, `businessDate`, `snapshotId`, `ruleVersion` và `resultVersion` khi phù hợp.

| Metric hoặc trường | Ý nghĩa |
| --- | --- |
| `scheduled_for` / `started_at` | Độ trễ kích hoạt so với lịch |
| `run_duration` | Thời gian từ bắt đầu đến kết thúc |
| `active_runs` / `queued_runs` | Mức chồng lấn và backlog |
| `misfire_count` / `catch_up_count` | Số trigger lỡ và đã chạy bù |
| `lease_expiration_count` | Số lần mất quyền sở hữu |
| `fencing_reject_count` | Attempt cũ bị từ chối commit |
| `retry_count` / `failure_stage` | Lỗi và tái thử ở bước nào |
| `source_cut_age` / `source_lag` | Độ cũ của nguồn và tiến độ thật |
| `late_event_count` | Số sự kiện có event time thuộc kỳ cũ nhưng ingest trễ |
| `late_beyond_grace_count` | Dữ liệu đến sau cut chốt theo chính sách |
| `snapshot_id` / `input_record_count` | Tập và quy mô đầu vào đã xử lý |
| `eligible_count` / `duplicate_count` | Grain và chất lượng dữ liệu |
| `output_sum` / `output_count` | Bất biến tổng hợp |
| `publication_version` / `supersedes` | Bản kết quả chính thức và lineage |
| `checkpoint_age` / `committed_parts` | Khả năng phục hồi và mức hoàn tất |

Đừng chỉ nhìn trạng thái scheduler **SUCCESS**. Một run có thể SUCCESS về mặt kỹ thuật nhưng dùng **sai ngày nghiệp vụ**, bỏ sót late event trong SLA, gộp hai tenant, hoặc bị backfill cũ ghi đè. Phải đối soát **đúng input, đúng kết quả và đúng version công bố**.

## 16. Kiểm thử lịch chạy, overlap và late data

### 16.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Trigger 00:30, job bắt đầu 00:47 | Business interval/cut theo hợp đồng, không tự trôi theo start |
| Ngày nghiệp vụ qua múi giờ | Dùng `ZoneId` và `[start,end)`; không double-count tại biên |
| Scheduler gửi trigger lặp | Chỉ một logical run theo khóa tương đương |
| Attempt kỹ thuật retry cùng snapshot | Không đổi kết quả nghiệp vụ, không ghi trùng |
| Hai kỳ khác nhau overlap | Theo policy QUEUE/SERIALIZE/PARALLEL có kiểm soát |
| Dùng SKIP khi kỳ sau vẫn cần báo cáo | Được coi là lỗi chính sách, không bỏ kỳ im lặng |
| Scheduler tắt ba ngày | Reconciliation tạo kỳ thiếu theo catch-up policy |
| Run cũ hết lease và tiếp tục chạy | Fencing từ chối commit token cũ |
| Hai attempt cùng ghi staging | Không trộn dữ liệu/manifest giữa attempts |
| FINAL v2 chạy chậm hơn CORRECTION v3 | Latest pointer không bị v2 ghi đè |
| Event time ngày 29/11, ingestion 30/11 01:15 | Không thuộc cut-0030, có thể thuộc cut-0215 |
| Event time ngày 29/11, ingestion 03:15 | Không thuộc FINAL cut-0215; cần correction/policy |
| Event đúng 30/11 00:00 | Thuộc ngày 30/11, không thuộc 29/11 |
| Bản gửi lại cùng event ID/payload | Không tăng `sum`/`count` |
| Cùng event ID nhưng payload khác | Phát hiện conflict theo chính sách |
| Sửa số tiền, tombstone, đổi region | Retract/upsert phù hợp grain, không cộng đè |
| Đổi rule/dimension giữa retry | Từ chối hoặc tạo version/run mới, không sửa input ngầm |
| Downstream chậm, queue đầy | Backpressure hoặc retry an toàn, không mất dữ liệu |
| Source snapshot không còn do retention | Báo blocker phục hồi, không giả vờ replay thành công |
| Nhiều partition chuyển owner | State/offset/fencing nhất quán |
| DST gap/overlap tại vùng có DST | Kích hoạt theo chính sách cụ thể, logical run không bị nhân đôi |
| Dữ liệu được công bố dở dang | Consumer chỉ thấy phiên bản COMMITTED |
| Đổi batch size/worker count | Cùng snapshot/rule cho giá trị tổng hợp tương đương |

### 16.2. Bất biến nên đối soát

1. **Một logical run có thể có nhiều attempt, nhưng chỉ một bản công bố hợp lệ cho một result version** tại một thời điểm.
2. **Input của retry giữ nguyên snapshot/cut, rule version và reference version**; khác những giá trị đó phải xem là tính lại có chủ đích.
3. **Đầu ra của một kỳ gồm đủ các part bắt buộc**; staging chưa hoàn thành không được consumer coi là bản chính thức.
4. **Kỳ nghiệp vụ bao phủ đúng các event theo `[start,end)`**; cut/manifest quyết định subset đã được quan sát.
5. **Late event không tự biến thành duplicate**, và duplicate không tự làm tăng tổng hợp.
6. **Bản công bố cũ không được ghi đè bản có version mới hơn** do attempt chồng lấn.
7. **Không mất logical run bắt buộc** khi scheduler mất kết nối hoặc tắt; run registry và catch-up cho phép đối soát kỳ còn thiếu.
8. **Checkpoint không đi trước phần output/state đã được commit**, kể cả khi queue và worker đã nhận đủ input.
9. Với tổng hợp **không chồng lặp**, sum/count của các nhóm cộng lại bằng sum/count của tập đủ điều kiện, theo cùng grain và quy tắc.
10. Khi có bản sửa hoặc hủy, dữ liệu mới phải **thay thế/rút đóng góp cũ** nếu báo cáo đo trạng thái hiện hành.

### 16.3. Kiểm thử Java cho ví dụ

~~~java
// Đặt trong phương thức test có Snapshot preliminary/finalCut,
// List<SaleEvent> source và JobRun như ví dụ ở phần 11.

var day = java.time.LocalDate.of(2026, 11, 29);
var zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");

var first = ScheduledBatchLateDataExample.calculate(
        new ScheduledBatchLateDataExample.JobRun(
                day, zone, "sales-v3", "cut-0030", 1),
        preliminary);
var retried = ScheduledBatchLateDataExample.calculate(
        new ScheduledBatchLateDataExample.JobRun(
                day, zone, "sales-v3", "cut-0030", 2),
        preliminary);
if (!first.equals(retried)) {
    throw new AssertionError("Retry changed business result");
}

var later = ScheduledBatchLateDataExample.calculate(
        new ScheduledBatchLateDataExample.JobRun(
                day, zone, "sales-v3", "cut-0215", 1),
        finalCut);
if (first.byRegion().get("HCM").sumCents() != 10_000
        || later.byRegion().get("HCM").sumCents() != 30_000
        || later.byRegion().containsKey("HN")) {
    throw new AssertionError("Wrong input cut or business interval");
}
~~~

Trong dự án thật, còn phải kiểm thử **giành quyền claim đồng thời, lease hết hạn, cố tình pause worker, crash ngay trước/sau sink commit, scheduler downtime/misfire, snapshot nguồn không còn, backfill chồng nhau và late event ngoài SLA**. Unit test của hàm `calculate` không chứng minh bộ điều phối phân tán có exactly-once hoặc publish atomic.

## 17. Bài thực hành: lịch chạy nào có thể công bố an toàn?

Một báo cáo ngày có lịch lúc **01:00**, giới hạn chờ dữ liệu đến muộn tới **03:00**, và mọi ngày đều phải có kết quả. Ngày 02/12, job của ngày 30/11 vẫn chạy, job ngày 01/12 đến hạn, một sự kiện ngày 30/11 vừa xuất hiện thêm và scheduler vừa được restart.

**Câu hỏi 1.** Có nên `SKIP` vô điều kiện job ngày 01/12 chỉ vì job ngày 30/11 chưa xong? — **Không** nếu cả hai kỳ bắt buộc có kết quả. Nên **QUEUE** hoặc chạy song song theo ngày với cô lập output và giới hạn tài nguyên.

**Câu hỏi 2.** Sự kiện ngày 30/11 đến sau cut của run cũ có được thêm vào attempt retry của run cũ không? — **Không** nếu attempt retry phải dùng cùng snapshot. Cần một **cut mới** và run/phiên bản backfill/correction riêng.

**Câu hỏi 3.** Scheduler restart, không biết callback lịch 01:00 đã phát hay chưa. Có nên tạo ngẫu nhiên run mới? — **Không**. Đối chiếu **run registry** bằng khóa logic ổn định, tạo run nếu chưa có, rồi claim atomically.

**Câu hỏi 4.** Worker A mất lease nhưng vẫn ghi kết quả; worker B đã có lease mới. Điều gì phải chặn A? — **Fencing token hoặc conditional commit** được thực thi ở lớp ghi state/publication.

**Câu hỏi 5.** Một event xảy ra lúc 30/11 23:59 nhưng đến 01/12 02:40. Theo chính sách grace đến 03:00, nó thuộc ngày nào và có được tính vào bản chốt không? — Nó thuộc **ngày nghiệp vụ 30/11** và **có thể** được nhận ở bản chốt với cut sau 02:40, nếu snapshot nguồn chốt đúng và mọi điều kiện hợp lệ được đáp ứng.

**Câu hỏi 6.** Nếu bản correction v3 xong trước bản final v2, có được cho v2 ghi `latest` sau đó không? — **Không**. Cần quy tắc version/publish không giảm và quyền ghi có điều kiện.

**Câu hỏi 7.** Nếu ba ngày bị bỏ lỡ và nguồn đã xóa lịch sử của ngày đầu, có thể chỉ chạy catch-up rồi đánh dấu SUCCESS không? — **Không**. Phải xác nhận nguồn có thể tái lập, hoặc dùng snapshot/lịch sử dự phòng và ghi rõ khoảng không thể khôi phục nếu thiếu.

**Câu hỏi 8.** Vì sao chỉ theo dõi `job_duration` chưa đủ? — Vì cần biết **scheduler lag, run backlog, cut và late-event lag, lease/fencing, input lineage, checksum và version công bố**; job nhanh nhưng dùng sai input vẫn tạo báo cáo sai.

## 18. Checklist thiết kế trước khi vận hành

- **Lịch:** Có timezone, cách hiểu cron/chu kỳ, policy DST, missed trigger và catch-up?
- **Kỳ:** Có businessDate/event-time interval nửa mở và nguồn thời gian có thẩm quyền?
- **Input:** Có snapshot/manifest hoặc source cut truy lại được, rule và reference version?
- **Concurrency:** Có overlap policy theo phạm vi khóa đúng, giới hạn số run và hàng chờ bền vững?
- **Ownership:** Có claim nguyên tử, lease/heartbeat, fencing và cơ chế thoát khi mất quyền?
- **Retry:** Attempt mới có giữ nguyên logical input, không trộn staging hoặc output?
- **Late data:** Có grace, PRELIMINARY/FINAL/CORRECTION, chỉ số late beyond grace và backfill?
- **Publication:** Có output version, chỉ công bố bản PASS, latest pointer không giảm version?
- **Resources:** Có giới hạn queue/worker, backoff, source retention và backpressure?
- **Verification:** Có bất biến input–output, test crash/restart, misfire, DST, trùng/sửa/xóa và quy trình đối soát?

**Kết luận:** **Quản lý lịch chạy** xác định đúng lúc kích hoạt và đúng kỳ dữ liệu; **quản lý chồng lấn** bảo vệ quyền thực thi, tài nguyên và tính nhất quán công bố; còn **xử lý dữ liệu đến muộn** xác định khi nào một kỳ cần bản tạm, bản chốt hoặc bản đính chính. Khi phân biệt trigger, business time, source cut, logical run và attempt, đồng thời triển khai idempotency, lease/fencing và versioned publication phù hợp, pipeline batch trong DATA_PROCESSING mới có thể chạy lại và đối soát mà không âm thầm bỏ sót, cộng trùng hoặc ghi đè kết quả mới.
