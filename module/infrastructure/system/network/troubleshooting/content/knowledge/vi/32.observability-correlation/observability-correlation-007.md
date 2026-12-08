# Chuẩn hóa múi giờ, độ chính xác thời gian và độ lệch đồng hồ

## Mục tiêu học tập

Bài thuộc chương **Liên kết dữ liệu quan sát** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn cách chẩn đoán lỗi mạng từ triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP, định tuyến, TCP, TLS và HTTP/gRPC; dùng đo đạc, phân tích gói tin và log để khoanh vùng nguyên nhân **thay vì thay đổi cấu hình theo phỏng đoán**.

Ở hệ thống phân tán, mỗi nguồn quan sát có thể ghi thời gian bằng múi giờ, độ phân giải và đồng hồ khác nhau: ứng dụng Java ghi UTC, Nginx ghi local time, router ghi syslog không có năm, packet capture lấy timestamp từ kernel/NIC, cloud flow log tổng hợp theo phút và hệ thống tracing hiển thị một span “bắt đầu trước span cha”. Trước khi kết luận packet đến muộn, backend phản hồi trước khi client gửi, hay timeout của TCP/HTTP là nguyên nhân, phải **chuẩn hóa mốc thời gian và đánh giá sai số**.

Sau bài này, người học có thể:

- Phân biệt **instant**, local date-time, timezone offset, IANA time zone, daylight saving time (DST), UTC và timestamp dạng Unix epoch.
- Đọc và tạo mốc **ISO 8601/RFC 3339** có offset rõ ràng, tránh timestamp không có vùng giờ; nhận diện timestamp syslog thiếu năm, timezone abbreviation mơ hồ và chuyển đổi DST.
- Tách biệt **độ phân giải** (resolution), **độ chính xác** (accuracy), **độ chụm** (precision), **độ bất định** (uncertainty), **độ lệch** (offset/skew), **trôi đồng hồ** (drift), **jitter** và **độ trễ ghi/thu thập**.
- Dùng **wall clock** để gắn thời điểm chung; dùng **monotonic clock** để đo duration cục bộ, hiểu giới hạn khi process restart/suspend/hypervisor đổi trạng thái.
- Giải thích nguyên tắc đồng bộ **NTP/chrony**, **PTP** và nguồn clock ảo trên VM; tính offset/delay từ bốn timestamp khi biết các giả định.
- Đọc an toàn trạng thái thời gian trên Linux (chronyc, timedatectl, journalctl), Windows (w32tm, PowerShell), Java, Kubernetes node/container và môi trường cloud.
- Chuẩn hóa log app/proxy, OpenTelemetry trace, PCAP/tshark, flow logs và metrics thành **timeline có nguồn, timestamp semantics và khoảng sai số**.
- Tính **cận thời gian khả dĩ** của sự kiện, phân biệt thứ tự chắc chắn với thứ tự không thể xác định; không đánh tráo timestamp sorting thành causal ordering.
- Phân tích DNS/TCP/TLS/HTTP timeout qua nhiều máy, retries, queueing, NAT/proxy/HTTP2 và phát hiện lỗi correlation do clock skew hoặc ingestion lag.
- Thiết kế runbook điều tra, ví dụ tính toán, các tình huống thực hành, checklist bàn giao và bài tập có đáp án.

> **Quy tắc trọng tâm:** Quy đổi mọi sự kiện về **một trục thời gian UTC rõ nghĩa**, nhưng **không giả định đồng hồ ở các máy đã đúng đến mức millisecond chỉ vì log in ra ba chữ số thập phân**.

## 1. Tình huống mở đầu: server ghi nhận request “trước” client

Một Java client tại Việt Nam gọi `https://api.example.test/v1/orders`. Các nhóm vận hành thu được ba record:

```text
Client Java (ICT): 2026-12-08T09:10:04.350+07:00 send start
Gateway (UTC):    2026-12-08T02:10:04.115Z received
Backend (UTC):    2026-12-08T02:10:04.470Z handler start
```

Sau đổi thời gian client sang UTC, client ghi `02:10:04.350Z` trong khi gateway ghi `02:10:04.115Z` — gateway “nhận trước” client **235 ms**. Kỹ sư chưa được phép kết luận request vượt thời gian; có thể:

1. Client wall clock chạy nhanh hơn gateway khoảng 300 ms.
2. Gateway gắn timestamp ở giai đoạn nhận TCP connection/TLS, còn client log ở lúc dispatch HTTP write.
3. Ingestion timestamp và event timestamp đã bị tráo.
4. Client/gateway thực không cùng request (ID bị tạo lại, log replay, retry).
5. Một nguồn syslog thiếu timezone hoặc thời điểm bị parse sai.
6. Một record thuộc request đầu, record khác thuộc retry.
7. PCAP được chụp ở proxy khác với backend mà nhóm đang xét.

Một timestamp có format đẹp không loại các giả thuyết ấy. Mục tiêu là **xác định semantics, đồng bộ clock và request identity**, sau đó mới dùng thứ tự/thời lượng để tìm đúng lỗi mạng.

## 2. Phân biệt instant, local date-time, offset và múi giờ

### 2.1. Instant là thời điểm vật lý trên trục UTC

Một `Instant` đại diện một điểm trên trục thời gian, độc lập cách hiển thị:

```text
2026-12-08T09:10:04.120+07:00  (Asia/Ho_Chi_Minh)
2026-12-08T02:10:04.120Z       (UTC)
2026-12-07T21:10:04.120-05:00  (UTC-05:00)
```

Ba chuỗi **biểu diễn cùng một instant**. Đổi offset khi hiển thị không có nghĩa clock lệch. Không được gọi chênh `7 giờ` giữa UTC và ICT là “NTP skew”.

### 2.2. Offset là mức lệch so với UTC tại mốc, không phải time zone

- `+07:00` là **offset** tại instant đó: local time = UTC + 7 giờ.
- `Asia/Ho_Chi_Minh` là **IANA time zone** với tập luật lịch sử/có thể thay đổi. Hiện vùng này dùng UTC+07, nhưng offset chỉ là một thuộc tính theo thời gian.
- `America/New_York` có thể là `-05:00` hoặc `-04:00` tùy DST và năm.
- `EST`, `CST`, `IST` là viết tắt **không duy nhất** giữa quốc gia/vùng. Không dùng làm timezone chuẩn trong log.
- `Z` tương đương offset `+00:00` trong biểu diễn UTC.

Cùng tên vùng không tự biến mọi local timestamp thành một instant nếu local time rơi vào giờ **trùng lặp** khi chuyển DST.

### 2.3. Timestamp không có offset là thiếu dữ kiện

```text
2026-12-08 09:10:04          # local time? UTC? ICT? không rõ
2026-12-08T09:10:04          # ISO-like local date-time, thiếu offset
2026-12-08T09:10:04+07:00    # instant rõ ràng
2026-12-08T02:10:04Z         # instant rõ ràng
```

Nếu log thiếu offset, phải tìm **host/container timezone config, logger pattern, runtime, timezone tại thời điểm phát sinh** và lịch sử thay đổi trước khi quy đổi. Không “thêm Z” để ép parser chạy, vì làm vậy có thể dịch một event sang sai instant.

### 2.4. DST: giờ không tồn tại và giờ xuất hiện hai lần

Ví dụ tại New York trong năm 2026:

- Khi đổi sang DST ngày **8/3/2026**, local time nhảy từ khoảng `01:59:59 -05:00` đến `03:00:00 -04:00`; `02:30` local **không tồn tại**.
- Khi hết DST ngày **1/11/2026**, local `01:30` có thể xuất hiện hai lần: một ở offset `-04:00`, một ở `-05:00`, cách nhau một giờ.

Đây là các ví dụ theo quy tắc time zone thông dụng cho năm 2026; timezone database và luật quốc gia có thể thay đổi về sau. Nếu log chỉ ghi `2026-11-01 01:30:00 America/New_York` mà không có offset/“fold”, **không thể chọn instant duy nhất**.

### 2.5. UTC không đồng nghĩa địa chỉ nơi đặt server

Server nằm ở Singapore, Vietnam, US hay Europe đều có thể dùng UTC logging. Nơi vật lý không thể suy ra từ offset; container timezone, JVM timezone và logger timezone có thể khác OS. Trong báo cáo, tách **deployment region/zone** khỏi **timezone representation**.

## 3. Chuẩn dữ liệu thời gian nên dùng

### 3.1. RFC 3339 và ISO 8601

Dạng khuyến nghị cho machine-readable event logs:

```text
2026-12-08T02:10:04.123Z
2026-12-08T02:10:04.123456Z
2026-12-08T09:10:04.123+07:00
```

RFC 3339 là profile được dùng rộng rãi trong API/JSON; ISO 8601 là họ tiêu chuẩn rộng hơn. Một số thư viện chấp nhận nhiều biến thể, nhưng nên đặt **hợp đồng output cụ thể**: bốn chữ số năm, ký tự `T`, offset `Z`/`±hh:mm`, dấu thập phân và số chữ số được hệ thống hỗ trợ.

Nếu log tập trung dùng UTC, chọn `Z` và thống nhất schema. Không tự thêm fractional digits bằng zero-padding để tuyên bố đo chính xác hơn đồng hồ thật.

### 3.2. Unix epoch: kiểm đơn vị

Unix timestamp thường là số giây từ mốc `1970-01-01T00:00:00Z` theo conventions hệ thống; nhiều hệ dùng **milliseconds**, **microseconds** hoặc **nanoseconds**:

| Kiểu | Ví dụ xấp xỉ cuối 2026 | Cảnh báo |
|---|---|---|
| Epoch seconds | `1796695804` | 10 chữ số là gợi ý, không phải hợp đồng |
| Epoch milliseconds | `1796695804123` | Chia 1000 để thành giây |
| Epoch microseconds | `1796695804123456` | Chia 1.000.000 |
| Epoch nanoseconds | `1796695804123456789` | Cần 64-bit integer hoặc representation an toàn |

**Các số ở bảng chỉ mang tính minh họa cấu trúc**, không được dùng như giá trị chuyển đổi đã xác minh của timestamp cụ thể. Trong bài tính thực tế, parse bằng công cụ có contract đơn vị và ghi kiểu dữ liệu. Một lỗi đổi milliseconds thành seconds làm sự kiện lệch hàng nghìn năm, không phải “clock skew”.

### 3.3. Epoch time và leap seconds

NTP và POSIX/Unix-style time có những conventions riêng khi gặp **leap second**; dịch vụ cloud có thể dùng **leap smear** trong một khoảng thời gian quanh sự kiện, còn hệ khác xử lý khác. Không đồng nhất:

- UTC dân sự với biểu diễn Unix epoch trong mọi thời khắc leap second;
- “23:59:60” với timestamp parser của mọi ngôn ngữ;
- leap smear của provider A với hành vi NTP server B.

Trong phần lớn incident thông thường, thời gian chuẩn hóa UTC đủ dùng. Nếu điều tra latency microsecond trên hạ tầng có smear/PTP/UTC mix, cần thu **clock source policy, leap handling và offset metrics** riêng.

### 3.4. Giữ raw timestamp và normalized timestamp

Một record điều tra tốt giữ cả giá trị gốc và kết quả chuẩn hóa:

```json
{
  "source": "gateway-a",
  "raw_timestamp": "2026-12-08T09:10:04.120+07:00",
  "normalized_utc": "2026-12-08T02:10:04.120Z",
  "timestamp_semantics": "request_received",
  "source_timezone": "Asia/Ho_Chi_Minh",
  "clock_offset_estimate_ms": 18,
  "clock_uncertainty_ms": 25
}
```

Các offset/uncertainty ở ví dụ này **giả định** và cần đến từ phép đo thực. Không sửa giá trị `raw_timestamp` khi dựng timeline, để người khác có thể audit cách chuyển đổi.

## 4. Độ phân giải, độ chụm, độ chính xác và sai số

### 4.1. Bốn khái niệm không hoán đổi

| Thuộc tính | Nghĩa | Ví dụ |
|---|---|---|
| **Resolution** | Bước nhỏ nhất mà nguồn timestamp/công cụ biểu diễn hoặc đo được | Log có đơn vị 1 ms |
| **Precision (độ chụm)** | Mức lặp lại nhất quán giữa các phép đo | Đồng hồ luôn lệch +250 ms nhưng dao động rất ít |
| **Accuracy (độ chính xác)** | Độ gần với thời gian tham chiếu đúng | Đồng hồ lệch UTC dưới 2 ms |
| **Uncertainty** | Khoảng/độ tin cậy về giá trị thật, gồm clock, sampling, timestamps | Event có thể trong ±40 ms so với dấu thời gian đã hiệu chỉnh |

“Có 9 chữ số sau dấu chấm” chỉ là **format/nominal representation**, không tự chứng minh accuracy nanosecond. Một timestamp của log pipeline có độ chi tiết microsecond nhưng thực chất được gán khi batch được gửi đi sau 2 giây.

### 4.2. Ví dụ sai số cùng độ phân giải

```text
Clock A:
  Print format: .123456789 (ns)
  Actual measured offset to UTC: +350 ms
  Jitter: ±5 ms

Clock B:
  Print format: .123 (ms)
  Actual offset to UTC: +1 ms
  Jitter: ±2 ms
```

Clock B có ít chữ số hiển thị hơn nhưng trong ví dụ **đáng tin hơn để ghép với UTC**. Không dùng timestamp A có 9 số lẻ để phán một network RTT 5 µs.

### 4.3. Sai số không chỉ từ clock

Kể cả clock đồng bộ tốt, “thời điểm event” có thể khác theo điểm gắn timestamp:

- Java `logger.info` được gọi trước khi log event vào queue.
- Async logger ghi `event-time` từ thread ứng dụng hoặc do appender gắn lúc flush.
- Kernel pcap timestamp packet sau/ở một giai đoạn network stack; NIC hardware timestamp có thể tại PHY/MAC trong cấu hình phù hợp.
- Cloud flow logs tổng hợp interval chứ không ghi từng packet.
- Reverse proxy gắn `request_time` vào cuối xử lý, không phải lúc request đến.
- Trace span start/end lấy từ client runtime, exporter nhận sau.

**Bản thân khái niệm “tại thời điểm nào” phải được định nghĩa** trước khi so các số.

### 4.4. Độ lệch có thể thay đổi theo thời gian

Nếu host lệch UTC +100 ms lúc 09:00 nhưng +150 ms lúc 10:00, không thể áp offset +100 ms cho mọi sự kiện một giờ sau nếu chưa ước lượng drift/uncertainty. Ghi thời gian của phép đo đồng hồ và độ phù hợp với incident window.

## 5. Đồng hồ wall clock, monotonic clock và duration

### 5.1. Wall clock cho cross-system correlation

`Instant.now()` trong Java hoặc epoch time trong proxy log được dùng để gắn một event với lịch UTC. Wall clock chịu điều chỉnh bởi time sync, VM/kernel, timezone display và đôi khi leap handling; có thể bị **step** tiến/lùi hoặc **slew** dần theo điều chỉnh.

### 5.2. Monotonic cho elapsed time trong một runtime

`System.nanoTime()` trong Java được thiết kế đo elapsed intervals với mốc gốc tùy ý; **không** là Unix timestamp. Để đo request duration:

```java
import java.time.Instant;
import java.util.concurrent.TimeUnit;

Instant eventWall = Instant.now();  // dùng làm mốc log UTC
long started = System.nanoTime();

// ... thực hiện một stage hoặc logical request ...
long elapsedNs = System.nanoTime() - started;
long elapsedMs = TimeUnit.NANOSECONDS.toMillis(elapsedNs);

// Ghi eventWall và elapsed_ms thành hai trường khác nhau.
// Không lấy nanoTime() để suy ra Unix epoch hoặc so giữa máy.
```

Duration là **khoảng đo theo local clock source**; nó vẫn có giới hạn về clock behavior, scheduler, pause/suspend và implementation. Không hứa nanosecond accuracy chỉ vì API tên `nanoTime`.

### 5.3. Vì sao không trừ hai wall-clock timestamps giữa hosts để đo network RTT?

Giả sử client log outbound tại `02:10:04.100Z`, backend log receive tại `02:10:04.080Z`. Nếu clocks có offset khác, phép trừ ra -20 ms **không đo RTT âm**. Dùng cùng process monotonic duration cho elapsed; dùng distributed timestamps để xây chronology **với offset/uncertainty**.

### 5.4. Suspend, migration và restart

Monotonic clock behavior có thể khác khi OS suspend/resume; Linux có `CLOCK_MONOTONIC` và `CLOCK_BOOTTIME` với semantics suspend khác nhau. Virtual machine migration, host time source changes, CPU frequency/clocksource issue có thể ảnh hưởng timestamp stability. Một process restart có thể đổi origin/performance counters; **không ghép số `nanoTime()` của hai processes** như cùng trục thời gian.

### 5.5. Stopwatch không tự bao hàm đúng giai đoạn

Một Java HTTP client timer đo từ lúc gọi `send()` đến lúc response body hoàn tất sẽ bao gồm queue/pool acquisition, connect, TLS, server processing và reading tùy API. Một proxy `upstream_connect_time` chỉ đo một đoạn. Dùng stage names và semantics, không gọi tất cả durations là “TCP RTT”.

## 6. Phân biệt offset, drift, jitter và latency

### 6.1. Offset (độ lệch đồng hồ)

Với một host H, định nghĩa nhất quán:

```text
offset(H, t) = displayed_wall_time_H(t) - reference_UTC_time(t)

offset = +200 ms: host H chạy nhanh hơn tham chiếu 200 ms
offset = -200 ms: host H chạy chậm hơn tham chiếu 200 ms

corrected_UTC = observed_host_timestamp - estimated_offset
```

Một số công cụ đồng bộ dùng dấu ngược (ví dụ “correction needed” hoặc “system time offset”); **phải kiểm sign convention theo tool**. Không lấy `chronyc System time ... fast/slow` và cộng thẳng vào timestamp nếu chưa hiểu chiều hiệu chỉnh.

### 6.2. Drift (trôi tần số)

Drift là thay đổi offset theo thời gian, thường do chênh tần số oscillator/clocksource, nhiệt độ, VM scheduling hoặc sự cố sync:

```text
clock drift rate ≈ change in offset / elapsed real time

If offset goes from +100 ms to +136 ms in one hour:
  drift ≈ +36 ms/hour
        ≈ +10 microseconds/second
        ≈ +10 ppm
```

Đây là ví dụ xấp xỉ trong một khoảng giả định clock không được step; NTP slewing có thể làm slope đo được khác oscillator drift tự nhiên.

### 6.3. Jitter, delay và measurement error

- **Jitter:** biến thiên của timing/offset/delay qua nhiều phép đo.
- **Network delay:** thời gian dữ liệu đi một chiều hoặc round-trip; không phải offset.
- **Timestamping error:** thời điểm packet được đóng dấu không trùng đúng physical event.
- **Ingestion delay:** khoảng event xảy ra đến khi collector nhận/hiển thị.
- **Clock uncertainty:** ước lượng biên tin cậy của thời gian thật, phụ thuộc tất cả nguồn đáng kể.

Một request latency tăng 200 ms **không tự chứng minh host clock lệch 200 ms**; cần phép đo clock độc lập.

## 7. Sơ đồ bốn miền thời gian trong điều tra sự cố

```mermaid
flowchart LR
  A["Ứng dụng<br/>wall + monotonic"] --> B["Gateway/Proxy<br/>event timestamps"]
  B --> C["Backend<br/>wall + monotonic"]
  A -. "Logs/traces async" .-> L["Log/Trace collector<br/>ingestion timestamps"]
  B -. "Network records" .-> P["Kernel/NIC PCAP<br/>capture timestamps"]
  C -. "Metrics" .-> M["Monitoring backend<br/>aggregation windows"]
  L --> N["Incident timeline<br/>UTC + semantics + uncertainty"]
  P --> N
  M --> N
```

Bốn câu hỏi phải luôn có đáp án:

1. **Clock domain:** timestamp do đồng hồ máy nào/thiết bị nào gắn? Có được đồng bộ với UTC không?
2. **Timezone representation:** timestamp chứa `Z`/offset hay local wall time không rõ?
3. **Event semantics:** được gắn khi nhận request, gửi packet, hoàn thành span hay collector ingest?
4. **Uncertainty:** clock accuracy, resolution, scheduling/log buffering và network measurement error có biên bao nhiêu?

Một biểu đồ vẽ theo `timestamp` sau khi chỉ đổi timezone vẫn có thể sai thứ tự nhân quả nếu các clock domains có offset.

## 8. Quy trình chuẩn hóa timestamp trong pipeline log và trace

### 8.1. Phân loại đầu vào trước khi parse

| Input | Phân loại | Xử lý đúng |
|---|---|---|
| `2026-12-08T02:10:04.120Z` | Instant rõ UTC | Parse trực tiếp, giữ gốc |
| `2026-12-08T09:10:04.120+07:00` | Instant có offset | Convert về UTC, giữ offset gốc |
| `2026-12-08 09:10:04` | Local date-time thiếu zone | Tra metadata nguồn/host logger, không tự gắn Z |
| `Dec  8 09:10:04 host ...` | Syslog-style thiếu năm/zone | Dựa theo cấu hình syslog và thời điểm nhận, ghi ambiguity |
| `1796695804123` | Epoch số không có đơn vị trong field | Yêu cầu schema seconds/ms/us/ns, không đoán số chữ số |
| `2026-11-01 01:30:00 America/New_York` | Local DST overlap | Cần offset/fold/nguồn để chọn một instant |
| `2026-03-08 02:30:00 America/New_York` | Local DST gap | Không tự normalize im lặng; báo invalid/ambiguous |
| `Monotonic 1234567890123 ns` | Local elapsed-clock reading | Không chuyển sang UTC nếu không có mapping được hiệu chuẩn |

### 8.2. Dạng record đã chuẩn hóa nên có

```json
{
  "source_system": "edge-gw-a",
  "source_host": "gateway-01",
  "raw_time": "2026-12-08T09:10:04.120+07:00",
  "event_time_utc": "2026-12-08T02:10:04.120Z",
  "ingest_time_utc": "2026-12-08T02:10:07.201Z",
  "time_precision": "milliseconds",
  "event_semantics": "request_headers_received",
  "clock_domain": "gateway-01/system-wall-clock",
  "offset_estimate_ms": 18,
  "offset_estimate_observed_at": "2026-12-08T02:10:00Z",
  "uncertainty_bound_ms": 25,
  "request_id": "req-f83"
}
```

Đây là record **minh họa**, không phải OpenTelemetry hay Elastic Common Schema bắt buộc. `ingest_time_utc` khác `event_time_utc`; độ trễ ingest = 3.081 giây trong ví dụ nhưng **chưa chứng minh đó là trễ network**: có thể async buffer/shipper/collector.

### 8.3. Quy tắc normalize không mất dữ liệu

1. **Parse theo schema đã khai báo**, không đoán định dạng bằng regex tùy tiện khi có nhiều date formats.
2. Lưu raw timestamp và timezone/offset nhận được.
3. Dùng UTC instant làm trường truy vấn/chắp timeline; format thống nhất ISO/RFC3339.
4. Lưu source host, clock domain, event semantics, field precision và bounds.
5. Giữ ingest/collector time riêng, không thay event time khi record đến trễ.
6. Nếu thiếu timezone hoặc epoch unit, đánh dấu `time_quality=ambiguous` và yêu cầu owner làm rõ.
7. Không silently làm tròn xuống phút/giây nếu phân tích RTT/timeout đang cần độ phân giải cao.
8. Không tăng precision bằng zero-padding để khẳng định accuracy.
9. Ghi cách hiệu chỉnh clock, giá trị offset **cùng thời điểm đo** và phương pháp đo.
10. Khi xuất logs cho điều tra, sanitize request IDs/PII, giữ đúng context để kiểm chứng lại.

### 8.4. Sorting theo timestamp không phải causal ordering

Nếu một client send và server receive có normalized timestamps chồng lên khoảng bất định, thứ tự nhân quả **vẫn có thể biết từ giao thức** (server không thể nhận request trước khi sender thực sự gửi bytes), nhưng **không thể suy one-way delay chính xác**. Dùng request/trace IDs, TCP sequence, spans và protocol dependencies để bổ sung ordering.

## 9. NTP: từ bốn timestamp đến offset và round-trip delay

### 9.1. Bốn mốc trong trao đổi thời gian

Trong mô hình trao đổi request/response kiểu NTP cơ bản:

```text
Client clock                    Server time reference
  T1: request send  ---------->  T2: server receive
  T4: response recv <----------  T3: server send

T1, T4 được đo trên client clock.
T2, T3 được đo trên server clock.
```

Gọi `theta` là offset của **server clock trừ client clock** theo giả định delay hai chiều gần đối xứng:

```text
theta ≈ ((T2 - T1) + (T3 - T4)) / 2

round-trip delay delta ≈ (T4 - T1) - (T3 - T2)
```

Đây là phương pháp ước lượng, **không phải phép đo trực tiếp độ trễ một chiều**. Nếu upstream và downstream path khác độ trễ, offset bị bias. NTP daemon thực có filtering, clock discipline, jitter/root dispersion và multiple sources; không dùng một sample duy nhất để điều chỉnh clock production.

### 9.2. Ví dụ tính tay với đồng hồ server nhanh hơn

Giả sử đơn vị milliseconds trên mỗi clock:

```text
T1 = 1000  (client sends)
T2 = 1120  (server receives)
T3 = 1130  (server sends)
T4 = 1050  (client receives)
```

Tính:

```text
theta = ((1120 - 1000) + (1130 - 1050)) / 2
      = (120 + 80) / 2
      = +100 ms (server clock approximately ahead of client)

delta = (1050 - 1000) - (1130 - 1120)
      = 50 - 10
      = 40 ms (network round-trip estimate)
```

Nếu giả định network path gần đối xứng, one-way delay xấp xỉ `delta/2 = 20 ms`. Nhưng **không báo “mỗi chiều 20 ms chắc chắn”**: routing, queueing, NIC/hypervisor delay và timestamp points có thể bất đối xứng.

### 9.3. Asymmetry làm offset estimate sai

Nếu đường client→server mất 35 ms, đường server→client mất 5 ms (tổng 40 ms) thì giả định symmetry tạo bias khoảng 15 ms so với offset thật (tùy quy ước dấu). Với phân tích timeout 2 s, bias 15 ms có thể chấp nhận; với one-way latency 1 ms là **không chấp nhận**. Cần topology/clock source/uncertainty phù hợp mục tiêu đo.

### 9.4. NTP/PTP đo clock, ping/mtr đo network path

- NTP/chrony theo dõi clock synchronization; estimated offset không phải application RTT.
- ICMP ping RTT phản ánh network/control-plane response behavior, không là clock offset.
- PTP có thể cho sync tốt hơn trong mạng có hỗ trợ hardware timestamp, grandmaster và boundary/transparent clocks; kết quả còn tùy deployment.
- Một host `NTP synchronized=yes` không mặc nhiên có absolute error dưới 1 ms. Cần đọc **offset, root distance/dispersion, jitter, source quality** và thời điểm đo.

### 9.5. Khả năng tin cậy và holdover

Một máy có thể vẫn báo đồng hồ đã từng đồng bộ nhưng hiện mất nguồn upstream; local oscillator sẽ drift. Cần hỏi “last good update khi nào?”, “đang selected source nào?”, “jitter/root dispersion tăng không?”, “có step correction gần incident không?”. Không chỉ đọc một boolean `synchronized`.

## 10. Linux: kiểm tra thời gian theo hướng quan sát, không chỉnh clock

### 10.1. Những lệnh read-only cơ bản

```bash
# Thời điểm UTC và offset local tại host đang kiểm.
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
date '+%Y-%m-%dT%H:%M:%S.%N%:z'

# Thông tin timezone và sync state của systemd nếu có.
timedatectl status
timedatectl show -p Timezone -p NTPSynchronized -p NTP

# Nếu host dùng chrony:
chronyc tracking
chronyc sources -v
chronyc sourcestats -v
```

`date %N` có độ phân giải biểu diễn tới nanoseconds trên nhiều GNU coreutils, **không chứng minh host sync đúng nanosecond**. `%:z` là dạng GNU date; không phải mọi `date` trên Unix đều hỗ trợ. Nếu host dùng systemd-timesyncd, chrony, ntpd, PTP daemon hoặc cloud time agent khác, đừng giả định `chronyc` luôn có.

### 10.2. Đọc chronyc tracking đúng ý nghĩa

Những trường có thể gặp tùy phiên bản:

| Trường | Ý nghĩa gần đúng | Cần cẩn thận |
|---|---|---|
| `Reference ID / Ref time` | Nguồn và thời điểm tham chiếu | Source có thể đổi; không tự kết luận chất lượng |
| `System time` | Độ lệch/độ hiệu chỉnh giữa system clock và ước lượng theo chrony | Chú ý dấu và mô tả `fast/slow` |
| `Last offset` | Offset ước lượng ở lần cập nhật gần đây | Một sample không đủ toàn incident |
| `RMS offset` | Thống kê biến thiên/offset | Không bằng worst-case upper bound |
| `Frequency / Residual freq` | Tốc độ clock cần điều chỉnh, thường ppm | Không trực tiếp là network latency |
| `Skew` | Độ bất định của tần số ước lượng (theo chrony terminology) | Không phải luôn là time offset |
| `Root delay / Root dispersion` | Độ trễ/độ phân tán đường tới nguồn thời gian | Giúp đánh giá uncertainty |
| `Leap status` | Trạng thái leap/sync theo nguồn | Không chứng minh các hosts cùng leap-smear policy |

Đặc biệt, `chronyc tracking` có field `Skew` mang ý nghĩa **ước lượng sai số tần số** (ppm), trong khi “clock skew” trong incident thường được nói là **chênh thời gian giữa hai máy**. Không nhầm hai nghĩa.

### 10.3. Đọc system journal theo UTC

```bash
# Lệnh chỉ đọc: xuất mốc UTC kèm độ phân giải theo hỗ trợ của journalctl.
journalctl --utc --output=short-iso-precise \
  --since '2026-12-08 02:00:00 UTC' \
  --until '2026-12-08 02:30:00 UTC' --no-pager

# Nếu hệ thống dùng service chrony/chronyd:
journalctl --utc -u chronyd --since '2026-12-08 02:00:00 UTC' \
  --until '2026-12-08 02:30:00 UTC' --no-pager
```

Service name có thể `chrony` thay vì `chronyd`; điều tra service thực được vận hành, không coi “unit not found” là đồng bộ thời gian bị hỏng. `journalctl --output=short-iso-precise` chỉ chọn cách trình bày, **không nâng accuracy nguồn**.

### 10.4. Các thay đổi không được thực hiện để debug một timeline

```text
KHÔNG thực hiện như phép thử read-only:
  timedatectl set-timezone ...
  timedatectl set-time ...
  date -s ...
  chronyc makestep
  systemctl restart chronyd
  sửa /etc/chrony.conf, ntp.conf hoặc time sync provider config
```

Những thao tác này đổi trạng thái đồng hồ, có thể làm cron, TLS certificate validity, JVM deadlines, distributed transactions, metrics và logs bất nhất; còn phá dữ liệu cần đo. Chỉ owner thời gian hạ tầng được thay sau approval/rollback và đánh giá tác động.

### 10.5. Linux clocksource và môi trường ảo

Host/container dùng kernel clock source; nguồn có thể là TSC, paravirtual clock hoặc hardware-specific mechanism. Khi nghi bước nhảy thời gian, CPU/hypervisor migration, suspend/resume hoặc kernel timekeeping issues, cần logs/metrics host phù hợp, không kết luận từ `date` hiện tại. Đồng hồ đã được sync hôm nay không chứng minh log hôm qua đúng.

## 11. Windows: kiểm tra timezone, W32Time và log thời gian

### 11.1. PowerShell và hệ thống thời gian

```powershell
# Current local and UTC timestamp, with explicit offset/ISO-8601 style.
Get-Date -Format o
[DateTimeOffset]::UtcNow.ToString("o")

# Time zone currently configured.
Get-TimeZone

# Windows Time service sync status/source/peers (read-only).
w32tm /query /status
w32tm /query /source
w32tm /query /peers

# Recent Windows Time service events in System event log.
Get-WinEvent -FilterHashtable @{
    LogName='System'
    ProviderName='Microsoft-Windows-Time-Service'
    StartTime=(Get-Date).AddHours(-4)
} -MaxEvents 50
```

Windows services/providers/Event Log channels khác nhau theo phiên bản/domain role; nếu `Get-WinEvent` không trả dòng, chưa chắc clock đúng hay sai. `w32tm /query` đọc trạng thái, không tương đương phép so offset trực tiếp với mọi hosts cần điều tra.

### 11.2. Stripchart: active probe cần đúng quyền

```powershell
# Đo theo host time server được owner cho phép (có phát network traffic).
w32tm /stripchart /computer:time.example.test /dataonly /samples:5
```

Đây là phép **chủ động gửi truy vấn thời gian**, không phải chỉnh clock; cần đường mạng đến server time, đúng permission/policy và hiểu bias/asymmetry. Không quét nhiều external time servers không được cho phép hay dùng kết quả stripchart như một chứng minh absolute clock accuracy.

### 11.3. Windows event time và thời gian trình bày

Event Log có timestamp/UTC semantics ở lớp lưu trữ nhưng Event Viewer/PowerShell có thể hiển thị local time. Ghi rõ thuộc tính đang dùng (`TimeCreated`, rendered time, ingest time trong SIEM), offset và nguồn. Nếu Windows host timezone là `UTC+07`, thời gian `09:10` local và `02:10Z` là cùng instant; không sửa W32Time để “chữa” chênh múi giờ.

### 11.4. Domain controllers, cloud VMs và nguồn tham chiếu

Máy domain-joined có thể lấy thời gian theo hierarchy domain; VM cloud có thể có host time integration hoặc provider-specific time service. Cần xác định **effective source** và policy do IT quản lý, không ép máy tham chiếu time server tùy tiện vì ảnh hưởng Kerberos/TLS và auditing. Nếu một member host drift, kiểm source/root/last sync, VM pause/migration và firewall đúng owner.

## 12. Kubernetes, VM cloud và service mesh: clock domains đi qua đâu?

### 12.1. Container thường chia sẻ thời gian kernel của node

Pod/container thông thường dùng thời gian kernel của host node; container image timezone config có thể khác nhưng **timezone chỉ đổi cách hiển thị**, không nhất thiết đổi underlying clock. Nếu một node lệch UTC +400 ms, nhiều Pods trên node có thể có lỗi timeline cùng chiều. Đừng kết luận mỗi container có NTP riêng chỉ vì `date` format khác.

### 12.2. Read-only kiểm placement và dấu vết node

```bash
# Truy vấn Kubernetes khi có quyền đọc.
kubectl -n shop get pods -o wide
kubectl get nodes -o wide
kubectl describe node worker-a

# Một Pod Java cụ thể: kiểm node placement, restart, image.
kubectl -n shop get pod orders-api-example -o yaml
```

`kubectl describe node` **không trực tiếp đo NTP offset**. Cần host telemetry được platform quản lý, clock-source metrics/logs hoặc số đo so với nguồn tham chiếu. Tránh `kubectl debug node`, `nsenter` hoặc privileged DaemonSet chỉ để lấy `date` khi chưa có owner approval.

### 12.3. Một request đi qua nhiều clock domains

```text
Java client Pod on node A --+-- node A wall clock
                            |
Ingress/LB managed service -+-- provider-controlled timestamp domain
                            |
Service mesh sidecar -------+-- node B kernel clock, nhưng log pipeline riêng
                            |
Java backend Pod on node C -+-- node C wall clock
                            |
Cloud flow logs ------------+-- provider collection windows/ingest
```

Nếu backend log sớm hơn sidecar log, có thể do node B/C offset. Nếu managed LB log có timezone UTC nhưng timestamp semantics là request completion, so với Java request start phải tính cả processing time, không chỉ clock skew.

### 12.4. Cloud provider time sources và leap smear

Nhiều cloud providers có dịch vụ đồng bộ thời gian riêng và có thể sử dụng **leap smear** hoặc chính sách đặc thù. Không mặc định AWS/GCP/Azure chọn cùng nguồn, tần số sync, method và leap handling; tra cấu hình thực của fleet. Khi trộn PTP/NTP/chrony across regions, lưu thông tin time source, version, network restrictions, clock quality và last sync trong incident.

### 12.5. Sidecar/ztunnel và timestamp điểm proxy

Envoy/NGINX/proxy có thể log request receive timestamp, response-complete timestamp hoặc duration tương đối. Container sidecar cùng node time source với app nhưng **log events ở các bước khác**; không suy lệch 500 ms là clock skew nếu app log “handler complete” và proxy log “first byte sent”. Với mTLS, packet capture trên network nhìn TLS ciphertext và timestamp kernel, còn app log có request_id; correlation cần proxy access logs.

## 13. Packet capture: timestamp do đâu gắn, độ chính xác bao nhiêu?

### 13.1. PCAP timestamp không tự là thời gian on-wire tuyệt đối

Một packet capture ở host thường dùng timestamp khi kernel/capture path quan sát packet; có thể nhận timestamps từ NIC/hardware khi hỗ trợ và cấu hình. Nếu TSO/GRO, virtual NIC hoặc mirror/SPAN, thời điểm packet được ghi có thể khác wire-time. Trong PCAP/PCAPNG, các interface có timestamp resolution/offset metadata khác nhau. Phải ghi **capture point, interface, timestamp source, resolution, drop count và timezone khi render**.

### 13.2. tcpdump output: local time, raw epoch và độ phân giải

```bash
# Dùng packet file đã được cấp quyền, không tạo traffic.
# -tttt thường hiển thị date + time theo timezone môi trường.
tcpdump -nn -tttt -r /secure/incident/flow.pcap 'tcp'

# -ttt là relative delta giữa packets, không là UTC timestamp.
tcpdump -nn -ttt -r /secure/incident/flow.pcap 'tcp'

# -tt là raw seconds-since-epoch style output.
tcpdump -nn -tt -r /secure/incident/flow.pcap 'tcp'
```

Tùy tcpdump/libpcap phiên bản và file format, độ chính xác in ra/epoch handling khác nhau. `-ttt` hữu ích xem local inter-packet gaps, **không so trực tiếp giữa hai PCAP files**. `-tttt` trên hai máy khác timezone có thể hiện chênh giờ dù capture cùng instant.

### 13.3. tshark fields nên dùng để nối timeline

```bash
# Epoch timestamp số từ capture; ghép với UTC event time.
tshark -r /secure/incident/flow.pcap \
  -T fields -e frame.time_epoch -e frame.number \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.stream

# Chỉ xem sự kiện TCP quan trọng, không giải mã TLS:
tshark -r /secure/incident/flow.pcap \
  -Y 'tcp.flags.syn==1 or tcp.flags.reset==1 or tcp.analysis.retransmission' \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.stream
```

`frame.time_epoch` là giá trị epoch của packet timestamp theo capture, không phải proof đồng hồ capture host đúng UTC. `tcp.stream` là index cục bộ **trong file**. IPv6 dùng `ipv6.src`/`ipv6.dst`; display filters `-Y` khác capture/BPF filters. Không đưa `frame.time_epoch` vào công thức one-way latency nếu chưa chuẩn hóa clock domains.

### 13.4. Hai điểm bắt gói có clock khác nhau

```text
PCAP A: sender packet timestamp 02:10:04.300Z
PCAP B: receiver packet timestamp 02:10:04.250Z
```

Không phải packet đi “ngược thời gian”. Nếu clock A nhanh +100 ms và B chậm -50 ms, hiệu chỉnh cho kết quả `A_correct=02:10:04.200Z` và `B_correct=02:10:04.300Z`: receiver sau sender 100 ms. Nhưng cần offset **đo gần sự kiện**, uncertainty và xác nhận đó là cùng packet/flow, không chỉ cùng độ dài packet.

### 13.5. Capture quality có thể tạo lỗi tương quan giả

- Capture drops/missing ACK làm Wireshark suy retransmission “lạ”.
- Offloading TSO/GSO/GRO/LRO thay packet lengths/timing quan sát.
- `tcpdump -i any` trên host có thể thấy một packet ở nhiều interfaces.
- SPAN/mirror buffer/oversubscription thêm jitter và drops.
- NAT/overlay/VXLAN/IPsec thay 5-tuple nhìn thấy tại các points.
- TCP segmentation/retransmission khiến một payload byte range xuất hiện nhiều lần với packet timestamps khác nhau.

Để match packets hai điểm, dùng 5-tuple tương ứng, TCP seq/ACK/length, direction, IP ID nếu có ý nghĩa trong context, TLS record boundaries và NAT mappings; **không gán một `tcp.stream` chung giữa files**.

### 13.6. Biện pháp an toàn

Capture tối thiểu theo thời gian, interface, source/dest/port và snaplen phù hợp; giới hạn quyền truy cập PCAP. `-s 128` không bảo đảm loại hết secrets; PCAP plaintext sau TLS termination có thể chứa credentials. Không bật TLS key logging hoặc thu private key chỉ để đo clock skew. Không tác động NTP settings hay network route trong lúc chụp trừ khi có change approval.

## 14. Distributed tracing: span time, context và đồng hồ khác nhau

### 14.1. Trace context không tự đồng bộ đồng hồ

Một distributed trace có `trace_id` xuyên các services và `span_id` cho từng thao tác. W3C `traceparent` giúp mang trace context giữa hops, **không mang một clock chuẩn hay NTP offset**. Vì vậy parent span ở Java client và child span ở backend vẫn có thể bị hiển thị “child start trước parent” khi clocks lệch, dù propagation hoàn toàn đúng.

```text
Trace 4bf92f3577b34da6a3ce929d0e0e4736
  orders-api client span:
    start=02:10:04.350Z (clock orders-api +300ms)
    end  =02:10:04.650Z
  inventory server span:
    start=02:10:04.145Z (clock inventory -20ms)
    end  =02:10:04.355Z
```

Nếu chưa có clock correction, sorting theo raw span timestamps cho thứ tự khó tin; **không** sửa trace bằng cách dời backend span thủ công rồi xem nó như thời gian thực đã được đo.

### 14.2. Span duration có thể tốt hơn cross-host start-time comparison

Một SDK/runtime có thể đo duration dựa trên monotonic source hoặc wall time được ghi start/end theo implementation. Phải kiểm instrumentation và processor/exporter. Một span duration 200 ms trong **cùng process** thường hữu ích cho local performance hơn phép trừ two-host timestamps. Nhưng cũng không mặc định mọi trace backend dùng cùng clock, cùng sampling hoặc cùng cách gắn timestamp.

### 14.3. Parent-child, span links và retries

- Parent-child relationship cung cấp **cấu trúc nhân quả** nếu trace context được truyền đúng, không cung cấp one-way propagation delay.
- Async queue/fan-out có thể tạo span links hoặc batch processing, không luôn là parent-child trực tiếp.
- Retry có thể sinh nhiều client spans hoặc một span có events; instrumentation khác nhau.
- Một trace ID có thể có spans thiếu do sampling/exporter drops; không thấy span không chứng minh network hop không tồn tại.
- `traceparent` từ client không tin cậy phải được xử lý theo policy; trace ID không là authentication credential.

### 14.4. “Clock skew correction” trên UI chỉ là suy luận

Một số trace viewers có thuật toán hiển thị/làm tròn/sắp xếp hoặc “correct clock skew” dựa vào parent-child relations và timings. Kết quả đó **không phải số đo NTP offset độc lập**. Nếu mục tiêu là ước lượng network RTT/one-way delay, cần telemetry clock và network từ đúng hosts, không lấy tọa độ UI của span làm sự thật vật lý.

### 14.5. Correlate trace với app/proxy/packet bằng ID và thời gian

```text
App log:       trace_id=4bf... request_id=req-f83, outbound attempt=2
Gateway log:   request_id=req-f83, selected_upstream=10.25.1.42:8443
Backend log:   trace_id=4bf..., server receive and outcome
Socket flow:   10.12.1.25:51240 -> 10.25.1.42:8443
PCAP:          packets on that tuple during bounded corrected-time window
```

TLS encryption thường che `traceparent`/`request_id` trong packet capture. Nếu NAT/LB/proxy đổi tuple, cần request ID/connection ID, NAT mapping và capture location. **Không** kết luận một `tcp.stream` chắc là một HTTP request nếu dùng HTTP keepalive hoặc HTTP/2.

## 15. Event time, ingestion time và processing time khác nhau

### 15.1. Các mốc cần tách rõ

| Loại thời gian | Được gắn khi nào? | Ví dụ |
|---|---|---|
| **Event time** | Ở chỗ code/proxy phát sinh sự kiện | Request received, response complete |
| **Capture time** | Khi NIC/kernel/tap quan sát packet | SYN captured at host A |
| **Collector receive time** | Agent/collector nhận log/trace | OTel Collector batch receive |
| **Ingestion time** | Search/observability backend index record | Elasticsearch/Loki ingest |
| **Processing time** | Pipeline thực xử lý/aggregate | Metrics rollup worker |
| **Query/display time** | UI chạy truy vấn và render | Dashboard “Last 15 minutes” |
| **Causal step time** | Thời gian thuộc operation contract | Retry scheduled, callback invoked |

Một log được ghi lúc `02:10:04Z` nhưng collector chỉ ingest lúc `02:10:09Z` có ingest lag 5 giây. Nếu UI dùng ingest time làm x-axis, request trông đến muộn **dù network packet đến đúng giờ**.

### 15.2. Backpressure, buffering và retry tại log pipeline

Async logger buffer, stdout collector batching, Kafka ingestion, retry khi network lỗi, queue overflow hoặc bulk indexing có thể:

- đưa log đến backend trễ nhiều giây/phút;
- làm thứ tự records trên các topics/shards khác nhau không trùng event order;
- tạo bản ghi duplicate khi at-least-once delivery;
- mất records khi buffer đầy hoặc sampling.

Đừng lấy **record arrival order** làm packet order. Kiểm collector metrics (queue depth, export failures, dropped spans/log records) và **per-source time quality**.

### 15.3. Syslog thiếu năm/zone và sự kiện vòng qua giao thừa

```text
Dec 31 23:59:58 host-a app: request start
Jan  1 00:00:02 host-a app: request end
```

Syslog kiểu truyền thống có thể thiếu năm, offset và fractional seconds. Collector nhận cùng ngày hoặc năm sau không đủ để suy đúng source year nếu backlog dài. Cần host timezone, source transport metadata, collector receipt, file rotation và incident context; đánh dấu ambiguous nếu không thể xác định.

### 15.4. Log rotation và replay

Khi agent restart, những log files còn tồn đọng có thể được upload lại, tạo event_time quá khứ và ingestion_time hiện tại. Không quy event-time cũ vừa xuất hiện trên dashboard là lỗi đang tái diễn **ngay lúc này**. Ghi offset/log file identity, duplicate detection và ingestion lag.

### 15.5. Alert time và incident start time

Alert bắt đầu lúc `09:15` có thể do monitor cần 5 phút liên tục vượt threshold; root event bắt đầu `09:10`. Một SLO burn-rate alert đánh giá window, không phải exact packet failure onset. Bàn giao phải tách **first bad event, detection/alert, diagnosis, mitigation, recovery**.

## 16. Metrics có windows: không lấy điểm trên biểu đồ làm packet timestamp

### 16.1. Counter, gauge và histogram khác nhau

- **Counter** tích lũy sự kiện, thường chỉ có timestamp lúc scrape/export, có reset khi process restart.
- **Gauge** phản ánh giá trị tại sampling/aggregation time, không ghi mỗi request.
- **Histogram** hoặc distribution tổng hợp latencies vào buckets theo period; p95/p99 là giá trị thống kê, không là timestamp của một request riêng.
- Cloud monitoring thường có bucket 1 phút/5 phút và ingestion delay; một điểm trên biểu đồ có thể là trung bình/tổng/min/max cả window.

### 16.2. Ví dụ sai lầm khi ghép chart với log

```text
Java log: 02:10:04.120Z   request timeout
Proxy log: 02:10:04.130Z  upstream reset
Metric point: 02:11:00Z  5xx_count=12 over [02:10:00, 02:11:00)
```

Metric ở `02:11` có thể là kết quả của **phút trước**, không có nghĩa 12 lỗi xảy ra đúng 02:11. Cần schema aggregation timestamp là start/end/center of bucket, sampling periods và query alignment.

### 16.3. PromQL và scrape interval

Trong Prometheus, query như:

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
```

trả rate ước tính qua cửa sổ 5 phút dựa trên samples, có xử lý counter resets/extrapolation theo Prometheus. Nó **không xác định millisecond nào request lỗi**. Lịch scrape, target clock, remote-write lag, staleness và dashboard step ảnh hưởng quan sát.

### 16.4. Không dùng request_id làm metric label

`request_id`/`trace_id` có cardinality rất cao, gây tăng series và tốn storage/CPU. Giữ chúng trong **logs/traces**, còn metrics dùng route template, status class, service, region/zone và những dimensions có kiểm soát. Correlate bằng exemplar/trace references nếu hệ thống hỗ trợ, không biến monitoring thành kho per-request metrics.

### 16.5. Metrics và clocks của collector

Một exporter có thể timestamp sample theo target host hoặc monitoring server tùy protocol/setting; khi target host clock lệch, hệ thống scrape có thể dùng server-side receive time, hoặc ingest timestamp khác. Phải xác minh semantics của **pipeline thực tế** trước khi dùng “Prometheus time trông đúng” như chứng nhận target NTP sync.

## 17. Đọc thứ tự DNS, TCP, TLS và HTTP không bị clock đánh lừa

### 17.1. Giai đoạn mạng phải được định nghĩa

```text
Client operation:
  DNS query -> DNS response -> TCP SYN -> SYN/ACK -> ACK
    -> TLS ClientHello -> TLS negotiation
    -> HTTP request bytes -> backend processing -> HTTP response
```

Không phải call nào cũng có các giai đoạn mới: DNS có thể cache, pooled TCP/TLS connection có thể reuse, HTTP/2 multiplex streams, QUIC/HTTP3 dùng UDP và handshake khác. **Vắng SYN trong capture của một HTTP request không tự là lỗi**, có thể socket đã mở trước.

### 17.2. Cùng một capture, elapsed thường dễ tin hơn hai captures

Nếu client PCAP có SYN tại `02:10:04.000Z` và SYN/ACK tại `02:10:04.040Z` trên **cùng host clock**, khoảng 40 ms là TCP handshake timing quan sát ở client (bao gồm path/server response), thường ít bị **cross-host offset** hơn phép trừ client SYN time với server SYN receive time. Tuy vậy capture timestamping/offload/jitter vẫn cần xét và 40 ms không luôn là application RTT.

### 17.3. Connect timeout vs network latency vs clock skew

Một `java.net.ConnectException`/`HttpConnectTimeoutException` báo không thiết lập được socket trong thời hạn; để biết mất ở đâu cần client SYN, server-side SYN/SYN-ACK và network policy. Không suy “mất 3 giây trong mạng” từ duration Java nếu call đã queue 2 giây chờ pool, trừ khi instrumentation xác định rõ stage.

### 17.4. TLS handshake failure và thời gian trước HTTP log

TLS handshake fail trước khi HTTP/1.1 request hoặc HTTP/2 stream được thiết lập có thể khiến Java Servlet filter không có log request ID; đây không phải “log mất vì clock skew”. Kiểm TLS listener/proxy logs, SNI/SAN/CA, ALPN/handshake timeline ở đúng leg, và response source.

### 17.5. HTTP 504 của gateway và backend 200 ở thời điểm sau

```text
T0: gateway forwards request
T1: backend receives and starts processing
T3: gateway upstream deadline expires -> HTTP 504 to client
T4: backend finishes and logs HTTP 200
```

Khi timeouts khác nhau, **gateway 504 và backend 200 không mâu thuẫn**. Cần ghép trusted request/trace IDs, attempts, monotonic durations và cancellation behavior; đừng “hiệu chỉnh clock” cho backend log 200 xuất hiện trước 504 chỉ để timeline đẹp.

### 17.6. Retry làm một operation có nhiều sự kiện nhận

Java client hoặc proxy có thể tự retry. Một logical request ID `req-42` đi tới backend A lúc T1 rồi backend B lúc T2. Chênh timestamps không nhất thiết do clock drift; đây có thể là **hai physical attempts**. Gắn `attempt` và upstream target/connection ID, kiểm idempotency trước khi gửi lại POST.

## 18. Khoảng tin cậy của event time và cách so sánh an toàn

### 18.1. Định nghĩa khoảng khả dĩ

Giả sử raw timestamp của host H là `E_H` và offset định nghĩa là **host clock minus UTC**. Ta có ước lượng offset `o_H` cùng bound uncertainty `u_H`. Khi ấy:

```text
Estimated corrected UTC = E_H - o_H

Earliest plausible UTC = E_H - o_H - u_H
Latest plausible UTC   = E_H - o_H + u_H

Event interval I_H = [E_H - o_H - u_H, E_H - o_H + u_H]
```

`u_H` trong công thức phải gồm **sai số clock estimate + timestamping error quan trọng**, không chỉ precision format. Nếu bounds là những giá trị xác suất (ví dụ 95%) chứ không phải giới hạn cứng, không được dùng kết luận “chắc chắn” theo nghĩa toán học ngoài mức tin cậy đã khai báo.

### 18.2. Ví dụ sự kiện tưởng đảo thứ tự đã được hiệu chỉnh

Giả định:

```text
Client:
  raw event = 02:10:04.350Z
  offset estimate = +300 ms
  uncertainty = +/-20 ms
  corrected interval = [02:10:04.030Z, 02:10:04.070Z]

Gateway:
  raw event = 02:10:04.115Z
  offset estimate = -20 ms
  uncertainty = +/-10 ms
  corrected interval = [02:10:04.125Z, 02:10:04.145Z]
```

Kết quả:

- Raw log làm gateway `02:10:04.115Z` sớm hơn client `02:10:04.350Z`.
- Sau hiệu chỉnh, event client nằm **trước** gateway theo cả hai khoảng.
- Độ trễ từ event client đến event gateway theo các khoảng mô hình nằm giữa **55 ms và 115 ms**, nếu hai events đúng ranh giới send/receive và bounds đã bảo vệ được.

Không gọi giá trị trung tâm 85 ms là “network one-way latency” nếu client log trước serialization, gateway log sau TLS/HTTP parsing hoặc clock uncertainties chưa được kiểm.

### 18.3. So interval, không chỉ so số giữa

Với event A có khoảng `[A_min, A_max]`, B có `[B_min, B_max]`:

- Nếu `A_max < B_min`, có thể nói **A xảy ra trước B** theo bounds đáng tin.
- Nếu `B_max < A_min`, B xảy ra trước A.
- Nếu hai khoảng giao nhau, **thứ tự không xác định chỉ từ timestamps**; cần causal info/clock quality tốt hơn.

Ví dụ A `[100,140] ms` và B `[130,170] ms` chồng lên `130–140 ms`: không kết luận A trước B chỉ vì timestamp center A nhỏ hơn B.

### 18.4. Chênh thời gian giữa hai events có khoảng

Khi A và B có khoảng đã hiệu chỉnh:

```text
Minimum possible (B - A) = B_min - A_max
Maximum possible (B - A) = B_max - A_min
```

Nếu minimum âm và maximum dương, thứ tự từ time bounds còn mơ hồ. Nếu đã biết A gây ra B theo giao thức, causal order có thể giúp bác bỏ clock assumptions hoặc thu hẹp khả năng, **nhưng không tự làm đo network latency chính xác hơn**.

### 18.5. Khi offset biến động trong incident window

Không lấy một `chronyc tracking Last offset` đo 2 giờ sau rồi giả sử đó là offset của mọi packet. Nếu có samples trước/sau, nội suy chỉ khi clock source/sync stable và bound drift hợp lý. Nếu có NTP step, VM suspend/migration hoặc mất sync, **đánh dấu khoảng thời gian không thể hiệu chỉnh tin cậy** thay vì dựng đường thẳng giả.

### 18.6. Sai số nên đủ nhỏ so với hiện tượng

Để phân biệt một timeout 5 giây, clock uncertainty ±100 ms có thể vẫn hữu dụng. Để kết luận packet one-way 2 ms, cùng uncertainty ±100 ms là quá lớn. Thiết kế mức đồng bộ/quan sát theo **latency scale và SLO cần đo**, không cố đo microsecond từ logs ứng dụng với clock accuracy không rõ.

## 19. Bảng ghép nhiều nguồn trên timeline chuẩn

### 19.1. Lược đồ correlation tối thiểu

```text
source              : client JVM / gateway / backend / PCAP / collector
raw_timestamp       : raw value from source
time_format         : RFC3339 with offset / epoch-ms / local/unknown
utc_time            : normalized instant if unambiguous
clock_domain        : host/node/NIC/provider time source
offset_bound        : offset estimate and uncertainty at event time
event_semantics     : request_begin / tcp_syn_seen / handler_end / ingest
service/instance    : workload identity + node/zone
request_id/trace_id : trusted correlation IDs if available
attempt/stream      : logical call vs retries/HTTP2 stream
5_tuple             : effective IP:port/protocol at capture point
evidence_quality    : observed, inferred, sampled, missing, ambiguous
```

### 19.2. Một request có nhiều timelines

Một request có thể có:

1. **Logical timeline:** client request ID, retries, spans, backend handler.
2. **Socket timeline:** DNS resolution, TCP connect/reuse, TLS handshake, FIN/RST, retransmission.
3. **Collector timeline:** logs emitted, batched, ingested và indexed.
4. **Control timeline:** LB/backend health transitions, route/endpoint changes, DNS cutovers.

Đừng trộn timeline control state (Ví dụ route updated 02:10:00) với time một request ở data plane như chúng là cùng packet; cần link qua generation/version/target selection.

### 19.3. Gắn đúng tính chất response status

HTTP `502`/`503`/`504` có thể phát ở LB/proxy hoặc app. Thời điểm gateway log request complete sau backend log handler complete là **bình thường**, nhưng nếu gateway 504 trước backend 200 cũng có thể là timeout. Chỉ timestamp không đủ; cần `upstream_status`, response flags, backend request ID và source-specific events.

### 19.4. Khi client, gateway và backend không có chung request ID

Có thể ghép gián tiếp bằng trace propagation, gateway mapping IDs, method/Host/path template, selected upstream, connection logs, bounded time window và tuple/NAT mapping. Nếu có 30 candidates trong window, ghi rõ **không thể xác định duy nhất**; tăng telemetry trong canary được owner duyệt, không tự chọn một event ngẫu nhiên.

## 20. Độ tin cậy của bằng chứng và bảo vệ dữ liệu

### 20.1. Từ nguồn ít xâm lấn đến nguồn nhạy cảm

Ưu tiên:

1. Existing structured logs có timestamp UTC/ID/route/status.
2. Existing time-sync metrics và NTP/chrony/w32tm status.
3. Existing trace spans, gateway flow/access logs và network policy telemetry.
4. Read-only socket metadata và targeted PCAP từ điểm có quyền.
5. Tăng logging/trace sampling/packet capture hoặc clock instrumentation **theo approval có giới hạn**.

Không bật full TLS keylog, body logging hoặc thu private keys chỉ để kiểm clock skew.

### 20.2. Time correlation có nguy cơ lộ dữ liệu

Raw URL paths, query strings, Authorization/Cookie, user IP, tenant IDs, traces, PCAP plaintext và host inventory có thể chứa PII/credentials. Ghi route template và random request ID, bỏ sensitive headers, bảo vệ ACL/retention, chỉ lưu window cần. `trace_id` không là secret nhưng có thể được dùng để tìm metadata nhạy cảm trong hệ thống observability; không dùng như quyền truy cập.

### 20.3. Không dùng logs để chỉnh clock production ngay lập tức

Nếu nghi node lệch 2 giây, **không** chạy `date -s`/`chronyc makestep`/restart NTP khi incident chưa có owner/plan; thay clock có thể gây lỗi TLS cert validity, Kerberos, cache TTL, cron, distributed locks và phá timeline đang thu. Ghi bằng chứng trước, báo platform time-sync owner, lên phương án có ảnh hưởng/rollback.

### 20.4. Độ tin cậy của evidence âm

“Không thấy packet”, “không có span”, “không có log” chỉ hữu dụng khi biết capture đúng interface/filter, collector không drop, tracing sampled đúng, timezone/time window đủ, và logging có coverage. Một khoảng trống có thể là **lỗi observability**, không tự chứng minh network drop.

## 21. Runbook 16 bước: chuẩn hóa thời gian trước khi khoanh vùng mạng

### Bước 1 — Chọn một triệu chứng có thời điểm và request identity

Ghi client network, app/Pod/VM, hostname, resolved IP, phương thức/route, exception hoặc HTTP/gRPC status, `request_id/trace_id` nếu có, và timestamp gốc **kèm timezone**. Không bắt đầu từ một biểu đồ tổng “5xx tăng hôm qua” thiếu zone/time.

### Bước 2 — Vẽ các hop có thể gắn clock

Client JVM → resolver → LB/gateway → mesh/proxy → backend JVM → database/remote API, cùng log collector, tracer và PCAP points. Mỗi hop có clock domain nào? Container và sidecar trên cùng node hay khác node?

### Bước 3 — Ghi semantics của từng timestamp

`request_begin`, `response_complete`, `tcp_syn_captured`, `backend_handler_end` hay `log_ingested`? Không so thời gian của hai giai đoạn khác nhau rồi gọi chênh đó là network latency.

### Bước 4 — Chuẩn hóa timezone và epoch unit

Parse RFC3339 có `Z`/offset, giữ raw; local timestamps cần source timezone và DST fold; Unix epoch cần seconds/ms/us/ns schema. Nếu không rõ, đánh dấu ambiguous, không tự thêm `Z`.

### Bước 5 — Xác minh clock source và chất lượng đồng bộ

Trên Linux dùng `chronyc tracking/sources`, `timedatectl`; trên Windows dùng `w32tm /query`; với VMs/K8s lấy metrics theo node qua owner. Ghi selected source, offset, uncertainty/root dispersion, last sync và step/holdover events.

### Bước 6 — Ghi clock offset theo cùng sign convention

Định nghĩa `o = host wall - UTC`. Nêu tool/định nghĩa dấu; đo gần incident window nhất có thể. Nếu chỉ có sample muộn, ghi giới hạn và ước lượng drift, không sửa timeline như thể offset cố định.

### Bước 7 — Tạo normalized event records

Giữ `raw_time`, `utc_time`, `source`, `clock_domain`, `event_semantics`, `precision`, `offset_estimate`, `uncertainty_bound` và ID/attempt/source. Không discard raw time.

### Bước 8 — Xây khoảng thời gian khả dĩ

`I = [E-o-u, E-o+u]`. Với clock metadata không đầy đủ, ước lượng conservative hoặc ghi “unbounded/unknown”; đừng báo một one-way delay giả với 6 số lẻ.

### Bước 9 — Dùng causal order để kiểm consistency

Từ trace parent-child, TCP SYN/SYN-ACK, HTTP request/response và queue producer→consumer relationships, kiểm xem chronology sau hiệu chỉnh có phù hợp. Một mâu thuẫn có thể do clock, ID mapping, retry hoặc timestamp semantics.

### Bước 10 — Tách event-time vs ingestion/metrics time

Kiểm log agent backlog, collector export retries, trace sampling, metrics window aggregation và alert evaluation lag. Không gán lỗi network khi chỉ thấy log đến muộn.

### Bước 11 — Ghép request ID và retries

Trusted IDs, attempt number, target/upstream, HTTP/2 stream/connection ID và NAT mappings. Một request có thể nhiều attempts và nhiều TCP sockets, một socket có nhiều requests.

### Bước 12 — Chọn phép đo network nhỏ nhất cần thiết

DNS query/reply, client-side TCP handshake, TLS/HTTP logs, gateway/backend response flags, flow logs, packet capture đúng netns/interface; tránh full packet payload và restart/time-source changes.

### Bước 13 — Kiểm timestamp source và quality của PCAP

Kernel/NIC, capture path, time zone rendering, snaplen/drops/offloading, epoch precision và clock sync giữa hai capture hosts. Không dùng `frame.time_epoch` của PCAP như UTC chuẩn nếu host clock chưa được đánh giá.

### Bước 14 — Viết giả thuyết bác bỏ được

Ví dụ “Client clock +300 ms gây gateway log trước client”: dự đoán time-source metrics có offset cùng chiều, timestamps sau hiệu chỉnh đảo lại hợp lý, duration ở từng host nhất quán. Nếu clocks trong ±2 ms mà chênh 235 ms vẫn tồn tại, kiểm ID/stage/source khác.

### Bước 15 — Chốt Observed / Inferred / Unknown

**Observed:** chuỗi thời gian/log nguyên gốc, NTP status, PCAP flags và trace links thực có. **Inferred:** khoảng khả dĩ/correlation hypotheses. **Unknown:** packet/hop/clock offset chưa đo. Không dùng “confirmed” nếu bounds/ID không đủ.

### Bước 16 — Đề xuất sửa qua đúng owner và xác minh

Nếu nguyên nhân là time sync, báo platform owner với bằng chứng offset/last sync, impact trên TLS/Kerberos/metrics. Nếu network timeout thật, sửa đúng DNS/TCP/TLS/HTTP/backends theo change process. Sau thay đổi, kiểm clock quality, timelines, user-visible outcomes, error rates và negative cases. Không đổi NTP config chỉ để biểu đồ trông thẳng hàng.

## 22. Mười hai tình huống chẩn đoán có phản chứng

### Tình huống A — UTC và ICT bị gọi nhầm là 7 giờ clock skew

**Triệu chứng:** Java log ghi `09:10:04+07:00`, gateway ghi `02:10:04Z`. Ticket mô tả “gateway sớm hơn ứng dụng 7 giờ” và yêu cầu sửa NTP.

**Giả thuyết:** Hai mốc cùng instant, chỉ khác múi giờ hiển thị.

**Phép kiểm:** Convert ISO 8601 có offset thành UTC, so cùng request ID và stage. Kiểm parser có giữ offset không, không tự gắn `Z` cho local string.

**Phản chứng:** Nếu sau convert vẫn lệch nhiều giây/phút và stage tương đồng, cần xem clock offset, log buffering hoặc retry.

**Hướng xử lý:** Thống nhất UTC format và schema; không chỉnh host clock để chữa timezone presentation.

### Tình huống B — DST làm log New York có hai lần 01:30

**Triệu chứng:** Ngày 1/11/2026, ứng dụng ở `America/New_York` có hai record `01:30:00`. Một SIEM xem record là duplicate và xóa một dòng.

**Giả thuyết:** DST fall-back tạo **hai instants khác nhau cùng local time** (offset `-04:00` và `-05:00`), không phải log duplicated.

**Phép kiểm:** Lấy raw offset nếu có, JVM/timezone logger config và epoch event timestamps; xác định first/second occurrence. So request IDs và monotonic durations nếu có.

**Phản chứng:** Nếu cả hai record đều có cùng epoch instant, same ID/sequence và collector retry, có thể là duplicate ingestion thật.

**Hướng xử lý:** Không drop log chỉ theo local timestamp; cần UTC+offset hoặc epoch và unique event ID.

### Tình huống C — Syslog ở thời điểm giao thừa thiếu năm

**Triệu chứng:** Log network appliance ghi `Jan 1 00:00:05`, collector nhận vào `2027-01-01T00:05Z` nhưng syslog file chứa backlog từ năm 2026. Tất cả events bị đẩy vào year 2027.

**Giả thuyết:** Parser suy năm theo collector/ingestion time thay vì source event year, làm chronology giả.

**Phép kiểm:** Kiểm raw syslog, device timezone, source file rotation, ingestion delay, neighboring messages, sequence IDs và provisioning metadata.

**Phản chứng:** Nếu thiết bị xác nhận boot/source wall clock đúng năm 2027 và không có backlog, lỗi parse năm chưa được chứng minh.

**Hướng xử lý:** Áp schema timestamp có năm/offset ở source hoặc parser có policy xử lý ambiguity; không tự sửa hàng loạt dữ liệu gốc.

### Tình huống D — Chrony báo synchronized nhưng root dispersion lớn

**Triệu chứng:** Một VM `NTPSynchronized=yes` nhưng chrony mất reliable source lâu, `Root dispersion` tăng; proxy/client timestamps lệch ~500 ms.

**Giả thuyết:** Host ở holdover hoặc quality kém, boolean sync state chưa phản ánh bound đủ nhỏ để đo latency.

**Phép kiểm:** `chronyc tracking`, selected source, last update, root delay/dispersion, offset history, chrony logs; so với host khác có clock health và gắn uncertainty.

**Phản chứng:** Nếu đo hai đồng hồ độc lập thấy offsets dưới 1 ms trong incident window, cần kiểm timezone/ID/stage/collector hơn là quy chrony.

**Hướng xử lý:** Time-sync/platform owner kiểm source reachability/clock discipline; không tự `makestep` production.

### Tình huống E — NTP step làm timeout duration tính bằng wall clock âm

**Triệu chứng:** Ứng dụng Java tính `endEpochMillis - startEpochMillis = -1800 ms` dù request thực mất khoảng 2 giây, đúng lúc host có NTP clock step backward.

**Giả thuyết:** Wall clock bị điều chỉnh lùi trong interval, làm duration âm.

**Phép kiểm:** Chrony/W32Time/system time-change events, Java logs start/end và cùng process `nanoTime` durations. Xác nhận timestamp semantics của app code.

**Phản chứng:** Nếu wall clock không step và monotonic duration cũng âm do overflow/bug/data corruption, không quy NTP cho chắc.

**Hướng xử lý:** Dùng monotonic timer đo elapsed, giữ UTC wall time để correlate; giao clock correction cho platform owner.

### Tình huống F — Hai PCAP báo packet “đến trước lúc gửi”

**Triệu chứng:** Capture A thấy TCP SYN tại `02:10:04.350Z`, capture B thấy SYN tại `02:10:04.115Z` và kỹ sư kết luận thiết bị B làm packet đảo thời gian.

**Giả thuyết:** Host A nhanh +300 ms, host B chậm -20 ms. Sau hiệu chỉnh, SYN ở A trước B; không có âm propagation.

**Phép kiểm:** Clock offsets đo trong incident, capture timestamp source, BPF/netns, same TCP seq/5-tuple/NAT mapping, uncertainty, timestamps after correction.

**Phản chứng:** Nếu A/B clocks đồng bộ tốt nhưng packet IDs khác hoặc A capture trên reply path, chúng không phải cùng SYN; không thể sửa bằng offset.

**Hướng xử lý:** Dựng match packet có provenance, ghi confidence; không thay route/MTU vì một timestamp âm.

### Tình huống G — Trace child span xuất hiện trước parent span

**Triệu chứng:** UI hiển thị backend span bắt đầu 200 ms trước client span. Trace ID được propagate đúng.

**Giả thuyết:** Client/backend clocks lệch hoặc trace start semantics khác; viewer sorting/correction có thể khác raw data.

**Phép kiểm:** Raw span times, source host clock metrics, event type, SDK duration semantics, parent/child IDs và sampling. So local monotonic elapsed.

**Phản chứng:** Nếu clocks tốt và raw spans thuộc retry khác, correlation phải tách attempts thay vì điều chỉnh clock.

**Hướng xử lý:** Sửa time sync hoặc trace propagation/instrumentation đúng owner; không dịch span thủ công rồi ghi nó là measured.

### Tình huống H — NTP network path bất đối xứng tạo offset bias

**Triệu chứng:** Kỹ sư dùng một bốn timestamp sample để khẳng định two-host clock offset 100 ms với accuracy 1 µs; nhưng đường đi qua VPN/NAT có queue khác hai chiều.

**Giả thuyết:** NTP offset estimation dựa vào giả định delay đối xứng và timestamp quality, nên one sample không đủ độ tin cậy như được quảng cáo.

**Phép kiểm:** Tính theta/delta, quan sát nhiều samples, source quality/jitter/root delay/dispersion, topology symmetry, time-source configuration. Ghi bound bảo thủ.

**Phản chứng:** Với PTP/hardware timestamp và calibration được chứng minh, có thể đạt uncertainty nhỏ hơn; không mặc định phương pháp kém với mọi deployment.

**Hướng xử lý:** Dùng nguồn time sync phù hợp SLO và quan sát đủ, không tuyên bố one-way latency chính xác từ giả định một chiều.

### Tình huống I — Collector backlog làm log trông đến muộn năm phút

**Triệu chứng:** Java logs có event_time `02:10:00Z` nhưng ingest_time `02:15:00Z`; dashboard mặc định hiển thị ingest time, trong khi PCAP lúc 02:10 có traffic.

**Giả thuyết:** Async log shipping/backpressure/collector retry tạo độ trễ quan sát, không phải gói tin ứng dụng mất năm phút trong mạng.

**Phép kiểm:** Raw event timestamp, source log time, collector queue/export failures, collector ingestion timestamps và metrics pipeline availability. Kiểm event source ID có đúng flow không.

**Phản chứng:** Nếu server logs không hề được ghi lúc 02:10 mà application itself queue work tới 02:15, đây có thể là app-level queue delay, không đơn thuần ingestion lag.

**Hướng xử lý:** Observability owner giải quyết backlog/alert timing; không tăng TCP timeout 5 phút theo dashboard.

### Tình huống J — Điểm metrics tại 02:11 bị hiểu là request 02:11

**Triệu chứng:** Cloud chart `5xx_count=12` ở 02:11, log ứng dụng lỗi tại 02:10:04; các nhóm nghi có hai đợt lỗi khác nhau.

**Giả thuyết:** Điểm metric đại diện bucket `[02:10:00,02:11:00)` theo aggregation semantics, không là event 02:11 chính xác.

**Phép kiểm:** Provider metric period/alignment, timezone, query window, aggregation method, actual request timestamps trong access logs.

**Phản chứng:** Nếu metric là per-event timestamp và log xác nhận 12 lỗi mới tại 02:11, không gộp hai đợt chỉ theo giả định rollup.

**Hướng xử lý:** Ghi rõ bucket boundary, display timezone và aggregation type trong incident.

### Tình huống K — Node Kubernetes lệch giờ gây lỗi certificate/JWT

**Triệu chứng:** Một nhóm Pods trên node B gặp `certificate not yet valid` hoặc JWT `nbf`/`exp` validation errors, node A cùng app version hoạt động.

**Giả thuyết:** Node B clock offset vượt ngưỡng chấp nhận, làm security validation thất bại; không phải L7 routing luôn sai.

**Phép kiểm:** Node placement, host time-sync status/source, peer certificates (metadata), token validity claim **không log token value**, server logs và NTP/chrony history.

**Phản chứng:** Nếu node clocks đồng bộ trong bound và certificate SAN/issuer/trust sai độc lập, clock không phải root cause; cần PKI/application owner.

**Hướng xử lý:** Time-sync/platform + PKI owners; không vô hiệu certificate/exp verification để “test”.

### Tình huống L — Leap smear vs unsmeared time làm hai nguồn lệch có quy luật

**Triệu chứng:** Trong cửa sổ leap event (tình huống giả định), một fleet dùng provider time service với smear, fleet khác dùng nguồn không smear; clock offsets giữa fleets thay đổi từ từ rồi trở lại bình thường.

**Giả thuyết:** Các nguồn có chính sách leap handling khác nhau, không chỉ một host oscillator hỏng.

**Phép kiểm:** Cấu hình time source/leap policy, offset time series, NTP/PTP peer status, múi giờ/UTC handling; so nhiều hosts thay vì một timestamp.

**Phản chứng:** Nếu không có leap event liên quan hoặc source policies giống nhau và chỉ một node drift, cần xem local clocksource/NTP failure.

**Hướng xử lý:** Standardize approved time-source policy và đánh giá ứng dụng nhạy cảm; không chủ động chạy leap smear/step ở production để kiểm thử.

## 23. Ma trận quyết định: thấy thời gian lệch thì kiểm gì trước?

| Dấu hiệu | Giả thuyết ưu tiên | Kiểm chứng hẹp | Không vội làm |
|---|---|---|---|
| Lệch đúng số giờ tròn | UTC/local offset hoặc DST | Parse raw ISO/offset/IANA zone | Chỉnh NTP |
| Lệch ~ms tới giây giữa hosts | Clock offset/step/drift | Chrony/W32Time, uncertainty | Sửa network route |
| Một host trong node group khác biệt | Node time source/VM issue | Node placements, time sync history | Restart toàn fleet |
| Log event đúng, ingest muộn | Collector backlog/retries | Event vs ingest, agent metrics | Nâng app timeout |
| Trace child start trước parent | Clock domains/trace semantics | Raw spans, offset, causal links | Chỉnh raw trace |
| PCAP receiver time trước sender | Clock skew/capture source | Two-host clock + packet match | Gán packet loss |
| Timestamps có nanoseconds, latency âm | Format vượt accuracy hoặc wall step | Clock quality, same-host monotonic | Khẳng định ns RTT |
| Syslog thiếu năm/zone | Parser ambiguity | Raw log/source config | Ép year/UTC hàng loạt |
| Error code tăng nhưng chart lệch phút | Metric window alignment | Aggregation/bucket timestamp | Tạo incident mới |
| Cert/JWT chỉ lỗi trên node B | Node clock hoặc trust config | NTP status + cert metadata | Tắt validation |
| HTTPS 504, backend 200 sau | Deadline/late work/retry | Per-hop logs, attempts, durations | Đổi time zone |
| Không thấy packet/log | Filter/sampling/ingestion gaps | Coverage và capture point | Kết luận packet absent |

## 24. Bốn bài thực hành có phép tính và mẫu Java

### 24.1. Bài A — Java 17+ normalize các timestamp có offset

**Đề bài:** Một ứng dụng Java ghi local ICT, một gateway ghi UTC, một backend New York ghi offset `-05:00`. Hãy chuyển chúng thành `Instant` trên cùng trục thời gian. Không được coi `LocalDateTime` không có offset là instant.

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.LocalDateTime;
import java.util.List;

public class NormalizeTimeDemo {
    public static void main(String[] args) {
        Instant javaUtc = OffsetDateTime.parse(
            "2026-12-08T09:10:04.120+07:00"
        ).toInstant();

        Instant gatewayUtc = Instant.parse(
            "2026-12-08T02:10:04.125Z"
        );

        Instant backendUtc = OffsetDateTime.parse(
            "2026-12-07T21:10:04.135-05:00"
        ).toInstant();

        System.out.println("Java    : " + javaUtc);
        System.out.println("Gateway : " + gatewayUtc);
        System.out.println("Backend : " + backendUtc);

        // Example of an ambiguous local time during DST fall-back.
        ZoneId ny = ZoneId.of("America/New_York");
        LocalDateTime ambiguous = LocalDateTime.parse(
            "2026-11-01T01:30:00"
        );
        List<ZoneOffset> candidateOffsets =
            ny.getRules().getValidOffsets(ambiguous);

        System.out.println("Candidate offsets: " + candidateOffsets);

        // Do NOT silently pick one if zero/multiple offsets exist.
        if (candidateOffsets.size() != 1) {
            System.out.println("Ambiguous or nonexistent local time");
        } else {
            Instant uniqueInstant =
                ambiguous.atOffset(candidateOffsets.get(0)).toInstant();
            System.out.println("Unique instant: " + uniqueInstant);
        }
    }
}
```

**Đọc kết quả:**

- Java instant: `02:10:04.120Z`.
- Gateway instant: `02:10:04.125Z`, sau Java 5 ms **trên timestamps được báo**.
- Backend instant: `02:10:04.135Z`, sau gateway 10 ms trên timestamps.
- New York `01:30` trong DST overlap có hai candidate offsets; đoạn mã **không tự chọn** một trong hai.
- Không tuyên bố one-way network latency 5 hoặc 10 ms trước khi biết clock errors và event semantics.

**Phép kiểm phản chứng:** Nếu source backend chỉ có `"2026-12-07 21:10:04"` không offset, mẫu trên không parse được theo `OffsetDateTime`; cần zone/offset gốc từ source. Không “thêm -05:00” cho mọi ngày trong năm vì DST.

### 24.2. Bài B — NTP four-timestamp và uncertainty

**Dữ liệu bài tập:**

```text
NTP exchange:
  T1(client send)   = 1000ms
  T2(server receive)= 1120ms
  T3(server send)   = 1130ms
  T4(client receive)= 1050ms

Candidate app events:
  JVM raw time:     02:10:04.350Z
  Gateway raw time: 02:10:04.115Z

Independent clock estimates:
  JVM offset(host minus UTC)     +300ms, bound +/-20ms
  Gateway offset(host minus UTC)  -20ms, bound +/-10ms
```

**Bước 1 — NTP:** Tính `theta = ((1120-1000)+(1130-1050))/2 = +100 ms`, `delta = (1050-1000)-(1130-1120) = 40 ms`. Server clock được ước lượng nhanh hơn client khoảng 100 ms nếu đường đi đối xứng.

**Bước 2 — Chuẩn hóa hai app events:** JVM corrected midpoint `.350-.300=.050`; gateway corrected midpoint `.115-(-.020)=.135`.

**Bước 3 — Tạo khoảng:** JVM `[.030,.070]` và gateway `[.125,.145]` trong giây `02:10:04`.

**Bước 4 — Đánh giá thứ tự:** JVM chắc trước gateway **trong mô hình bounds đã cho**, vì `.070 < .125`. Chênh có thể trong khoảng **55–115 ms**, không phải -235 ms như raw timestamps.

**Giới hạn:** NTP theta và clock estimates trong bài là **hai dữ liệu bài tập độc lập**, không lấy theta=100ms rồi áp nó trực tiếp cho JVM hoặc gateway trừ khi chúng là đúng hai clock domains của NTP exchange. Đây là chỗ rất dễ làm sai khi gộp phép đo từ hai server khác.

### 24.3. Bài C — Khi hai khoảng chồng lên nhau

```text
A = [02:10:04.100Z, 02:10:04.160Z]
B = [02:10:04.140Z, 02:10:04.200Z]
```

Ta có:

```text
B_minus_A_min = B_min - A_max = 140 - 160 = -20ms
B_minus_A_max = B_max - A_min = 200 - 100 = +100ms
```

Vì khoảng chênh trải từ âm đến dương, **không xác định thứ tự từ clocks đơn thuần**. Nếu A là “client đã ghi byte request ra socket” và B là “server TCP nhận đúng byte đó”, causal relation cho biết A không thể *thực tế* xảy ra sau B; việc các intervals chồng nhau chỉ cho thấy **time metadata chưa đủ chính xác để đo one-way latency**. Không ép một giá trị trung bình 40 ms rồi gọi là measured latency.

### 24.4. Bài D — Metrics bucket và ingestion delay

**Dữ liệu giả định:**

```text
Java event_time:        02:10:04.120Z
Java ingest_time:       02:10:09.201Z
Cloud metric bucket:    [02:10:00Z, 02:11:00Z)
Metric display label:   02:11:00Z
Client 5xx alert time:  02:12:00Z
```

**Bài toán:** Có bao nhiêu sự kiện xảy ra đúng `02:11:00Z` chỉ từ metric bucket? **Không biết**. Bucket chỉ chứng minh dữ liệu tổng hợp thuộc thời đoạn được chỉ định (giả sử vendor semantics được xác minh). Ingestion lag của Java record là khoảng **5.081 giây**; nó không phải network transit time. Alert trễ 1–2 phút có thể do evaluation window/notification delivery, không nhất thiết root incident bắt đầu tại alert timestamp.

**Phép kiểm:** Đọc event-time logs có request ID, collector queue/export health, bucket alignment/query step, dashboard timezone và alert evaluation configuration. Không tăng app timeout 5 giây vì log được ingest muộn.

## 25. Mẫu biên bản điều tra timeline và clock quality

### 25.1. Ví dụ sự cố mô phỏng

```text
INCIDENT ID            : TIME-CORRELATION-DEMO-007
MODULE / SERVICE       : NETWORK_TROUBLESHOOTING / orders-api
Time window UTC        : 2026-12-08T02:10:00Z..02:11:00Z
Client locale          : Asia/Ho_Chi_Minh (+07:00 at incident date)
Client raw timestamp   : 2026-12-08T09:10:04.350+07:00
Client normalized UTC  : 2026-12-08T02:10:04.350Z
Client clock domain    : node-orders-a/system-wall
Client offset          : +300ms (host minus UTC), bound +/-20ms
Gateway raw timestamp  : 2026-12-08T02:10:04.115Z
Gateway clock domain   : managed-gateway/runtime-clock
Gateway offset         : -20ms (host minus UTC), bound +/-10ms
Clock sample time      : 2026-12-08T02:10:00Z (minh họa)
Client corrected range : [02:10:04.030Z,02:10:04.070Z]
GW corrected range     : [02:10:04.125Z,02:10:04.145Z]
Event semantics        : client send start vs GW request received
Observed ordering      : Raw GW timestamp precedes raw client timestamp
Corrected ordering     : Client interval fully precedes GW interval
Latency range model    : 55ms..115ms between specified event boundaries
NTP status             : To verify source/stratum/root dispersion
Trace / request ID     : req-f83 / trace 4bf... (trusted mapping)
Proxy / NAT            : Source mapping and target not yet verified
PCAP point             : Client host eth0, no server-side PCAP yet
PCAP clock status      : Source/offset and drop statistics not yet verified
Network outcome        : Client HTTP 504; backend may have late HTTP 200
Metric 5xx bucket      : [02:10:00Z,02:11:00Z), not per-request time
Collector lag          : Event-to-ingest approx 5.081s in one source
Observed               : Timestamps from two clocks disagree in raw order
Inferred               : Clock offset explains apparent inversion
Unknown                : Real one-way RTT; NAT/packet match; retries
Next discriminator     : Clock-source history + request/flow IDs
Not performed          : No time change, no NTP restart, no TLS keylog
Owner                  : Platform time-sync / gateway / app teams
Post-fix verification  : Time quality + 5xx + request tracing + SLO
Privacy                : Scoped metadata; no tokens/private keys/PII
```

### 25.2. Checklist trước khi bàn giao

```text
[ ] Raw timestamps retained with original timezone/offset or ambiguity noted
[ ] Epoch seconds/ms/us/ns units explicitly confirmed
[ ] Instant/local-time/DST overlap/gap treated correctly
[ ] Source systems, instances, nodes, region/zone and clock domains mapped
[ ] Event semantics distinguished from ingestion/metric bucket times
[ ] Time sync status/source/last update captured near incident window
[ ] Offset sign convention documented; uncertainty bound and drift considered
[ ] Wall-clock vs monotonic-duration calculations separated
[ ] Trace/request ID trusted, retry attempts/HTTP2 streams distinguished
[ ] Socket 5-tuples mapped per hop with NAT/proxy details and time
[ ] PCAP point, timestamp source/resolution/drops/offload assessed
[ ] Corrected event intervals and justified ordering recorded
[ ] Client, gateway, backend HTTP/gRPC outcomes and timeouts correlated
[ ] Data source quality, sampling, missing events and alternative hypotheses noted
[ ] Security-sensitive fields redacted; ACL and retention set
[ ] Change owner, approval/rollback and end-to-end verification agreed
```

### 25.3. Ba cấp phát biểu

| Mức | Cách nói hợp lệ | Không được nâng cấp thành |
|---|---|---|
| **Observed** | “Raw client/GW timestamps, chrony status và PCAP metadata được ghi như trên.” | “Network tạo negative latency.” |
| **Inferred** | “Offset cùng chiều và đủ lớn giải thích thứ tự đảo; corrected intervals không chồng nhau.” | “Đã đo chính xác 85 ms one-way.” |
| **Confirmed** | “Clock offsets/quality có đo độc lập cùng window, mapped đúng request/packet, chronology và phép thử đối chứng phù hợp.” | “Mọi timeout đều do đồng hồ.” |

### 25.4. Khi thiếu thông tin

Một managed LB có thể không expose its clock offset hoặc packet capture. Khi ấy chỉ có thể nói “gateway timestamp UTC theo log; offset error bound chưa đo”, và xây kết luận dựa trên **request IDs, order relation, client-side elapsed, proxy response flags**. Không bịa clock quality để vẽ time intervals có vẻ chính xác.

## 26. Những ngộ nhận cần loại bỏ khi điều tra thời gian

- **“UTC và giờ Việt Nam lệch 7 giờ nên server clock sai.”** Offset trình bày khác clock offset vật lý.
- **“Một timestamp có Z tức host clock đã chính xác.”** `Z` chỉ mô tả timezone, không chất lượng sync.
- **“ISO 8601 timestamp luôn có timezone.”** Có local date-time thiếu offset; phải có schema rõ.
- **“LocalDateTime là một instant.”** Không thể đặt trên UTC timeline nếu thiếu zone/offset.
- **“Asia/Ho_Chi_Minh và +07:00 có ý nghĩa giống nhau trong mọi năm.”** Zone bao gồm luật lịch sử, offset là giá trị ở một thời điểm.
- **“EST/CST/IST là tên vùng giờ duy nhất.”** Viết tắt mơ hồ; dùng IANA zone/offset.
- **“Chuyển DST làm hệ thống đi ngược thời gian vật lý.”** Local clock display có thể lặp/nhảy; instant UTC vẫn theo trục thời gian.
- **“Giờ New York 01:30 lúc hết DST chỉ có một instant.”** Có hai khả năng offset trong DST overlap.
- **“Lỗi parse DST có thể chữa bằng thêm Z.”** Thêm Z có thể dịch sự kiện sang instant sai.
- **“Epoch 13 chữ số chắc luôn là milliseconds.”** Độ dài chỉ là dấu hiệu; cần hợp đồng đơn vị.
- **“In nanoseconds nghĩa đo chính xác nanoseconds.”** Format/resolution khác accuracy/uncertainty.
- **“Precision cao đồng nghĩa accuracy cao.”** Một clock ổn định có thể lệch +500 ms so với UTC.
- **“Root dispersion bằng đúng clock error thực.”** Nó là chỉ số chất lượng ước lượng, không một chứng nhận tuyệt đối.
- **“chronyc Skew tính bằng ppm là clock offset millisecond.”** Skew theo chrony là bất định tần số, không phải time difference trực tiếp.
- **“NTPSynchronized=yes bảo đảm sai số dưới 1 ms.”** Cần source, offset, jitter, dispersion, last sync.
- **“NTP offset từ một sample là giá trị tuyệt đối không có bias.”** Network asymmetry và timestamps ảnh hưởng.
- **“NTP RTT chia hai cho one-way latency chính xác.”** Chỉ là xấp xỉ với path đối xứng.
- **“Ping RTT là clock skew.”** ICMP RTT và time-source offset đo đại lượng khác.
- **“PTP luôn tốt hơn NTP ở mọi máy cloud.”** Cần hỗ trợ HW timestamp, grandmaster, topology/operation thích hợp.
- **“Clock offset không thay đổi sau khi đo.”** Drift, step, suspend, failover làm quality khác.
- **“Thay đổi timezone sửa được timestamp clock drift.”** Timezone chỉ đổi cách trình bày.
- **“System.nanoTime() là epoch UTC.”** Không; dùng đo elapsed trong phạm vi runtime.
- **“Lấy wall end minus wall start luôn đo duration tốt.”** Clock steps/slew có thể làm âm/sai.
- **“nanoTime có chữ nano là accuracy nanosecond.”** Độ phân giải thực và scheduler vẫn giới hạn.
- **“Trừ timestamps client và server là đo one-way network latency.”** Cần offset/uncertainty và event boundaries.
- **“Hai normalized timestamps chênh 1 ms nghĩa A chắc trước B.”** Nếu bounds rộng/chồng nhau không thể kết luận.
- **“Sắp theo timestamp là sắp theo quan hệ nhân quả.”** Cần trace links/protocol ordering/clock quality.
- **“Một trace có trace_id nghĩa các machines đã synchronized.”** Trace context không điều chỉnh clock.
- **“Trace UI clock-skew-corrected là số đo NTP.”** UI có thể dùng thuật toán suy luận.
- **“Child span trước parent luôn do bug tracing.”** Có thể clock skew hoặc span semantics.
- **“Không có span nghĩa request không đi qua backend.”** Sampling/exporter issues còn.
- **“Event time bằng ingestion time.”** Async queue, retry/shipper delay thường làm khác.
- **“Dashboard metric tại 02:11 là một packet lúc 02:11.”** Có thể đại diện bucket 02:10–02:11.
- **“Log xuất hiện mới là incident mới.”** Collector có thể replay dữ liệu cũ.
- **“Alert time là root event start.”** Có evaluation window và notification delay.
- **“PCAP timestamp là on-wire timestamp tuyệt đối.”** Kernel/NIC/virtualization/mirror timing và clock quality ảnh hưởng.
- **“tcpdump -tttt trên hai máy hiển thị cùng timezone.”** Có thể local timezone khác.
- **“tshark frame.time_epoch chắc có UTC nanosecond accuracy.”** Epoch render không chứng minh sync/hardware accuracy.
- **“PCAP ở receiver sớm hơn sender chứng minh packet bị reorder thời gian.”** Kiểm clock offset và packet match.
- **“tcp.stream giống nhau ở hai files là cùng flow.”** Index cục bộ từng capture.
- **“Capture thiếu SYN chứng minh client không connect.”** Có thể bắt giữa flow hoặc reused socket.
- **“Client HTTP 504 nhưng backend 200 chắc timestamps sai.”** Deadline/retry/late response có thể gây khác.
- **“Không có DNS packet nghĩa Java không resolve.”** Cache hoặc proxy có thể resolve chặng khác.
- **“NTP mất sync nên cứ makestep ngay production.”** Là thay đổi ảnh hưởng ứng dụng và phá hiện trường.
- **“Lấy NTP offset của hôm nay sửa tất cả logs hôm qua.”** Phải kiểm drift/step/last sync theo window.
- **“Một epoch timestamp đẹp có thể thay request_id.”** High concurrency, retries, batching yêu cầu thêm identity.
- **“Để ghép thời gian cần thu full packet body/TLS keys.”** Metadata/logs đủ cho nhiều bài toán, tránh nhạy cảm.
- **“Thêm request_id làm Prometheus label là tiện nhất.”** Cardinality có thể bùng nổ; dùng logs/traces.

## 27. Bài tập tự đánh giá có đáp án

### Bài tập 1 — ICT sang UTC

Một log ghi `2026-12-08T09:10:04.120+07:00`. Hãy xác định UTC instant tương ứng.

**Đáp án:** `2026-12-08T02:10:04.120Z`. Đây là đổi representation, không phải hiệu chỉnh clock skew.

### Bài tập 2 — UTC và -05:00

Backend ghi `2026-12-07T21:10:04.135-05:00`. UTC instant là gì?

**Đáp án:** `2026-12-08T02:10:04.135Z`. Cộng 5 giờ từ offset -05:00, ngày chuyển sang 8/12.

### Bài tập 3 — Timestamp thiếu offset

Một nguồn chỉ có `2026-12-08 09:10:04`. Có thể mặc định UTC ngay không?

**Đáp án:** Không. Cần timestamp schema, source timezone/offset tại incident và DST handling. Nếu không có, đánh dấu ambiguous.

### Bài tập 4 — DST overlap

`2026-11-01 01:30:00` tại `America/New_York` là một instant duy nhất không?

**Đáp án:** Không; có thể thuộc offset `-04:00` hoặc `-05:00` khi DST kết thúc. Cần raw offset/epoch hoặc metadata xác định lần xuất hiện.

### Bài tập 5 — DST gap

`2026-03-08 02:30:00` theo `America/New_York` có hợp lệ như local wall time thực không?

**Đáp án:** Không theo lịch DST được dùng trong năm này; khoảng 02:00–02:59 không tồn tại khi nhảy tới 03:00. Parser cần báo invalid/giải quyết theo policy minh bạch, không im lặng ép instant.

### Bài tập 6 — Nanoseconds và accuracy

Một log in `2026-12-08T02:10:04.123456789Z` nhưng host offset +450 ms. Nó có accuracy nanosecond không?

**Đáp án:** Không. Có 9 chữ số chỉ phản ánh biểu diễn; clock có thể sai 450 ms. Phải đo clock offset/uncertainty.

### Bài tập 7 — Epoch unit

Input timestamp `1796695804123` chưa có schema. Có thể chắc chắn là milliseconds?

**Đáp án:** Không nên khẳng định tuyệt đối chỉ bằng số chữ số. Cần contract seconds/ms/us/ns; nếu provider khai ms thì convert `/1000` để thành seconds.

### Bài tập 8 — Wall clock vs monotonic

Để đo duration một Java HTTP request trong process, nên dùng `Instant.now()` hay `System.nanoTime()`?

**Đáp án:** Dùng `System.nanoTime()` cho elapsed measurement trong cùng runtime; `Instant.now()` để gắn event timestamp UTC/cross-service correlation. Không so `nanoTime` giữa machines.

### Bài tập 9 — Drift rate

Offset máy tăng từ +100 ms lên +136 ms trong 1 giờ, không có step. Drift trung bình gần bao nhiêu ppm?

**Đáp án:** `36 ms / 3600 s = 0.00001 s/s = 10 ppm`. Đây là rate xấp xỉ; NTP slewing có thể làm observed slope không bằng oscillator drift tự do.

### Bài tập 10 — NTP theta

Với `T1=1000ms, T2=1120ms, T3=1130ms, T4=1050ms`, server minus client offset ước lượng là?

**Đáp án:** `((1120-1000)+(1130-1050))/2 = +100ms` khi giả định path delay đối xứng; không có bảo đảm one-sample accuracy.

### Bài tập 11 — NTP delta

Tiếp tục bài 10, round-trip network delay estimate?

**Đáp án:** `(1050-1000)-(1130-1120)=40ms`. Không coi 20ms/chiều là measured one-way delay chắc chắn nếu path bất đối xứng.

### Bài tập 12 — Chronyc Skew

`chronyc tracking` ghi `Skew: 1.5 ppm`. Có thể nói clock lệch UTC 1,5 milliseconds không?

**Đáp án:** Không. Trường `Skew` liên quan sai số ước lượng **tần số**, đơn vị ppm; không phải instantaneous time offset. Đọc thêm System time/Last offset/RMS offset/root dispersion.

### Bài tập 13 — Last sync từ lâu

Một host từng sync tốt nhưng mất time source hai giờ, thời điểm incident trễ hơn phép đo offset hai giờ. Có dùng offset cũ như hằng số không?

**Đáp án:** Không khi chưa có bound drift/holdover. Ghi last sync/source quality và uncertainty tăng; có thể không xác định được ordering mức millisecond.

### Bài tập 14 — Hiệu chỉnh offset có dấu

Client raw `02:10:04.350Z`, offset (host−UTC)=`+300ms`. Corrected midpoint là?

**Đáp án:** `02:10:04.050Z` (raw minus +300 ms). Không cộng vì sẽ làm lệch thêm.

### Bài tập 15 — Offset âm

Gateway raw `02:10:04.115Z`, offset (host−UTC)=`-20ms`. Corrected midpoint?

**Đáp án:** `02:10:04.135Z`, vì `.115 - (-.020) = .135`.

### Bài tập 16 — Khoảng sai số

Client midpoint `.050Z`, bound `±20ms`. Khoảng khả dĩ?

**Đáp án:** `[02:10:04.030Z, 02:10:04.070Z]` theo assumptions.

### Bài tập 17 — Chênh thời gian có bounds

Client interval `[.030,.070]` và gateway interval `[.125,.145]` trong cùng một giây. Khoảng gateway minus client?

**Đáp án:** Min `.125-.070=55ms`, max `.145-.030=115ms`. Client chắc trước gateway nếu bounds đáng tin và timestamps cùng ý nghĩa send/receive.

### Bài tập 18 — Khoảng chồng nhau

A `[100,140]ms`, B `[130,170]ms`. Có đủ để nói A chắc trước B từ timestamps không?

**Đáp án:** Không. Intervals chồng nhau 130–140 ms. Cần causal events, clock quality hoặc phép đo khác.

### Bài tập 19 — PCAP -ttt

`tcpdump -ttt` hiển thị +0.025 giây giữa hai packets trong một PCAP. Có thể diễn giải là 25 ms tương đối không?

**Đáp án:** Có, đó là inter-packet delta theo capture timestamps; nhưng không phải absolute UTC, không phải ứng dụng RTT nếu packets không đúng cặp/clock path.

### Bài tập 20 — PCAP hai máy

Sender PCAP ghi SYN sau receiver PCAP 200 ms. Có kết luận packet tới trước khi gửi không?

**Đáp án:** Không. Kiểm clock offsets, PCAP timestamp source, 5-tuple/NAT, TCP sequence/flags, capture drops và event semantics. Chỉ sau khi clocks và identity đủ mới tính one-way latency.

### Bài tập 21 — Ingestion lag

Log event_time `02:10:04.120Z`, ingest_time `02:10:09.201Z`. Ingest lag?

**Đáp án:** `5.081 giây`. Đây là event-to-ingestion lag, không tự là network packet transit latency.

### Bài tập 22 — Histogram window

Metrics chart hiển thị `5xx=12` tại `02:11:00Z` cho bucket `[02:10:00Z,02:11:00Z)`. Có thể nói 12 requests lỗi đúng 02:11?

**Đáp án:** Không. Các lỗi được tổng hợp trong cả window; muốn timestamp từng request phải xem access logs/traces.

### Bài tập 23 — Client 504, backend 200

Gateway trả HTTP 504 lúc T3, backend log handler 200 lúc T4 cho cùng logical request. Có nhất thiết là clock skew?

**Đáp án:** Không. Gateway deadline có thể hết trước backend hoàn thành; còn retries/late response/connection cancellation. Dùng per-attempt logs, monotonic durations, HTTP status source và clock-corrected ordering.

### Bài tập 24 — Sửa đồng hồ production

Một kỹ sư muốn chạy `chronyc makestep` và đổi JVM timezone đồng thời để timeline hết âm, chưa xác định clock source/offset hoặc timezone thực. Có nên không?

**Đáp án:** Không. Đây là hai thay đổi có thể ảnh hưởng lớn và xóa hiện trường; phân biệt timezone display với clock offset, thu chrony/clock samples và raw logs, đề xuất một sửa đổi có owner/approval/rollback, rồi xác minh request/network outcomes.

## 28. Tổng kết: một trục UTC có sai số, không phải một chuỗi số tuyệt đối

```mermaid
flowchart TD
  A["Nguồn log/trace/PCAP/metrics"] --> B{"Timestamp có offset/epoch unit rõ?"}
  B -->|Không| C["Thu source timezone/DST/schema<br/>hoặc đánh dấu ambiguous"]
  B -->|Có| D["Parse instant UTC<br/>giữ raw timestamp"]
  C --> D
  D --> E["Ghi event semantics + clock domain<br/>event time != ingest time"]
  E --> F["Thu NTP/PTP/clock metadata<br/>offset + drift + uncertainty"]
  F --> G["Tạo event time intervals<br/>[E - o - u, E - o + u]"]
  G --> H{"Intervals đủ tách biệt?"}
  H -->|Không| I["Thứ tự chưa chắc<br/>dùng causal IDs/protocol"]
  H -->|Có| J["Sắp thứ tự với bounded confidence"]
  I --> K["Ghép request/attempt/flow/packet<br/>và phân tích DNS/TCP/TLS/HTTP"]
  J --> K
  K --> L["Observed / Inferred / Unknown<br/>giả thuyết có phản chứng"]
  L --> M["Owner + approved fix + rollback<br/>xác minh end-to-end"]
```

**Sáu ý cần nhớ:**

1. **Timezone offset không phải clock skew.** `09:10+07:00` và `02:10Z` là cùng instant nếu ngày và giây khớp.
2. **Độ phân giải không phải độ chính xác.** Log nanosecond trên host lệch 300 ms không đủ đo RTT microsecond.
3. **Wall clock cho thời điểm, monotonic cho duration cục bộ.** Không trừ hai hosts wall timestamps để khẳng định one-way delay khi chưa có uncertainty.
4. **NTP/PTP là phương pháp ước lượng và điều khiển đồng hồ, không phải chứng nhận thần kỳ.** Đọc offset/sign/source/dispersion/last sync và clock changes.
5. **Event time, trace time, capture time, ingest time và metrics bucket khác nhau.** Xác định stage và source trước khi so.
6. **Tương quan sự kiện cần ID, flow và bounded time.** Không coi một `tcp.stream`, một trace_id hoặc một timestamp được format đẹp là chứng cứ tuyệt đối.

**Kết luận:** Để **chuẩn hóa múi giờ, độ chính xác thời gian và độ lệch đồng hồ** khi chẩn đoán mạng, hãy **giữ timestamp gốc → phân loại timezone/epoch → chuẩn hóa UTC → ghi clock domain và event semantics → đo offset/uncertainty → dựng khoảng thời gian → ghép request ID, TCP/TLS/HTTP và logs theo hop**. Chỉ đưa ra kết luận khi thứ tự và thời lượng được nhiều nguồn chứng cứ độc lập hỗ trợ; **không sửa đồng hồ hoặc cấu hình mạng theo phỏng đoán**.











