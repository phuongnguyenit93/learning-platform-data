# Kiểm tra độ lệch đồng hồ và giới hạn độ tin cậy của timestamp

Trong một sự cố dịch vụ, mọi nhóm đều dựa vào thời gian để ra quyết định: **lỗi bắt đầu trước hay sau triển khai**, một request bị timeout ở thành phần nào trước, cảnh báo đến trễ bao lâu, người dùng thực sự phục hồi lúc nào và có cần rollback hay không. Thế nhưng log của gateway có thể ghi `10:05:02.900Z` trong khi log của payment service lại ghi `10:05:02.650Z` cho bước được gọi **sau** gateway. Đây không nhất thiết là một nghịch lý về xử lý request: hai host có thể đang dùng đồng hồ lệch nhau, timestamp có thể đo các thời điểm khác nhau hoặc pipeline quan trắc có thể ghi nhận trễ.

Bài học nằm trong chương **Thông tin và bằng chứng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp tác động, Incident Command, điều tra, giảm thiểu và xác nhận khôi phục đến truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Việc kiểm tra **clock skew** và **độ tin cậy của timestamp** giúp đội không dựng sai timeline, không kết luận sai quan hệ nhân quả và không công bố thời điểm khôi phục với độ chính xác không được bằng chứng hỗ trợ.

> **Nguyên tắc:** Chuẩn hóa múi giờ chỉ giải quyết vấn đề **cách biểu diễn giờ**; nó không tự sửa đồng hồ của máy bị nhanh hoặc chậm. Khi so sánh timestamp từ nhiều nguồn, cần biết **đồng hồ nào tạo mốc, độ lệch ước tính, sai số/độ phân giải, ngữ nghĩa của timestamp và thời điểm thu thập bằng chứng**. Khi thứ tự chưa đủ chắc chắn, ghi một **khoảng thời gian** hoặc “thứ tự chưa xác nhận”, không bịa ra mốc chính xác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt timezone/UTC offset với **clock offset**, clock drift, đồng hồ bị bước nhảy (*step*), hiệu chỉnh dần (*slew*) và độ chính xác của nguồn thời gian.
2. Phân biệt *wall clock* với *monotonic clock*, thời gian xảy ra sự kiện với thời gian ingest, quan sát, cảnh báo và ghi tài liệu.
3. Đọc dấu hiệu trạng thái đồng bộ thời gian từ host/VM/node, kết hợp log hệ điều hành và nguồn NTP/PTP mà không làm thay đổi đồng hồ trong lúc điều tra.
4. Ước tính độ lệch và **khoảng bất định** theo từng nguồn; biết giới hạn của một con số offset đo ở thời điểm hiện tại khi suy về quá khứ.
5. So sánh thứ tự sự kiện giữa hệ thống theo khoảng thời gian, correlation ID và quan hệ nhân quả thay vì chỉ sắp xếp chuỗi timestamp.
6. Ghi *timestamp confidence* trong timeline, evidence log, decision log và thông báo sự cố.
7. Xử lý tình huống timestamp mâu thuẫn khi nghiên cứu deploy, đánh giá timeout, impact start và recovery time.
8. Đề xuất quy trình kiểm tra, bàn giao và cải tiến telemetry/runbook trong postmortem không đổ lỗi.

## 2. Những khái niệm cần tách bạch

| Khái niệm | Ý nghĩa | Ví dụ/cảnh báo |
| --- | --- | --- |
| **Timezone / UTC offset** | Quy tắc hiển thị và chuyển đổi giờ giữa các khu vực | `2026-10-14T17:05:00+07:00` cùng một thời điểm với `2026-10-14T10:05:00Z` |
| **Clock offset** | Chênh lệch giữa giờ một đồng hồ hiển thị và mốc tham chiếu tại thời điểm so sánh | Host A nhanh hơn UTC tham chiếu 420 ms; giờ nó ghi lớn hơn 420 ms |
| **Clock drift / frequency error** | Tốc độ đồng hồ chạy khác tốc độ tham chiếu, làm offset thay đổi theo thời gian | Offset khi đo hiện tại không nhất thiết bằng offset trước đó 2 giờ |
| **Clock step** | Hệ thống điều chỉnh đồng hồ bằng bước nhảy, tiến hoặc lùi | Wall-clock duration có thể âm hoặc bất thường |
| **Clock slew** | Điều chỉnh tốc độ đồng hồ dần để sửa offset | Không có bước nhảy lớn, nhưng tốc độ thời gian đo theo wall clock có thể bị ảnh hưởng |
| **Accuracy** | Giá trị timestamp gần thời gian thực đến mức nào | Timestamp ghi 10:05:00.123Z có 3 chữ số ms không bảo đảm chính xác ±1 ms |
| **Resolution / granularity** | Bước nhỏ nhất mà nguồn ghi/hiển thị được | Dashboard bucket 1 phút không cho biết một event xảy ra ở giây nào trong phút |
| **Precision** | Mức biểu diễn/độ chi tiết hoặc tính lặp lại của phép đo; không đồng nghĩa accuracy | Log ghi nanosecond dù nguồn thực tế chỉ có độ tin cậy ở mức vài chục ms |
| **Uncertainty bound** | Khoảng mà thời điểm thực **có thể** nằm trong, nếu giả định và phép đo đủ căn cứ | Event time 10:05:00.500Z ± 100 ms |
| **Latency / elapsed time** | Khoảng thời gian trôi qua giữa hai mốc | Nên đo bằng nguồn monotonic phù hợp cùng host |
| **Synchronization state** | Trạng thái đồng hồ có bám nguồn tham chiếu không | “Synchronized” không chứng minh hai host có offset bằng 0 |
| **Ordering / causality** | Thứ tự và quan hệ phụ thuộc giữa các sự kiện | Request B được tạo từ A có thể có quan hệ nhân quả dù wall-clock ghi B sớm hơn A |

**Ví dụ về timezone, không phải clock skew:** máy ở Việt Nam hiển thị `17:05+07:00`, server UTC hiển thị `10:05Z`. Nếu đều được đồng bộ chính xác, đây là **cùng một thời điểm**, không lệch bảy giờ về chất lượng đồng hồ.

**Ví dụ về clock skew:** hai host đều xuất ISO 8601 với hậu tố `Z` nhưng A có đồng hồ nhanh 420 ms, B chậm 180 ms. Hai chuỗi UTC của chúng vẫn có sai lệch so với thời gian tham chiếu; **định dạng chuẩn không làm chúng đúng**.

### 2.1. Đồng hồ tham chiếu cũng có sai số

Nói “A lệch +420 ms so với UTC” thường là cách nói rút gọn. Trong thực hành, phép đo là **so với nguồn tham chiếu cụ thể** như dịch vụ đồng bộ nội bộ, NTP server được cấu hình hoặc hệ đo thời gian chuẩn. Bản thân nguồn có thể không tuyệt đối chính xác, có đường mạng bất đối xứng và có mức bất định. Vì vậy, cần ghi:

- Nguồn tham chiếu, khi nào kiểm tra, thiết bị/host được kiểm tra.
- Offset quan sát hoặc ước tính, phương pháp đo và ý nghĩa dấu +/−.
- Độ bất định được công cụ hoặc cơ chế giám sát hỗ trợ, nếu có.
- Tình trạng đồng bộ và sự kiện mất nguồn hoặc điều chỉnh thời gian gần đó.
- Phạm vi khẳng định: đây là **offset ở lúc đo**, không mặc nhiên áp dụng cho toàn bộ lịch sử incident.

Không biến một con số trong lệnh đồng bộ thành “sai số tối đa chắc chắn” nếu công cụ không cung cấp bảo đảm đó.

## 3. Wall clock và monotonic clock phục vụ hai bài toán khác nhau

**Wall clock** trả lời “bây giờ là ngày giờ nào?”; nó liên quan lịch, UTC, timezone và các thao tác đồng bộ hóa. **Monotonic clock** trả lời “bao nhiêu thời gian đã trôi qua?” trên một hệ thống và phạm vi đồng hồ cụ thể; nó được thiết kế không nhảy lùi theo các điều chỉnh ngày giờ thông thường. Hai nguồn không thể thay thế hoàn toàn cho nhau.

| Nhu cầu | Đồng hồ phù hợp | Giới hạn |
| --- | --- | --- |
| Ghi mốc sự cố để đối chiếu nhiều dịch vụ | Wall clock có đồng bộ/offset và timestamp UTC | Dễ bị lệch giữa các host; cần uncertainty |
| Đo request latency/timeout trong một tiến trình | Monotonic elapsed time | Không tự chuyển thành UTC; phạm vi của clock cần được hiểu |
| Đo khoảng giữa hai log của cùng host | Monotonic nếu instrumentation có; wall-clock chỉ khi ổn định và có kiểm tra | Restart/clock step có thể làm wall-clock duration sai |
| Đo khoảng thời gian giữa hai host | Timestamp có đồng bộ hoặc protocol đo được offset/RTT; causal context | Monotonic origin của hai host thường không so trực tiếp được |
| Tính incident duration theo impact start/end | Các mốc wall-clock đã chuẩn hóa, kèm giới hạn độ tin cậy | Nếu chỉ biết bucket, duration cũng là khoảng |
| Đặt deadline trong ứng dụng | Monotonic clock khi có thể | Quy tắc timer có thể khác khi host suspend; kiểm tra platform semantics |

### 3.1. Vì sao wall clock có thể cho duration âm?

Giả sử một tiến trình ghi `start_wall=10:00:01.900Z`, sau đó đồng hồ bị bước lùi 500 ms, rồi ghi `end_wall=10:00:01.600Z`. Lấy hiệu thời gian theo wall clock cho ra −300 ms dù request thực tế đã chạy một khoảng **dương**. Một timer dựa trên monotonic clock trong cùng tiến trình có thể vẫn đo elapsed time đúng trong giới hạn clock và hệ điều hành.

Cần phân biệt *clock step* với việc đọc hai log ở các host khác nhau. Trong distributed trace, span “con” có vẻ bắt đầu trước span “cha” còn có thể do thời gian khởi tạo, instrumentation khác nhau, cách suy diễn start time và clock skew. Không sửa timestamp bằng tay để làm cây trace “đẹp” nếu chưa xác định nguyên nhân.

### 3.2. Monotonic không phải “UTC chính xác hơn”

Monotonic timestamp của host A không có mốc zero chung với monotonic timestamp host B. Khởi động lại máy/VM cũng có thể thay phạm vi so sánh; ngữ nghĩa khi suspend phụ thuộc clock API. Không đem hai giá trị `monotonic_ns` từ hai máy ra trừ như hai UTC timestamps. Nếu cần so thời gian cross-host, dùng event time kèm ước lượng offset hoặc cơ chế tương quan nhân quả.

### 3.3. Đo tác động bằng cùng định nghĩa

Nếu metric `request_duration_seconds` được đo qua monotonic timer thì nó có thể đáng tin hơn việc trừ hai wall-clock timestamps giữa các service. Nhưng **request duration** vẫn có cách tính riêng: có bao gồm queue wait, network, retry, TLS handshake hay downstream processing không? Khi so với SLA/SLO, phải ghi định nghĩa phép đo, không chỉ nói “mất 800 ms”.

## 4. Những timestamp xuất hiện trong một incident

Cùng một hiện tượng có thể sinh ra nhiều mốc thời gian. Nhầm chúng sẽ làm timeline sai lệch ngay cả khi đồng hồ tất cả máy đều chính xác.

| Mốc | Nguồn tạo | Mô tả |
| --- | --- | --- |
| **Event time** | Application, kernel, agent hoặc producer | Khi sự kiện xảy ra theo đồng hồ nguồn |
| **Request start/end** | Runtime/trace instrumentation | Thời điểm nhận, gửi hoặc xử lý request; định nghĩa phụ thuộc thư viện |
| **Log emitted time** | Logger/agent | Khi dòng log được tạo; có thể muộn hơn thao tác nội bộ |
| **Ingestion time** | Queue/collector/log backend | Khi backend tiếp nhận; chịu độ trễ mạng, buffer, retry |
| **Metric bucket/sample time** | Monitoring pipeline | Thời gian điểm đo hoặc cửa sổ aggregate; không nhất thiết là thời điểm một request cụ thể |
| **Alert evaluated/fired time** | Alert engine | Khi rule đánh giá và điều kiện cảnh báo đáp ứng |
| **Alert delivered/acknowledged time** | Notification/chat/on-call system | Khi thông báo tới hoặc người trực xác nhận |
| **Change applied/effective time** | Deployment/config/runtime | Khi thao tác được thực hiện so với khi workload thật sự dùng thay đổi |
| **Observed/captured time** | Kỹ sư điều tra | Khi người hoặc công cụ xem/trích xuất bằng chứng |
| **Recorded time** | Scribe/incident document | Khi mốc được nhập vào tài liệu |
| **Impact start/end** | Suy luận/đối chiếu ảnh hưởng người dùng | Thường được **ước tính từ dữ liệu**, không nhất thiết có event đơn lẻ |

Ví dụ:

~~~text
10:00:03.200 UTC  Request tại gateway trả 503 (event time, clock gateway).
10:00:05.100 UTC  Log của request mới tới log backend (ingestion time).
10:01:00.000 UTC  Alert engine đánh giá bucket trước đó và fired.
10:01:17.000 UTC  On-call nhận thông báo.
10:02:05.000 UTC  SRE mở dashboard thấy spike.
10:03:10.000 UTC  Scribe ghi vào incident timeline.
~~~

Không nên ghi “impact start = 10:01” vì alert fired lúc 10:01. Đó là **mốc phát hiện qua một rule**, không phải mốc tác động đầu tiên. Cũng không nên ghi “request lỗi lúc 10:00:05.100” vì đó là thời gian log được ingest. Nếu timestamp 10:00:03.200 có clock skew, cần ghi độ bất định của event time.

### 4.1. Ingestion delay khác clock skew

Nếu một producer được đồng bộ đúng nhưng collector nhận dữ liệu trễ ba phút, event timestamp vẫn có thể đúng; chênh lệch ingest–event phản ánh một phần độ trễ pipeline. Ngược lại, nếu clock nguồn nhanh hơn vài phút, log có thể hiển thị **event time ở tương lai** so với ingest. Đừng tự kết luận pipeline có “negative latency” hoặc dữ liệu sai hoàn toàn nếu chưa kiểm tra clock offset.

Một chỉ số thường hữu ích là chênh lệch `ingested_at - event_at`, nhưng nó **không phải phép đo độ trễ pipeline đáng tin** khi các timestamp đến từ đồng hồ chưa được đối chiếu. Muốn đo ingestion lag, cần xem ngữ nghĩa từng timestamp và độ tin cậy của các clock tạo ra chúng.

## 5. Những nguồn gây lệch và giảm độ tin cậy của timestamp

### 5.1. Mất đồng bộ NTP/PTP

Network Time Protocol (NTP), Precision Time Protocol (PTP) hoặc nguồn đồng bộ platform có thể giúp các host bám tham chiếu. Nhưng đồng bộ có thể bị ảnh hưởng khi:

- Không truy cập được time servers, DNS hoặc đường mạng có vấn đề.
- Time sources không đủ tin cậy, bị cấu hình nhầm hoặc mất đồng thuận.
- Nút mới khởi động có offset lớn trước khi đồng bộ ổn định.
- Host ở chế độ holdover, nguồn tham chiếu lâu không cập nhật.
- Đồng hồ phần cứng/VM bị điều chỉnh khi migration, suspend/resume hoặc thay đổi tần số.
- Đường mạng bất đối xứng tạo sai số đo thời gian truyền.
- Cơ chế container/VM và hypervisor có đặc tính thời gian khác nhau; vẫn cần kiểm tra host thực tế.

**Độ tin cậy PTP/NTP phụ thuộc thiết kế, phần cứng, mạng và cách cấu hình.** Không tuyên bố “NTP luôn chính xác 1 ms” hay “PTP luôn chính xác 1 µs” cho mọi môi trường.

### 5.2. Bước nhảy, hiệu chỉnh dần và drift

Một sự kiện hiệu chỉnh đồng hồ lớn có thể làm nhiều log hoặc metric trông như đảo thời gian. Nếu clock bị **step** tiến, một số mốc có vẻ bị bỏ qua; nếu step lùi, mốc có thể lặp hoặc đi ngược. **Slew** giảm độ lệch bằng thay đổi tốc độ đồng hồ, tránh bước nhảy rõ ràng nhưng offset vẫn có thể thay đổi dần. Trong môi trường incident, việc **tự ý chỉnh đồng hồ** có thể ảnh hưởng authentication tokens, TLS/cert, lease, TTL, cron, tracing và khả năng tái dựng sự cố. Chỉ tiến hành sửa theo runbook và người có quyền.

Một phép đo offset ở 10:20 không tự chứng minh offset cùng giá trị ở 10:05. Cần xem lịch sử sync, host reboot, NTP discipline, time correction event và drift. Nếu không có lịch sử, ghi **giới hạn điều tra** thay vì áp dụng offset hiện tại như phép sửa chính xác cho mọi dòng log cũ.

### 5.3. Timezone, DST và leap seconds

- Timezone offset là **quy tắc hiển thị**. Lưu bản gốc có offset như `+07:00` hoặc `Z`; dùng UTC trong timeline để thống nhất.
- Với khu vực có daylight saving time, giờ local có thể **lặp** hoặc **bị bỏ qua**. Nếu chỉ có “01:30”, có thể có hai thời điểm khác nhau; cần offset và, khi cần, tên timezone IANA để hiểu quy tắc lịch sử.
- Leap second có thể được xử lý khác nhau giữa nguồn: một số hệ dùng clock smear, một số theo UTC tiêu chuẩn và log/parser không phải lúc nào cũng biểu diễn `23:59:60` được. Khi incident xảy ra gần mốc điều chỉnh thời gian hoặc nguồn dùng chính sách smear khác nhau, cần ghi nguồn và phương pháp xử lý, không tự cộng trừ giây tùy ý.
- Chuyển time zone đúng vẫn **không chữa clock skew**. Không trộn hai thao tác “đổi múi giờ” và “hiệu chỉnh offset vật lý” trong cùng một cột không giải thích.

### 5.4. Độ phân giải và làm tròn

Một dashboard bucket `10:05–10:06` có thể chỉ hiển thị nhãn `10:05`. Request lỗi có thể xuất hiện bất kỳ lúc nào trong bucket, tùy ngữ nghĩa trục và backend. Nếu thời gian bắt đầu sự cố chỉ được suy từ bucket đầu tiên lỗi tăng, nên ghi **“khoảng 10:05–10:06 UTC”** thay vì “10:05:00.000 UTC”. Một timestamp đủ chữ số nanosecond có thể được lưu bởi serializer nhưng độ chính xác thực tế chỉ ở millisecond hoặc lớn hơn.

### 5.5. Sampling, buffering và đồng hồ tầng khác nhau

Trace sampling làm mất một số event; asynchronous logging có thể đẩy log sau khi request kết thúc; browser client có clock do người dùng điều chỉnh; hệ thống mobile có thể mất mạng và gửi event trễ. Do đó không nên gộp client-side event time, edge receive time và backend process time mà không nêu nguồn tạo mốc. Với hành trình người dùng, có thể ưu tiên **server receive timestamp** để có mốc giám sát nhất quán, nhưng phải ghi nó là “lúc server nhận” chứ không phải “lúc người dùng bấm nút”.

## 6. Kiểm tra clock skew theo cách an toàn

Trong lúc incident đang diễn ra, mục tiêu đầu tiên là **quan sát trạng thái và giới hạn của đồng hồ**, không vội chỉnh thời gian trên production. Đội cần chọn cùng tham chiếu hoặc ít nhất hiểu rõ time source của từng host liên quan.

### 6.1. Các nguồn nên thu thập

| Nhóm | Cần kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Host system | Giờ hiện tại, timezone, synchronization state | Phân biệt sai timezone với clock chưa đồng bộ |
| Time service | Peer/source, offset estimate, frequency/drift, last sync, error metrics nếu có | Đánh giá chất lượng bám nguồn thời gian |
| Time events | Log step/slew, nguồn mất đồng bộ, reboot/resume | Kiểm tra offset đã thay đổi trong cửa sổ sự cố |
| VM/container/node | Host clock, hypervisor/platform event, node ID và thời gian thu thập | Xác định timestamp được tạo ở tầng nào |
| Monitoring | Time sync dashboard, NTP offset, max error metrics khi được instrument | So nhiều host, phát hiện outlier |
| Application | Logger timestamp source, timezone/parser, request ID, trace ID | Biết ngữ nghĩa và độ phân giải |
| Log pipeline | Producer event_time, collector receive time, index ingestion_time | Phân biệt lag và skew |
| Change audit | Config time source hoặc thời điểm reboot/clock change | Tìm thay đổi tác động phép đo |

### 6.2. Ví dụ lệnh chỉ đọc trên Linux

Các lệnh sau **chỉ minh họa**. Tùy môi trường có thể không cài `chrony`, `systemd` hoặc sử dụng một daemon đồng bộ khác. Chỉ chạy khi có quyền và theo runbook; không chạy lệnh chỉnh đồng hồ chỉ để “xác nhận lại”.

~~~bash
# Xem ngày giờ, timezone và trạng thái đồng bộ do hệ thống báo.
date --iso-8601=seconds
date -u --iso-8601=seconds
timedatectl status

# Nếu môi trường dùng chrony:
chronyc tracking
chronyc sources -v

# Nếu môi trường dùng ntpd:
ntpq -pn

# Xem các sự kiện đã ghi nhận của dịch vụ đồng bộ,
# nếu quyền truy cập và phạm vi truy vấn cho phép.
journalctl -u chronyd --since "2026-10-14 09:30:00 UTC" \
  --until "2026-10-14 11:00:00 UTC"
~~~

Không phải mọi phiên bản `date`/`journalctl` đều hỗ trợ chính xác cùng tham số; điều chỉnh theo bản phân phối. Lệnh `timedatectl status` có thể cho trạng thái synchronized nhưng **không đủ làm chứng nhận sai số cho từng timestamp**. `chronyc tracking` có các trường như reference ID, stratum, reference time, system time, last offset, RMS offset, frequency, residual frequency, root delay/dispersion…; ý nghĩa và dấu của từng trường cần đọc theo tài liệu phiên bản daemon. **Không dùng “last offset” đơn lẻ làm bound chính xác cho tất cả sự kiện.**

Nếu trên Windows, một số kiểm tra đọc trạng thái thời gian gồm:

~~~powershell
w32tm /query /status
w32tm /query /peers
w32tm /query /configuration
~~~

Các lệnh trên có thể cần quyền phù hợp và output không tương đương một phép đo offset có bound hoàn chỉnh. Cần đối chiếu nhật ký time service và thời gian tham chiếu thực tế; không suy “healthy” chỉ vì lệnh chạy thành công.

### 6.3. Đặc biệt lưu ý với Kubernetes và containers

Trong triển khai Linux container thông thường, các process trong container dùng thời gian hệ thống do kernel của host cung cấp cho wall-clock; tuy nhiên đặc điểm platform, time namespaces và môi trường ảo hóa có thể ảnh hưởng các clock API cụ thể. Khi nhiều pod trên một node đều có timestamp lệch theo cùng chiều, nên kiểm tra **node clock và collector clocks** thay vì mặc định từng container có đồng hồ độc lập.

Khi pod đã bị thay hoặc node recycled, giữ node/pod UID, instance ID và metric time-sync **trong cửa sổ trước sự cố**, không dùng giờ của node mới để suy chính xác đồng hồ node cũ. Việc kiểm tra đồng hồ sau restart có thể cung cấp ngữ cảnh nhưng không hồi phục hoàn toàn lịch sử skew.

### 6.4. Không tự ý sửa đồng hồ giữa chừng

Trừ khi được người có thẩm quyền phê duyệt theo runbook, tránh các thao tác như:

~~~text
date -s <time>
timedatectl set-time ...
chronyc makestep
ntpdate ...
w32tm /resync
~~~

Danh sách nêu **ví dụ thao tác thay đổi trạng thái** để phân biệt với lệnh kiểm tra; không phải khuyến nghị sử dụng trong sự cố. Thay đổi đồng hồ có thể làm mất dấu vết điều tra hoặc gây tác động phụ cho certificate, distributed leases, scheduled jobs và metrics. Nếu clock skew quá lớn khiến vận hành gặp rủi ro, IC cùng Platform Owner cần đánh giá cách sửa, phạm vi, kiểm tra an toàn và ghi decision/action log riêng.

## 7. Cách xây dựng khoảng bất định cho một timestamp

Nếu muốn đối chiếu thứ tự giữa nhiều hệ thống, tốt hơn nên dùng một **khoảng ước tính** có căn cứ thay vì giả định mọi đồng hồ chính xác.

Ký hiệu:

- `t_raw`: timestamp được ghi từ host (sau khi chuyển format về UTC, chưa chỉnh clock skew).
- `o_hat`: ước tính offset của host so với tham chiếu, quy ước **offset = host clock − reference clock**.
- `u_offset`: sai số/bound có căn cứ của ước lượng offset tại thời điểm event.
- `u_record`: bất định thêm do độ phân giải, buffering, instrumentation hoặc ý nghĩa mốc.
- `u_total`: tổng bound bảo thủ có thể lấy `u_offset + u_record` nếu từng thành phần thực sự đã có bound phù hợp.

Ước tính thời gian tham chiếu:

~~~text
t_estimated = t_raw - o_hat

Nếu các giả định về giới hạn sai số là hợp lệ:
t_true nằm trong [t_estimated - u_total, t_estimated + u_total].
~~~

Cách cộng tuyến tính là một **bound bảo thủ có điều kiện**, không phải ước tính xác suất chính xác. Nếu không có bound đáng tin hoặc offset đo ở thời gian khác mà không biết drift, không được bịa `u_total = 10 ms`. Có thể dùng nhãn “chưa lượng hóa” và chỉ so thứ tự theo causal context.

### 7.1. Ví dụ hai host ghi timestamp đảo thứ tự

Giả sử một request đi từ host A đến host B, cả hai timestamp ghi dạng UTC:

| Nguồn | Timestamp gốc | Clock offset ước tính | Bound giả định hợp lệ tại event | Thời gian tham chiếu ước tính |
| --- | --- | --- | --- | --- |
| Host A — gửi request | `10:00:00.900Z` | +420 ms (nhanh) | ±80 ms | `10:00:00.480Z` |
| Host B — nhận request | `10:00:00.650Z` | −180 ms (chậm) | ±120 ms | `10:00:00.830Z` |

Mặc dù A ghi `.900` và B ghi `.650`, nên nếu sắp chuỗi timestamp gốc sẽ tưởng **B trước A**, nhưng sau hiệu chỉnh có điều kiện:

- A nằm trong **[10:00:00.400Z, 10:00:00.560Z]**.
- B nằm trong **[10:00:00.710Z, 10:00:00.950Z]**.

Hai khoảng không chồng nhau; nếu các offset và bound thật sự đáng tin **tại thời điểm sự kiện**, có thể kết luận mốc A xảy ra **trước** B theo tham chiếu đang dùng. Bản thân việc B nhận request do A gửi cũng là một quan hệ nhân quả hỗ trợ kiểm tra, miễn request ID và instrumentation chứng minh đúng đường đi.

Ví dụ này không phải phép đo thật và **không khẳng định NTP tự động cung cấp ±80/±120 ms**. Trong vận hành, chỉ sử dụng bound khi có căn cứ phương pháp, dữ liệu time-sync và lịch sử đủ tin cậy.

### 7.2. Khoảng thời gian chồng nhau thì sao?

Xét hai sự kiện X và Y sau khi chuẩn hóa:

~~~text
X: 10:00:00.400Z ... 10:00:00.800Z
Y: 10:00:00.650Z ... 10:00:00.900Z
~~~

Khoảng X và Y **chồng nhau từ .650 đến .800**. Từ thời gian này **không thể kết luận chắc chắn** X trước Y hay ngược lại. Cần nhìn sequence number, trace parent-child, transaction ID, ACK, hoặc bằng chứng log cùng process. Nếu không có, ghi “thứ tự giữa X và Y chưa xác nhận”. Không chọn đại timestamp trung tâm chỉ vì kết quả trông gọn.

Một nguyên tắc so thứ tự bằng interval:

- Nếu **cuối khoảng A nhỏ hơn đầu khoảng B**, A chắc chắn trước B trong mô hình bound.
- Nếu **các khoảng giao nhau**, không đủ căn cứ thứ tự chỉ từ timestamp; cần causal evidence.
- Nếu **không có bound**, không thể dùng quy tắc interval này như một chứng minh cứng.

### 7.3. Khi duration cũng có bất định

Giả sử impact start nằm trong [10:01:00, 10:03:00] và recovery end nằm trong [10:22:00, 10:24:00], đều UTC và được hỗ trợ bằng bucket/synthetic. Khi đó incident duration nằm trong khoảng:

~~~text
duration tối thiểu = recovery_earliest - impact_latest
                   = 10:22 - 10:03 = 19 phút
duration tối đa    = recovery_latest - impact_earliest
                   = 10:24 - 10:01 = 23 phút

=> Duration ước tính trong khoảng 19–23 phút.
~~~

Không nên báo “MTTR chính xác 21 phút” trừ khi tổ chức định nghĩa quy tắc quy đổi và ghi rõ đó là ước tính điểm, không phải sự thật có độ chính xác đến phút. Khi tính báo cáo SLO hoặc thời gian downtime, cần dùng định nghĩa ảnh hưởng khách hàng và tiêu chuẩn đo đã phê duyệt.

## 8. Nhận diện thứ tự nhân quả khi đồng hồ không đồng bộ

Trong hệ thống phân tán, timestamp không phải loại chứng cứ duy nhất về thứ tự.

### 8.1. Các bằng chứng giúp xác định “happens-before”

- **Trong cùng process/thread**, sequence number hoặc thứ tự log có thể hỗ trợ thứ tự hoạt động, với điều kiện logger không sắp lại bất đồng bộ.
- **Request/response và trace context:** nếu B nhận message do A gửi, việc gửi xảy ra trước việc nhận trong quan hệ nhân quả, dù wall-clock timestamp bị đảo.
- **Transaction/commit ID:** một DB commit record có thể gắn thứ tự riêng, nhưng semantics khác giữa engine và replication mode.
- **Queue/stream offset:** trong cùng partition, offset thường cung cấp thứ tự được append theo quy tắc broker; không tự áp dụng thứ tự đó cho các partition khác.
- **Lamport/logical clock hoặc vector clock:** nếu hệ thống instrument loại đồng hồ logic này, có thể hỗ trợ suy luận quan hệ nhân quả; không giả định hệ thống thông thường tự có.
- **Deployment/job sequence:** một hệ có audit trail các bước rõ ràng có thể cho thứ tự thao tác, nhưng thời điểm hiệu lực trên các instance vẫn cần đo.

Một cơ chế nhân quả có thể minh họa:

~~~mermaid
flowchart LR
    A["Gateway gửi request\ntrace=R17"] --> B["Payment service nhận R17"]
    B --> C["Payment service ghi response/timeout"]
    C --> D["Gateway nhận kết quả\nvà trả 503"]
~~~

Đường mũi tên biểu diễn **phụ thuộc logic của request**, không phản ánh khoảng cách thời gian theo pixel. Nếu log B có timestamp “sớm hơn” A, cần kiểm tra clock skew, instrumentation, logger buffering và việc liên kết đúng trace ID trước khi phát biểu hệ thống xử lý “ngược thời gian”.

### 8.2. Không đồng nhất thứ tự log với nguyên nhân

Từ “deploy hoàn tất” rồi “lỗi tăng” có thể tạo giả thuyết deploy gây lỗi, nhưng không chứng minh. Có thể cùng lúc một dependency suy giảm, feature flag được bật, traffic spike hoặc metric bị đổi cấu hình. Giữ separate labels cho **OBSERVED**, **HYPOTHESIS**, **DECISION** và **CONFIRMED_FINDING** trong tài liệu incident.

Một timeline tốt nên cho phép **sự kiện có thứ tự chưa rõ** mà không buộc người biên tập phải đoán một mốc duy nhất.


## 9. Quy trình điều tra timestamp mâu thuẫn trong Incident Command

Khi dashboard, trace và log đưa ra các mốc không khớp, mục tiêu là **xác định nguồn gốc mâu thuẫn và mức chắc chắn của câu chuyện**, chứ không sửa mọi mốc cho bằng nhau. Có thể áp dụng quy trình tám bước.

### Bước 1 — Chốt câu hỏi cần trả lời

Ví dụ:

- “Deployment thực sự có hiệu lực **trước** khi request đầu tiên lỗi không?”
- “Payment service có bắt đầu xử lý sau khi gateway gửi request không?”
- “Sự cố bắt đầu lúc 10:04 hay 10:06 UTC?”
- “Rollback tạo thay đổi trong 5xx ngay sau job complete hay có độ trễ?”
- “Có thể báo downtime bao nhiêu phút trong phạm vi người dùng bị ảnh hưởng?”

Không cần đo mọi host trong cluster nếu chỉ có hai service liên quan. Chọn phạm vi dựa trên request path, Incident ID và triệu chứng đã xác nhận.

### Bước 2 — Giữ timestamp nguyên gốc và định danh nguồn

Bản ghi cần có:

- Chuỗi timestamp **nguyên gốc**, có timezone/offset nếu nguồn cung cấp.
- Host/node/container ID, process, service, version, trace/request ID.
- Nguồn dữ liệu và truy vấn, bộ lọc, cửa sổ, thứ tự kết quả.
- Trường timestamp đang xem là event, log emission, ingest hay alert evaluation.
- Thời gian Scribe **thu thập** chứng cứ và nguồn đồng hồ đang dùng.

Không ghi đè bản gốc bằng thời điểm đã “sửa”. Cả bản gốc lẫn bản ước tính cần tồn tại để kiểm toán, sửa lỗi phép hiệu chỉnh và kiểm tra lại khi có dữ kiện mới.

### Bước 3 — Chuẩn hóa format và timezone

Đưa bản sao của mốc có offset về ISO 8601 UTC; lưu metadata timezone gốc. Nếu log chỉ có giờ local không kèm offset, xác định hostname, cấu hình timezone ở thời điểm event và khả năng DST. Không mặc định mọi log với chữ “UTC” trong tên trường thật sự lấy từ clock chính xác hoặc ở timezone đó nếu instrumentation chưa được kiểm tra.

### Bước 4 — Đánh giá chất lượng clock tại thời điểm sự kiện

Kiểm tra:

1. Time service đang dùng, peer/reference được chọn và trạng thái sync.
2. Offset ước lượng, các số liệu lỗi/bất định phù hợp của hệ thống; ý nghĩa dấu.
3. Lịch sử sync, reboot, step/slew, holdover và mạng trong **cửa sổ incident**.
4. Clock nào sinh event time và clock nào sinh ingest/receive time.
5. Tần suất đo offset và liệu khoảng bất định có được **bảo đảm/ước tính** đến thời điểm event không.

Nếu chỉ đo được offset **sau khi sự cố kết thúc**, không có lịch sử drift, phải ghi “không đủ căn cứ hiệu chỉnh chính xác mốc trong sự cố”. Không tự áp dụng một phép trừ 500 ms cho toàn bộ log ngày hôm đó.

### Bước 5 — Đánh giá độ phân giải và latency ghi nhận

Một số dữ liệu tạo ra **interval** tự nhiên:

- Metric bucket một phút: triệu chứng có thể xảy ra trong cửa sổ, không nhất thiết tại nhãn trên trục.
- Alert có pending period: trigger muộn hơn thời điểm điều kiện bắt đầu.
- Batch/job completion: thời điểm status được đánh dấu không nhất thiết là thời điểm request đầu tiên nhận phiên bản mới.
- Buffering/queue: log đến backend trễ; giao dịch được xử lý trước thời điểm hiển thị.
- User-reported time: có thể là giờ thiết bị người dùng, độ tin cậy thấp nếu không có đối chiếu server.

Khoảng bất định về **ngữ nghĩa event** có thể lớn hơn clock skew. Cải thiện NTP tới vài ms không làm một metric bucket một phút trở nên chính xác đến millisecond.

### Bước 6 — Đối chiếu bằng chứng nhân quả

Dùng trace IDs, sequence IDs, request-response linkage, message offsets, release audit và application semantics. Nếu mốc vật lý mâu thuẫn với quan hệ request gửi/nhận đã được chứng minh, cần ưu tiên điều tra clock/instrumentation và giữ thông tin mâu thuẫn. Causal linkage cũng có thể sai nếu correlation IDs bị tái sử dụng hoặc trace propagation lỗi; cần xác nhận các ID thật sự thuộc cùng một request.

### Bước 7 — Cập nhật timeline với mức độ tin cậy

Nên ghi một trong những nhãn làm việc sau (đây là **quy ước đề xuất**, không phải chuẩn bắt buộc):

| Nhãn | Diễn giải |
| --- | --- |
| `CONFIRMED_INTERVAL` | Có khoảng thời gian đã được xác lập theo nguồn/giả định có căn cứ |
| `ESTIMATED_CORRECTED` | Có mốc ước tính sau hiệu chỉnh clock, bound và phương pháp được ghi |
| `SOURCE_REPORTED` | Nguồn hiển thị một timestamp, nhưng chưa kiểm tra chất lượng đồng hồ |
| `COARSE_BUCKET` | Chỉ biết khoảng bucket/granularity của metric |
| `CONFLICTING_SOURCES` | Hai nguồn cho mốc trái nhau, thứ tự chưa xác định |
| `UNKNOWN_TIME` | Không đủ thông tin xác định mốc sự kiện |
| `CORRECTED_RECORD` | Có đính chính với nguồn và lịch sử chỉnh sửa |

Nhãn phải đi cùng **căn cứ**, không dùng “CONFIRMED” chỉ vì người trực nói “chắc chắn”. Khi chỉ có chuỗi thời gian do nguồn báo, ghi “theo nguồn E12” thay vì biến nó thành thời gian vật lý chính xác.

### Bước 8 — Kiểm tra tác động lên quyết định và thông báo

Độ bất định có thể làm thay đổi:

- Cách kết luận có hay không mối quan hệ **trước/sau** với deploy.
- Mốc phát hiện, mốc ảnh hưởng đầu tiên và thời gian khôi phục.
- Ước tính downtime/MTTR và khả năng tuân thủ SLO.
- Lý do chọn rollback/failover trong decision log.
- Lời văn truyền thông khách hàng và thời gian xảy ra sự cố trong postmortem.

Nếu nghi clock skew lớn làm hỏng tính hợp lệ của dữ liệu, IC nên tách một nhiệm vụ xác minh timestamp và không dùng mốc chưa tin cậy để chốt root cause. Nhưng vẫn có thể giảm thiểu ảnh hưởng bằng bằng chứng khác, chẳng hạn synthetic transaction hiện đang thất bại.

## 10. Mẫu evidence record cho chất lượng timestamp

Trong một incident document, mỗi mốc quan trọng có thể tham chiếu **Timestamp Evidence ID** bên cạnh log/metric/trace gốc. Bản ghi cần phân biệt phép đo ở host và việc diễn giải của người điều tra.

~~~yaml
incident_id: INC-20261014-058
timestamp_evidence_id: TS-02
related_evidence_id: E17
event: "gateway sent payment request"
source:
  system: "application tracing"
  service: checkout-gateway
  host_id: "gw-sg-a2"
  trace_id: "trace-example-17"
  span_id: "span-example-2"
  timestamp_semantics: "event_time_from_host_wall_clock"
original:
  timestamp: "2026-10-14T10:00:00.900Z"
  timezone_or_offset: "Z"
  resolution: "milliseconds_as_recorded"
clock_assessment:
  reference: "internal time service, hypothetical"
  offset_definition: "host_minus_reference"
  estimated_offset_ms: 420
  assumed_error_bound_ms: 80
  valid_at_event: "ASSUMED_FOR_EXERCISE"
  historical_clock_data_ref: "TS-SYNC-A"
derived:
  estimated_reference_time: "2026-10-14T10:00:00.480Z"
  earliest: "2026-10-14T10:00:00.400Z"
  latest: "2026-10-14T10:00:00.560Z"
  status: ESTIMATED_CORRECTED
captured_at_utc: "2026-10-14T10:12:00Z"
recorded_at_utc: "2026-10-14T10:13:00Z"
collector_owner_role: "On-call SRE"
limitations:
  - "Offset va bound la gia dinh de minh hoa, khong phai NTP guarantee"
  - "Chi ap dung neu clock khong step/drift vuot cac gia dinh"
related:
  timeline_ids: [T03]
  hypothesis_ids: [H01, H02]
access: INTERNAL
~~~

Trong ví dụ, **offset và ±80 ms là giả định học tập** để minh họa phép tính; không được dùng như một phép đo thực tế. Trong hệ thống thật, `valid_at_event` chỉ được xác nhận khi dữ liệu lịch sử và phương pháp ước lượng đủ căn cứ.

### 10.1. Mẫu bảng timeline có uncertainty

| Timeline ID | Raw timestamp/source | Mốc UTC tin cậy dùng để diễn giải | Độ tin cậy và giới hạn |
| --- | --- | --- | --- |
| T01 — Deploy job complete | `10:04:50.000Z`, CD audit | Theo CD, khoảng 10:04:50Z trong độ chính xác nguồn đã kiểm tra | Xác nhận job, chưa phải runtime exposure |
| T02 — Gateway gửi request | `10:00:00.900Z`, host A | `10:00:00.400–.560Z` theo mô hình điều chỉnh | Offset/bound giả định, trace ID có đối chiếu |
| T03 — Payment nhận request | `10:00:00.650Z`, host B | `10:00:00.710–.950Z` theo mô hình điều chỉnh | Khoảng giả định và causal linkage |
| T04 — Alert fired | `10:06:10Z`, alert engine | Theo alert engine; không phải impact start | Cần kiểm tra rule pending/aggregation |
| T05 — Recovery observed | Bucket `10:13–10:18Z` | Chỉ biết SLI đã đạt tiêu chí trong cửa sổ | Không khẳng định phục hồi bắt đầu ở 10:13:00 |

Bảng này kết hợp hai câu hỏi: **nguồn đã báo gì** và **đội đủ căn cứ kết luận đến đâu**. Không nên nén tất cả thành một ô timestamp có nhiều chữ số để tạo cảm giác chính xác.

### 10.2. Lưu lịch sử hiệu chỉnh thay vì sửa đè

Nếu trong lúc sự cố phát hiện một log backend lưu event time ở timezone khác hoặc host có step clock, Scribe nên tạo dòng:

> “10:21 UTC — Đính chính T08: mốc raw `10:05:03.650Z` là event time từ host B, có nghi vấn đồng hồ chậm. Trong phép đối chiếu tạm thời với nguồn TS-SYNC-B, event được ước tính ở khoảng `10:05:03.710–10:05:03.950Z`; đang xác nhận lịch sử sync. Giữ raw và đường dẫn truy vấn.”

Khi có bằng chứng mới bác bỏ offset tạm, cập nhật tiếp và giữ dấu vết. Không xóa nhận định cũ đã ảnh hưởng tới quyết định IC. Nếu công cụ hỗ trợ version history/audit, sử dụng đúng khả năng của nó.

## 11. Tình huống xuyên suốt: thứ tự sự kiện bị đảo bởi clock skew

Đây là **tình huống giả định** trong một sự cố `checkout-api` tại vùng Singapore ngày 14/10/2026. Một đợt phát hành đã hoàn tất, sau đó một số giao dịch thanh toán trả HTTP 503. Một trace ghi gateway gọi payment service, nhưng timestamp trong payment log **sớm hơn** gateway log. Tranh luận nảy sinh: “Payment log đã có lỗi trước khi gateway bắt đầu gọi, vậy lỗi từ upstream xảy ra trước rollout?”.

### 11.1. Những dữ kiện đội thấy ban đầu

| Nguồn | Dữ kiện raw | Điều chắc chắn trong phạm vi nguồn |
| --- | --- | --- |
| E01 — CD audit | Deploy run `deploy-541` báo complete lúc `10:04:50Z` | Một job phát hành hoàn tất theo CD; chưa xác minh first-serving |
| E02 — Metric gateway | Bucket `10:05–10:06Z` cho thấy 5xx tăng | Tác động đã biểu hiện trong bucket; cần kiểm tra metric clock/aggregation |
| E03 — Gateway log A | Request ID R17 gửi sang payment lúc `10:05:03.900Z` | Event được host A ghi theo wall clock |
| E04 — Payment log B | R17 được nhận lúc `10:05:03.650Z` | Event được host B ghi theo wall clock |
| E05 — Trace context | Cùng trace ID, span payment là con của call từ gateway | Hỗ trợ quan hệ gửi trước nhận nếu instrumentation đúng |
| E06 — Alert engine | Alert fired lúc `10:06:10Z` | Phát hiện qua alert; không đồng nghĩa impact start |
| E07 — SRE investigation | Cấu hình đồng bộ thời gian và log lịch sử ở hai host cho thấy clock skew có thể đáng kể | Cần xác nhận offset tại event, không sửa timestamp vội |

Một người có thể nhìn E03 và E04 rồi nói “payment nhận trước gateway gửi 250 ms”. Câu đó **chỉ đúng về thứ tự chuỗi timestamp raw**; không phải quan hệ thời gian vật lý đã xác nhận.

### 11.2. Kiểm tra đồng hồ và xây khoảng

Giả sử trong bài tập nhóm có **bằng chứng lịch sử đủ tốt** để chấp nhận các offset/bound sau tại khoảng `10:05:03Z`:

| Nguồn | Clock offset (host − reference) | Bound giả định |
| --- | --- | --- |
| Gateway A | +420 ms | ±80 ms |
| Payment B | −180 ms | ±120 ms |

Khi đó:

| Mốc | Raw UTC | Thời điểm ước tính sau hiệu chỉnh | Khoảng giả định |
| --- | --- | --- | --- |
| Gateway gửi R17 | `10:05:03.900Z` | `10:05:03.480Z` | `10:05:03.400–.560Z` |
| Payment nhận R17 | `10:05:03.650Z` | `10:05:03.830Z` | `10:05:03.710–.950Z` |

Khoảng A kết thúc ở `.560`, trước khi khoảng B bắt đầu ở `.710`. Trong **mô hình giả định này**, dữ liệu phù hợp với quan hệ **gateway gửi → payment nhận**, chứ không còn đảo thứ tự. Thậm chí nếu không thể lượng hóa offset, trace ID và quan hệ request/response vẫn giúp điều tra vì sao hai log có timestamp không đồng nhất.

**Lưu ý:** Offset ±80/±120 ms không thể suy ra trực tiếp từ một dòng `chronyc tracking` bất kỳ; bài giả định nhóm đã xác minh lịch sử clock cùng phương pháp giới hạn sai số. Nếu trong thực tế chỉ có trạng thái sync **hiện tại**, nên gắn nhãn `UNVERIFIED_HISTORICAL_OFFSET` và tránh tuyên bố khoảng chính xác như trên.

### 11.3. Deploy có gây lỗi không?

E01 báo job complete lúc 10:04:50, trong khi E02 thấy lỗi ở bucket 10:05–10:06. Sự gần nhau về thời gian khiến deploy là **một giả thuyết hợp lý để điều tra**, nhưng chưa đủ kết luận nhân quả. Có ba điểm cần xem thêm:

1. **Mốc runtime exposure:** phiên bản mới thực sự xử lý request lỗi từ khi nào, có thông tin version/image digest trên trace/log không?
2. **Các thay đổi đồng thời:** feature flag, config, dependency, network, traffic và hạ tầng có đổi không?
3. **Kiểm tra phân biệt:** 5xx tập trung ở instance/version mới hay xuất hiện cả trên nhóm chưa nhận deploy? Có lỗi từ service khác gọi cùng payment dependency không?

Đội tạo các giả thuyết:

| Mã | Giả thuyết | Dự đoán kiểm chứng |
| --- | --- | --- |
| H01 | Release mới làm tăng timeout khi gọi payment | Request trên version mới có lỗi cao hơn nhóm chưa rollout trong mẫu có thể so sánh |
| H02 | Dependency payment bị suy giảm độc lập với release | Các caller không deploy nhưng dùng dependency cũng ghi timeout |
| H03 | Clock skew gây hiểu sai thời điểm và làm nghi ngờ deploy quá mức | Sau kiểm tra clock, mốc R17 không đảo thứ tự; metric/bucket cần được xem theo nguồn tạo |

**H03 không phải một giả thuyết về nguyên nhân làm checkout trả 503**; nó là giả thuyết về **chất lượng của bằng chứng thời gian**. Sửa clock/timeline không tự chữa lỗi checkout. Đây là khác biệt quan trọng để tránh biến điều tra telemetry thành biện pháp phục hồi sai mục tiêu.

### 11.4. Giảm thiểu và xác nhận khôi phục

Giả sử IC phê duyệt chuyển một phần lưu lượng thanh toán sang tuyến dự phòng lúc `10:09Z` theo runbook, sau khi kiểm tra idempotency và an toàn giao dịch. Action owner thực hiện lúc `10:10Z`. Các chỉ số sau thay đổi cho thấy 5xx giảm và synthetic checkout bắt đầu thành công. Đội theo dõi đủ cửa sổ theo SLO/runbook trước khi IC xác nhận phục hồi.

Nhật ký nên tách:

| Loại | Bản ghi |
| --- | --- |
| `DECISION` | IC phê duyệt chuyển tuyến với phạm vi, điều kiện, lý do, rủi ro |
| `ACTION` | Owner bắt đầu và hoàn tất thay đổi routing, link job/audit |
| `EVIDENCE` | Metric theo tuyến nguồn/đích, sample count và synthetic result |
| `VERIFICATION` | Đã đạt tiêu chí độ ổn định, kiểm tra backlog/giao dịch tồn đọng |
| `ROOT_CAUSE_STATUS` | Chưa xác nhận nếu chỉ biết chuyển tuyến làm giảm lỗi |

Không cần đợi clock skew được giải quyết hoàn toàn mới thực hiện biện pháp giảm thiểu an toàn. Nhưng nếu báo khoảng downtime hoặc thứ tự triển khai–sự cố cho bên liên quan, phải giữ giới hạn của timestamp.

### 11.5. Cách ghi timeline và thông báo

Bản timeline:

> “Ảnh hưởng checkout được xác định **trong cửa sổ 10:05–10:06 UTC**, dựa trên metric E02. Job triển khai báo hoàn tất lúc 10:04:50 UTC, nhưng thời điểm bản mới bắt đầu phục vụ request còn cần đối chiếu. Một cặp log của R17 có thứ tự timestamp raw đảo chiều do hai host có clock skew; phép đối chiếu thời gian sau hiệu chỉnh hiện chỉ được sử dụng trong phạm vi có dữ liệu sync lịch sử xác nhận.”

Bản thông báo nội bộ:

> “Checkout tại vùng sg đang có tỷ lệ giao dịch lỗi cao; nhóm đã ghi nhận tín hiệu trong cửa sổ khoảng 10:05–10:06 UTC và đang thực hiện phương án giảm tác động. Có một số log giữa các host không đồng nhất về timestamp, hiện được kiểm tra cùng telemetry và trace context để tránh kết luận sai. Nguyên nhân gốc chưa được xác nhận; IC sẽ cập nhật trạng thái và kết quả kiểm chứng theo lịch.”

Bản khách hàng nên ưu tiên ảnh hưởng thực tế, hành động đang thực hiện, trạng thái và thời điểm cập nhật tiếp theo. Không nêu “thanh toán bắt đầu lỗi chính xác 10:05:00.000” nếu chỉ có bucket một phút, và không viện dẫn clock skew như lý do chắc chắn của lỗi nghiệp vụ khi chưa có căn cứ.

## 12. Sai lầm phổ biến khi dùng timestamp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Đổi múi giờ rồi cho rằng đã sửa clock | Host vẫn có offset so với UTC tham chiếu | Tách timezone conversion và clock synchronization assessment |
| Cho rằng chuỗi có `Z` luôn đúng tuyệt đối | Serializer chỉ ghi định dạng, không bảo đảm đồng hồ | Kiểm tra nguồn thời gian và chất lượng sync |
| Lấy `last offset` ở hiện tại sửa toàn bộ log quá khứ | Offset thay đổi theo drift, step/slew | Tìm lịch sử time sync, ghi uncertainty hoặc không hiệu chỉnh |
| Timestamp đến ms/nanosecond nên coi cực kỳ chính xác | Độ biểu diễn khác accuracy | Ghi độ phân giải và bound có chứng cứ |
| Sắp log từ mọi host bằng timestamp rồi gán nhân quả | Đồng hồ cross-host có thể lệch | Kiểm tra causal linkage, trace, request IDs và interval |
| Trừ hai wall clocks cross-host ra “network latency” | Hiệu đồng hồ lẫn vào latency | Dùng cơ chế đo RTT/elapsed phù hợp và mô hình offset |
| Dùng wall-clock duration qua một clock step | Duration có thể âm/nhảy | Dùng monotonic timer trong phạm vi phù hợp |
| Dùng thời điểm ingest làm thời điểm event | Buffering và đường truyền làm dữ liệu tới muộn | Giữ hai trường và semantics riêng |
| Dùng alert fired làm impact start | Rule aggregation/pending làm phát hiện muộn | Đối chiếu metric và tín hiệu khách hàng |
| Dùng deployment job completed làm lúc người dùng nhận code | Rollout và routing có độ trễ | Ghi runtime exposure/version trên telemetry |
| Đọc phút của metric bucket như chính xác đến giây | Bucket chỉ cho khoảng | Ghi interval và giới hạn |
| Đồng nhất NTP “synchronized” với sai số bằng không | Sync status không cấp bound cho từng event | Giữ source/offset/error/history nếu có |
| Điều chỉnh đồng hồ production để “log đúng” ngay | Có thể ảnh hưởng timeout, lease, token, lịch và chứng cứ | Chỉ sửa theo runbook được phê duyệt, ghi decision/action |
| Tự khẳng định client và server cùng nguồn đồng hồ | Thiết bị người dùng có thể chỉnh giờ hoặc offline | Phân biệt client event và server receive time |
| Bỏ qua clock reset khi node/VM recycle | Không tái tạo được offset lịch sử từ máy mới | Giữ node ID, time service history và incident evidence |
| Xóa timestamp raw sau khi hiệu chỉnh | Mất khả năng kiểm chứng lại phép tính | Lưu raw, correction method, assumptions và audit trail |

## 13. Vai trò và giao thức giao tiếp trong war room

Để tránh tranh luận vòng quanh “log nào mới đúng”, Incident Commander có thể phân công:

| Vai trò | Nhiệm vụ liên quan timestamp |
| --- | --- |
| **IC** | Xác định câu hỏi quyết định nào phụ thuộc thứ tự thời gian; không trì hoãn giảm thiểu nếu không cần |
| **Scribe** | Giữ raw timestamp, timezone, source, event/captured/recorded times; đánh dấu uncertain |
| **On-call SRE/Platform Owner** | Kiểm tra node clocks, time-service history, offset/peer, bước nhảy, ước lượng uncertainty có căn cứ |
| **Technical Lead** | Xác nhận semantics của log/trace/metric, causal context, request IDs; đưa giả thuyết kiểm tra |
| **Observability SME** | Phân biệt sampling, ingestion delay, bucket aggregation và đồng hồ của pipeline |
| **Action Owner** | Ghi decision, start/completion, job/rollout/effective time riêng cho giảm thiểu |
| **Verification Owner** | Đo thời điểm và phạm vi khôi phục bằng SLI, synthetic và business checks |
| **Communications Lead** | Dùng khoảng thời gian đã xác nhận; không phát giờ chính xác giả hoặc root cause chưa đủ bằng chứng |

Một mẫu đối thoại:

> “E17 là event time từ host B, nhưng TS-02 cho thấy clock B có nghi vấn chậm. Tôi giữ timestamp raw và gắn `CONFLICTING_SOURCES`. SRE sẽ kiểm tra lịch sử sync và bound; Technical Lead xác nhận trace R17. Trong lúc đó, IC tiếp tục biện pháp giảm tác động dựa trên SLI đang lỗi. Trước khi gửi thông báo, Communications Lead chỉ sử dụng cửa sổ 10:05–10:06 UTC đã được metric hỗ trợ.”

Cách nói này giúp tách **điều chưa biết về thời gian** khỏi **điều đã biết về ảnh hưởng**, cho phép đội ra quyết định có trách nhiệm mà không mất tốc độ.

### 13.1. Bàn giao ca

Người nhận ca cần biết:

1. Nguồn nào đang có clock skew, host/node IDs và thời gian kiểm tra.
2. Những mốc timeline nào đã được hiệu chỉnh, những mốc nào giữ raw và đang tranh chấp.
3. Bằng chứng lịch sử dùng để suy offset và **độ tin cậy của bound**.
4. Các giả thuyết về nguyên nhân **không phụ thuộc** clock skew và các giả thuyết bị ảnh hưởng bởi việc sắp thứ tự.
5. Những thao tác giảm thiểu đang có hiệu lực, trạng thái kiểm chứng người dùng và lịch cập nhật.
6. Nơi lưu log/time service history, quyền truy cập và nguy cơ hết retention.

Nếu ca sau không thể mở được TS-SYNC evidence do thiếu quyền, cần escalation qua kho/phân quyền đúng. Không copy thông tin hạ tầng nhạy cảm hay credential vào channel chung để giải quyết nhanh quyền truy cập.

## 14. Bảo toàn dữ liệu thời gian và cải tiến runbook

### 14.1. Metadata thời gian nên được thiết kế sẵn

Các hệ thống có độ tin cậy cao thường dễ điều tra hơn khi telemetry chuẩn hóa:

- Log event có **UTC timestamp với offset rõ**, host/node identity, instance/version và trace/request IDs.
- Backend lưu **event_time** và **ingestion_time** riêng, không ghi đè một trường thành trường kia.
- Trace instrumentation có monotonic elapsed duration đáng tin, đồng thời ghi wall clock cho tương quan timeline khi cần.
- Dashboard ghi **time range tuyệt đối**, timezone, query version, unit, aggregation và sample count.
- Có metric/cảnh báo về **time synchronization health** theo node/host, nguồn thời gian và offset khi được đo đáng tin.
- Log của time service, node replacement và clock correction events được giữ trong thời gian phù hợp với chính sách và nhu cầu postmortem.
- Deployment, feature flag, config và IaC audit có timestamp rõ; ứng dụng có metadata về **runtime exposure**, không chỉ job completion.

Thực tế không nên gắn timestamp từ thời gian client chưa được xác minh vào một khóa thời gian chung mà không nêu nguồn. Với offline/mobile events, cần giữ client event time và server received time, cùng chất lượng clock nếu có.

### 14.2. Giới hạn về bảo mật và dữ liệu nhạy cảm

Clock diagnostics, trace/logs có thể chứa hostnames, topology, user IDs, session IDs, raw headers hoặc môi trường nội bộ. Khi lưu:

- Giữ source refs và metadata ở incident document, raw log trong kho phân quyền.
- Không gắn token/password hoặc signed URLs có quyền truy cập rộng vào tài liệu chung.
- Nếu cần export để giữ lịch sử sync trước khi bị rotation, sử dụng quy trình lưu được phê duyệt, retention phù hợp.
- Nếu sửa timestamp trong bản trích xuất, giữ bản gốc và mô tả phương pháp; không gọi bản sửa là nguồn nguyên thủy.
- Không công bố độ lệch đồng hồ hay cấu trúc hạ tầng nhạy cảm ra ngoài khi không cần cho thông báo ảnh hưởng.

### 14.3. Bài học đưa vào postmortem không đổ lỗi

Những câu hỏi nên đặt:

- Vì sao khi incident xảy ra, đội không biết clock nào tạo event time và clock nào tạo ingestion time?
- Tại sao node time-sync health không được theo dõi hoặc cảnh báo?
- Độ phân giải metric/alert có đủ xác định impact start/end ở mức dịch vụ cần không?
- Có cần thêm trace context hoặc request IDs để dựng quan hệ nhân quả dù wall-clock skew?
- Có bước nào trong runbook khiến Scribe vô tình biến clock offset hiện tại thành “sai số lịch sử” không?
- Có thể cải thiện việc lưu time service events qua node replacement/rollback không?
- Decision log có lưu bằng chứng *sẵn có tại thời điểm chốt* để đánh giá công bằng không?

Đầu ra nên là action items cụ thể có owner và tiêu chí nghiệm thu, ví dụ: thêm dashboard phát hiện lệch giờ cross-node, quy ước timestamp schema, giữ host time-sync events, kiểm tra tool logging trong staging, và diễn tập một incident có log đảo thứ tự. Không quy lỗi cho kỹ sư phát hành hoặc người trực chỉ vì các clock không được thiết kế/giám sát đầy đủ.

## 15. Bài tập thực hành: sắp xếp sự kiện khi timestamp xung đột

### 15.1. Đề bài A — Chuyển UTC nhưng không “sửa clock”

Hai log thể hiện:

~~~text
Gateway log: 2026-10-14T17:10:04.200+07:00
Payment log: 2026-10-14T10:10:04.000Z
~~~

1. Chuyển gateway log về định dạng UTC.
2. Nếu chưa có dữ liệu đồng bộ clock của hai nguồn, có thể nói request nào xảy ra trước không?
3. Người trực nói “hai host lệch bảy giờ nên phải chỉnh NTP ngay” — nhận định này sai ở đâu?

**Đáp án:** `2026-10-14T17:10:04.200+07:00` tương đương `2026-10-14T10:10:04.200Z` về **biểu diễn timezone**. Sau chuyển đổi, gateway raw lớn hơn payment raw 200 ms. Nhưng không thể kết luận thứ tự vật lý chỉ từ hai timestamp nếu chưa biết clock skew và semantics. Chênh bảy giờ ở chuỗi ban đầu **là timezone offset hợp lệ**, không phải bằng chứng NTP sai. Phải kiểm tra clocks riêng; không tự chỉnh thời gian trên production.

### 15.2. Đề bài B — Đánh giá khoảng bất định

Hai hệ thống ghi các mốc trong cùng một request:

| Nguồn | Raw timestamp UTC | Clock offset theo quy ước host − reference | Bound tại event (giả định đã được chứng minh) |
| --- | --- | --- | --- |
| A — gửi message | `11:00:00.700Z` | +300 ms | ±100 ms |
| B — nhận message | `11:00:00.500Z` | −100 ms | ±150 ms |

Hãy tính khoảng tham chiếu cho A, B và cho biết liệu chúng có đảo thứ tự thật không.

**Đáp án:**

- A: trung tâm `11:00:00.400Z`; khoảng **[11:00:00.300Z, 11:00:00.500Z]**.
- B: trung tâm `11:00:00.600Z`; khoảng **[11:00:00.450Z, 11:00:00.750Z]**.
- Hai khoảng **chồng nhau** từ `.450` đến `.500`. Do đó, dù tâm A trước B, **không đủ dữ kiện từ interval để chứng minh thứ tự một cách chắc chắn**. Nếu hai mốc thực sự là “A gửi” và “B nhận cùng message”, quan hệ gửi trước nhận bổ sung bằng chứng nhân quả, không nên dựa vào phép so timestamp một mình.

Nhắc lại: việc đề bài nói “bound đã được chứng minh” là **giả định didactic**, không phải một bảo đảm do mọi dịch vụ NTP cung cấp.

### 15.3. Đề bài C — Tìm lỗi trong một timeline

Bản nháp:

~~~text
10:04:50.000Z  Deploy completed, therefore customers started receiving new code.
10:05:00.000Z  Incident started because first metric bucket label was 10:05.
10:06:10.000Z  Alert fired, so on-call identified root cause.
10:07:00.000Z  Rollback approved and completed.
10:08:00.000Z  5xx decreased after rollout, confirming deploy was root cause.
~~~

Yêu cầu: chỉ ra ít nhất sáu chỗ **vượt quá dữ kiện** và viết lại.

**Đáp án gợi ý:**

| Phát biểu cũ | Vấn đề | Cách viết đúng hơn |
| --- | --- | --- |
| Deploy completed ⇒ customers received | Job complete không đồng nghĩa first-serving | “CD báo complete 10:04:50; runtime exposure đang xác minh” |
| Impact started 10:05:00 | Bucket một phút không chứng minh giây đầu | “Tín hiệu tăng trong bucket 10:05–10:06 UTC” |
| Alert fired ⇒ root cause known | Alert chỉ phát hiện rule condition | “Alert được kích hoạt lúc 10:06:10 UTC” |
| Rollback approved and completed cùng 10:07 | Lẫn quyết định với thao tác | Ghi `decided_at`, `started_at`, `completed_at` riêng |
| 5xx giảm ⇒ deploy là root cause | Tương quan/hành động khác đồng thời | “Lỗi giảm trong cửa sổ sau thao tác; đang kiểm tra các yếu tố góp phần” |
| Timestamp đến mili giây mặc nhiên đáng tin | Chưa nêu nguồn clock, độ phân giải | Giữ raw và uncertainty/nguồn cụ thể |
| Không ghi request count/scope | Có thể lỗi giảm do traffic thay đổi | Lưu metric/route/region, numerator/denominator, volume |
| Không nêu ai phê duyệt, ai xác nhận | Quyết định và recovery thiếu trách nhiệm | Ghi owner và bằng chứng verificaton |

Bản sửa có thể tóm tắt:

> “CD audit E01 báo deployment complete lúc 10:04:50Z; thời điểm lưu lượng thực sự dùng bản mới chưa xác nhận. Monitoring E02 ghi nhận 5xx tăng trong bucket 10:05–10:06Z, không đủ cơ sở xác định giây bắt đầu tác động. Alert E03 fired 10:06:10Z. IC phê duyệt rollback theo D01 lúc [thời điểm cần xác minh], Action Owner hoàn tất job theo A01 lúc [thời điểm cần xác minh]. Các chỉ số sau thao tác giảm trong [cửa sổ cần điền], nhưng chưa xác định quan hệ nhân quả với deploy. Chưa có đủ dữ liệu clock/offset để khẳng định thứ tự các mốc sát nhau giữa host khác nhau.”

### 15.4. Đề bài D — Chọn nguồn đo thời gian

Chọn cách đo phù hợp và nêu lý do:

1. Đo `request latency` trong cùng một tiến trình.
2. So thời điểm deploy job hoàn tất với một metric bucket 1 phút.
3. Đo chênh giữa log của browser người dùng và log server.
4. Dựng lại thời điểm request gửi–nhận giữa hai host có clock skew.
5. Báo tổng downtime khi chỉ biết start trong hai phút và recovery trong ba phút.

**Gợi ý:**

1. Monotonic elapsed timer trong tiến trình, với định nghĩa request span rõ.
2. Wall-clock CD audit cộng với interval của bucket, xác minh runtime exposure; không tạo độ chính xác giây không có căn cứ.
3. Ghi client event time và server receive time riêng; cần clock assessment của client nếu so vật lý.
4. Causal context, trace/request IDs và offset/uncertainty lịch sử; không trừ raw timestamps như network latency.
5. Tính khoảng duration tối thiểu/tối đa, nêu định nghĩa impact và phương pháp ước tính.

## 16. Runbook mẫu và checklist cuối bài

### 16.1. Mẫu “Timestamp trust review” cho một incident

~~~markdown
## Timestamp trust review — <Incident ID>

### 1. Câu hỏi ảnh hưởng quyết định
- Cần phân biệt thứ tự giữa mốc nào và để quyết định việc gì?
- Ảnh hưởng đến impact start, deploy correlation, recovery hay SLO?

### 2. Nguồn và ngữ nghĩa
| ID | Source/host | Raw timestamp | Timezone | Event/ingest/alert/bucket? |
| --- | --- | --- | --- | --- |
| TS01 | ... | ... | ... | ... |
| TS02 | ... | ... | ... | ... |

### 3. Kiểm tra đồng hồ
- Time reference/service và phương pháp: ...
- Sync state/peer, offset, correction events, captured_at UTC: ...
- Bằng chứng lịch sử tương ứng thời điểm event: ...
- Offset sign convention: host_clock - reference_clock
- Có bound được hỗ trợ? Nếu không, ghi UNQUANTIFIED.

### 4. Diễn giải
- UTC normalized (chỉ chuyển timezone): ...
- Estimated corrected time / interval: ...
- Assumptions và limitations: ...
- Causal links: request ID, trace, sequence, transaction ...

### 5. Quyết định và truyền thông
- Mốc/tuyên bố nào được phép dùng: ...
- Mốc nào chưa xác nhận và owner kiểm tra: ...
- Có cần điều chỉnh postmortem, SLO hoặc incident duration? ...
- Decision/action/recovery evidence refs: ...

### 6. Bàn giao
- Source links và retention: ...
- Người nhận ca, thời điểm, next update: ...
- Corrections/audit history: ...
~~~

### 16.2. Checklist trước khi khẳng định một timestamp đáng tin

- **Định nghĩa:** Đây là event time, logged time, ingested time, alert time, captured at hay impact window?
- **Múi giờ:** Giá trị có offset/UTC hay local time mơ hồ; có liên quan DST/leap smear?
- **Nguồn:** Host/node/process nào tạo mốc, clock nào đã dùng, có correlation ID?
- **Đồng bộ:** Biết reference, trạng thái time service, lịch sử sync, drift hoặc step/slew?
- **Giới hạn:** Có căn cứ cho offset và error bound **tại thời điểm event** không?
- **Độ phân giải:** Metric bucket/rounding và latency pipeline có làm khoảng bất định lớn hơn clock skew?
- **Phạm vi:** Có so hai đồng hồ cross-host hoặc khác client/server mà không hiệu chỉnh?
- **Thứ tự:** Các khoảng có thực sự không chồng nhau; có causal evidence nào mạnh hơn?
- **Tính toàn vẹn:** Raw timestamp và chuỗi gốc vẫn được lưu kèm phương pháp điều chỉnh?
- **Thao tác:** Deploy/rollback decision, job complete và runtime effective time đã tách?
- **Khôi phục:** Tác động người dùng được xác nhận bằng SLI, synthetic và backlog trong cửa sổ đã ghi?
- **Truyền thông:** Có tránh giờ chính xác giả, kết luận nhân quả vội và cam kết không có căn cứ?
- **Bàn giao:** Người nhận ca thấy rõ độ tin cậy, khoảng chưa xác nhận và người kiểm tra tiếp?
- **Hậu kiểm:** Có action item cho sync monitoring, timestamp semantics, logging và diễn tập?

**Ghi nhớ:** timestamp là **một phép đo có nguồn và giới hạn**, không phải sự thật tuyệt đối chỉ vì được in bằng ISO 8601 với nhiều chữ số. Trong Incident Command, kiểm tra clock skew, phân biệt event time với ingest/alert time, đo duration đúng loại đồng hồ và trình bày interval khi cần sẽ giúp đội dựng timeline đáng tin hơn, ra quyết định giảm thiểu có căn cứ, xác nhận khôi phục chính xác và viết postmortem không đổ lỗi để cải tiến runbook, hệ thống quan trắc và năng lực diễn tập.
