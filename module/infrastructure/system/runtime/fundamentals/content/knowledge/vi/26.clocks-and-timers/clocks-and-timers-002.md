# Dấu thời gian, khoảng thời gian và đơn vị đo

Chương trình cần biểu diễn thời điểm một việc xảy ra, đo thời gian một thao tác kéo dài bao lâu và tính thời gian còn lại trước deadline. Ba đại lượng này có liên hệ nhưng không thể dùng thay thế nhau:

- **Dấu thời gian (timestamp):** biểu diễn một thời điểm trong một clock domain và time scale xác định.
- **Khoảng thời gian (duration/interval):** biểu diễn độ dài giữa hai thời điểm hoặc một lượng thời gian cần chờ.
- **Đơn vị đo (time unit):** quy ước dùng để biểu diễn đại lượng, ví dụ giây, millisecond, microsecond hoặc nanosecond.

Một timestamp dạng số không tự nói nó là giây kể từ epoch nào, có thuộc UTC hay monotonic clock, hoặc có bao gồm leap second theo cách nào. Một duration bằng 500 không có ý nghĩa nếu không biết đơn vị là millisecond hay second. Hai timestamp có cùng định dạng số cũng không thể tự động trừ cho nhau nếu chúng thuộc hai clock domain khác nhau.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho OS, runtime, database, log, network protocol, thiết bị và hệ thống phân tán; API và định dạng cụ thể phụ thuộc nền tảng.

## 1. Ba đại lượng thời gian cần phân biệt

Một hệ thống thường xử lý ít nhất ba loại dữ liệu:

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Timestamp | Một thời điểm trên một trục thời gian | 2026-12-03T10:30:00Z |
| Duration | Độ dài thời gian | 250 ms |
| Time unit | Đơn vị dùng để biểu diễn duration hoặc độ phân giải timestamp | ns, µs, ms, s |

Ví dụ một request được nhận tại timestamp A và hoàn tất tại timestamp B. Thời gian xử lý là duration B trừ A, nếu A và B thuộc cùng một clock domain phù hợp. Khi lưu log, hệ thống có thể ghi cả timestamp UTC để đối chiếu lịch và duration monotonic để đo latency.

~~~mermaid
flowchart TD
    A["Timestamp bắt đầu"]
    B["Timestamp kết thúc"]
    A --> D["Hiệu hai thời điểm"]
    B --> D
    D --> E["Duration"]
    E --> U["Biểu diễn bằng ns / µs / ms / s"]
~~~

Không nên lưu một duration dưới dạng timestamp, hoặc dùng timestamp tuyệt đối làm timeout mà không xác định clock domain.

## 2. Timestamp là gì?

Timestamp là giá trị biểu diễn một thời điểm theo một quy ước thời gian. Timestamp thường cần ít nhất những thông tin sau để diễn giải đúng:

- **Time scale:** UTC, Unix/POSIX time, monotonic time hoặc scale riêng.
- **Epoch/origin:** mốc thời gian mà giá trị được tính từ đó.
- **Unit:** giây, millisecond, microsecond, nanosecond hoặc tick.
- **Clock domain:** nguồn clock tạo ra giá trị.
- **Timezone/offset:** cần thiết khi biểu diễn giờ dân sự; timestamp UTC thường dùng ký hiệu Z.
- **Precision/uncertainty:** mức chi tiết và sai số nếu nghiệp vụ cần.

Chỉ lưu một số như 1796293800 mà không có schema hoặc contract là dễ gây nhầm: số đó có thể là Unix seconds, milliseconds bị cắt, counter monotonic hoặc một ID.

## 3. Epoch và Unix timestamp

**Epoch** là mốc gốc dùng để tính timestamp. Một quy ước phổ biến là Unix epoch: 1970-01-01T00:00:00Z.

Unix timestamp thường được biểu diễn bằng số giây kể từ epoch, có thể kèm phần lẻ để biểu diễn phần nhỏ của giây. Nhiều API cũng dùng millisecond hoặc nanosecond thay vì giây.

Ví dụ minh họa:

~~~text
Unix seconds:      1796293800
Unix milliseconds: 1796293800123
Unix microseconds: 1796293800123456
Unix nanoseconds:  1796293800123456789
~~~

Các giá trị trên là những cách biểu diễn cùng một dạng đại lượng với đơn vị khác nhau, không phải các timestamp có thể thay thế trực tiếp. Trước khi parse hoặc truyền dữ liệu, phải biết đơn vị chính xác.

Epoch không nhất thiết là Unix epoch. Một thiết bị, media stream hoặc monotonic clock có thể dùng mốc riêng. Không được áp dụng phép chuyển đổi Unix cho timestamp thuộc epoch khác.

## 4. Timestamp tuyệt đối và timestamp monotonic

Timestamp tuyệt đối thường biểu diễn thời điểm lịch, có thể quy đổi sang UTC hoặc local time. Nó phù hợp với audit, log, lịch hẹn và thời điểm nghiệp vụ.

Timestamp monotonic biểu diễn vị trí trên một trục chỉ tiến về phía trước theo hợp đồng clock. Nó phù hợp để tính elapsed time và deadline trong cùng domain, nhưng thường không có ý nghĩa ngày giờ dân sự.

| Tiêu chí | Wall-clock timestamp | Monotonic timestamp |
| --- | --- | --- |
| Mục đích | Thời điểm theo lịch | Đo khoảng thời gian, deadline |
| Epoch | Thường có epoch quy ước | Thường là mốc nội bộ/boot |
| Có thể bị chỉnh giờ? | Có thể step hoặc slew | Thường không lùi do wall-clock step |
| Dùng hiển thị ngày giờ? | Có, sau khi định dạng timezone | Không |
| So sánh giữa host? | Có thể đối chiếu, nhưng chịu clock offset | Không trực tiếp |
| Lưu làm thời điểm nghiệp vụ? | Thường phù hợp | Thường không |

Một API có tên timestamp không đảm bảo đó là wall clock. Cần đọc tài liệu để biết clock source và domain.

## 5. Duration là gì?

Duration biểu diễn độ dài thời gian, không phải một ngày giờ trên lịch. Duration có thể là kết quả đo hoặc giá trị cấu hình.

Ví dụ:

- Request mất 85 ms.
- Retry sau 2 s.
- Cache có TTL 10 phút.
- Một job được phép chạy tối đa 30 s.
- Một khoảng nghỉ định kỳ là 24 giờ.

Duration thường có thể cộng, trừ, nhân với hệ số hoặc so sánh nếu cùng đơn vị và semantics. Khi cộng duration vào timestamp, cần xác định clock domain và ý nghĩa của kết quả.

Một duration không nhất thiết dương: phép trừ hai timestamp có thứ tự ngược có thể tạo giá trị âm. Một số API timeout chỉ chấp nhận duration không âm; cần kiểm tra và xử lý trường hợp deadline đã qua.

## 6. Duration và khoảng giữa hai timestamp

Nếu A và B được lấy từ cùng một monotonic clock domain, duration có thể tính bằng:

~~~text
elapsed = B - A
~~~

Ví dụ:

~~~text
start = 12.400 s
finish = 12.675 s
elapsed = 0.275 s = 275 ms
~~~

Nếu A và B là wall-clock timestamp, phép trừ có thể bị ảnh hưởng khi đồng hồ hệ thống được chỉnh trong khoảng đo. Với phép đo latency, nên lấy cả hai bằng monotonic clock.

Không nên trừ timestamp từ hai máy khác nhau chỉ vì cả hai đều được ghi bằng UTC. Clock offset, drift và network delay có thể làm kết quả sai hoặc thậm chí âm.

## 7. Đơn vị thời gian phổ biến

| Đơn vị | Ký hiệu thường gặp | Quan hệ |
| --- | --- | --- |
| Giây | s | Đơn vị cơ sở thông dụng trong API |
| Millisecond | ms | 1 ms = 10⁻³ s |
| Microsecond | µs hoặc us | 1 µs = 10⁻⁶ s |
| Nanosecond | ns | 1 ns = 10⁻⁹ s |
| Minute | min | 60 s |
| Hour | h | 3.600 s |
| Day | d | 86.400 s trong phép tính duration cố định |

Cần cẩn thận với ký hiệu: chữ m có thể được hiểu là meter hoặc minute tùy ngữ cảnh; ms là millisecond, không phải microsecond. Một số hệ thống dùng us vì khó nhập ký tự µ.

Ngày lịch không luôn dài đúng 86.400 giây theo giờ địa phương do DST hoặc thay đổi lịch. Giá trị 86.400 giây phù hợp khi nói về duration cố định một ngày SI-like theo quy ước ứng dụng, không phải “ngày mai cùng giờ địa phương” trong mọi timezone.

## 8. Chuyển đổi đơn vị

Khi đổi đơn vị, phải dùng hệ số đúng:

- Giây sang millisecond: nhân 1.000.
- Millisecond sang giây: chia 1.000.
- Giây sang microsecond: nhân 1.000.000.
- Giây sang nanosecond: nhân 1.000.000.000.
- Nanosecond sang millisecond: chia 1.000.000.

~~~text
duration_ms = duration_s * 1000
duration_us = duration_s * 1000000
duration_ns = duration_s * 1000000000

duration_s = duration_ms / 1000
~~~

Đổi đơn vị chỉ thay cách biểu diễn cùng một lượng thời gian. Nó không làm clock chính xác hơn, cũng không tạo thêm độ phân giải thực tế.

Nên đặt tên biến có hậu tố đơn vị, ví dụ timeout_ms, elapsed_ns hoặc retry_delay_s, thay vì dùng tên chung như timeout hoặc value khi đơn vị không rõ.

## 9. Độ phân giải, độ chính xác và sai số

Các thuộc tính thường bị nhầm lẫn:

- **Resolution:** bước nhỏ nhất clock/API có thể biểu diễn hoặc quan sát.
- **Precision:** mức độ lặp lại, độ phân tán của phép đo.
- **Accuracy:** mức độ gần với giá trị tham chiếu đúng.
- **Uncertainty:** khoảng không chắc chắn của phép đo.
- **Granularity:** bước mà timer hoặc scheduler thực sự xử lý.
- **Jitter:** biến động thời điểm đo hoặc callback.
- **Latency:** độ trễ từ thời điểm mục tiêu đến khi công việc thực sự chạy.

Một API trả timestamp nanosecond chỉ cho biết định dạng có thể biểu diễn đến nanosecond. Nguồn clock có thể cập nhật thưa hơn; scheduler có thể đánh thức muộn; clock có thể lệch khỏi UTC.

Ví dụ, một timer có granularity 1 ms nhưng callback chạy trễ thêm 4 ms dưới tải cao. Ghi log đến nanosecond không làm callback bớt trễ.

## 10. Integer timestamp và floating-point timestamp

Timestamp có thể được biểu diễn bằng số nguyên hoặc số thực dấu phẩy động.

**Integer representation** thường lưu số tick kể từ epoch hoặc số nguyên giây cộng phần nhỏ. Ưu điểm là phép tính đơn vị rõ và không có lỗi biểu diễn nhị phân của số thập phân theo cách floating-point. Cần quản lý giới hạn miền giá trị và overflow.

**Floating-point representation** thuận tiện cho phép tính khoa học hoặc API dùng giây dạng số thực. Tuy nhiên, độ chính xác tương đối có giới hạn; khi giá trị timestamp rất lớn, khoảng cách giữa hai số biểu diễn được cũng tăng. Có thể mất phần microsecond/nanosecond khi chuyển đổi.

Ví dụ, một floating-point có thể biểu diễn duration nhỏ rất tốt gần 0 nhưng không còn biểu diễn mọi nanosecond khi cộng vào timestamp lớn tính từ epoch. Không nên giả định số thực double giữ được nanosecond chính xác ở mọi thời điểm.

## 11. Overflow và miền biểu diễn

Nếu lưu nanosecond từ epoch vào integer 32-bit, giá trị sẽ tràn rất nhanh. Ngay cả integer 64-bit cũng có giới hạn; cần xác định signed/unsigned và đơn vị.

Một số lỗi thường gặp:

- Nhân seconds với 1.000.000.000 trước khi nâng kiểu số, gây overflow ở kiểu nhỏ.
- Cộng duration vào timestamp vượt miền integer.
- Trừ hai unsigned timestamp theo thứ tự ngược và nhận số rất lớn.
- Chuyển nanosecond sang millisecond rồi làm tròn sai.
- Lưu epoch milliseconds vào field được hiểu là seconds.
- Dùng số âm cho timestamp trước epoch nhưng parser không hỗ trợ.

Hãy kiểm tra miền giá trị, dùng kiểu số đủ rộng và thực hiện phép chuyển đổi theo thứ tự an toàn. Với dữ liệu đến từ bên ngoài, cần validate range trước khi cộng, nhân hoặc cấp phát dựa trên duration.

## 12. Rounding, truncation và quantization

Khi đổi đơn vị có thể xuất hiện phần dư. Ví dụ 1.234.567 microsecond đổi sang millisecond là 1.234,567 ms. Nếu lưu integer millisecond, hệ thống phải quyết định làm tròn hay cắt phần lẻ.

Các cách thường gặp:

- **Truncation:** bỏ phần lẻ về phía 0 hoặc theo semantics kiểu dữ liệu.
- **Floor:** làm tròn xuống.
- **Ceiling:** làm tròn lên.
- **Round to nearest:** làm tròn tới giá trị gần nhất, có quy tắc xử lý trường hợp đúng giữa hai giá trị.
- **Quantization:** ánh xạ giá trị liên tục vào các mức rời rạc.

Với timeout, làm tròn xuống có thể khiến thời gian chờ ngắn hơn yêu cầu; làm tròn lên có thể chờ lâu hơn. Với billing hoặc SLA, cần quy tắc nghiệp vụ rõ. Với timestamp, truncation có thể làm nhiều event khác nhau trông như cùng một thời điểm.

Không nên đổi qua lại nhiều đơn vị nhiều lần vì sai số làm tròn có thể tích lũy.

## 13. UTC, timezone và offset

UTC là time scale phổ biến để biểu diễn thời điểm tuyệt đối. Timezone là bộ quy tắc chuyển đổi giữa UTC và giờ dân sự ở một địa điểm; offset chỉ là chênh lệch tại một thời điểm cụ thể.

Ví dụ:

- 2026-12-03T10:00:00Z là timestamp UTC.
- 2026-12-03T17:00:00+07:00 biểu diễn cùng thời điểm ở offset +07:00.
- Asia/Ho_Chi_Minh là timezone identifier, chứa quy tắc lịch sử và hiện hành.

Một offset cố định không thay thế được timezone database trong vùng có DST hoặc quy tắc chính trị thay đổi. Nếu nghiệp vụ cần “09:00 giờ địa phương mỗi ngày”, hãy lưu timezone identifier và quy tắc lịch, không chỉ lưu offset hiện tại.

## 14. Định dạng timestamp để trao đổi dữ liệu

Khi trao đổi timestamp giữa service, cần một format có contract rõ ràng:

- Định dạng văn bản như ISO 8601/RFC 3339 với timezone/offset rõ.
- Số nguyên epoch seconds/milliseconds/microseconds/nanoseconds với tên field nói rõ unit.
- Cấu trúc gồm seconds và fractional nanoseconds.
- Protocol timestamp type có quy định epoch và range.

Ví dụ văn bản:

~~~text
2026-12-03T10:30:45.123Z
2026-12-03T17:30:45.123+07:00
~~~

Ví dụ cấu trúc tách phần nguyên và phần lẻ:

~~~text
seconds = 1796293845
nanoseconds = 123000000
~~~

Không nên gửi timestamp số mà không ghi rõ unit. Cũng không nên parse một chuỗi ngày giờ không có timezone rồi tự giả định UTC hoặc local time nếu hợp đồng không nói rõ.

## 15. Timestamp trước epoch và giá trị âm

Một số hệ thống cần biểu diễn thời điểm trước Unix epoch. Khi đó timestamp có thể âm, hoặc được biểu diễn bằng cấu trúc seconds/nanoseconds có quy tắc chuẩn hóa riêng.

Cần chú ý cách biểu diễn phần lẻ của timestamp âm. Ví dụ, -0,5 giây có thể được biểu diễn theo kiểu số thực, hoặc dưới dạng giây nguyên và phần nanosecond theo một quy ước canonical. Hai cách biểu diễn có thể trông khác nhau nhưng mô tả cùng thời điểm.

Khi parse/serialize, phải dùng đúng semantics của protocol và kiểm tra giá trị biên. Không nên tự tách phần nguyên/phần lẻ bằng phép chia số nguyên nếu ngôn ngữ hoặc kiểu số làm tròn về 0 thay vì floor.

## 16. Duration dạng calendar và duration cố định

Duration cố định đo một lượng thời gian, ví dụ 3.600 giây. Calendar period mô tả đơn vị lịch như một tháng hoặc một năm, vốn có độ dài thay đổi.

| Biểu thức | Loại | Cách hiểu |
| --- | --- | --- |
| 90 seconds | Duration cố định | 90 giây |
| 24 hours | Duration cố định | 86.400 giây theo quy ước |
| 1 calendar day | Period theo lịch | Cùng ngày kế tiếp theo lịch/timezone |
| 1 month | Period theo lịch | Tháng kế tiếp theo quy tắc lịch |
| 1 year | Period theo lịch | Năm kế tiếp theo lịch |

Nếu cần hết hạn sau 30 ngày chính xác theo elapsed time, có thể dùng duration 30 × 24 giờ. Nếu cần hết hạn vào cùng giờ địa phương sau một tháng, phải dùng calendar arithmetic và timezone.

Không nên cộng số giây cố định để thay thế mọi phép tính tháng/năm.

## 17. Đo khoảng thời gian bằng monotonic clock

Khi đo latency hoặc thời gian xử lý, lấy hai lần đọc từ cùng monotonic clock:

~~~text
start = monotonic_now()
perform_work()
finish = monotonic_now()

elapsed = finish - start
~~~

Monotonic clock tránh lỗi wall clock bị chỉnh tiến/lùi trong lúc đo. Tuy nhiên, cần biết clock có tính khoảng suspend hay không và hai lần đọc có thuộc cùng domain hay không.

Đối với benchmark, nên ghi duration thay vì chỉ ghi hai wall timestamp. Duration dễ so sánh hơn trong cùng môi trường, còn timestamp UTC giúp đặt phép đo vào bối cảnh vận hành.

## 18. Deadline và timeout là duration gắn với clock domain

Một timeout 5 giây thường có nghĩa “không chờ lâu hơn 5 giây kể từ lúc bắt đầu”. Cách quản lý ổn định là chuyển duration thành deadline trên monotonic clock:

~~~text
deadline = monotonic_now() + 5 seconds

while not complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        timeout()
        break
    wait(remaining)
~~~

Nếu mỗi tầng trong pipeline đặt lại timeout 5 giây, tổng thời gian có thể kéo dài hơn 5 giây. Thay vào đó, truyền deadline hoặc ngân sách còn lại để DNS, connect, pool wait, request và retry cùng tuân thủ giới hạn tổng.

Một absolute wall-clock deadline như “hết hạn lúc 17:00 UTC” có ý nghĩa khác. Khi thực thi, cần chuyển đổi sang cơ chế chờ phù hợp và xác định điều gì xảy ra nếu wall clock bị điều chỉnh.

## 19. Timer và thời điểm callback thực tế

Timer thường yêu cầu runtime/OS đánh thức một task tại hoặc sau deadline. Thời điểm callback thực sự chạy có thể muộn hơn vì scheduler, event loop, CPU load, power management hoặc timer coalescing.

Cần phân biệt:

- **Requested deadline:** thời điểm ứng dụng yêu cầu.
- **Timer expiration:** thời điểm timer trở nên đến hạn.
- **Wake-up time:** lúc thread/task được đánh thức.
- **Callback start:** lúc handler bắt đầu chạy.
- **Completion time:** lúc handler hoàn tất.

Sự khác nhau giữa các mốc này tạo nên timer latency và scheduling jitter. Timer resolution cao không bảo đảm callback đúng hạn.

## 20. Fixed-rate, fixed-delay và missed tick

Timer định kỳ có thể dùng hai cách lập lịch:

- **Fixed-rate:** các lần chạy dựa trên một timeline định kỳ.
- **Fixed-delay:** lần tiếp theo được lên lịch sau khi lần xử lý trước hoàn tất và cộng thêm delay.

~~~mermaid
sequenceDiagram
    participant T as Timer
    participant W as Worker
    T->>W: Tick 1
    W->>W: Xử lý 700 ms
    T->>W: Tick 2 theo fixed-rate
    Note over T,W: Có thể trễ, overlap hoặc catch-up
    W->>W: Hoàn tất
    W->>T: Fixed-delay: bắt đầu tính delay sau khi xong
    T->>W: Tick tiếp theo sau delay
~~~

Nếu handler lâu hơn chu kỳ, hệ thống cần policy cho missed tick: bỏ tick, chạy bù, gộp số tick hoặc chỉ chạy một lần rồi tiếp tục lịch. Không nên giả định callback sẽ chạy một lần cho mỗi chu kỳ đã qua.

## 21. Clock synchronization và timestamp giữa các máy

Mỗi máy có oscillator và clock domain riêng. NTP hoặc PTP có thể giảm offset, nhưng không làm timestamp của mọi host giống hệt nhau.

Khi so sánh timestamp giữa host, cần xem:

- Clock offset và frequency drift.
- Network delay và asymmetry.
- Thời điểm đồng bộ gần nhất.
- Sai số ước lượng hoặc uncertainty.
- VM pause/migration và host time synchronization.
- Nguồn clock và time scale.

Nếu cần biết thứ tự nhân quả, dùng sequence number, version hoặc logical clock. Timestamp vật lý hỗ trợ quan sát thời gian nhưng không tự chứng minh event nào xảy ra trước event nào trong hệ phân tán.

## 22. Timestamp trong log, database và telemetry

Một record vận hành thường cần nhiều trường thời gian có ý nghĩa riêng:

- Event timestamp: thời điểm occurrence theo wall clock.
- Ingest timestamp: thời điểm hệ thống nhận record.
- Process start/end hoặc duration: thời gian xử lý.
- Commit timestamp: thời điểm kết quả được xác nhận.
- Sequence/offset: vị trí thứ tự trong log hoặc partition.

Không nên dùng một trường timestamp duy nhất cho mọi ý nghĩa. Nếu event đến muộn, ingest timestamp có thể lớn hơn event timestamp; đó không nhất thiết là lỗi.

Database có thể lưu timestamp với precision khác nhau giữa engine, column type và driver. Một hệ thống ghi nanosecond rồi đọc lại microsecond có thể mất phần lẻ. Cần xác định precision end-to-end và không so sánh dữ liệu đã bị quantize như thể còn nguyên độ chính xác ban đầu.

## 23. Chọn kiểu dữ liệu và schema

Khi thiết kế schema, hãy ghi rõ đơn vị và miền giá trị:

~~~text
event_time_utc: timestamp with explicit timezone semantics
elapsed_ns: signed 64-bit integer, nanoseconds
timeout_ms: non-negative integer, milliseconds
deadline_monotonic: process/boot-local monotonic value
clock_domain: identifier for source/domain
uncertainty_ns: estimated uncertainty, if available
~~~

Đây là ví dụ mô tả schema, không phải một chuẩn bắt buộc. Cần chọn kiểu phù hợp với database, protocol và runtime.

Các quy tắc nên có:

- Tên field thể hiện unit.
- Timestamp có epoch/time scale rõ.
- Duration không trộn với absolute timestamp.
- Quy định rounding và precision khi serialize.
- Kiểm tra overflow và range.
- Không truyền monotonic timestamp qua host/reboot như thời điểm tuyệt đối.
- Nếu cần so sánh host, ghi nguồn và uncertainty.

## 24. Chẩn đoán lỗi timestamp và duration

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Timestamp lệch hàng nghìn lần | Nhầm seconds với milliseconds | Unit của API, field name, parser |
| Duration âm | Dùng wall clock bị step hoặc trừ sai thứ tự | Clock source, domain, start/end |
| Duration lớn bất thường | Trộn timestamp từ domain/host khác nhau | Epoch, monotonic domain, conversion |
| Mất phần microsecond | Precision database/serialization thấp hơn | Column type, driver, rounding |
| Giá trị nhảy rất lớn | Integer overflow hoặc signed/unsigned conversion | Kiểu số, phép nhân, range |
| Event hiển thị sai ngày | Timezone/offset không rõ | UTC, timezone identifier, parser |
| Lịch chạy lệch quanh DST | Nhầm calendar period với duration | Timezone rules, scheduling semantics |
| Benchmark không ổn định | Clock resolution/jitter hoặc scheduler noise | Monotonic source, histogram, CPU load |
| Timeout vượt ngân sách | Reset timeout ở từng tầng | Deadline propagation, retry budget |
| Host ghi thứ tự timestamp ngược | Clock offset/drift | NTP/PTP state, sequence/logical clock |

Khi debug, ghi cả raw value, unit, clock domain, định dạng sau chuyển đổi và nguồn API. Chỉ ghi chuỗi ngày giờ cuối cùng thường không đủ để tìm lỗi conversion.

## 25. Các lỗi thiết kế thường gặp

- Lưu epoch milliseconds vào field được consumer hiểu là seconds.
- Dùng timestamp wall clock để đo latency.
- Dùng monotonic timestamp làm dữ liệu nghiệp vụ lâu dài.
- Dùng float cho timestamp cần độ chính xác cao mà không đánh giá precision.
- Nhân số nguyên trước khi chuyển sang kiểu đủ rộng, gây overflow.
- Chuyển đổi qua nhiều unit và làm tròn nhiều lần.
- Cộng 24 giờ để tính ngày kế tiếp theo timezone.
- So sánh timestamp từ hai host như thể clock đã đồng bộ hoàn hảo.
- Đặt lại timeout ở từng tầng thay vì truyền deadline tổng.
- Bỏ timezone/offset khi serialize giờ dân sự.
- Dùng đơn vị mơ hồ trong tên field hoặc API.
- Coi resolution nanosecond là accuracy nanosecond.

## 26. Quy trình thiết kế biểu diễn thời gian

1. Xác định giá trị là timestamp, duration, calendar period hay CPU time.
2. Chọn clock domain và time scale phù hợp.
3. Chọn epoch và đơn vị biểu diễn rõ ràng.
4. Chọn integer hoặc floating-point dựa trên precision/range cần thiết.
5. Định nghĩa rounding, overflow và giá trị âm.
6. Nếu là giờ dân sự, lưu timezone identifier và quy tắc calendar.
7. Nếu là duration/deadline, dùng monotonic clock trong cùng domain.
8. Xác định precision end-to-end qua API, serialization và database.
9. Nếu qua nhiều host, ghi nhận đồng bộ clock và uncertainty.
10. Nếu cần ordering, bổ sung sequence/version/logical metadata.
11. Kiểm thử giá trị biên, DST, leap-second policy và timestamp trước epoch.
12. Quan sát raw timestamp, converted value và duration trong production.

### 26.1. Bản ghi contract thời gian mẫu

~~~text
Field:
Meaning: timestamp | duration | calendar period
Clock domain:
Time scale / epoch:
Unit:
Signed or unsigned:
Range:
Precision:
Rounding policy:
Timezone semantics:
Overflow behavior:
Serialization format:
Comparison rules:
~~~

Contract này giúp producer và consumer hiểu cùng một giá trị, tránh lỗi chỉ vì cùng dùng kiểu số nhưng khác đơn vị hoặc epoch.

## 27. Những nhầm lẫn cần tránh

**“Timestamp và duration đều là số thời gian.”** Không. Timestamp chỉ một thời điểm; duration là độ dài giữa hai thời điểm hoặc khoảng chờ.

**“Timestamp số luôn là Unix seconds.”** Không. Nó có thể là milliseconds, microseconds, nanoseconds hoặc một clock domain khác.

**“Đổi sang nanosecond làm phép đo chính xác hơn.”** Không. Chỉ thay đơn vị biểu diễn; nguồn clock có thể không có resolution hoặc accuracy tương ứng.

**“Hai timestamp UTC luôn trừ được chính xác.”** Không. Cần cùng time scale và hiểu sai số/clock synchronization; giữa hai host có thể có offset.

**“Monotonic timestamp có thể lưu làm thời điểm lịch.”** Không. Epoch monotonic thường không có ý nghĩa dân sự và có thể đổi sau reboot.

**“1 day luôn bằng ngày lịch kế tiếp.”** Không. Duration 24 giờ khác calendar day trong timezone có DST hoặc thay đổi lịch.

**“Float luôn giữ được nanosecond.”** Không. Precision của floating-point giảm tương đối khi giá trị timestamp lớn.

**“Timer hết hạn nghĩa callback chạy ngay.”** Không. Scheduler và tải hệ thống tạo callback latency.

**“NTP/PTP tạo total order cho event.”** Không. Đồng bộ clock giảm sai số thời gian vật lý; sequence/logical clock mới biểu diễn thứ tự theo contract.

**“Timeout mỗi tầng bằng nhau sẽ giữ deadline tổng.”** Không. Mỗi tầng có thể tiêu thụ thêm thời gian; cần truyền deadline hoặc ngân sách còn lại.

## 28. Ghi nhớ

**Timestamp** trả lời “thời điểm nào?”. **Duration** trả lời “kéo dài bao lâu?”. **Unit** trả lời “giá trị đang được đo bằng gì?”. Muốn diễn giải đúng một giá trị thời gian, cần biết clock domain, epoch/time scale, đơn vị, precision và quy tắc chuyển đổi.

Hãy nhớ:

1. **Tách timestamp khỏi duration:** đừng dùng một kiểu số chung mà không có contract.
2. **Ghi rõ đơn vị:** seconds, milliseconds, microseconds và nanoseconds khác nhau theo hệ số lớn.
3. **Biết epoch và clock domain:** Unix wall time, monotonic time và CPU time không thể thay thế nhau.
4. **Đo duration bằng monotonic clock:** tránh wall-clock adjustment làm phép đo sai.
5. **Phân biệt precision với accuracy:** nhiều chữ số không chứng minh clock chính xác.
6. **Kiểm soát conversion:** rounding, truncation, overflow và floating-point precision có thể làm thay đổi kết quả.
7. **Tách calendar khỏi elapsed time:** timezone, DST và tháng/năm cần calendar arithmetic.
8. **Đặt schema rõ:** timestamp UTC, duration có unit, deadline có domain và sequence nếu cần ordering.

Một hệ thống biểu diễn thời gian đáng tin cậy phải làm rõ giá trị đang mô tả thời điểm hay khoảng thời gian, thuộc clock nào và dùng đơn vị gì. Khi contract đó nhất quán từ runtime tới log, database và network protocol, chương trình có thể đo, so sánh, lưu trữ và lập lịch mà không nhầm lẫn giữa các đại lượng thời gian, độc lập với ngôn ngữ lập trình.
