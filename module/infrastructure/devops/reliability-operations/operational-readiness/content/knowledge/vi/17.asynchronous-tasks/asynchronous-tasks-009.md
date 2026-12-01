# Kiểm tra múi giờ, thay đổi lịch và điều kiện chạy bù

Tác vụ bất đồng bộ thường được kích hoạt theo lịch: tổng hợp báo cáo mỗi ngày, đối soát thanh toán theo giờ, đồng bộ dữ liệu theo vùng, xóa dữ liệu hết hạn hoặc gửi thông báo theo thời điểm người dùng chọn. Một lịch chạy có vẻ đơn giản như “02:30 mỗi ngày” có thể trở nên phức tạp khi múi giờ chuyển sang giờ mùa hè, người vận hành thay đổi lịch, scheduler bị gián đoạn hoặc worker không hoàn thành trước lần chạy tiếp theo. Nếu hệ thống không xác định rõ một lần chạy thuộc thời điểm nào và có được phép chạy bù hay không, việc phục hồi có thể bỏ sót dữ liệu, chạy trùng hoặc tạo side effect nhiều lần.

Kiểm tra múi giờ, thay đổi lịch và điều kiện chạy bù là việc xác minh cách hệ thống tính thời điểm dự kiến, xử lý thay đổi recurrence, nhận diện lần chạy bị trễ/bỏ lỡ và quyết định có thực hiện lại công việc đã quá hạn hay không. Mục tiêu là bảo đảm mỗi occurrence được xử lý theo đúng ngữ nghĩa nghiệp vụ, trong giới hạn tài nguyên và quyền hạn đã phê duyệt.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, khả năng vận hành tác vụ bất đồng bộ là một phần của mức sẵn sàng production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy lịch chạy cần có owner, timezone rõ ràng, chính sách khi lịch thay đổi, điều kiện catch-up/backfill, quan sát tiến độ và cách xác minh dữ liệu sau phục hồi. Operational Readiness Review (ORR) cần xem được các quy tắc này cùng bằng chứng kiểm thử, không chỉ thấy một biểu thức cron trong cấu hình.

## 1. Phân biệt lịch, occurrence và lần thực thi

Trước khi thiết kế scheduler, cần thống nhất thuật ngữ. Nhiều lỗi vận hành bắt nguồn từ việc dùng “lần chạy” để chỉ cả thời điểm được lên lịch lẫn một lần worker thực sự thực hiện.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Schedule | Quy tắc xác định các thời điểm dự kiến | Mỗi ngày lúc 09:00 theo `Asia/Ho_Chi_Minh` |
| Occurrence | Một lần chạy logic được sinh ra từ schedule | Lần chạy của ngày 2026-12-02 |
| Scheduled time | Thời điểm occurrence được lên lịch | 2026-12-02 02:00 UTC |
| Due time/deadline | Thời điểm công việc cần bắt đầu hoặc hoàn tất theo nghiệp vụ | Báo cáo phải sẵn sàng trước 09:15 giờ địa phương |
| Enqueue time | Thời điểm occurrence được đưa vào queue | 02:00:03 UTC |
| Actual start time | Thời điểm worker thực sự bắt đầu | 02:04:10 UTC |
| Completion time | Thời điểm công việc hoàn tất | 02:06:45 UTC |
| Misfire | Occurrence đã đến hạn nhưng scheduler không kích hoạt đúng lúc theo policy | Scheduler downtime trong 20 phút |
| Catch-up | Thực hiện các occurrence bị trễ hoặc bị bỏ lỡ theo policy | Chạy bù các ngày còn thiếu |
| Backfill | Tái xử lý một khoảng dữ liệu/lịch sử đã xác định | Tạo lại projection cho 3 ngày |

Catch-up thường nói về các occurrence lịch đã bỏ lỡ. Backfill thường nói về việc xử lý lại một khoảng dữ liệu hoặc thời gian nghiệp vụ. Hai hoạt động có thể liên quan nhưng không đồng nhất: một occurrence bị bỏ lỡ có thể chỉ cần chạy một lần tổng hợp cho trạng thái hiện tại; ngược lại, backfill có thể cần chạy nhiều partition/ngày dù scheduler không hề downtime.

### 1.1. Một occurrence cần định danh ổn định

Không dùng thời điểm worker bắt đầu làm định danh của occurrence. Nếu một job được retry lúc 10:12 và chạy lại lúc 10:20, cả hai attempt vẫn thuộc cùng occurrence dự kiến lúc 10:00.

Một định danh có thể được tạo từ:

- Schedule ID.
- Schedule revision hoặc version áp dụng.
- Logical occurrence time/window.
- Partition, tenant hoặc business key nếu công việc được chia nhỏ.

Ví dụ khóa logic `schedule_id + occurrence_date + partition_id` giúp phân biệt lần chạy ngày 2 với lần chạy ngày 3, đồng thời nhận diện retry của cùng một occurrence. Không đưa `attempt_number` vào idempotency key nếu mục tiêu là ngăn side effect lặp giữa các lần retry.

## 2. Mô hình thời gian: instant, local time và timezone

### 2.1. Instant và giờ địa phương

Một instant là một thời điểm cụ thể trên trục thời gian toàn cục. Có thể biểu diễn instant bằng timestamp UTC. Giờ địa phương là cách hiển thị instant theo quy tắc của một vùng, ví dụ `Asia/Ho_Chi_Minh` hoặc `America/New_York`.

UTC offset như `+07:00` chỉ cho biết chênh lệch tại một thời điểm. Nó không mô tả đầy đủ quy tắc lịch sử và tương lai của một vùng. Một vùng có thể thay đổi offset theo quyết định chính sách hoặc quy tắc daylight saving time (DST). Vì vậy, lịch theo giờ địa phương nên lưu tên timezone theo cơ sở dữ liệu IANA thay vì chỉ lưu một offset cố định.

### 2.2. Lưu thời điểm và quy tắc lịch riêng biệt

Một thiết kế thường cần lưu:

- Instant UTC cho thời điểm đã xảy ra: scheduled, enqueued, started, completed.
- Tên timezone IANA cho lịch có ý nghĩa theo giờ địa phương.
- Recurrence rule (cron/calendar rule) và phiên bản cấu hình.
- Chính sách xử lý thời điểm local không tồn tại hoặc bị lặp do DST.
- Ngày bắt đầu/kết thúc hiệu lực của schedule.
- Chính sách catch-up/misfire và giới hạn thực thi.

Không chỉ lưu chuỗi `02:30` rồi dựa vào timezone mặc định của máy chạy. Cùng một cấu hình có thể tạo kết quả khác nhau khi worker chuyển region, container đổi `TZ` hoặc runtime được triển khai ở môi trường khác.

### 2.3. Các loại timestamp cần phân biệt

| Timestamp | Dùng để làm gì? |
|---|---|
| `scheduled_at` | Occurrence dự kiến theo recurrence và timezone |
| `due_at` | Hạn nghiệp vụ hoặc thời điểm cần hoàn tất |
| `enqueued_at` | Đo thời gian chờ trong queue |
| `started_at` | Đo scheduler/worker dispatch lag |
| `completed_at` | Đo runtime và xác định kết quả |
| `event_time` | Thời điểm sự kiện nghiệp vụ xảy ra |
| `processed_at` | Thời điểm hệ thống xử lý sự kiện |
| `created_at` | Thời điểm bản ghi được tạo trong hệ thống |

Không thay thế `event_time` bằng `processed_at` khi đối soát dữ liệu đến muộn. Không dùng `created_at` của retry làm thời điểm logic của occurrence. Định nghĩa rõ timestamp nào quyết định kỳ báo cáo, cửa sổ dữ liệu và idempotency.

### 2.4. UTC cho lưu trữ, timezone cho ngữ nghĩa

Một nguyên tắc hữu ích là lưu các instant trong UTC, đồng thời giữ timezone IANA và quy tắc recurrence khi nghiệp vụ nói “theo giờ địa phương”. Ví dụ, một báo cáo chạy lúc 09:00 giờ Việt Nam nên giữ timezone `Asia/Ho_Chi_Minh`; thời điểm thực thi cụ thể có thể lưu thành UTC để so sánh và truy vết.

Với một sự kiện chỉ có ngày địa phương như ngày chốt sổ, lưu cả `business_date` và timezone/business calendar. Không suy ra business date chỉ từ ngày UTC vì thời điểm gần nửa đêm có thể thuộc ngày nghiệp vụ khác.

## 3. Múi giờ và daylight saving time

DST tạo ra hai trường hợp đặc biệt khi đồng hồ địa phương đổi giờ.

### 3.1. Local time không tồn tại (spring forward)

Khi đồng hồ chuyển tiến, một khoảng giờ địa phương bị bỏ qua. Ví dụ một vùng chuyển từ 01:59:59 sang 03:00:00 thì `02:30` không xuất hiện trong ngày đó.

Với lịch `02:30` mỗi ngày, hệ thống cần policy rõ:

- Skip occurrence trong ngày đó.
- Dời sang instant hợp lệ tiếp theo, ví dụ 03:00.
- Dời theo khoảng thời gian tương ứng, ví dụ giữ phút và chạy lúc 03:30.
- Chạy theo một quy tắc business-specific đã được owner phê duyệt.

Không mặc định thư viện cron hoặc scheduler xử lý giống nhau. Một thư viện có thể skip, một thư viện có thể shift, và một số nền tảng yêu cầu cấu hình riêng. Kiểm thử trên đúng engine/version và ghi lại semantics.

### 3.2. Local time bị lặp (fall back)

Khi đồng hồ lùi, một khoảng giờ địa phương xuất hiện hai lần. `01:30` có thể tương ứng với hai instant UTC khác nhau. Nếu job chạy cả hai lần, một báo cáo hoặc khoản thanh toán có thể bị xử lý trùng. Nếu chỉ chạy một lần, hệ thống cần xác định lần nào được chọn.

Các policy thường gặp:

- Chạy ở lần xuất hiện đầu tiên.
- Chạy ở lần xuất hiện thứ hai.
- Chạy đúng một lần theo logical local occurrence.
- Chạy cả hai lần nếu nghiệp vụ thực sự cần hai instant riêng.

Với công việc tài chính hoặc tạo side effect, policy “chạy đúng một lần” thường cần idempotency theo business date/occurrence, không chỉ dựa vào UTC timestamp. Nếu hai instant đều được phép chạy, cần định danh riêng cho từng fold và xác minh tác động.

### 3.3. Lưu timezone IANA, không hard-code offset

Ví dụ:

- `Asia/Ho_Chi_Minh` mô tả giờ địa phương Việt Nam theo database timezone.
- `America/New_York` có quy tắc DST thay đổi theo thời gian.
- `Europe/London` cũng có quy tắc chuyển giờ riêng.

Không thay `America/New_York` bằng `UTC-5` vì offset có thể chuyển sang `UTC-4`. Không giả định mọi vùng trong một quốc gia có cùng quy tắc. Dùng tên vùng do người dùng/owner chọn và xác thực bằng timezone database của runtime.

### 3.4. Timezone database có thể thay đổi

Quy tắc timezone được cập nhật theo quyết định của các quốc gia/vùng lãnh thổ. Khi tzdata thay đổi, các occurrence tương lai có thể được tính lại khác trước. Hệ thống cần xác định:

- Dùng tzdata từ runtime, container image hay thư viện đóng gói riêng.
- Phiên bản tzdata đang dùng.
- Khi cập nhật tzdata, có tái tính lịch tương lai không.
- Các occurrence đã materialize có giữ instant cũ hay áp dụng quy tắc mới.
- Ai phê duyệt thay đổi nếu ảnh hưởng lịch nghiệp vụ.

Với lịch dài hạn, cần có quy trình kiểm tra sau khi cập nhật tzdata. Không âm thầm đổi các lần chạy đã được khách hàng hoặc nghiệp vụ xác nhận nếu contract yêu cầu giữ nguyên thời điểm.

### 3.5. Đồng hồ hệ thống và clock skew

Scheduler dựa vào đồng hồ hệ thống để xác định occurrence đến hạn. Sai lệch clock có thể khiến job chạy sớm, trễ hoặc chạy trùng giữa các scheduler node. Cần:

- Đồng bộ thời gian host/container theo cơ chế chuẩn của nền tảng.
- Theo dõi clock offset và NTP/time synchronization health.
- Dùng monotonic clock để đo duration trong process thay vì trừ hai wall-clock timestamp có thể bị điều chỉnh.
- Dùng UTC timestamps cho correlation xuyên hệ thống.
- Có leader/lease/fencing nếu nhiều scheduler cùng điều phối một schedule.

Đồng hồ monotonic phù hợp đo khoảng thời gian; nó không thay thế instant UTC để lưu lịch sử và phối hợp giữa các máy.

## 4. Thiết kế recurrence và cách tính lần chạy tiếp theo

### 4.1. Cron và lịch theo calendar

Cron phù hợp với nhiều quy tắc lặp đơn giản, nhưng cú pháp và semantics có thể khác giữa scheduler. Một biểu thức năm trường, sáu trường hoặc có field seconds không giống nhau giữa mọi hệ thống. Cần ghi dialect và timezone đi kèm.

Lịch theo calendar có thể cần mô tả:

- Ngày làm việc đầu tiên/cuối cùng trong tháng.
- Ngày làm việc tiếp theo sau ngày lễ.
- Ngày cuối tháng, kể cả tháng có 28/29/30/31 ngày.
- Ngày thanh toán hoặc kỳ kế toán.
- Lịch theo tenant hoặc vùng địa lý.
- Một lần chạy tại local time do người dùng chọn.

Không ép mọi quy tắc nghiệp vụ vào cron nếu thư viện không thể biểu diễn chính xác. Có thể dùng calendar service hoặc recurrence engine có hỗ trợ business calendar.

### 4.2. Fixed interval và wall-clock schedule

Hai kiểu lịch thường bị nhầm:

- **Fixed interval:** chạy sau mỗi khoảng thời gian đã trôi qua, ví dụ mỗi 15 phút kể từ instant bắt đầu.
- **Wall-clock schedule:** chạy tại một giờ địa phương xác định, ví dụ 09:00 mỗi ngày theo `Asia/Ho_Chi_Minh`.

Fixed interval thường phù hợp polling hoặc housekeeping. Wall-clock schedule phù hợp báo cáo, nghiệp vụ theo ngày và lịch người dùng. DST có thể làm khoảng thời gian giữa hai lần wall-clock schedule khác 23, 24 hoặc 25 giờ; điều đó không nhất thiết là lỗi.

### 4.3. Tính next occurrence một cách xác định

Scheduler nên có một hàm/engine duy nhất chịu trách nhiệm tính next occurrence từ:

- Schedule revision.
- Recurrence rule.
- IANA timezone.
- Start/end effective time.
- DST ambiguity policy.
- Holiday/business calendar nếu có.
- Occurrence cursor hoặc last successful/last materialized occurrence.

Kết quả cần là instant UTC, local representation, occurrence key và lý do nếu occurrence bị skip. Không để mỗi worker tự tính lịch theo timezone máy cục bộ.

### 4.4. Materialize lịch tương lai

Một số hệ thống tạo trước các occurrence trong tương lai; số khác chỉ tính lần kế tiếp khi gần đến hạn. Nếu materialize trước, cần xác định điều gì xảy ra khi schedule thay đổi hoặc tzdata cập nhật:

- Xóa/đánh dấu stale các occurrence chưa chạy.
- Tái tính occurrence tương lai theo revision mới.
- Giữ nguyên occurrence đã được xác nhận hoặc đã bắt đầu.
- Tránh hai revision cùng tạo một logical occurrence.

Lưu schedule revision trên từng occurrence giúp truy vết vì sao một lần chạy được tạo ở thời điểm đó.

## 5. Thay đổi lịch trong khi hệ thống đang hoạt động

Thay đổi lịch có thể ảnh hưởng job đã lên queue, occurrence đang chạy và các lần chạy tương lai. Không chỉ sửa chuỗi cron trong config rồi khởi động lại scheduler.

### 5.1. Hồ sơ yêu cầu thay đổi

Một schedule change nên ghi:

| Trường | Nội dung |
|---|---|
| Schedule ID | Định danh lịch ổn định |
| Current revision | Phiên bản đang có hiệu lực |
| Proposed revision | Phiên bản sau thay đổi |
| Change reason | Lý do nghiệp vụ/vận hành |
| Old recurrence | Quy tắc cũ |
| New recurrence | Quy tắc mới |
| Timezone | Tên IANA và chính sách DST |
| Effective from | Instant hoặc business date bắt đầu hiệu lực |
| Pending occurrences | Xử lý occurrence đã materialize nhưng chưa chạy |
| In-flight policy | Tiếp tục, hủy hoặc drain lần đang chạy |
| Misfire policy | Điều gì xảy ra nếu scheduler vắng mặt |
| Catch-up policy | Có chạy bù, giới hạn phạm vi và concurrency không |
| Approval/owner | Người yêu cầu, reviewer và approver |
| Verification | Cách xác nhận lịch mới có hiệu lực đúng |

### 5.2. Chọn thời điểm hiệu lực

Thay đổi có thể có hiệu lực ngay, từ lần occurrence tiếp theo hoặc từ một business date cụ thể. Phải ghi rõ timezone của mốc hiệu lực nếu nó được nhập theo giờ địa phương.

Ví dụ, đổi lịch từ 09:00 sang 08:00 giờ Việt Nam từ ngày mai. Cần xác định occurrence hôm nay đã chạy chưa, occurrence ngày mai đã được materialize chưa, và lần chạy đang queue sẽ được cập nhật hay hủy. Không dùng thời điểm deploy config làm mốc hiệu lực nếu nghiệp vụ yêu cầu mốc ngày cụ thể.

### 5.3. Xử lý occurrence pending

Khi schedule revision thay đổi, occurrence chưa chạy có thể:

- Hủy và tạo lại theo revision mới.
- Giữ nguyên nếu đã được cam kết với downstream hoặc người dùng.
- Chỉ thay đổi những occurrence sau `effective_from`.
- Đưa vào review nếu thay đổi tạo ra hai occurrence trùng hoặc khoảng trống.

Không để occurrence cũ và mới cùng tồn tại mà không có uniqueness rule. Có thể dùng unique key gồm schedule ID và logical occurrence key, kết hợp revision policy để quyết định occurrence nào có hiệu lực.

### 5.4. Xử lý lần chạy đang thực thi

Khi schedule thay đổi trong lúc job đang chạy, cần policy:

- **Finish current:** để occurrence hiện tại hoàn tất, revision mới áp dụng từ lần kế tiếp.
- **Cancel safely:** yêu cầu dừng tại checkpoint nếu job hỗ trợ cancellation an toàn.
- **Drain:** ngừng tạo occurrence mới và chờ các lần đang chạy hoàn tất.
- **Replace:** chỉ dùng khi công việc có cơ chế thay thế được kiểm chứng và không làm mất tiến độ.

Không kill worker giữa một side effect không idempotent chỉ vì lịch đã đổi. Nếu hủy, phải biết trạng thái đã commit và cách resume.

### 5.5. Lịch sử và audit

Lưu ai đổi lịch, lúc nào, revision cũ/mới, timezone, recurrence, effective time, pending occurrences được xử lý thế nào và kết quả xác minh. Không ghi đè lịch sử để làm như lịch mới đã tồn tại từ trước.

## 6. Nhận diện misfire và occurrence bị bỏ lỡ

Một occurrence đến hạn nhưng chưa được thực hiện có thể do nhiều nguyên nhân:

- Scheduler downtime hoặc leader election kéo dài.
- Queue/dispatcher backlog.
- Worker capacity cạn hoặc worker bị crash.
- Dependency không sẵn sàng.
- Lịch được tạo ở timezone khác dự kiến.
- DST khiến local time bị bỏ qua hoặc lặp.
- Schedule bị pause, disabled hoặc hết hiệu lực.
- Một lần chạy trước còn active và policy không cho overlap.
- Rate limit hoặc concurrency limit chặn dispatch.

Trước khi chạy bù, xác định đây là occurrence bị bỏ lỡ thật, occurrence đã được enqueue nhưng còn backlog, hay công việc đã hoàn tất nhưng trạng thái chưa cập nhật. Chạy bù khi chưa xác minh có thể tạo duplicate.

### 6.1. Phân loại trạng thái

| Trạng thái | Ý nghĩa | Hành động ban đầu |
|---|---|---|
| On time | Bắt đầu trong giới hạn cho phép | Theo dõi như bình thường |
| Late | Bắt đầu sau scheduled time nhưng còn trong lateness budget | Theo dõi lag và deadline |
| Misfired | Scheduler không dispatch occurrence theo policy | Áp dụng misfire policy |
| Queued/backlogged | Đã enqueue nhưng worker chưa xử lý | Theo dõi queue age và capacity |
| Failed | Attempt kết thúc lỗi | Retry hoặc đưa DLQ theo policy |
| Unknown | Không xác định được đã commit hay chưa | Đối soát trước khi retry |
| Skipped | Policy chủ động bỏ occurrence | Lưu reason và metric |
| Cancelled | Owner hoặc change process hủy occurrence | Lưu actor, reason và trạng thái side effect |

### 6.2. Định nghĩa lateness budget

Với mỗi schedule, xác định khoảng trễ tối đa có thể chấp nhận. Ví dụ, báo cáo nội bộ có thể chấp nhận bắt đầu trễ 10 phút; đối soát thanh toán có thể có deadline khác; một tác vụ gửi mã xác thực có thể không còn ý nghĩa sau vài phút.

Lateness budget nên dựa trên business deadline, downstream dependency và SLO. Không mặc định mọi job đều phải chạy ngay khi scheduler phục hồi.

## 7. Chính sách catch-up và backfill

Không có một chính sách catch-up đúng cho mọi tác vụ. Cần chọn theo semantics của công việc.

### 7.1. Các chiến lược phổ biến

| Chiến lược | Hành vi | Phù hợp khi |
|---|---|---|
| Run all missed occurrences | Chạy từng occurrence bị bỏ lỡ theo thứ tự | Mỗi kỳ có side effect hoặc kết quả riêng cần bảo toàn |
| Skip missed occurrences | Ghi nhận bỏ qua và tiếp tục lịch mới | Công việc cũ đã hết giá trị hoặc không được phép chạy muộn |
| Run latest only | Chỉ chạy occurrence mới nhất | Job tạo snapshot trạng thái hiện tại, các kỳ cũ có thể thay thế |
| Coalesce | Gộp nhiều occurrence thành một lần xử lý khoảng dữ liệu | Có thể xử lý một range tương đương nhiều lần chạy |
| Bounded catch-up | Chạy tối đa N occurrence hoặc một time range | Cần giới hạn backlog và tải |
| Manual approval | Chờ owner xác nhận trước khi chạy bù | Tác động tài chính, thông báo, dữ liệu hoặc side effect cao |
| Rebuild/backfill | Tạo lại kết quả cho một khoảng dữ liệu đã xác định | Projection/report có thể tái tạo từ source of truth |

### 7.2. Chọn policy theo ngữ nghĩa nghiệp vụ

Ví dụ:

- Job tạo snapshot cache mỗi 5 phút có thể dùng latest-only nếu chỉ cần trạng thái hiện tại.
- Job tính lãi theo ngày thường cần bảo toàn từng business date và chạy bù có kiểm soát.
- Job gửi email nhắc lịch có thể bỏ qua thông báo đã quá hạn hoặc chuyển sang xử lý tổng hợp, tránh gửi hàng loạt thông báo cũ.
- Job xóa dữ liệu hết hạn có thể coalesce theo range, nhưng cần giữ retention boundary và audit.
- Consumer xử lý event cần replay theo offset/sequence và idempotency, không chỉ chạy lại cron occurrence.

### 7.3. Quyết định có chạy bù hay không

Trước khi catch-up, trả lời:

1. Công việc có còn giá trị nghiệp vụ sau deadline không?
2. Source data cho khoảng thời gian đó còn đầy đủ không?
3. Occurrence đã tạo side effect một phần hoặc toàn bộ chưa?
4. Có thể xác định chính xác khoảng dữ liệu cần xử lý không?
5. Có idempotency/deduplication và checkpoint không?
6. Downstream có đủ capacity để nhận backlog không?
7. Chạy bù có làm trễ công việc mới hoặc vi phạm SLO khác không?
8. Có cần domain owner hoặc người có thẩm quyền phê duyệt không?

Nếu không xác định được trạng thái side effect hoặc source of truth, đưa occurrence vào `UNKNOWN/REVIEW_REQUIRED`; không retry mù.

## 8. Giới hạn catch-up để bảo vệ production

Chạy bù có thể tạo tải lớn hơn lịch bình thường vì nhiều occurrence dồn lại trong thời gian ngắn.

### 8.1. Giới hạn phạm vi

Đặt:

- Khoảng thời gian bắt đầu/kết thúc.
- Danh sách schedule/tenant/partition được phép.
- Số occurrence tối đa.
- Số record hoặc event tối đa mỗi occurrence.
- Deadline và độ cũ tối đa của dữ liệu.
- Các occurrence cần manual review.

Không dùng “chạy lại tất cả” khi chỉ một ngày hoặc một partition bị thiếu.

### 8.2. Giới hạn tốc độ và concurrency

Đặt max worker, max concurrency, rate limit và batch size. Theo dõi DB connection, provider quota, queue age, CPU/I/O và SLI của traffic người dùng. Có thể chạy bù ngoài peak hoặc ưu tiên workload critical hơn workload có thể trì hoãn.

Không tăng concurrency chỉ để xóa backlog nhanh nếu downstream đang bão hòa. Một catch-up job có thể khiến service chính vi phạm SLO và làm backlog lớn hơn do retry.

### 8.3. Ưu tiên công việc

Một policy có thể ưu tiên theo:

- Business criticality.
- Deadline còn lại.
- Tuổi occurrence.
- Tenant/service tier.
- Dependency availability.
- Chi phí và khả năng tái tạo.

Tránh starvation: workload ít ưu tiên không nên bị bỏ đói vô thời hạn. Có thể dùng quota hoặc weighted fair scheduling để cân bằng.

### 8.4. Điều kiện dừng catch-up

Dừng hoặc pause nếu:

- SLI người dùng suy giảm vượt guardrail.
- Queue age tiếp tục tăng dù đã chạy bù.
- DB/provider/network chạm giới hạn.
- Duplicate, invariant violation hoặc side effect không mong đợi xuất hiện.
- Batch error hoặc số record khác dry-run estimate.
- Không thể xác định checkpoint/commit state.
- Approval hoặc quyền truy cập không còn hợp lệ.

Mỗi điều kiện cần owner, ngưỡng và cách resume. Không xóa backlog để làm dashboard xanh nếu công việc nghiệp vụ chưa được giải quyết.

## 9. Idempotency, overlap và xử lý trùng

Scheduler thường cung cấp giao hàng ít nhất một lần hoặc có thể dispatch lại sau timeout. Worker có thể đã commit side effect nhưng mất kết nối trước khi xác nhận thành công. Vì vậy, “scheduler chỉ tạo một lần” không đủ để bảo đảm job chỉ tạo side effect một lần.

### 9.1. Idempotency key theo logical occurrence

Một idempotency key có thể dựa trên:

```text
schedule_id + logical_occurrence_key + partition_or_business_key
```

Ví dụ, `daily-settlement + 2026-12-01 + merchant-123`. Mọi retry của cùng occurrence dùng lại key đó. Không dùng thời điểm retry hoặc worker ID làm thành phần khiến cùng một công việc tạo key mới.

### 9.2. Unique constraint và execution ledger

Lưu execution record với unique key cho occurrence. Trạng thái có thể gồm:

- `SCHEDULED`
- `ENQUEUED`
- `RUNNING`
- `SUCCEEDED`
- `FAILED_RETRYABLE`
- `FAILED_FINAL`
- `SKIPPED`
- `CANCELLED`
- `UNKNOWN`
- `REVIEW_REQUIRED`

Chuyển trạng thái cần có transaction/compare-and-set phù hợp để hai scheduler hoặc worker không cùng nhận quyền thực thi. Nếu worker lease hết hạn, worker mới cần kiểm tra fencing token/version để worker cũ không tiếp tục ghi dữ liệu sau khi mất quyền.

### 9.3. Exactly-once không nên được giả định

Trong hệ thống phân tán, timeout có thể khiến caller không biết side effect đã xảy ra hay chưa. Thực tế thường phải kết hợp at-least-once delivery với idempotent handler, deduplication, transactional outbox/inbox hoặc unique constraint.

Nếu job gọi provider ngoài, gửi thông báo hoặc tạo giao dịch, cần dùng idempotency key do provider hỗ trợ hoặc lưu execution state đủ để đối soát trước khi thử lại. Không tuyên bố exactly-once chỉ vì queue có tính năng deduplication trong một khoảng thời gian.

### 9.4. Ngăn overlap

Nếu một occurrence chưa hoàn tất khi lần tiếp theo đến hạn, policy cần quy định:

- Cho phép overlap nếu các occurrence độc lập và tài nguyên đủ.
- Skip occurrence mới nếu job trước vẫn chạy.
- Coalesce nhiều occurrence thành một lần xử lý.
- Queue tuần tự theo schedule/partition.
- Hủy occurrence cũ chỉ khi cancellation an toàn.

Khóa phân tán hoặc lease cần có expiry, renewal và fencing. Một lock không có fencing có thể cho phép worker cũ ghi tiếp sau khi lease đã được cấp cho worker mới.

## 10. Thứ tự, watermark và dữ liệu đến muộn

Một lịch chạy có thể xử lý dữ liệu theo event time hoặc processing time. Khi dữ liệu đến muộn, chạy job theo `now()` có thể bỏ sót record hoặc tính vào sai kỳ.

### 10.1. Xác định window của occurrence

Ví dụ job tổng hợp theo ngày cần xác định window `[business_day_start, next_business_day_start)` theo timezone nghiệp vụ. Tính hai biên thành instant UTC riêng, vì ngày DST có thể dài 23 hoặc 25 giờ.

Không giả định một business day luôn bằng 86.400 giây. Dùng calendar/timezone engine để tính biên ngày địa phương rồi chuyển từng biên thành instant.

### 10.2. Watermark và lateness allowance

Nếu event có thể đến muộn 15 phút, job tổng hợp có thể đợi watermark hoặc chạy lại một cửa sổ gần đây. Cần định nghĩa:

- Event time và ingest time.
- Watermark hiện tại.
- Allowed lateness.
- Quy tắc cập nhật kết quả đã xuất bản.
- Thời điểm kỳ dữ liệu được xem là final.

Chạy bù có thể phải mở lại một partition hoặc tạo correction record nếu dữ liệu đến sau khi báo cáo đã công bố. Không ghi đè kết quả đã chốt mà không có audit và quy trình điều chỉnh.

### 10.3. Ordering và dependency giữa các job

Nếu job B phụ thuộc job A, lịch B không nên chỉ dựa vào giờ cố định. Cần kiểm tra completion state hoặc data watermark của A. Khi catch-up, chạy theo dependency order hoặc dùng orchestration DAG. Không chạy job downstream trên dữ liệu chưa hoàn tất chỉ vì thời gian lịch đã đến.

## 11. Ước lượng backlog và thời gian drain

Khi scheduler phục hồi, cần biết catch-up có thể hoàn tất trước deadline hay không.

Gọi:

- `B` là số đơn vị công việc đang backlog.
- `μ` là throughput xử lý bền vững mỗi giây.
- `λ` là tốc độ công việc mới tiếp tục đến mỗi giây.

Nếu công việc mới vẫn đến và `μ > λ`, thời gian drain lý thuyết gần đúng là:

\[
T_{drain}=\frac{B}{\mu-\lambda}
\]

Nếu tạm dừng nguồn công việc mới, ước lượng đơn giản là:

\[
T_{drain}=\frac{B}{\mu}
\]

Ví dụ backlog có 120.000 task, worker xử lý bền vững 50 task/giây và lịch mới tiếp tục tạo 20 task/giây. Thời gian drain lý thuyết là 120.000/(50-20) = 4.000 giây, khoảng 66,7 phút. Đây là ước lượng; retry, task có thời gian xử lý khác nhau và downstream throttling có thể làm thời gian thực tế dài hơn.

Không lấy throughput peak ngắn hạn làm `μ`. Dùng throughput đã đo trong giới hạn SLI/capacity và cập nhật ETA khi tải thay đổi.

## 12. Thay đổi timezone hoặc recurrence: quy trình kiểm soát

Thay timezone có thể thay đổi instant của mọi occurrence tương lai dù local clock vẫn giữ nguyên. Thay recurrence có thể tạo thêm hoặc loại bỏ occurrence. Đây là thay đổi có tác động nghiệp vụ, không phải chỉ chỉnh một chuỗi cấu hình.

### 12.1. Quy trình thay đổi

1. Xác định schedule ID, owner và revision hiện tại.
2. Ghi yêu cầu và lý do: thay local time, timezone, recurrence, DST policy hay business calendar.
3. Chọn `effective_from` và timezone của mốc hiệu lực.
4. Tính trước occurrence cũ và mới trong một khoảng đủ dài, bao gồm DST/holiday nếu có.
5. So sánh occurrence bị thêm, bỏ, dời hoặc trùng.
6. Xác định xử lý pending và in-flight occurrences.
7. Chọn misfire/catch-up policy và giới hạn tài nguyên.
8. Review tác động side effect, downstream và SLO.
9. Phê duyệt theo quyền của domain/service owner.
10. Apply revision một cách nguyên tử hoặc có version check.
11. Xác minh next run, queue và execution ledger.
12. Theo dõi ít nhất các occurrence đầu tiên sau thay đổi.

### 12.2. Preview lịch trước khi lưu

Giao diện hoặc công cụ thay đổi lịch nên hiển thị danh sách lần chạy sắp tới với:

- Local date/time và timezone.
- Instant UTC/offset tương ứng.
- DST ambiguity/nonexistent-time handling.
- Business date hoặc calendar rule.
- Occurrence bị skip/shift/duplicate do thay đổi.
- Revision áp dụng.

Preview giúp người phê duyệt phát hiện nhầm timezone, nhầm AM/PM, nhầm ngày hiệu lực hoặc thay đổi bất ngờ quanh DST.

### 12.3. Rollback schedule change

Khôi phục recurrence cũ không nhất thiết đảo ngược các occurrence đã chạy theo lịch mới. Cần phân biệt:

- Revert cấu hình cho occurrence tương lai.
- Hủy occurrence pending được tạo từ revision sai.
- Đối soát side effect đã xảy ra.
- Chạy bù occurrence bị bỏ qua nếu còn giá trị.
- Sửa dữ liệu hoặc compensation nếu job đã tạo kết quả sai.

Lưu revision history để có thể giải thích tại sao một occurrence được tạo và thực thi theo lịch nào.

## 13. Runbook khi lịch chạy sai hoặc job bị bỏ lỡ

Runbook cần hướng dẫn người trực xác định lỗi thời gian trước khi quyết định chạy bù.

Trình tự tham khảo:

1. Xác định schedule ID, revision, owner, recurrence và timezone.
2. Ghi lại `scheduled_at`, `enqueued_at`, `started_at` và trạng thái occurrence.
3. Kiểm tra timezone của schedule, runtime/container và phiên bản tzdata.
4. Kiểm tra scheduler health, leader/lease, clock sync và evaluation errors.
5. Kiểm tra queue age, worker capacity, retry, dependency và execution ledger.
6. Phân loại occurrence: late, misfired, queued, failed, unknown, skipped hay cancelled.
7. Xác minh side effect đã xảy ra chưa bằng idempotency key, business reference hoặc source of truth.
8. Xác định business deadline, lateness budget và dữ liệu nguồn còn đầy đủ không.
9. Chọn skip, latest-only, coalesce, bounded catch-up hoặc manual backfill.
10. Tạo dry-run report với phạm vi, số occurrence/record và tải dự kiến.
11. Xin approval nếu tác động hoặc policy yêu cầu.
12. Chạy bù có giới hạn, checkpoint, rate limit và stop conditions.
13. Đối soát kết quả, downstream state và các occurrence mới.
14. Ghi audit, cập nhật incident và xác nhận lịch tiếp tục đúng.

### 13.1. Khi không xác định được trạng thái commit

Nếu worker timeout sau khi gọi provider hoặc commit database nhưng chưa cập nhật execution ledger, trạng thái có thể là `UNKNOWN`. Không chạy lại ngay. Tra cứu provider reference, outbox/inbox, business record hoặc audit log. Nếu không có bằng chứng, chuyển owner/domain review để quyết định compensation hoặc retry có kiểm soát.

### 13.2. Khi phát hiện timezone sai

Tạm dừng tạo occurrence mới nếu lịch có thể tiếp tục tạo side effect sai. Xác định revision và phạm vi thời gian bị ảnh hưởng; tính lại expected occurrence theo timezone đúng; đối chiếu các occurrence đã chạy; sau đó mới quyết định hủy, chạy bù hoặc sửa kết quả. Không đổi timezone rồi giả định dữ liệu cũ tự được sửa.

## 14. Metrics và cảnh báo cho scheduler/catch-up

Theo dõi cả tính đúng của lịch và khả năng hoàn thành công việc.

| Nhóm | Metric gợi ý | Câu hỏi trả lời |
|---|---|---|
| Scheduling | Next occurrence, schedule evaluation error, schedule revision | Lịch có được tính đúng không? |
| Dispatch | Scheduled-to-enqueued lag, misfire count, dispatch failure | Occurrence có được đưa vào queue đúng hạn? |
| Execution | Start lag, duration, success/failure, retry count | Worker có bắt đầu và hoàn tất đúng hạn? |
| Backlog | Queue depth, oldest occurrence age, pending count | Công việc đang tồn đọng bao nhiêu và cũ đến mức nào? |
| Catch-up | Missed count, eligible count, skipped count, catch-up progress | Chính sách chạy bù đang xử lý gì? |
| Safety | Duplicate occurrence, idempotency conflict, overlap rejection | Có nguy cơ chạy trùng hoặc chồng lấn không? |
| Time | Clock offset, timezone/tzdata version, DST policy outcome | Tính thời gian có nhất quán không? |
| Capacity | Worker concurrency, DB pool, provider quota, CPU/I/O | Catch-up có làm quá tải dependency không? |
| Correctness | Business invariant, reconciliation mismatch, late data | Kết quả nghiệp vụ có đúng không? |

Alert nên tập trung vào:

- Critical schedule không tạo occurrence trong khoảng dự kiến.
- Scheduled-to-start lag vượt lateness budget.
- Oldest backlog age vượt business deadline.
- Misfire/skip count tăng bất thường.
- Catch-up ETA vượt cửa sổ được phê duyệt.
- Duplicate/idempotency conflict hoặc invariant violation xuất hiện.
- Timezone/tzdata mismatch hoặc clock offset vượt giới hạn.
- Scheduler/notification pipeline không có owner hoặc không phát telemetry.

Không alert chỉ dựa trên queue depth nếu job được phép chờ. Kết hợp oldest age, completion rate, deadline và mức độ quan trọng.

## 15. Kiểm thử timezone và schedule trước production

Kiểm thử cần dùng đúng scheduler engine, timezone database và runtime dự kiến production.

### 15.1. Bộ test thời gian

- Schedule theo UTC và theo local timezone.
- DST spring-forward với local time không tồn tại.
- DST fall-back với local time xuất hiện hai lần.
- Ngày cuối tháng, tháng 2 có/không có ngày 29.
- Năm nhuận và ranh giới năm.
- Ngày lễ, cuối tuần và business calendar.
- Thay timezone hoặc recurrence với effective date.
- Tzdata update làm thay đổi occurrence tương lai.
- Clock skew hoặc scheduler restart quanh scheduled time.
- Hai scheduler node cùng nhìn thấy occurrence đến hạn.

### 15.2. Bộ test misfire/catch-up

- Scheduler downtime trước và sau thời điểm dự kiến.
- Occurrence đã enqueue nhưng worker chưa chạy.
- Worker crash trước commit, sau commit và trước khi ack.
- Retry cùng occurrence nhiều lần.
- Lịch mới được áp dụng trong lúc occurrence cũ đang chạy.
- Nhiều occurrence bị bỏ lỡ trong thời gian dài.
- Backfill gặp dữ liệu thiếu, duplicate hoặc event đến muộn.
- Catch-up bị pause/resume giữa batch.
- Dependency rate limit hoặc bão hòa trong lúc drain backlog.

### 15.3. Test invariant

Không chỉ kiểm tra số lần worker chạy. Xác minh:

- Mỗi logical occurrence có trạng thái cuối xác định.
- Không có side effect duplicate ngoài policy.
- Các business date/window không bị bỏ sót hoặc chồng lấn.
- Dữ liệu downstream có thể đối soát.
- Job mới không bị starvation vô thời hạn bởi catch-up.
- Pause/resume không mất checkpoint hoặc chạy lại sai phạm vi.

## 16. Ví dụ 1: lịch báo cáo theo giờ địa phương

Một tổ chức cần tạo báo cáo mỗi ngày lúc 09:00 theo `Asia/Ho_Chi_Minh`. Đây là lịch wall-clock, không phải cứ 24 giờ tính từ lần chạy trước. Schedule nên lưu timezone IANA, recurrence hàng ngày, business date và chính sách xử lý khi lịch được thay đổi.

Khi deploy worker ở một region khác, lịch vẫn phải tạo occurrence theo 09:00 giờ Việt Nam. Thời điểm UTC tương ứng được tính từ timezone database; worker không dùng timezone mặc định của container. Nếu job hôm nay hoàn tất lúc 09:08, lần ngày mai vẫn được tính theo lịch 09:00, không phải 24 giờ sau 09:08.

Nếu báo cáo hôm qua bị bỏ lỡ, owner cần quyết định chạy bù ngày hôm qua hay chỉ tạo snapshot hiện tại. Nếu báo cáo là bản ghi lịch sử theo business date, cần chạy đúng window của ngày đó; nếu chỉ là cache hiện trạng, latest-only có thể phù hợp hơn.

## 17. Ví dụ 2: lịch 02:30 trong vùng có DST

Một job ở `America/New_York` được lên lịch 02:30 mỗi ngày. Vào ngày chuyển DST mùa xuân, 02:30 có thể không tồn tại; vào ngày chuyển giờ mùa thu, 01:30 có thể xuất hiện hai lần, tùy vùng và năm.

Trước production, owner phải chọn policy cho nonexistent/ambiguous local time và kiểm thử trên đúng năm chuyển DST. Nếu job tạo bút toán theo business date, có thể định nghĩa một occurrence cho mỗi business date và bảo vệ bằng idempotency key theo ngày nghiệp vụ. Nếu job cần chạy ở cả hai instant trong fall-back, occurrence key phải phân biệt fold/instant để tránh dedup nhầm.

Không suy đoán behavior từ cron expression đơn thuần. Ghi lại scheduler library/version, timezone database và kết quả test cho các ngày chuyển đổi.

## 18. Ví dụ 3: catch-up sau scheduler downtime

Một job đồng bộ chạy mỗi 10 phút. Scheduler ngừng hoạt động 90 phút, tương ứng khoảng 9 occurrence có thể bị ảnh hưởng. Khi hệ thống phục hồi, cần:

1. Xác định 9 occurrence đã được tạo/enqueue hay chưa.
2. Đối chiếu execution ledger và source data để xác định occurrence nào đã hoàn tất.
3. Xác định job có cần xử lý từng cửa sổ 10 phút hay có thể coalesce thành một range 90 phút.
4. Kiểm tra downstream có đủ capacity và dữ liệu có watermark/lateness allowance phù hợp.
5. Tạo dry run, giới hạn batch/concurrency và chọn thứ tự.
6. Chạy bù với idempotency key theo logical window.
7. Theo dõi queue age, completion rate, downstream SLI và duplicate conflict.
8. Đối soát khoảng thời gian bị gián đoạn trước khi đóng incident.

Nếu job gửi notification cho từng occurrence, coalesce có thể làm mất thông báo riêng biệt; nếu job cập nhật một projection có thể rebuild, coalesce có thể tiết kiệm tải. Quyết định phụ thuộc semantics, không chỉ số lượng occurrence.

## 19. Mẫu schedule definition

Ví dụ YAML minh họa một schedule có timezone, revision, misfire policy và catch-up guardrails:

```yaml
schedule:
  id: daily-order-reconciliation
  revision: 7
  owner: order-platform
  enabled: true
  recurrence:
    type: cron
    expression: "0 9 * * *"
    dialect: "[scheduler-specific dialect]"
    timezone: Asia/Ho_Chi_Minh
    dst_policy:
      nonexistent_local_time: shift_to_next_valid_time
      ambiguous_local_time: run_once_first_occurrence
  effective_from: "[UTC instant or approved business date]"
  execution:
    overlap_policy: forbid
    idempotency_key: "schedule_id + business_date + partition_id"
    timeout: "[approved duration]"
    retry:
      max_attempts: 4
      backoff: exponential_with_jitter
  misfire:
    policy: bounded_catch_up
    max_missed_occurrences: 3
    max_lateness: "[business-approved duration]"
    older_occurrences: manual_review
  catch_up:
    max_concurrency: 2
    max_records_per_batch: 5000
    rate_limit: "[approved rate]"
    pause_on_sli_degradation: true
    require_dry_run: true
  verification:
    expected_business_window: "[business calendar reference]"
    reconciliation_required: true
    success_owner: order-platform-oncall
```

Các giá trị trong mẫu chỉ minh họa cấu trúc. Cron dialect, DST behavior, timeout, retry, concurrency và rate limit phải được xác minh theo scheduler/runtime thực tế. `effective_from` cần có semantics rõ; không dùng chuỗi mơ hồ theo local timezone mà không chỉ rõ zone.

## 20. Mẫu catch-up plan

Trước khi chạy bù một khoảng lớn, tạo plan có thể review:

| Trường | Nội dung |
|---|---|
| Catch-up ID | Định danh duy nhất |
| Incident/change reference | Lý do scheduler/job bị gián đoạn |
| Schedule ID/revision | Lịch và version liên quan |
| Timezone/calendar | IANA zone, business calendar và DST policy |
| Missed range | Occurrence/window đầu và cuối |
| Eligibility | Occurrence nào còn giá trị nghiệp vụ |
| Execution state | Thành công, failed, unknown, pending hoặc skipped |
| Side effect check | Provider/database/downstream evidence |
| Strategy | Run-all, latest-only, coalesce, bounded hoặc manual |
| Idempotency | Logical occurrence key và dedup mechanism |
| Capacity | Throughput, max concurrency, rate limit và ETA |
| Stop conditions | SLI, backlog, duplicate, invariant và dependency thresholds |
| Approval | Owner, reviewer và approver |
| Verification | Reconciliation, business invariant và closure criteria |

Dry run cần báo số occurrence đủ điều kiện, số đã hoàn tất, số unknown, số bị bỏ qua, số record dự kiến và tải ước lượng. Nếu kết quả khác xa phạm vi dự kiến, dừng để review trước khi thực thi.

## 21. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu UTC offset | Lịch địa phương sai khi DST hoặc quy tắc vùng thay đổi | Lưu IANA timezone và recurrence |
| Dùng timezone mặc định của máy | Cùng lịch tạo instant khác nhau giữa môi trường | Khai báo timezone trong schedule và test |
| Không định nghĩa DST policy | Bỏ lỡ hoặc chạy trùng occurrence | Quy định nonexistent/ambiguous time handling |
| Coi mỗi ngày luôn là 24 giờ | Window nghiệp vụ sai quanh DST | Tính biên ngày bằng timezone/calendar engine |
| Đổi cron nhưng không xử lý pending occurrence | Lịch cũ và mới cùng chạy hoặc tạo khoảng trống | Version hóa, effective time và pending policy |
| Chạy bù tất cả sau downtime | Tạo burst tải và side effect quá hạn | Chọn catch-up policy theo business semantics |
| Retry khi trạng thái commit unknown | Tạo giao dịch/thông báo trùng | Đối soát trước, dùng idempotency và execution ledger |
| Không giới hạn catch-up | Làm DB/provider bão hòa, ảnh hưởng SLI người dùng | Batch, concurrency, rate limit và stop conditions |
| Dùng giờ xử lý làm business date | Dữ liệu vào sai kỳ | Giữ event time, business date và timezone |
| Không theo dõi scheduler pipeline | Job bị bỏ lỡ nhưng không có alert | Metric misfire, start lag, oldest age và schedule health |
| Không audit schedule change | Không giải thích được vì sao occurrence thay đổi | Lưu revision, actor, reason và effective time |

## 22. Checklist ORR cho timezone, schedule và catch-up

Reviewer cần xác nhận:

1. Mỗi schedule có owner, ID, recurrence, timezone IANA và effective time rõ ràng.
2. Instant UTC, local time, business date và event/processing time được phân biệt.
3. Cron dialect và cách tính next occurrence đã được kiểm thử trên đúng scheduler/runtime.
4. DST nonexistent/ambiguous local time có policy và test case.
5. Tzdata version/update và việc tái tính occurrence tương lai được quản lý.
6. Clock sync, scheduler HA, leader/lease và duplicate dispatch được kiểm soát.
7. Schedule change có revision, approval, pending/in-flight policy và audit.
8. Misfire, late, queued, failed, unknown và skipped được phân biệt.
9. Catch-up policy phù hợp semantics: run-all, skip, latest, coalesce, bounded hoặc manual.
10. Backfill có phạm vi, dry run, idempotency, checkpoint và giới hạn tài nguyên.
11. Overlap, retry và side effect được bảo vệ bằng deduplication/transaction phù hợp.
12. Business window, watermark và late-arriving data được xử lý đúng.
13. Backlog drain ETA và capacity headroom đã được đánh giá.
14. Dashboard/alert theo dõi schedule lag, misfire, queue age, catch-up và correctness.
15. Runbook hướng dẫn xác minh timezone, trạng thái commit, chạy bù và đối soát sau phục hồi.
16. Có bằng chứng diễn tập scheduler downtime, DST, schedule change và pause/resume catch-up.

Các thiếu sót có thể chặn phát hành gồm: không xác định được timezone/occurrence; DST có thể tạo lần chạy trùng hoặc bỏ lỡ mà không có policy; schedule change không có audit hoặc effective time; catch-up có thể tạo side effect lặp; hoặc không có giới hạn tải và cách xác minh dữ liệu sau chạy bù. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

Khi timezone, recurrence, thay đổi lịch và catch-up được định nghĩa rõ, nhóm có thể xử lý scheduler downtime hoặc thay đổi nghiệp vụ mà vẫn biết chính xác occurrence nào cần chạy, occurrence nào phải bỏ qua và cách bảo vệ side effect. Đây là bằng chứng quan trọng để ORR xác nhận các tác vụ bất đồng bộ có thể vận hành và phục hồi an toàn trong production.
