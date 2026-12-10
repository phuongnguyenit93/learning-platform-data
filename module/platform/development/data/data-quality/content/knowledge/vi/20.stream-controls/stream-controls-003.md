# Xử lý thời gian sự kiện, thời gian xử lý và mốc chờ dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **event time (thời gian sự kiện)**, **ingestion time (thời gian nhận)** và **processing time (thời gian xử lý)**, kể cả khi sự kiện đến sai thứ tự.
2. Giải thích **watermark/mốc chờ dữ liệu** là tín hiệu về tiến độ event time, không phải bằng chứng tuyệt đối rằng tất cả sự kiện cũ đã đến.
3. Dùng cửa sổ nửa mở `[start,end)`, phân biệt **phát kết quả ban đầu**, **chấp nhận cập nhật muộn** và **cleanup khi hết thời hạn sửa**.
4. Không nhầm **bounded out-of-orderness**, **allowed lateness**, processing lag và source/event-time delay.
5. Thiết kế đường xử lý riêng cho sự kiện đúng hạn, muộn còn được nhận, quá hạn, trùng, sai định dạng, thiếu reference và lỗi evaluator.
6. Thiết kế watermark theo partition/idle source, kiểm soát timestamp tương lai, rollback, retention, replay, early triggers và changelog.
7. Tính tay bộ **17 deliveries** trên ba cửa sổ năm phút, trong đó có **13 events được tính**, hai quá hạn, một sai format và một replay.
8. Dùng **PostgreSQL** để kiểm chứng ranh giới và disposition, đối chiếu amount với reference, đối soát số bản ghi và tổng tiền.
9. Triển khai mô phỏng tương đương bằng **Java 17** với `Instant`, `Duration`, kiểm tra idempotency và watermark không lùi.
10. Xây dựng golden tests, runbook, giám sát và chỉ tiêu sáu chiều **DATA_QUALITY**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

## 1. Vì sao timestamp hợp lệ vẫn có thể tạo báo cáo sai?

Trong chương **Kiểm soát luồng** của module **DATA_QUALITY**, một pipeline có thể nhận:

~~~text
Processing at 10:05:20: event time 10:04:40
Processing at 10:08:00: event time 10:04:00
Processing at 10:10:10: event time 10:04:59
~~~

Cả ba event time đều nằm trong khoảng **[10:00,10:05)**. Nếu nhóm theo processing time, ba giao dịch sẽ bị chia sang các cửa sổ khác nhau. Nếu công bố kết quả event-time window ngay sau đồng hồ máy chạm 10:05 và bỏ hai sự kiện sau, báo cáo sẽ thiếu dữ liệu.

Do đó một stream cần làm rõ:

- **Thời điểm nào** là khóa phân nhóm nghiệp vụ?
- **Nguồn có thể gửi không theo thứ tự** hay không?
- **Chờ đến lúc nào** trước khi phát kết quả ban đầu?
- **Có được cập nhật kết quả đã phát** khi event muộn xuất hiện không?
- **Đâu là giới hạn cuối** của việc cập nhật trong stream?
- **Điều gì xảy ra** với bản muộn sau giới hạn, bản sai định dạng và retry?
- **Khi nào** dữ liệu đủ bằng chứng để công bố cho consumer nhạy cảm?

**Nguyên tắc:** event time quyết định cửa sổ nghiệp vụ; watermark và late policy quyết định lịch phát/cập nhật; processing time mô tả khi pipeline xử lý, không phải mặc nhiên thời gian nghiệp vụ.

### 1.1. Sáu chiều chất lượng trong luồng

| Chiều | Rủi ro | Kiểm soát |
|---|---|---|
| **Completeness** | Event muộn bị bỏ, thiếu source population | Late side output, manifest/reference, đối soát |
| **Validity** | Timestamp không parse được, timezone thiếu, amount sai grammar | Strict parsing, quarantine, domain check |
| **Accuracy** | Gán sai window, amount khác nguồn chuẩn, nhầm bản tạm là cuối | Event-time rules, reference as-of, restatement |
| **Consistency** | Hai pipeline dùng window/timezone/watermark khác nhau | Rule version, common event ID và cutoff |
| **Uniqueness** | Replay làm cộng amount hai lần | Event ID, payload equality, durable dedup |
| **Timeliness** | Chốt sớm mất dữ liệu hoặc chờ quá lâu | Watermark lag, time-to-publish và SLO |

Một window có tổng tiền đúng nhưng công bố trễ vẫn có lỗi **timeliness**. Một window được công bố nhanh nhưng bỏ event muộn có thể vi phạm **completeness/accuracy**.

## 2. Ba loại thời gian phải lưu độc lập

### 2.1. Event time: thời điểm hành vi nghiệp vụ xảy ra

Ví dụ một thanh toán xảy ra `2026-12-09T10:04:00Z`; đây là timestamp để gán vào window giao dịch. Nó thường do producer cung cấp, và có thể sai do clock skew, sử dụng giờ địa phương không offset, dữ liệu được backdate hoặc source correction.

Một chuỗi ISO 8601 parse hợp lệ **không chứng minh thời điểm đó đúng**. Với Critical Data Elements (CDE), có thể cần đối chiếu hệ thống có thẩm quyền.

### 2.2. Ingestion time: thời điểm một tầng hệ thống nhận sự kiện

`ingested_at` nên ghi rõ được đo ở đâu: gateway, broker, landing store hay consumer. Hai pipeline đo ingestion ở hai tầng khác nhau có thể đưa ra thời gian nhận khác nhau mà cả hai đều hợp lệ.

Nó dùng cho source-to-broker delay, backlog, source health và giới hạn retention; **không** nên dùng thay event time trong báo cáo kỳ nghiệp vụ nếu mục tiêu là thời gian xảy ra.

### 2.3. Processing time: lúc một task xử lý bản ghi

`processed_at` phụ thuộc scheduling, thread pool, retry và backpressure. Cùng một event có thể có nhiều processing timestamps trong các lần replay.

Processing time phù hợp với runtime timeout, retry scheduling, job duration và operational SLO. Nhưng khi cần doanh thu thực trong [10:00,10:05), dùng processing time có thể làm sai nhóm.

### 2.4. Một sự kiện, nhiều độ trễ

Ví dụ E07:

| Thuộc tính | Giá trị UTC |
|---|---|
| Event time | 10:04:00 |
| Ingestion time | 10:07:58 |
| Processing time | 10:08:00 |
| Watermark trước xử lý | 10:05:00 |
| Window | [10:00,10:05) |

Từ đó:

- **Event-to-processing delay:** 4 phút.
- **Ingestion-to-processing delay:** 2 giây.
- **Event-to-ingestion delay:** 3 phút 58 giây.
- **Watermark lag tại processing time:** 3 phút (10:08 trừ 10:05), nhưng lag này không là bằng chứng về missing events.

Cần đo đúng loại trễ với đúng timestamp, không trộn chúng thành một chỉ số tên chung `latency`.

## 3. Ranh giới cửa sổ event time

### 3.1. Cửa sổ tumbling năm phút, UTC

Chọn ngày 09/12/2026, các cửa sổ:

\[
W_0=[10{:}00{:}00,10{:}05{:}00),\qquad
W_1=[10{:}05{:}00,10{:}10{:}00),\qquad
W_2=[10{:}10{:}00,10{:}15{:}00).
\]

Sự kiện đúng **10:05:00** thuộc **W1**, không thuộc W0. Tương tự **10:10:00** thuộc W2.

~~~sql
WHERE event_at >= :window_start_utc
  AND event_at <  :window_end_utc
~~~

Không dùng `BETWEEN start AND end` cho hai cửa sổ liền nhau vì `BETWEEN` gồm cả hai biên.

### 3.2. Không áp dụng máy móc từ tumbling sang mọi window

- **Tumbling:** mỗi event time vào đúng một cửa sổ cố định.
- **Hopping/sliding:** một event có thể vào nhiều windows; tổng contributions có thể lớn hơn số events.
- **Session:** cửa sổ theo khoảng ngắt hoạt động, các event đến muộn có thể nối/gộp sessions.

Bộ thực hành dùng **tumbling**. Quy tắc `một sự kiện được tính một lần trong một window` không còn đúng cho sliding windows khi một event có thể đóng góp vào nhiều windows.

### 3.3. Timezone là thành phần của hợp đồng

Window theo ngày Việt Nam khác ngày UTC. Nếu cần ngày theo `Asia/Ho_Chi_Minh`, hãy xác định **mốc bắt đầu/kết thúc local day** rồi chuyển thành instant UTC để so sánh. Với những múi giờ có DST, một ngày local có thể không dài đúng 86.400 giây; không suy “mỗi ngày là đúng 24 giờ” cho mọi locale.

Ví dụ của bài dùng UTC cố định, tránh vấn đề lịch.

## 4. Watermark là gì?

### 4.1. Tín hiệu tiến độ của event time

Một **watermark** \(W\) mô tả mốc event time mà operator/nguồn xem là đã tiến tới theo một chính sách cụ thể. Nó hỗ trợ đóng window, phát kết quả, tính late status và giải phóng state.

Nó **không phải**:

- Bảo đảm sẽ không có event cũ hơn W đến sau.
- Source-commit offset hay checkpoint đọc dữ liệu.
- Chứng nhận completeness 100% của source.
- Đồng hồ processing time.
- Căn cứ được phép xóa raw/audit.
- Chứng nhận tất cả partitions đã đủ bản ghi.

Một event xuất hiện sau khi watermark đã tiến có event time cũ là điều chính sách phải dự kiến, **không tự chứng minh lỗi engine**.

### 4.2. Bounded out-of-orderness

Một watermark generator thường gặp:

\[
W_{\mathrm{candidate}}=\max(\mathrm{eventTimeSeen})-\Delta
\]

với \(\Delta\) là khoảng dự phòng cho việc đến sai thứ tự.

Để watermark không lùi:

\[
W_{\mathrm{new}}=\max(W_{\mathrm{previous}},W_{\mathrm{candidate}}).
\]

Ví dụ max event time đã thấy 10:08 và \(\Delta=2\) phút, candidate watermark 10:06. Công thức chỉ là **một loại generator**; công cụ thực tế có thể quy định mốc theo đơn vị mili-giây và strictness khác nhau.

**Điểm then chốt:** \(\Delta=2\) phút **không đảm bảo** sẽ không có event đến muộn 5 phút. Đó là giả định/SLO dựa trên profiling, không phải định luật.

### 4.3. Watermark trước xử lý khác sau xử lý

Trong bộ dữ liệu mẫu, cột `watermark_before` là tín hiệu **đã có hiệu lực ngay trước khi bản được xét**.

Không sử dụng:
- Max event time của **toàn bộ** tập records rồi tự gán lại cho từng record, vì đó là nhìn trước tương lai.
- Watermark tính **sau khi** đưa chính event hiện tại vào generator, nếu nhãn yêu cầu watermark-before.
- Processing time của lúc đọc file thay cho watermark của engine.

Watermark nên tăng đơn điệu trong cùng phạm vi. Nếu nó lùi lại, cần phát hiện `WATERMARK_REGRESSION`, không tự mở lại state window đã xóa.

## 5. Initial firing, allowed lateness và cleanup

Chọn W0 `[10:00,10:05)`, **allowed lateness L=2 phút**.

| Watermark trước record W0 | Quyết định với record hợp lệ |
|---|---|
| `W < 10:05` | **ON_TIME**, cửa sổ chưa đóng ban đầu |
| `10:05 ≤ W < 10:07` | **LATE_ACCEPTED**, được cập nhật kết quả đã phát |
| `W ≥ 10:07` | **TOO_LATE**, state đã hết hạn; cần side output |

Đặt \(e\) là window end và \(L\) là allowed lateness:

\[
\mathrm{ON\_TIME} \iff W<e
\]

\[
\mathrm{LATE\_ACCEPTED} \iff e\le W<e+L
\]

\[
\mathrm{TOO\_LATE} \iff W\ge e+L.
\]

**Watermark đúng 10:05** là mốc đóng initial result, và đúng **10:07** là mốc cleanup trong **quy ước của bài này**. Một engine cụ thể có thể biểu diễn trigger ở độ chính xác mili-giây/one-tick khác; muốn chuyển mã phải đối chiếu API và test đúng biên.

### 5.1. Khác nhau giữa hai loại “late”

Một event có `event_at <= watermark` có thể được xem là **late relative to progress signal**, nhưng nếu watermark vẫn **nhỏ hơn window end** thì event đó chưa trễ so với **mốc đóng window**. Bài xếp ON_TIME/LATE_ACCEPTED dựa vào **window state**, không dựa duy nhất vào `event_at < watermark`.

### 5.2. Không nhầm out-of-orderness với allowed lateness

- **Out-of-orderness \(\Delta\):** watermark chậm hơn max event time bao nhiêu theo generator.
- **Allowed lateness \(L\):** window giữ state và nhận late updates bao lâu theo **event-time watermark** sau initial close.
- **Physical delay:** chênh giữa event, ingest và processing timestamps.

Không cộng \(\Delta+L\) rồi tuyên bố hệ thống luôn phải “đợi đúng tổng phút đó ngoài đời”. Watermark có thể dừng khi nguồn im lặng trong khi processing time vẫn trôi.

### 5.3. Một cửa sổ có thể được cập nhật nhiều lần

Ví dụ:

~~~text
Watermark reaches 10:05: W0 emits initial amount=1300
Late E07 (+700): revised W0 amount=2000
Late E09 (+900): revised W0 amount=2900
Watermark reaches 10:07: W0 cleanup
E10 (+1000) after cleanup: TOO_LATE side output
~~~

Nếu consumer lưu mọi emission như các dòng doanh thu mới, tổng sẽ sai:

\[
1300+2000+2900=6200 \ne 2900.
\]

Cần **versioned upsert/retraction**, không cộng các **revision của cùng window** như các giao dịch độc lập.

## 6. Đầu ra sớm, cập nhật muộn và “final” của nghiệp vụ

### 6.1. Kết quả tạm không tự được dùng để quyết toán

Một kiến trúc có thể tạo:

~~~text
(window=W0, revision=1, sum=1300, status=INITIAL)
(window=W0, revision=2, sum=2000, status=UPDATED)
(window=W0, revision=3, sum=2900, status=UPDATED)
(window=W0, last_revision=3, status=ENGINE_CLOSED)
~~~

- **INITIAL:** phát khi watermark đạt window end.
- **UPDATED:** late-accepted event thay kết quả cũ.
- **ENGINE_CLOSED:** state window đã cleanup theo watermark policy.
- **BUSINESS_FINAL:** chỉ khi có source manifest/reconciliation và business approval tương ứng.

Một window ENGINE_CLOSED vẫn có thể cần **restatement ngoại tuyến** nếu có event quá hạn sau cleanup. Watermark không phải chứng chỉ business completeness.

### 6.2. Các loại sink

| Sink | Cách nhận cập nhật | Rủi ro |
|---|---|---|
| Materialized table | Upsert theo (window, group), monotone revision | Không được overwrite revision mới bằng cũ |
| Append-only changelog | Giữ bản before/after hoặc revision | Không được SUM tất cả revisions |
| Kafka compacted topic | Stable key và idempotent consumer | Cần source version/epoch |
| Dashboard | Hiển thị revision, trạng thái tạm/final | Có thể hiển thị kết quả cũ một thời gian |
| Finance reporting | Gate, reconciliation và restatement | Không dùng kết quả tạm khi cần chứng từ |

Một stream engine xử lý state đúng không bảo đảm external sink **exactly once**. Cần outbox, transactions hoặc idempotency downstream.

### 6.3. State và TTL

Một window aggregator có thể lưu:

~~~text
window_start, window_end, group_key
sum_vnd, event_count
watermark_at_initial_close
last_emitted_revision, last_emitted_sum
status OPEN | INITIAL_EMITTED | CLEANED_UP
source_event_id_contributions / dedup ledger
rule_version, reference_snapshot_id
last_processing_time
~~~

**State TTL của window khác TTL dedup.** Nếu xóa khóa dedup ngay khi window cleanup, một identical replay đến muộn có thể lại tạo side effect ở sink khác hoặc bị hiểu như event mới. Dedup retention phải theo replay/backfill SLA và consumer idempotency, không chỉ bằng `L=2 phút`.

## 7. Watermark theo partition, idle source và hồi phục

### 7.1. Watermark hợp nhất từ nhiều partitions

Với một operator nhận nhiều input partitions, watermark hiệu lực thường bị giới hạn bởi **mốc nhỏ nhất trong các partitions đang hoạt động**:

\[
W_{\mathrm{merged}}=\min(W_{p_1},W_{p_2},\ldots).
\]

Ví dụ:

~~~text
Partition A watermark: 10:12
Partition B watermark: 10:04
Merged operator watermark: 10:04
~~~

W0 vẫn chưa được đóng theo watermark hợp nhất, dù partition A đã tiến xa. Không được dùng watermark của partition nhanh nhất để kết luận **toàn nguồn** đã giao đủ dữ liệu.

### 7.2. Idle detection không phải bằng chứng completeness

Một engine có thể đánh dấu B **idle** nếu partition không phát sự kiện mới trong một thời hạn, để không kéo watermark chung đứng yên.

Nhưng:

- Không thấy bản mới **không chứng minh** đã nhận đủ events hoặc source offset.
- Partition resume có thể mang event time rất cũ, tạo TOO_LATE.
- Cần lưu idle/resume time, source partition/epoch/offset và watermark trước/sau.
- Không đánh dấu idle chỉ để làm dashboard bớt trễ.
- Outage cần alert riêng, không tự coi nguồn đã hoàn thành.

**Source liveness, watermark progress và dữ liệu completeness là ba mục tiêu khác nhau.**

### 7.3. Rebalance, regression và epoch

Nếu watermark một partition đột ngột lùi từ 10:12 về 10:02 sau khi đổi consumer, cần kiểm tra reset, checkpoint restore, partition epoch và source visibility. Không mở lại window đã cleanup chỉ vì tín hiệu watermark cũ đến muộn.

Chính sách khuyến nghị:
1. Gắn watermark với stream/partition/epoch.
2. Ghi nhận thứ tự và mốc hiệu lực trong checkpoint.
3. Detect `WATERMARK_REGRESSION` và chặn thay đổi state không hợp lệ.
4. Đối soát source offsets độc lập.
5. Giữ side output cho events của partition vừa resume.
6. Dùng correction/restatement khi ảnh hưởng kết quả đã công bố.

### 7.4. Theo dõi partition skew

Theo dõi `min_active_watermark`, `max_active_watermark`, chênh lệch giữa chúng, số partitions idle, tỷ lệ resume quá hạn, source offset lag và sự kiện tương lai. Chỉ số cần partition granularity và đúng thời điểm snapshot; lấy max watermark của một partition không chứng minh tất cả partition hoàn chỉnh.

## 8. Chọn watermark và độ trễ từ dữ liệu quan sát

### 8.1. Profiling các độ trễ

Đo riêng theo source, partition, event type, ngày/giờ và nhóm đối tượng:

\[
D_{\mathrm{event\to ingest}}=t_{\mathrm{ingest}}-t_{\mathrm{event}}
\]

\[
D_{\mathrm{ingest\to process}}=t_{\mathrm{process}}-t_{\mathrm{ingest}}.
\]

Nếu có source commit time đáng tin, đo thêm \(\ t_{\mathrm{ingest}}-t_{\mathrm{commit}}\). Mỗi chỉ số nên có count, p50/p95/p99, max quan sát, null rate và phân đoạn quan trọng.

Độ trễ âm có thể do clock skew hoặc timestamp sai contract; **không tự coi đó là năng suất xử lý âm**.

### 8.2. Tradeoff

| Chính sách | Lợi ích | Rủi ro |
|---|---|---|
| Watermark tiến nhanh | Phát kết quả ban đầu sớm | Nhiều late updates/TOO_LATE hơn |
| Watermark tiến chậm | Thu thêm bản muộn trước initial close | Tăng latency và state |
| Allowed lateness dài | Sửa window lâu hơn | Nhiều revisions, giữ state tốn hơn |
| Allowed lateness ngắn | Ít state và churn | Cần restatement ngoài engine |
| Early trigger theo processing time | Dashboard có số tạm nhanh | Consumer nhầm tạm thành final |
| Business reconciliation | Nâng độ tin cậy quyết toán | Chậm và tốn chi phí |

Watermark delay và allowed lateness phải được điều chỉnh bằng **profiling + business impact**, không mặc định vài phút cho mọi nguồn.

### 8.3. Timestamp tương lai có thể đẩy watermark đi sai

Giả sử hiện tại 09/12/2026 10:00 nhưng producer gửi event time ngày 01/01/2027. Nếu watermark generator dựa trên max seen timestamp không có guard, nó có thể đẩy watermark rất xa, làm đóng nhiều cửa sổ và khiến dữ liệu bình thường đến sau thành TOO_LATE.

Trước khi cho timestamp tham gia tính watermark, kiểm tra source contract:

~~~text
event_time_parse_status = PASS
event_at <= processed_at + approved_clock_skew
event_at >= accepted_source_minimum
source_event_id present and traceable
~~~

Bản lệch ngoài giới hạn nên `HOLD_FUTURE_TIMESTAMP`, giữ raw và chờ source correction, không tự biến event time thành processing time.

### 8.4. Timestamp thiếu hoặc không parse được

Các raw như NULL, `not-a-date`, `2026-13-40` hay giờ địa phương không offset có thể không đủ điều kiện gán window.

Hai hướng xử lý:
- **Quarantine** và source verification.
- **Fallback được phê duyệt** sang ingestion time, với nhãn `time_basis=INGESTION_FALLBACK`, rule version và kiểm toán.

Không gán fallback là event time thật; với số tiền/đối soát nhạy cảm thường cần giữ HOLD.

## 9. Bộ dữ liệu: 17 deliveries trên ba cửa sổ năm phút

### 9.1. Hợp đồng nguồn giả lập

~~~text
delivery_id         physical delivery, unique
event_id            stable logical event identity
order_id            O[0-9]{3}, TEXT
event_at            validated UTC Instant
processed_at        UTC Instant when classified
wm_before           upstream effective watermark before record
amount_raw          positive VND integer 1..12 ASCII digits
reference           independent verified event amount
window              tumbling 5 minutes, UTC
allowed_lateness    2 minutes in event time
close rule          wm_before >= window_end
cleanup rule        wm_before >= window_end + 2 minutes
~~~

Các watermark được **cung cấp sẵn như tín hiệu nguồn giả lập**, không tính từ max event time của cả dataset (vốn sẽ dùng thông tin tương lai). Chúng tăng đơn điệu theo thứ tự arrival.

### 9.2. 17 raw deliveries, cùng ngày 09/12/2026 UTC

Event E01 tương ứng order O001, ..., E16 tương ứng O016. D14 là **retry** của E05/O005, giống raw event time và amount D05.

| Delivery | Event ID | Event time | Processing time | Watermark before | Amount | Dự kiến |
|---|---|---|---|---|---|---|
| D01 | E01 | 10:00:30 | 10:00:40 | 09:59:00 | 100 | W0 ON_TIME |
| D02 | E02 | 10:02:10 | 10:02:30 | 10:00:00 | 200 | W0 ON_TIME |
| D03 | E03 | **10:05:00** | 10:05:10 | 10:00:30 | 300 | W1 ON_TIME đúng biên |
| D04 | E04 | 10:04:40 | 10:05:20 | 10:01:00 | 400 | W0 ON_TIME |
| D05 | E05 | 10:07:10 | 10:07:20 | 10:02:00 | 500 | W1 ON_TIME |
| D06 | E06 | 10:03:40 | 10:07:30 | 10:03:00 | 600 | W0 ON_TIME |
| D07 | E07 | 10:04:00 | 10:08:00 | **10:05:00** | 700 | W0 LATE_ACCEPTED |
| D08 | E08 | 10:09:50 | 10:10:05 | 10:05:20 | 800 | W1 ON_TIME |
| D09 | E09 | 10:04:59 | 10:10:10 | 10:06:30 | 900 | W0 LATE_ACCEPTED |
| D10 | E10 | 10:04:30 | 10:10:20 | **10:07:00** | 1000 | W0 TOO_LATE |
| D11 | E11 | 10:11:10 | 10:11:15 | 10:07:00 | 1100 | W2 ON_TIME |
| D12 | E12 | 10:08:30 | 10:11:20 | 10:07:20 | **oops** | HOLD_INVALID |
| D13 | E13 | 10:09:00 | 10:11:30 | 10:08:00 | 1200 | W1 ON_TIME |
| D14 | **E05** | 10:07:10 | 10:11:40 | 10:09:00 | 500 | SKIP_IDENTICAL_REPLAY |
| D15 | E14 | 10:08:00 | 10:12:00 | **10:10:00** | 1300 | W1 LATE_ACCEPTED |
| D16 | E15 | 10:08:30 | 10:12:30 | **10:12:00** | 1400 | W1 TOO_LATE |
| D17 | E16 | 10:12:40 | 10:13:00 | 10:12:30 | 1500 | W2 ON_TIME |

Điểm đáng lưu ý: D03 đúng **10:05:00** thuộc W1, không thuộc W0. D07 late vì wm_before đã đạt W0 end; D10 quá hạn vì wm_before đúng W0 cleanup. D12 invalid là lỗi format độc lập với late status.

### 9.3. Tổng số bản theo disposition

| Disposition | Deliveries | Count |
|---|---|---:|
| ON_TIME | D01 D02 D03 D04 D05 D06 D08 D11 D13 D17 | **10** |
| LATE_ACCEPTED | D07 D09 D15 | **3** |
| TOO_LATE | D10 D16 | **2** |
| HOLD_INVALID | D12 | **1** |
| SKIP_IDENTICAL_REPLAY | D14 | **1** |
| **Tổng** | | **17** |

\[
17=10+3+2+1+1.
\]

Có **16 event IDs phân biệt**. Trong đó 13 được tính vào window (10+3), hai TOO_LATE sang side output, một invalid vào quarantine và một replay không tạo side effect. **Đây là accounting trên deliveries đã thấy**, chưa chứng minh source event population đã đầy đủ.

### 9.4. Tổng VND trên những event được phép tính

| Window | ON_TIME | LATE_ACCEPTED | Tổng trong policy |
|---|---:|---:|---:|
| W0 [10:00,10:05) | 100+200+400+600=**1.300** | 700+900=**1.600** | **2.900** |
| W1 [10:05,10:10) | 300+500+800+1200=**2.800** | **1.300** | **4.100** |
| W2 [10:10,10:15) | 1100+1500=**2.600** | 0 | **2.600** |
| **Tổng** | **6.700** | **2.900** | **9.600** |

\[
2900+4100+2600=\mathbf{9600\ VND}.
\]

Hai TOO_LATE mang amount1000+1400=**2.400 VND** không được âm thầm cộng vào ba tổng trên. D12 amount raw=`oops` không thể tự lấy số tiền tham chiếu để “làm đẹp” báo cáo.

### 9.5. Timeline của kết quả từng window

~~~text
WM reaches 10:05  -> W0 initial emission 1300
D07 arrives       -> W0 update revision 2: 2000
D09 arrives       -> W0 update revision 3: 2900
WM reaches 10:07  -> W0 cleanup; D10 goes TOO_LATE

WM reaches 10:10  -> W1 initial emission 2800
D15 arrives       -> W1 update revision 2: 4100
WM reaches 10:12  -> W1 cleanup; D16 goes TOO_LATE

After D17, WM-only signal reaches 10:15 -> W2 initial 2600
Later WM-only signal reaches 10:17 -> W2 cleanup
~~~

Hai watermark-only signals cuối **không phải deliveries**, nên không tăng mẫu số 17. Không nhầm `watermark_before của D17=10:12:30` với việc W2 đã đóng ở 10:15.

## 10. Phân loại event theo rule, watermark và bằng chứng

### 10.1. Thứ tự quyết định trong ví dụ

~~~mermaid
flowchart TD
    A["Nhận raw + event ID + event/processing time"] --> B{"Same event ID, conflicting payload?"}
    B -->|Có| X["HOLD_EVENT_CONFLICT"]
    B -->|Không| C{"Identical replay?"}
    C -->|Có| Y["SKIP_IDENTICAL_REPLAY"]
    C -->|Không| D["Kiểm tra event time, amount, reference"]
    D --> E{"Valid và đủ bằng chứng?"}
    E -->|Không| Z["HOLD_INVALID / HOLD_EVIDENCE"]
    E -->|Có| F["Gán window theo event time"]
    F --> G{"watermark >= window_end + L?"}
    G -->|Có| H["TOO_LATE side output"]
    G -->|Không| I{"watermark >= window_end?"}
    I -->|Có| J["LATE_ACCEPTED + window revision"]
    I -->|Không| K["ON_TIME state update"]
    J --> M["Aggregate + audit"]
    K --> M
    H --> N["Correction/restatement workflow"]
    X --> N
    Z --> N
~~~

**Đây là trình tự ưu tiên để đưa một bản vào một disposition chính.** Production nên lưu đầy đủ *all rule results* cho mỗi record; một bản có thể vừa thiếu reference, vừa sai schema, vừa có event time lùi quá xa.

### 10.2. Event-time window không phụ thuộc processing-time bucket

D06 có event_at10:03:40, xử lý lúc10:07:30 (sau event **3 phút 50 giây**), nhưng watermark trước xử lý chỉ là 10:03:00. W0 chưa phát initial result theo watermark, nên D06 được xếp **ON_TIME**.

Đừng giải thích ON_TIME là “đến trong vòng X giây sau khi xảy ra”. Nó chỉ mô tả trạng thái của **window**. Độ trễ vận hành vẫn phải đo riêng.

### 10.3. Một bản INVALID không được tính chỉ vì window còn mở

D12 có event time10:08:30, watermark10:07:20 và W1 chưa đóng ban đầu; nhưng amount `oops` sai grammar. Nó cần **HOLD_INVALID**, không được góp amount vào W1.

Nếu source/reference service không truy cập được, nên có trạng thái **ERROR_EVALUATING / HOLD_EVIDENCE**, không gán `REFERENCE_NOT_FOUND` một cách sai lệch.

### 10.4. Identical replay và payload conflict

D14 mang cùng source event ID E05 và cùng payload (order ID O005, event_at10:07:10, amount500) như D05. Vì vậy D14 là **SKIP_IDENTICAL_REPLAY**. Nếu D14 đổi amount thành 550, có **payload conflict**:

~~~text
E05 original: event_at=10:07:10, amount=500
E05 conflicting: event_at=10:07:10, amount=550
Expected for complete snapshot: HOLD_EVENT_CONFLICT both
~~~

Trong streaming thực tế, original có thể đã publish trước khi conflict tới. Phải có incident, correction/retraction, snapshot version và downstream audit; không giả rằng original chưa từng có tác động.

### 10.5. Source event ID khác business key

Hai sự kiện khác nhau có thể cùng business order ID trong hệ thống lifecycle event; không được xóa một event chỉ vì trùng order ID. Ngược lại, cùng source event ID nhưng payload khác là **xung đột idempotency key**, trừ khi nguồn có correction/version contract rõ.

Trong bộ demo, E01..E16 có order IDs tương ứng đơn giản để người học dễ kiểm tra; production cần thiết kế identity và event ordering độc lập với window.

## 11. TOO_LATE side output và workflow đối soát

### 11.1. TOO_LATE không đồng nghĩa payload sai

D10 amount1000 và D16 amount1400 có format hợp lệ; reference được giả định khớp. Nhưng watermark đã tới cleanup boundary, state window không nhận chúng nữa.

Side output nên chứa:

~~~text
delivery_id, event_id, order_id
source_partition, source_offset, source_snapshot_id
event_at, ingested_at, processed_at, watermark_before
window_start, window_end, cleanup_deadline
reason_code = TOO_LATE_AFTER_CLEANUP
raw_payload_pointer, reference_snapshot_id
policy_version, severity, owner
correction_status, restatement_status
~~~

Đừng bỏ hai bản này vì “engine đã drop”. Nếu cả hai là doanh thu thật cần công bố, nghiệp vụ có thể mở quy trình restatement theo policy riêng, **không tự viết chúng trở lại vào window state đã cleanup**.

### 11.2. Dữ liệu chưa đủ bằng chứng

D12 `oops` có thể có reference amount dự kiến, nhưng **không** được copy reference vào raw để tạo một sự kiện tưởng như hợp lệ. Nguồn cần correction event hoặc approved remediation, lưu lineage và đánh giá lại trong một run/snapshot mới.

### 11.3. Phân biệt evaluation error

Khi reference query timeout:

- `REFERENCE_UNAVAILABLE` hoặc `ERROR_EVALUATING`, có retry kỹ thuật.
- Không gán là `REFERENCE_NOT_FOUND` nếu chưa truy vấn thành công.
- Không tự chuyển bất kỳ UNKNOWN/ERROR nào thành PASS.
- Không cho một event chưa đánh giá qua publication gate.

Trong ví dụ SQL, reference snapshot đã chốt và truy cập được theo giả định. Production cần health/availability proof và fail-closed behavior.

### 11.4. Quarantine có SLA và retention

Mọi exception nên gắn source, reason, window, watermark, tuổi HOLD, độ nghiêm trọng, business owner, evidence, approval và correction ID. Một nguồn im lặng có thể làm watermark không tiến; một late side output lớn có thể phản ánh clock skew hoặc cấu hình idle sai, không nhất thiết producer không tuân SLA.

## 12. Watermark, checkpoint và state restore

### 12.1. Source checkpoint không phải event-time watermark

- **Checkpoint/offset:** nguồn đã đọc/ghi disposition đến vị trí nào.
- **Watermark:** tiến độ event time dùng để đóng window.
- **Processing time:** đồng hồ runtime khi operator xử lý.

Ví dụ cuối D17:

~~~text
Physical source delivery D17 has been processed.
Watermark before D17 = 10:12:30.
D17 event time = 10:12:40 (W2).
W2 end = 10:15:00.
Therefore W2 initial emission has not yet fired.
~~~

Dù source đã giao D17, watermark vẫn chưa tới W2 end; cần tín hiệu watermark-only 10:15 để phát kết quả ban đầu.

### 12.2. Ghi bền vững và retry

Cần checkpoint state, event-id ledger, window aggregation state, emitted revision và source position với tính nhất quán. Nếu crash sau khi cộng E07 vào W0 nhưng trước khi ghi dedup, replay có thể cộng +700 lần hai.

Giải pháp: transaction/checkpoint atomic theo khả năng engine, idempotent sink theo key+revision, audit raw và source offsets, không chỉ một biến watermark trong RAM.

### 12.3. Restart và khôi phục từ partition

Sau restart cần xác minh partition assignment/epoch, source offset, watermark restore và state TTL. Không cho watermark regression làm mở cửa sổ đã cleanup; không cho source events được đọc lại tạo side effect lặp. Event đến sau cleanup vẫn phải được ghi trong late side output và có business correction path.

### 12.4. Checkpoint ingestion có thể tiến khi window bị HOLD

Một event invalid đã được ghi **durable quarantine** có thể được hệ thống đánh dấu là “đã tiêu thụ nguồn” theo hợp đồng ingestion, nhưng không được phát vào aggregate. **Ingestion completeness khác business publication readiness.**

Nếu không có bằng chứng rằng raw/exception được ghi bền vững, checkpoint không nên tiến qua event như thể đã xử lý.

## 13. PostgreSQL: chuẩn bị bảng raw và reference snapshot

Các ví dụ dưới dùng **PostgreSQL 14+** cho hàm `date_bin`, cùng một session với `TEMP TABLE`. Không có phụ thuộc vào bảng khác. Toàn bộ dữ liệu/giá trị đều giả lập.

### 13.1. Bảng raw 17 lượt giao

~~~sql
CREATE TEMP TABLE dq_stream_raw (
    delivery_seq INTEGER PRIMARY KEY,
    delivery_id TEXT NOT NULL UNIQUE,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ,
    processed_at TIMESTAMPTZ NOT NULL,
    watermark_before TIMESTAMPTZ NOT NULL,
    amount_raw TEXT
);

INSERT INTO dq_stream_raw
 (delivery_seq, delivery_id, event_id, order_id,
  event_at, processed_at, watermark_before, amount_raw)
VALUES
 (1,'D01','E01','O001',
  '2026-12-09 10:00:30+00','2026-12-09 10:00:40+00',
  '2026-12-09 09:59:00+00','100'),
 (2,'D02','E02','O002',
  '2026-12-09 10:02:10+00','2026-12-09 10:02:30+00',
  '2026-12-09 10:00:00+00','200'),
 (3,'D03','E03','O003',
  '2026-12-09 10:05:00+00','2026-12-09 10:05:10+00',
  '2026-12-09 10:00:30+00','300'),
 (4,'D04','E04','O004',
  '2026-12-09 10:04:40+00','2026-12-09 10:05:20+00',
  '2026-12-09 10:01:00+00','400'),
 (5,'D05','E05','O005',
  '2026-12-09 10:07:10+00','2026-12-09 10:07:20+00',
  '2026-12-09 10:02:00+00','500'),
 (6,'D06','E06','O006',
  '2026-12-09 10:03:40+00','2026-12-09 10:07:30+00',
  '2026-12-09 10:03:00+00','600'),
 (7,'D07','E07','O007',
  '2026-12-09 10:04:00+00','2026-12-09 10:08:00+00',
  '2026-12-09 10:05:00+00','700'),
 (8,'D08','E08','O008',
  '2026-12-09 10:09:50+00','2026-12-09 10:10:05+00',
  '2026-12-09 10:05:20+00','800'),
 (9,'D09','E09','O009',
  '2026-12-09 10:04:59+00','2026-12-09 10:10:10+00',
  '2026-12-09 10:06:30+00','900'),
 (10,'D10','E10','O010',
  '2026-12-09 10:04:30+00','2026-12-09 10:10:20+00',
  '2026-12-09 10:07:00+00','1000'),
 (11,'D11','E11','O011',
  '2026-12-09 10:11:10+00','2026-12-09 10:11:15+00',
  '2026-12-09 10:07:00+00','1100'),
 (12,'D12','E12','O012',
  '2026-12-09 10:08:30+00','2026-12-09 10:11:20+00',
  '2026-12-09 10:07:20+00','oops'),
 (13,'D13','E13','O013',
  '2026-12-09 10:09:00+00','2026-12-09 10:11:30+00',
  '2026-12-09 10:08:00+00','1200'),
 (14,'D14','E05','O005',
  '2026-12-09 10:07:10+00','2026-12-09 10:11:40+00',
  '2026-12-09 10:09:00+00','500'),
 (15,'D15','E14','O014',
  '2026-12-09 10:08:00+00','2026-12-09 10:12:00+00',
  '2026-12-09 10:10:00+00','1300'),
 (16,'D16','E15','O015',
  '2026-12-09 10:08:30+00','2026-12-09 10:12:30+00',
  '2026-12-09 10:12:00+00','1400'),
 (17,'D17','E16','O016',
  '2026-12-09 10:12:40+00','2026-12-09 10:13:00+00',
  '2026-12-09 10:12:30+00','1500');
~~~

**Để ví dụ có thể chạy ngay**, `event_at` được lưu bằng `TIMESTAMPTZ` đã qua parser. Trong ingestion thực, nếu raw timestamp là text không parse được thì không để một cast lỗi làm rơi cả batch: cần tầng raw text/strict parse riêng và ghi lỗi vào quarantine. Phần kiểm thử cuối có các case `NULL` và `not-a-date` cho tầng đó.

### 13.2. Bảng nguồn tham chiếu độc lập

Trong bài giả định snapshot reference đã được chủ dữ liệu xác minh và có một dòng cho mỗi logical event ID. **Không sinh reference bằng SELECT DISTINCT từ raw** rồi tự khẳng định chính xác.

~~~sql
CREATE TEMP TABLE dq_stream_reference (
    event_id TEXT PRIMARY KEY,
    expected_amount_vnd NUMERIC(18,0) NOT NULL
      CHECK (expected_amount_vnd > 0)
);

INSERT INTO dq_stream_reference VALUES
 ('E01',100),('E02',200),('E03',300),('E04',400),
 ('E05',500),('E06',600),('E07',700),('E08',800),
 ('E09',900),('E10',1000),('E11',1100),('E12',1200),
 ('E13',1200),('E14',1300),('E15',1400),('E16',1500);
~~~

E12 dù có expected amount1200 vẫn **không được tự điền** thay cho `oops`. Reference có thể giúp xác minh sau correction, nhưng cần giữ lineage và phê duyệt.

### 13.3. Profiling ban đầu

~~~sql
SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT event_id) AS logical_events,
    COUNT(*) FILTER (
       WHERE amount_raw IS NULL
          OR amount_raw !~ '^[0-9]{1,12}$'
    ) AS amount_shape_failed,
    MIN(event_at) AS min_event_time,
    MAX(event_at) AS max_event_time,
    MIN(processed_at) AS min_processing_time,
    MAX(processed_at) AS max_processing_time
FROM dq_stream_raw;
~~~

Kỳ vọng **17 physical deliveries**, **16 event IDs**, **1 amount_shape_failed**. Số sự kiện quan sát không chứng minh expected population của một stream; cần source offset/manifest nếu muốn đánh giá completeness toàn nguồn.

### 13.4. Phát hiện watermark regression

~~~sql
WITH ordered AS (
    SELECT
        delivery_seq,
        delivery_id,
        watermark_before,
        LAG(watermark_before) OVER (
            ORDER BY delivery_seq
        ) AS previous_watermark
    FROM dq_stream_raw
)
SELECT *
FROM ordered
WHERE previous_watermark IS NOT NULL
  AND watermark_before < previous_watermark;
~~~

Kết quả demo là **0 hàng**. Nếu có regression, phải điều tra upstream/partition assignment hoặc watermark version; không tự dùng giá trị lùi để khôi phục state đã cleanup.

### 13.5. Kiểm tra xử lý và event time bất thường

~~~sql
SELECT
    delivery_id,
    event_at,
    processed_at
FROM dq_stream_raw
WHERE event_at > processed_at
   OR event_at IS NULL
ORDER BY delivery_seq;
~~~

Trong bộ ví dụ không có hàng. Production phải có max clock skew, event-at domain và source-specific rules rõ; event timestamp nằm tương lai nhỏ có thể được cho phép tùy clock sync, không mặc định mọi `event_at > processed_at` đều là gian lận.

## 14. PostgreSQL: phân loại có watermark-before và reference

### 14.1. View phân loại đầy đủ

Truy vấn không sửa raw; nó tính một **canonical candidate**, một **event-time window** và một **disposition**. Event ID conflict được kiểm tra theo toàn bộ snapshot trước khi chọn lần giao đầu. Với streaming online, nếu conflict được phát hiện sau khi original đã publish, cần correction/retraction riêng; đánh giá snapshot này không tự thực hiện được hành động đó.

~~~sql
CREATE TEMP VIEW dq_stream_decisions AS
WITH event_payload_groups AS (
    SELECT
        event_id,
        COUNT(DISTINCT ROW(
            order_id, event_at, amount_raw
        )) AS payload_variants
    FROM dq_stream_raw
    GROUP BY event_id
),
ranked AS (
    SELECT
        r.*,
        g.payload_variants,
        ROW_NUMBER() OVER (
            PARTITION BY r.event_id
            ORDER BY r.delivery_seq
        ) AS attempt_rank
    FROM dq_stream_raw AS r
    JOIN event_payload_groups AS g
      ON g.event_id=r.event_id
),
parsed AS (
    SELECT
        r.*,
        COALESCE(
          r.amount_raw ~ '^[0-9]{1,12}$',
          FALSE
        ) AS amount_shape_ok,
        CASE
          WHEN r.amount_raw ~ '^[0-9]{1,12}$'
            THEN r.amount_raw::numeric(18,0)
        END AS amount_vnd
    FROM ranked AS r
),
windowed AS (
    SELECT
        p.*,
        date_bin(
            INTERVAL '5 minutes',
            p.event_at,
            TIMESTAMPTZ '2026-12-09 00:00:00+00'
        ) AS window_start
    FROM parsed AS p
),
with_boundaries AS (
    SELECT
        w.*,
        w.window_start + INTERVAL '5 minutes'
          AS window_end,
        w.window_start + INTERVAL '7 minutes'
          AS cleanup_at,
        ref.expected_amount_vnd,
        (ref.event_id IS NOT NULL) AS reference_found
    FROM windowed AS w
    LEFT JOIN dq_stream_reference AS ref
      ON ref.event_id=w.event_id
),
classified AS (
    SELECT
        b.*,
        CASE
          WHEN b.payload_variants>1
            THEN 'HOLD_EVENT_CONFLICT'
          WHEN b.attempt_rank>1
            THEN 'SKIP_IDENTICAL_REPLAY'
          WHEN b.event_at IS NULL
            THEN 'HOLD_INVALID'
          WHEN b.amount_raw IS NULL
            OR NOT b.amount_shape_ok
            OR b.amount_vnd<=0
            THEN 'HOLD_INVALID'
          WHEN NOT b.reference_found
            THEN 'HOLD_EVIDENCE'
          WHEN b.amount_vnd IS DISTINCT FROM
               b.expected_amount_vnd
            THEN 'HOLD_EVIDENCE'
          WHEN b.watermark_before>=b.cleanup_at
            THEN 'TOO_LATE'
          WHEN b.watermark_before>=b.window_end
            THEN 'LATE_ACCEPTED'
          ELSE 'ON_TIME'
        END AS disposition,
        CASE
          WHEN b.payload_variants>1
            THEN 'EVENT_ID_PAYLOAD_CONFLICT'
          WHEN b.attempt_rank>1
            THEN 'IDENTICAL_REPLAY'
          WHEN b.event_at IS NULL
            THEN 'MISSING_EVENT_TIME'
          WHEN b.amount_raw IS NULL
            THEN 'MISSING_AMOUNT'
          WHEN NOT b.amount_shape_ok
            THEN 'INVALID_AMOUNT_FORMAT'
          WHEN b.amount_vnd<=0
            THEN 'NON_POSITIVE_AMOUNT'
          WHEN NOT b.reference_found
            THEN 'REFERENCE_NOT_FOUND'
          WHEN b.amount_vnd IS DISTINCT FROM
               b.expected_amount_vnd
            THEN 'AMOUNT_REFERENCE_MISMATCH'
          WHEN b.watermark_before>=b.cleanup_at
            THEN 'TOO_LATE_AFTER_CLEANUP'
          WHEN b.watermark_before>=b.window_end
            THEN 'LATE_WITHIN_ALLOWED_LATENESS'
          ELSE 'ELIGIBLE_ON_TIME'
        END AS reason_code
    FROM with_boundaries AS b
)
SELECT
    delivery_seq, delivery_id, event_id, order_id,
    event_at, processed_at, watermark_before,
    amount_raw, amount_vnd, expected_amount_vnd,
    attempt_rank, payload_variants,
    window_start, window_end, cleanup_at,
    reason_code, disposition
FROM classified;
~~~

**Quan trọng:** SQL demo sử dụng `date_bin` PostgreSQL 14+ và `TIMESTAMPTZ` UTC; nếu app dùng database khác, cần kiểm tra cách truncating/bucketing và ranh giới. Cột `cleanup_at=window_start+7 minutes` vì cửa sổ 5 phút cộng **L=2 phút**, nên `cleanup_at=window_end+2 minutes`.

### 14.2. Vì sao kiểm tra theo thứ tự này?

- Nếu event ID có **payload xung đột**, giữ cả nhóm và không tự chọn “last wins”.
- Với payload identical, các attempts sau đầu tiên không tạo effect mới.
- Không parse `oops` trực tiếp thành NUMERIC vì sẽ làm cả query lỗi cast; chỉ cast khi grammar đã đạt.
- Reference bắt buộc có và amount phải khớp để đánh giá accuracy trên bộ minh họa.
- Một event đủ bằng chứng mới được so với watermark; việc window còn mở **không cứu** một amount sai.
- Mức TOO_LATE có thứ tự ưu tiên cao hơn LATE_ACCEPTED để record tại đúng cleanup boundary bị loại.
- Raw và `amount_vnd` ứng viên được giữ riêng; nếu amount invalid, ứng viên là NULL, không đổi `oops` thành 0.

Trong production, mỗi rule nên có PASS/FAIL/UNKNOWN/ERROR và `rule_version`. Hai cột `reason_code`/`disposition` chỉ mô tả **lỗi chính**, chưa thay bảng lưu toàn bộ rule failures.

### 14.3. Chi tiết từng delivery

~~~sql
SELECT
    delivery_id,
    event_id,
    TO_CHAR(
      window_start AT TIME ZONE 'UTC',
      'HH24:MI'
    ) AS window_start_utc,
    TO_CHAR(
      watermark_before AT TIME ZONE 'UTC',
      'HH24:MI:SS'
    ) AS wm_before_utc,
    reason_code,
    disposition
FROM dq_stream_decisions
ORDER BY delivery_seq;
~~~

Kết quả chính:

~~~text
D01 E01 W0  ELIGIBLE_ON_TIME            ON_TIME
D02 E02 W0  ELIGIBLE_ON_TIME            ON_TIME
D03 E03 W1  ELIGIBLE_ON_TIME            ON_TIME
D04 E04 W0  ELIGIBLE_ON_TIME            ON_TIME
D05 E05 W1  ELIGIBLE_ON_TIME            ON_TIME
D06 E06 W0  ELIGIBLE_ON_TIME            ON_TIME
D07 E07 W0  LATE_WITHIN_ALLOWED_LATENESS LATE_ACCEPTED
D08 E08 W1  ELIGIBLE_ON_TIME            ON_TIME
D09 E09 W0  LATE_WITHIN_ALLOWED_LATENESS LATE_ACCEPTED
D10 E10 W0  TOO_LATE_AFTER_CLEANUP      TOO_LATE
D11 E11 W2  ELIGIBLE_ON_TIME            ON_TIME
D12 E12 W1  INVALID_AMOUNT_FORMAT       HOLD_INVALID
D13 E13 W1  ELIGIBLE_ON_TIME            ON_TIME
D14 E05 W1  IDENTICAL_REPLAY            SKIP_IDENTICAL_REPLAY
D15 E14 W1  LATE_WITHIN_ALLOWED_LATENESS LATE_ACCEPTED
D16 E15 W1  TOO_LATE_AFTER_CLEANUP      TOO_LATE
D17 E16 W2  ELIGIBLE_ON_TIME            ON_TIME
~~~

Để xem nhãn W0/W1/W2, có thể ánh xạ từ giá trị `window_start_utc=10:00/10:05/10:10`. SQL thực in giờ, không tự sinh chữ W0.

## 15. PostgreSQL: đối soát counts và tổng tiền

### 15.1. Bảo toàn 17 physical deliveries

~~~sql
SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(*) FILTER (
      WHERE disposition='ON_TIME'
    ) AS on_time,
    COUNT(*) FILTER (
      WHERE disposition='LATE_ACCEPTED'
    ) AS late_accepted,
    COUNT(*) FILTER (
      WHERE disposition='TOO_LATE'
    ) AS too_late,
    COUNT(*) FILTER (
      WHERE disposition='HOLD_INVALID'
    ) AS invalid,
    COUNT(*) FILTER (
      WHERE disposition='SKIP_IDENTICAL_REPLAY'
    ) AS replay_skipped,
    COUNT(*) FILTER (
      WHERE disposition='HOLD_EVIDENCE'
         OR disposition='HOLD_EVENT_CONFLICT'
    ) AS other_hold
FROM dq_stream_decisions;
~~~

Kết quả:

~~~text
raw_deliveries=17
on_time=10
late_accepted=3
too_late=2
invalid=1
replay_skipped=1
other_hold=0
~~~

Kiểm tra tổng:

\[
10+3+2+1+1+0=17.
\]

Nếu có disposition NULL hoặc record bị nhân ở join, checkpoint/publication phải HOLD và điều tra. Không “cân bảng” bằng cách bỏ những bản không có status.

### 15.2. Tổng tiền theo window đúng grain

~~~sql
SELECT
    window_start,
    window_end,
    COUNT(*) FILTER (
      WHERE disposition='ON_TIME'
    ) AS on_time_events,
    COUNT(*) FILTER (
      WHERE disposition='LATE_ACCEPTED'
    ) AS late_accepted_events,
    SUM(amount_vnd) FILTER (
      WHERE disposition='ON_TIME'
    ) AS initial_sum_vnd,
    COALESCE(
      SUM(amount_vnd) FILTER (
        WHERE disposition='LATE_ACCEPTED'
      ), 0
    ) AS late_delta_vnd,
    SUM(amount_vnd) FILTER (
      WHERE disposition IN (
        'ON_TIME','LATE_ACCEPTED'
      )
    ) AS window_sum_vnd
FROM dq_stream_decisions
WHERE disposition IN ('ON_TIME','LATE_ACCEPTED')
GROUP BY window_start,window_end
ORDER BY window_start;
~~~

Kỳ vọng:

~~~text
W0: on_time=4 late=2 initial=1300 delta=1600 sum=2900
W1: on_time=4 late=1 initial=2800 delta=1300 sum=4100
W2: on_time=2 late=0 initial=2600 delta=0    sum=2600
~~~

Chỉ tính **các event đủ bằng chứng trong window policy**, không đem D10/D16 hay D12 vào SUM, không cộng D14 replay.

### 15.3. Reconciliation tổng accepted/side output

~~~sql
SELECT
    COUNT(*) FILTER (
      WHERE disposition IN (
        'ON_TIME','LATE_ACCEPTED'
      )
    ) AS accepted_events,
    COALESCE(
      SUM(amount_vnd) FILTER (
        WHERE disposition IN (
          'ON_TIME','LATE_ACCEPTED'
        )
      ),0
    ) AS accepted_amount_vnd,
    COUNT(*) FILTER (
      WHERE disposition='TOO_LATE'
    ) AS too_late_events,
    COALESCE(
      SUM(amount_vnd) FILTER (
        WHERE disposition='TOO_LATE'
      ),0
    ) AS too_late_amount_vnd
FROM dq_stream_decisions;
~~~

Kết quả: **13 accepted events**, **9.600 VND**, **2 too-late events**, **2.400 VND** ở side output. Đây là số liệu của bộ nhận được, **không phải doanh thu được chứng nhận toàn nguồn**.

### 15.4. Changelog theo thứ tự arrival

Để chứng minh cửa sổ được sửa khi event muộn đến, tính running sum **trên các record được nhận** rồi chỉ chọn những records LATE_ACCEPTED:

~~~sql
WITH accepted AS (
    SELECT
        delivery_seq,
        delivery_id,
        window_start,
        disposition,
        SUM(amount_vnd) OVER (
            PARTITION BY window_start
            ORDER BY delivery_seq
            ROWS BETWEEN UNBOUNDED PRECEDING
              AND CURRENT ROW
        ) AS current_window_sum
    FROM dq_stream_decisions
    WHERE disposition IN (
        'ON_TIME','LATE_ACCEPTED'
    )
)
SELECT
    delivery_id,
    window_start,
    current_window_sum
FROM accepted
WHERE disposition='LATE_ACCEPTED'
ORDER BY delivery_seq;
~~~

Kỳ vọng:

~~~text
D07 W0 current_window_sum=2000
D09 W0 current_window_sum=2900
D15 W1 current_window_sum=4100
~~~

Đây là **minh họa running aggregate sau mỗi late record**, không phải engine trigger thật: initial firing xảy ra khi upstream watermark đạt window_end. Cần lấy watermark signal từ nguồn/operator để thực hiện triggers thực, không suy trigger chỉ từ SUM.

### 15.5. Hai mức chất lượng khác nhau

| Chỉ số | Giá trị trên sample | Ý nghĩa |
|---|---:|---|
| Raw deliveries | 17 | Đã nhận 17 physical attempts |
| Unique event IDs | 16 | Một retry trùng |
| Event ID được nhận vào window | 13 | 10 on-time + 3 late |
| Event ID quá hạn | 2 | Cần side output/restatement |
| Event ID invalid | 1 | Cần source correction |
| Accepted amount | 9.600 VND | Tổng trong streaming policy |
| Too-late amount | 2.400 VND | Chưa tính trong window |
| Source expected event count | Chưa xác minh | Cần manifest/offset evidence |
| Business-certified revenue | Chưa xác minh | Cần accuracy/coverage và approval |

Không tự điền “Completeness=13/13=100%” nếu mẫu số thực tế là **expected source population chưa xác định**. Accepted subset đã loại các bản khó nên tỷ lệ đẹp không tự chứng minh đầu vào tốt.

## 16. PostgreSQL: kiểm tra ranh giới và ngoại lệ

### 16.1. Kiểm thử dấu bằng tại window boundary

~~~sql
SELECT
    delivery_id,
    event_at,
    window_start,
    window_end,
    disposition
FROM dq_stream_decisions
WHERE delivery_id IN ('D03','D07','D10','D15','D16')
ORDER BY delivery_seq;
~~~

Kỳ vọng:

- D03 event time đúng 10:05 → window_start 10:05 (W1).
- D07 watermark đúng 10:05 → W0 LATE_ACCEPTED.
- D10 watermark đúng 10:07 → W0 TOO_LATE.
- D15 watermark đúng 10:10 → W1 LATE_ACCEPTED.
- D16 watermark đúng 10:12 → W1 TOO_LATE.

Một test bỏ dấu bằng có thể thay nhiều quyết định dù amount không đổi.

### 16.2. Xem side output riêng

~~~sql
SELECT
    delivery_id,
    event_id,
    event_at,
    watermark_before,
    window_end,
    cleanup_at,
    amount_vnd,
    reason_code
FROM dq_stream_decisions
WHERE disposition='TOO_LATE'
ORDER BY delivery_seq;
~~~

Trả **D10/E10** và **D16/E15**. Hai dòng này cần durable exception store; không tự xóa vì state window không còn.

### 16.3. Xem lỗi validity và replay riêng

~~~sql
SELECT
    delivery_id,
    event_id,
    amount_raw,
    reason_code,
    disposition
FROM dq_stream_decisions
WHERE disposition IN (
    'HOLD_INVALID','SKIP_IDENTICAL_REPLAY'
)
ORDER BY delivery_seq;
~~~

Trả D12 `oops`, D14 identical replay. Đây là hai nguyên nhân khác nhau; không gộp vào “late record” để tính late rate.

### 16.4. Mô phỏng trạng thái initial close và cleanup sau D17

Hai tín hiệu watermark-only từ upstream sau D17:

~~~sql
CREATE TEMP TABLE dq_stream_wm_signals (
    signal_id TEXT PRIMARY KEY,
    watermark_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_stream_wm_signals VALUES
 ('AFTER_D17_CLOSE_W2','2026-12-09 10:15:00+00'),
 ('LATER_CLEANUP_W2','2026-12-09 10:17:00+00');

SELECT
    s.signal_id,
    d.window_start,
    MAX(d.window_end) AS window_end,
    BOOL_AND(s.watermark_at>=d.window_end)
        AS initial_close_reached,
    BOOL_AND(s.watermark_at>=d.cleanup_at)
        AS cleanup_reached
FROM dq_stream_wm_signals AS s
CROSS JOIN dq_stream_decisions AS d
WHERE d.disposition IN ('ON_TIME','LATE_ACCEPTED')
GROUP BY s.signal_id,d.window_start
ORDER BY s.signal_id,d.window_start;
~~~

Tại signal 10:15, W2 **đã đến initial close** nhưng chưa đến cleanup 10:17. Tại signal 10:17, W2 **đã đến cleanup**. W0/W1 đã cleanup trước đó. Bảng signal là control metadata, **không được cộng vào source deliveries**.

### 16.5. Quarantine không phải bản ghi bị xóa

Một hệ thống thực cần ghi:

~~~text
delivery_id, event_id, source_offset
raw payload and raw event_time text
parsed event_time / parse error
processing_at, wm_before
window_start/end, cleanup deadline
primary reason + all rule statuses
reference snapshot ID, rule version
disposition, owner, evidence, audit time
correction/replay and publication status
~~~

Nếu reference có lỗi 503, pipeline nên phân luồng `ERROR_EVALUATING`, không dùng dữ liệu reference cũ mà không version rồi gọi là PASSED. Nếu không thể ghi durable quarantine, không tự đánh dấu source checkpoint đã an toàn.

## 17. Chống dùng watermark của toàn bộ dữ liệu để đánh giá quá khứ

Một lỗi phân tích hay gặp:

~~~sql
SELECT
  r.*,
  MAX(event_at) OVER () - INTERVAL '2 minutes'
    AS wrong_watermark_for_every_row
FROM dq_stream_raw AS r;
~~~

Nó nhìn **toàn bộ dataset**, kể cả events chưa đến ở thời điểm D01/D02, rồi gán cùng watermark cho mọi hàng. Kết quả các bản sớm có thể bị đánh giá late giả.

Để tái hiện real-time cần:

1. Watermark-before có nguồn và thứ tự signal.
2. Thứ tự record arrival/partition, checkpoint/epoch.
3. Mô hình watermark generator được version hóa nếu tự tính.
4. Một bộ dữ liệu biết rõ window policy và allowed lateness.
5. Test late events trước và sau cleanup.
6. Tách source event time khỏi thời gian xử lý query replay.

**Truy vấn SQL demo đã ghi tường minh watermark-before** để tránh sử dụng thông tin tương lai và giữ khả năng kiểm chứng. Trong hệ thống thực, nó là một phần của operator metadata/timeline, không phải lúc nào cũng là cột đính kèm vào từng message từ nguồn.

## 18. Java 17: mô phỏng event-time windows và watermark

Ví dụ Java 17 tính cùng 17 deliveries và cùng policy như PostgreSQL. Dùng `Instant`/`Duration` cho thời gian và `long` số nguyên VND; `Math.addExact` giúp phát hiện overflow khi cộng. Chương trình xem `watermark_before` là **tín hiệu upstream đã biết trước khi xử lý mỗi record**, không tạo watermark bằng cách nhìn trước cả tập.

Đây là chương trình mô phỏng **một snapshot trên bộ nhớ** để kiểm tra thuật toán. Nó không thay thế checkpoint/transaction state bền vững của Kafka Streams, Flink hoặc các stream processor.

### 18.1. Chương trình Java 17 hoàn chỉnh

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class EventTimeWatermarkLesson {
    static final Duration WINDOW = Duration.ofMinutes(5);
    static final Duration LATENESS = Duration.ofMinutes(2);
    static final Duration MAX_FUTURE_SKEW =
        Duration.ofMinutes(5);

    enum Status {
        ON_TIME, LATE_ACCEPTED, TOO_LATE,
        HOLD_INVALID, HOLD_EVIDENCE,
        HOLD_EVENT_CONFLICT, SKIP_IDENTICAL_REPLAY
    }

    record Raw(
        int seq, String deliveryId,
        String eventId, String orderId,
        Instant eventAt, Instant processedAt,
        Instant watermarkBefore, String amountRaw
    ) {}

    record Result(
        Raw raw, Instant start, Long amount,
        Status status, String reason
    ) {}

    static Instant at(String time) {
        return Instant.parse(
            "2026-12-09T" + time + "Z");
    }

    static Raw d(
        int seq, String id, String eventId,
        String orderId, String eventTime,
        String processingTime, String wm, String amount
    ) {
        return new Raw(
            seq,id,eventId,orderId,
            at(eventTime),at(processingTime),
            at(wm),amount
        );
    }

    static List<Raw> sample() {
        return List.of(
            d(1,"D01","E01","O001",
              "10:00:30","10:00:40","09:59:00","100"),
            d(2,"D02","E02","O002",
              "10:02:10","10:02:30","10:00:00","200"),
            d(3,"D03","E03","O003",
              "10:05:00","10:05:10","10:00:30","300"),
            d(4,"D04","E04","O004",
              "10:04:40","10:05:20","10:01:00","400"),
            d(5,"D05","E05","O005",
              "10:07:10","10:07:20","10:02:00","500"),
            d(6,"D06","E06","O006",
              "10:03:40","10:07:30","10:03:00","600"),
            d(7,"D07","E07","O007",
              "10:04:00","10:08:00","10:05:00","700"),
            d(8,"D08","E08","O008",
              "10:09:50","10:10:05","10:05:20","800"),
            d(9,"D09","E09","O009",
              "10:04:59","10:10:10","10:06:30","900"),
            d(10,"D10","E10","O010",
              "10:04:30","10:10:20","10:07:00","1000"),
            d(11,"D11","E11","O011",
              "10:11:10","10:11:15","10:07:00","1100"),
            d(12,"D12","E12","O012",
              "10:08:30","10:11:20","10:07:20","oops"),
            d(13,"D13","E13","O013",
              "10:09:00","10:11:30","10:08:00","1200"),
            d(14,"D14","E05","O005",
              "10:07:10","10:11:40","10:09:00","500"),
            d(15,"D15","E14","O014",
              "10:08:00","10:12:00","10:10:00","1300"),
            d(16,"D16","E15","O015",
              "10:08:30","10:12:30","10:12:00","1400"),
            d(17,"D17","E16","O016",
              "10:12:40","10:13:00","10:12:30","1500")
        );
    }

    // Separately authorized reference snapshot, not from raw.
    static Map<String,Long> references() {
        return Map.ofEntries(
            Map.entry("E01",100L),
            Map.entry("E02",200L),
            Map.entry("E03",300L),
            Map.entry("E04",400L),
            Map.entry("E05",500L),
            Map.entry("E06",600L),
            Map.entry("E07",700L),
            Map.entry("E08",800L),
            Map.entry("E09",900L),
            Map.entry("E10",1000L),
            Map.entry("E11",1100L),
            Map.entry("E12",1200L),
            Map.entry("E13",1200L),
            Map.entry("E14",1300L),
            Map.entry("E15",1400L),
            Map.entry("E16",1500L)
        );
    }

    static Instant windowStart(Instant time) {
        long width=WINDOW.getSeconds();
        return Instant.ofEpochSecond(
            Math.floorDiv(time.getEpochSecond(),width)*width);
    }

    static boolean samePayload(Raw a, Raw b) {
        return Objects.equals(a.eventId(),b.eventId())
            && Objects.equals(a.orderId(),b.orderId())
            && Objects.equals(a.eventAt(),b.eventAt())
            && Objects.equals(a.amountRaw(),b.amountRaw());
    }

    static Result result(
        Raw r, Instant start, Long amount,
        Status status, String reason
    ) {
        return new Result(r,start,amount,status,reason);
    }

    static List<Result> classify(
        List<Raw> raw, Map<String,Long> references
    ) {
        List<Raw> input=new ArrayList<>(raw);
        input.sort(Comparator.comparingInt(Raw::seq));

        Set<Integer> seqs=new HashSet<>();
        Set<String> deliveries=new HashSet<>();
        Map<String,Raw> first=new HashMap<>();
        Set<String> conflicting=new HashSet<>();
        for (Raw r: input) {
            if (!seqs.add(r.seq())
                || !deliveries.add(r.deliveryId())) {
                throw new IllegalStateException(
                    "Physical delivery collision");
            }
            if (r.eventId()!=null) {
                Raw original=first.putIfAbsent(
                    r.eventId(),r);
                if (original!=null
                    && !samePayload(original,r)) {
                    conflicting.add(r.eventId());
                }
            }
        }

        List<Result> out=new ArrayList<>();
        Instant previousWm=null;
        for (Raw r: input) {
            Instant wm=r.watermarkBefore();
            if (wm==null) {
                throw new IllegalStateException(
                    "Missing watermark metadata");
            }
            if (previousWm!=null
                && wm.isBefore(previousWm)) {
                throw new IllegalStateException(
                    "WATERMARK_REGRESSION at "
                    + r.deliveryId());
            }
            previousWm=wm;

            Instant start=r.eventAt()==null
                ? null : windowStart(r.eventAt());

            if (r.eventId()==null
                || r.eventId().isBlank()
                || r.orderId()==null
                || !r.orderId().matches("O[0-9]{3}")) {
                out.add(result(r,start,null,
                    Status.HOLD_INVALID,"INVALID_IDENTITY"));
                continue;
            }

            if (conflicting.contains(r.eventId())) {
                out.add(result(r,start,null,
                    Status.HOLD_EVENT_CONFLICT,
                    "EVENT_ID_PAYLOAD_CONFLICT"));
                continue;
            }
            if (first.get(r.eventId())!=r) {
                out.add(result(r,start,null,
                    Status.SKIP_IDENTICAL_REPLAY,
                    "IDENTICAL_REPLAY"));
                continue;
            }

            if (r.eventAt()==null) {
                out.add(result(r,null,null,
                    Status.HOLD_INVALID,"MISSING_EVENT_TIME"));
                continue;
            }
            if (r.eventAt().isAfter(
                    r.processedAt().plus(MAX_FUTURE_SKEW))) {
                out.add(result(r,start,null,
                    Status.HOLD_INVALID,"FUTURE_EVENT_TIME"));
                continue;
            }
            if (r.amountRaw()==null
                || !r.amountRaw().matches("[0-9]{1,12}")) {
                out.add(result(r,start,null,
                    Status.HOLD_INVALID,"INVALID_AMOUNT_FORMAT"));
                continue;
            }
            long amount=Long.parseLong(r.amountRaw());
            if (amount<=0) {
                out.add(result(r,start,amount,
                    Status.HOLD_INVALID,"NON_POSITIVE_AMOUNT"));
                continue;
            }

            Long expected=references.get(r.eventId());
            if (expected==null) {
                out.add(result(r,start,amount,
                    Status.HOLD_EVIDENCE,"REFERENCE_NOT_FOUND"));
                continue;
            }
            if (amount!=expected.longValue()) {
                out.add(result(r,start,amount,
                    Status.HOLD_EVIDENCE,
                    "AMOUNT_REFERENCE_MISMATCH"));
                continue;
            }

            Instant end=start.plus(WINDOW);
            Instant cleanup=end.plus(LATENESS);
            if (!wm.isBefore(cleanup)) {
                out.add(result(r,start,amount,
                    Status.TOO_LATE,"TOO_LATE_AFTER_CLEANUP"));
            } else if (!wm.isBefore(end)) {
                out.add(result(r,start,amount,
                    Status.LATE_ACCEPTED,
                    "LATE_WITHIN_ALLOWED_LATENESS"));
            } else {
                out.add(result(r,start,amount,
                    Status.ON_TIME,"ELIGIBLE_ON_TIME"));
            }
        }
        return out;
    }

    static boolean accepted(Status s) {
        return s==Status.ON_TIME
            || s==Status.LATE_ACCEPTED;
    }

    static Map<Instant,Long> windowTotals(
        List<Result> results
    ) {
        Map<Instant,Long> sums=new TreeMap<>();
        for (Result r: results) {
            if (accepted(r.status())) {
                sums.merge(r.start(),r.amount(),
                    Math::addExact);
            }
        }
        return sums;
    }

    static void verify(List<Result> results) {
        EnumMap<Status,Integer> count=
            new EnumMap<>(Status.class);
        for (Result r: results) {
            count.merge(r.status(),1,Integer::sum);
        }
        if (results.size()!=17
            || count.getOrDefault(Status.ON_TIME,0)!=10
            || count.getOrDefault(Status.LATE_ACCEPTED,0)!=3
            || count.getOrDefault(Status.TOO_LATE,0)!=2
            || count.getOrDefault(Status.HOLD_INVALID,0)!=1
            || count.getOrDefault(
                Status.SKIP_IDENTICAL_REPLAY,0)!=1
            || count.getOrDefault(Status.HOLD_EVIDENCE,0)!=0
            || count.getOrDefault(
                Status.HOLD_EVENT_CONFLICT,0)!=0) {
            throw new IllegalStateException(
                "Disposition counts changed");
        }
        Map<Instant,Long> totals=windowTotals(results);
        if (totals.size()!=3
            || totals.get(at("10:00:00"))!=2900L
            || totals.get(at("10:05:00"))!=4100L
            || totals.get(at("10:10:00"))!=2600L) {
            throw new IllegalStateException(
                "Window golden totals failed");
        }
    }

    static final class Observer {
        final List<Instant> windows=List.of(
            at("10:00:00"),at("10:05:00"),at("10:10:00"));
        final Map<Instant,Long> sums=new TreeMap<>();
        final Map<Instant,Integer> revisions=new TreeMap<>();
        final Set<Instant> fired=new HashSet<>();
        final Set<Instant> cleaned=new HashSet<>();

        void watermark(Instant wm) {
            for (Instant start: windows) {
                Instant end=start.plus(WINDOW);
                if (!fired.contains(start)
                    && !wm.isBefore(end)) {
                    fired.add(start);
                    revisions.put(start,1);
                    System.out.printf(Locale.ROOT,
                        "INITIAL %s rev=1 sum=%d%n",
                        start,sums.getOrDefault(start,0L));
                }
                if (!cleaned.contains(start)
                    && !wm.isBefore(end.plus(LATENESS))) {
                    cleaned.add(start);
                    System.out.println("CLEANUP "+start);
                }
            }
        }

        void accept(Result r) {
            watermark(r.raw().watermarkBefore());
            if (!accepted(r.status())) return;
            sums.merge(r.start(),r.amount(),Math::addExact);
            if (r.status()==Status.LATE_ACCEPTED) {
                if (!fired.contains(r.start())) {
                    throw new IllegalStateException(
                        "Late event before initial emission");
                }
                int version=revisions.merge(
                    r.start(),1,Integer::sum);
                System.out.printf(Locale.ROOT,
                    "UPDATE %s rev=%d sum=%d%n",
                    r.start(),version,sums.get(r.start()));
            }
        }
    }

    public static void main(String[] args) {
        List<Raw> raw=sample();
        List<Result> results=classify(raw,references());
        verify(results);

        Observer observer=new Observer();
        for (Result r: results) {
            System.out.printf(Locale.ROOT,
                "%s %s -> %s (%s)%n",
                r.raw().deliveryId(),r.raw().eventId(),
                r.status(),r.reason());
            observer.accept(r);
        }

        // Control-only watermark signals after the last record.
        observer.watermark(at("10:15:00"));
        observer.watermark(at("10:17:00"));

        // Conflict test: change one replay payload, keep event ID.
        List<Raw> changed=new ArrayList<>(raw);
        for (int i=0; i<changed.size(); i++) {
            Raw r=changed.get(i);
            if ("D14".equals(r.deliveryId())) {
                changed.set(i,new Raw(
                    r.seq(),r.deliveryId(),r.eventId(),
                    r.orderId(),r.eventAt(),r.processedAt(),
                    r.watermarkBefore(),"550"));
            }
        }
        List<Result> conflicting=classify(
            changed,references());
        for (String id: List.of("D05","D14")) {
            Result r=conflicting.stream()
                .filter(x -> id.equals(x.raw().deliveryId()))
                .findFirst().orElseThrow();
            if (r.status()!=Status.HOLD_EVENT_CONFLICT) {
                throw new IllegalStateException(
                    "Conflict was not held: "+id);
            }
        }
        System.out.println(
            "Conflict: D05 and D14 HOLD_EVENT_CONFLICT");
        System.out.println("Golden tests PASS");
    }
}
~~~

### 18.2. Các kết quả quan trọng

~~~text
INITIAL 2026-12-09T10:00:00Z rev=1 sum=1300
UPDATE  2026-12-09T10:00:00Z rev=2 sum=2000
UPDATE  2026-12-09T10:00:00Z rev=3 sum=2900
CLEANUP 2026-12-09T10:00:00Z

INITIAL 2026-12-09T10:05:00Z rev=1 sum=2800
UPDATE  2026-12-09T10:05:00Z rev=2 sum=4100
CLEANUP 2026-12-09T10:05:00Z

INITIAL 2026-12-09T10:10:00Z rev=1 sum=2600
CLEANUP 2026-12-09T10:10:00Z

Conflict: D05 and D14 HOLD_EVENT_CONFLICT
Golden tests PASS
~~~

Chương trình còn in từng dòng D01–D17 với disposition; bảng trên chỉ trích những sự kiện về window outputs và golden tests.

### 18.3. Những điều mã minh họa cố ý không khẳng định

- `classify` biết cả snapshot để phát hiện conflict. Trong stream thực, conflict có thể xuất hiện **sau khi bản đầu đã publish** và cần correction/retraction.
- `Observer.watermark` chạy **trước** khi event có watermark-before đó được áp. Vì vậy initial W0 xảy ra trước D07, cleanup W0 xảy ra trước D10.
- Java đang dùng snapshot metadata giả lập, không chạy cùng job checkpoint với nguồn/broker.
- Mã không triển khai outbox hoặc external settlement, nên **không có bảo đảm exactly-once end-to-end**.
- Hệ thống thật cần retention riêng của event ID dedup ledger, window state, source offset và late side output.
- Nếu dùng engine khác, cần xác nhận API boundary (đơn vị mili-giây và dấu bằng) bằng golden tests, không sao chép `wm>=end` từ ví dụ mà bỏ qua semantics thực của engine.
- Nếu correction thay amount đã cộng, phải **trừ/retract** contribution cũ và thêm bản được duyệt, không chỉ cộng amount mới.

## 19. Kiến trúc triển khai trong pipeline DATA_QUALITY

### 19.1. Các tầng dữ liệu và quyết định

~~~text
SOURCE + BROKER
  | raw event, event ID, source partition/offset
  v
INGESTION (raw immutable + timestamps)
  | strict parse, source identity, source evidence
  v
WATERMARK GENERATION / OPERATOR
  | watermark progress per partition, idle signal
  v
EVENT-TIME WINDOW ASSIGNMENT + DQ RULES
  | on-time, late, too-late, invalid, replay
  +--> ON_TIME / LATE_ACCEPTED
  |     | state update + changelog revision
  |     v
  |   MATERIALIZED WINDOW VIEW (provisional)
  |
  +--> TOO_LATE -> durable side output -> business review
  +--> HOLD_INVALID/EVIDENCE -> quarantine
  +--> REPLAY -> audit, no second effect
  +--> CONFLICT -> incident/correction
  |
  v
CHECKPOINT / RECONCILIATION
  | source offsets, event ledger, window state, versions
  v
PUBLICATION GATE
  | business evidence and critical rule checks
  +--> APPROVED -> consumer/report
  +--> HOLD -> exception workflow
~~~

### 19.2. Source offset và watermark phải sống song song

Một Kafka partition có thể đã consume đến offset500 nhưng watermark chỉ đến10:10 do bản chậm. Ngược lại, watermark nhanh không bảo đảm source offset không bị gap khi replay.

Cần theo dõi:

- Stream/partition offset, checkpoint epoch và lag.
- Source/broker expected messages/manifest.
- Watermark per partition, merged watermark và idle state.
- Raw/event IDs, duplicates, conflicting payloads.
- Window firing/revision, cleanup và correction lineage.
- Quarantine/side output có delivery guarantee.
- Publication version và quyền dùng dữ liệu.

Không dùng duy nhất một biến `max_event_at` làm cả checkpoint nguồn và watermark.

### 19.3. Chính sách gộp/split khi sửa quá hạn

Nếu D10 và D16 sau này được nghiệp vụ xác minh là giao dịch thật cần báo cáo, có thể:

1. Ghi verified correction events vào một luồng correction với source ID và version.
2. Xác định affected windows và consumer snapshots.
3. Recompute trạng thái theo **đúng policy version** hoặc phát restatement có nhãn policy mới.
4. Dùng revision monotone và idempotent upsert/retraction ở downstream.
5. Giữ as-was-known report và restated report.
6. Không im lặng đưa D10/D16 thành events đã ON_TIME ban đầu.

Một corrected report có thể khác tổng **9.600** minh họa; phải ghi rõ nguyên nhân tăng/giảm, không gọi policy stream ban đầu là “sai” nếu nó đã tuân contract đã duyệt.

### 19.4. Khi thiếu reference

Nếu stream không được phép dùng khi thiếu source of truth, trạng thái `HOLD_EVIDENCE` phải chặn publication. Nếu chỉ có yêu cầu visualization tạm, có thể hiển thị provisional counts với **nhãn rõ và không gắn nhãn accuracy đã được kiểm chứng**.

Không dùng `COALESCE(missing_reference, amount_raw)` để nói đã đối soát, vì dữ liệu được dùng làm bằng chứng cho chính nó.

## 20. Chỉ số, SLI/SLO và giám sát watermark

### 20.1. Mỗi chỉ số phải có mẫu số

| SLI | Cách tính | Dùng để |
|---|---|---|
| `raw_delivery_count` | Physical deliveries | Volume |
| `unique_event_id_count` | Event IDs distinct theo source | Replay profile |
| `on_time_window_count` | ON_TIME deliveries | Ban đầu window |
| `late_accepted_count` | Late accepted deliveries | Churn của window |
| `too_late_rate` | TOO_LATE / valid unique evaluated events | Sức khỏe late policy |
| `invalid_event_rate` | HOLD_INVALID / raw deliveries | Validity nguồn |
| `evidence_hold_rate` | HOLD_EVIDENCE / raw deliveries | Độ bao phủ đối soát |
| `dedup_skipped_rate` | Identical replays / raw deliveries | Chống nạp trùng |
| `future_event_rate` | Events vượt source clock-skew contract | Timestamp validity |
| `watermark_lag_seconds` | Observer clock − watermark | Tiến độ event time, cần biết thời gian đồng hồ |
| `watermark_regression_count` | Tín hiệu watermark bị lùi | Recovery/partition correctness |
| `watermark_spread_seconds` | Max−min across active partitions | Skew và idle |
| `window_update_count` | Revisions phát ra sau initial | Churn downstream |
| `source_to_process_p95` | Process time − source event time | End-to-end timeliness |
| `broker_to_process_p95` | Process time − broker ingestion time | Consumer lag |
| `window_initial_latency` | First emission time − window end | Delay khi có initial result |
| `business_final_latency` | Approval time − window end | SLA report cuối |
| `late_side_output_age_p95` | Tuổi ngoại lệ TOO_LATE chưa đóng | Xử lý bù |
| `reconciliation_difference` | Window sums vs approved reference | Accuracy |
| `restatement_rate` | Windows có phiên bản sửa / windows đã công bố | Ổn định báo cáo |

**Tránh nhầm denominator:** dataset có 17 physical deliveries, 16 event IDs unique, 13 accepted events. Nếu tính TOO_LATE rate, phải tuyên bố rõ loại population: ví dụ **2 trên 15 unique events hợp lệ và đã có reference**, sau khi loại E12 invalid (16−1=15). Đừng trộn 2/17 với 2/15 rồi nói hệ thống cải thiện mà chỉ vì đổi mẫu số.

### 20.2. KPI thực hành trên dataset

| Chỉ số | Giá trị |
|---|---:|
| Raw physical deliveries | 17 |
| Distinct logical event IDs | 16 |
| ON_TIME | 10 |
| LATE_ACCEPTED | 3 |
| TOO_LATE | 2 |
| HOLD_INVALID | 1 |
| Identical replay skipped | 1 |
| Window accepted events | 13 |
| Accepted amount VND | 9.600 |
| Too-late side amount VND | 2.400 |
| W0 initial amount → last streaming revision | 1.300 → 2.900 |
| W1 initial amount → last streaming revision | 2.800 → 4.100 |
| W2 amount after watermark-only close | 2.600 |
| Business expected source event population | Chưa được chứng minh |

`13/16` là tỷ lệ accepted trên unique observed IDs, **không** là completeness toàn nguồn. D10/D16 quá hạn có thể vẫn là business data thật, D12 invalid chưa có kết luận; cần xử lý các nhóm này trong publication gate.

### 20.3. Ví dụ SLO

Một sản phẩm dữ liệu có thể định nghĩa:

- 100% window revisions có source IDs, policy version và idempotent key.
- 100% TOO_LATE events được ghi durable side output hoặc một ngoại lệ có bằng chứng.
- 0 bản thiếu/invalid timestamp được ép thành event time thật mà không có phê duyệt.
- 0 event ID identical replay tạo thêm amount lần hai.
- 100% watermark regressions được phát hiện và điều tra.
- 99% accepted events được xử lý trong source-to-processing SLO đã được consumer đồng ý.
- 100% critical source/reference errors ngăn công bố nghiệp vụ cuối.
- P95 thời gian xử lý backlog TOO_LATE không vượt SLA đã được owner duyệt.

Đây là các mục tiêu **minh họa**, không phải chuẩn mặc định cho mọi ngành. Nên chọn dựa trên source, phân bố trễ, mức rủi ro của CDE, volume, state budget và khả năng bù/truy vết.

### 20.4. Phân biệt nhanh nhưng thiếu và chậm nhưng đủ

Một sản phẩm giảm watermark lag từ 5 phút xuống 1 phút có thể phát initial result sớm hơn, nhưng đồng thời tăng TOO_LATE nếu source thường đến chậm. Một dashboard nên luôn đặt **latency và completeness/late rates cạnh nhau**, không tối ưu một số duy nhất.

## 21. Quản trị chính sách thời gian và thay đổi version

### 21.1. Những field phải lưu với một kết quả window

~~~yaml
data_product: orders-stream
source_stream: orders-vn
source_snapshot_id: demo-source-v1
source_partition_set: example-partitions
window_type: tumbling
window_size: PT5M
timezone: UTC
window_boundary: "[start,end)"
watermark_policy_version: wm-demo-v1
watermark_origin: upstream-signal
allowed_lateness: PT2M
event_time_field: event_at
amount_unit: VND_INTEGER
dq_rule_version: dq-demo-v1
reference_snapshot_id: demo-verified-reference-v1
publication_policy_version: business-demo-v1
materialization_mode: revisioned-upsert
side_output_policy: durable-exception
~~~

Production cần ghi thêm **window key, evaluation cutoff, source offsets, emitted revisions, checksums, actor/approval, processing cluster/job version** và quyền sử dụng dữ liệu.

### 21.2. Không đổi allowed lateness mà giả như dữ liệu được cải thiện

Nếu tăng `L=2` thành 10 phút, một số bản trước đây TOO_LATE có thể vào aggregate. Đó là **đổi policy**, chưa chứng minh nguồn gửi dữ liệu đúng giờ hơn.

Cần báo:
- Policy trước/sau với version và effective time.
- Số events bị đổi disposition và affected windows.
- Tác động state/memory/consumer churn.
- Thay đổi SLO latency và correction workload.
- Kết quả as-published và restated trên cùng policy nếu muốn so trend.

### 21.3. Không mở window đã cleanup bằng thao tác “ép watermark lùi”

Nếu cần thêm bản muộn vào báo cáo, phải dùng **reprocessing có version/correction path**, không sửa watermark đã qua để làm quá khứ như chưa từng được đóng. Điều này đặc biệt quan trọng nếu hệ thống có downstream settlement hoặc audit yêu cầu truy vết.

## 22. Những sai lầm kỹ thuật thường gặp

| Sai lầm | Hậu quả | Giải pháp |
|---|---|---|
| Group theo processing time cho báo cáo business-event time | Một giao dịch rơi sai kỳ | Group theo event_at |
| Dùng `BETWEEN start AND end` cho các windows liền nhau | Đếm đôi event đúng biên | Nửa mở `[start,end)` |
| Đọc `max(event_at)` toàn dataset rồi suy watermark-before | Nhìn trước tương lai, late giả | Watermark theo signal/arrival order |
| Coi watermark là chứng nhận completeness | Bỏ qua events đến rất muộn | Source manifest/offset reconciliation |
| Coi watermark là source checkpoint | Mất/gap source messages | Source offset ledger riêng |
| Lấy max watermark của partitions | Đóng quá sớm theo partition chậm | Min active watermarks theo engine semantics |
| Đánh dấu outage partition thành idle mà không alert | Che thiếu nguồn | Liveness, offset và idle SLI |
| Watermark lùi sau restart | Window state/time logic không nhất quán | Detect regression, versioned restore |
| Dùng timestamp tương lai cho maxSeen | Đóng hàng loạt windows | Clock skew guard, quarantine |
| Cho event invalid vào window vì nó “đúng hạn” | Aggregate sai dù timeline đúng | Validity/accuracy gates trước |
| Tự điền amount từ reference vào raw `oops` | Che lỗi producer, sai lineage | Source correction có chứng cứ |
| Không phân biệt TOO_LATE với INVALID | Sai nguyên nhân/owner | Reason code riêng |
| Quăng TOO_LATE đi không lưu | Không thể restate/audit | Durable side output |
| Tính late rate trên accepted subset | Mẫu số chọn lọc, số đẹp giả | Raw, unique, eligible denominators |
| Coi allowed lateness là số phút processing sleep | Sai trigger, sai SLA | Watermark-driven window semantics |
| Coi initial emission là business final | Báo cáo thiếu bản muộn | Provisional/revision/approval |
| Append mọi revision rồi SUM tất cả | Đếm tiền nhiều lần | Keyed upsert/retract |
| Không giữ revision ở sink | Event cũ overwrite phiên bản mới | Monotone version + idempotency |
| Dedup theo order ID thay event ID | Bỏ các lifecycle events hợp lệ | Business vs event identity |
| Xóa event-id ledger ngay khi state cleanup | Retry quá hạn sinh side effect | Dedup TTL theo replay contract |
| Chọn last-arrival-wins cho event ID conflict | Sai nghĩa nghiệp vụ | HOLD, source correction/retract |
| Dùng timezone server thay business timezone | Lệch cửa sổ ngày | Contract timezone và UTC instants |
| Không kiểm tra precision dấu bằng | Sai decision ở end/cleanup | Golden tests tại exact boundary |
| Chỉ theo dõi watermark lag | Không thấy source mất hoặc errors | Lag + counts + quality + idle metrics |
| Không version hóa policy | Không so được reports qua thời gian | Policy registry, as-was-known/restated |
| Cho checkpoint tiến khi side-output storage lỗi | Mất events cần điều tra | Atomic/durable exception path |
| Hứa exactly-once end-to-end chỉ từ stateful operator | External side effects trùng | Transaction/outbox/idempotent sink |

## 23. Runbook khi nghi ngờ mất, trùng hoặc chốt sai sự kiện

### 23.1. Điều tra theo đúng thứ tự chứng cứ

1. **Xác định window, timezone, phiên bản:** data product, cửa sổ nửa mở, rule version, watermark policy, allowed lateness.
2. **Xác định source event IDs:** kiểm tra raw pointer, partition/offset, source manifest, event_at, ingested_at, processed_at.
3. **Xác minh độ bao phủ nguồn:** source offsets, producer liveness, idle partitions và source outage.
4. **Kiểm tra watermark history:** mốc trước event, merged watermark, watermark regression, idle/resume.
5. **Đánh giá chính xác dấu bằng:** watermark đã tới `window_end` hay `window_end+L`?
6. **Phân biệt lỗi loại nào:** TOO_LATE, INVALID_TIMESTAMP/AMOUNT, REPLAY, CONFLICT, REFERENCE_UNAVAILABLE hay mismatch.
7. **Đối chiếu reference:** chỉ dùng source of truth và snapshot đã xác minh, không suy accuracy từ raw.
8. **Kiểm tra dedup:** một event ID bị gửi lại hay hai sự kiện business khác nhau?
9. **Kiểm tra window revisions:** có initial emission, late update và cleanup? Sink đang lấy revision cuối hay cộng mọi revision?
10. **Kiểm tra late side output:** các bản quá hạn có được ghi bền vững, có owner và SLA không?
11. **Đối soát metrics:** raw/unique/admitted/late/invalid counts, amount, source reference và consumer publication.
12. **Đánh giá tác động:** report tạm đã được dùng, có giao dịch CDE/financial liên quan?
13. **Chọn correction phù hợp:** source correction, replay có version, restatement, hoặc policy change được phê duyệt.
14. **Đảm bảo idempotency:** event ID, source offset và output revision được kiểm tra trước khi ghi lại.
15. **Kết thúc bằng audit:** root cause, owner, source/policy versions, affected windows, test mới và thông báo consumer.

### 23.2. Incident A — D09 xuất hiện muộn nhưng không thấy trong W0

D09 có event time10:04:59, processing time10:10:10, watermark_before10:06:30. Vì W0 cleanup10:07 nên D09 **LATE_ACCEPTED** và phải tăng W0 từ2.000 lên2.900.

Nếu dashboard chỉ hiện2.000, kiểm tra:
- Operator đã cleanup state trước mốc10:07?
- Pipeline nhầm processing clock10:10:10 với watermark10:06:30?
- Sink đã nhận revision3 nhưng UI vẫn đọc revision2?
- Dedup theo order ID vô tình bỏ event E09?
- Cơ chế update/retraction gửi sai key?

Không gọi D09 là TOO_LATE chỉ vì processing time đã quá10:07; chính sách dựa vào **watermark**, không phải đồng hồ máy.

### 23.3. Incident B — D10 “biến mất”

D10 hợp lệ về amount nhưng đến lúc watermark10:07 nên TOO_LATE. Nó phải có trong **late side output**, dù không vào tổng W0. Business owner quyết định có restate báo cáo hay không. Không xóa raw và không cộng +1000 vào W0 mà không có provenance.

### 23.4. Incident C — Partition im lặng, watermark không tiến

Nếu một partition dừng phát, merged watermark có thể kẹt. Kiểm tra source offset lag, liveness, assignment/epoch và idle policy. Không coi idle là “đã nhận đủ”, cũng không dùng watermark max của partition nhanh để tự đóng window khác.

### 23.5. Incident D — Timestamp tương lai làm watermark nhảy

Một raw có event time năm2027 trong khi các event khác còn ở tháng12/2026. Nếu generator dùng maxSeen không lọc, watermark có thể nhảy xa làm các cửa sổ cũ đóng sớm. Cần cách ly timestamp bất thường, xác minh đồng hồ nguồn, restore/backfill window có version và bổ sung clock-skew tests.

## 24. Bài tập thực hành có lời giải

### Bài tập A — Ba loại thời gian

E07 có event_at10:04:00, ingested_at10:07:58 và processed_at10:08:00.

**Lời giải:** Event-to-processing = **4 phút**, ingestion-to-processing = **2 giây**. Event time quyết định W0; thời gian nhận/xử lý đo latency và queue behavior.

### Bài tập B — Event đúng 10:05

E03 có event_at=10:05:00. Nó thuộc window nào?

**Lời giải:** **W1 [10:05,10:10)**. W0 [10:00,10:05) không bao gồm biên phải.

### Bài tập C — Watermark bằng window end

D07 có wm_before=10:05:00, W0 end10:05 và L=2 phút.

**Lời giải:** **LATE_ACCEPTED**, vì \(10{:}05\le W<10{:}07\). Initial result đã phát, còn cập nhật được.

### Bài tập D — Watermark bằng cleanup

D10 có wm_before10:07:00, W0 cleanup10:07.

**Lời giải:** **TOO_LATE**, ghi durable side output và không tự cộng amount1000 vào W0.

### Bài tập E — Trước cleanup một giây

Event W0 có watermark_before10:06:59.

**Lời giải:** **LATE_ACCEPTED**; tại đúng10:07:00 là TOO_LATE theo quy ước bài. Dấu bằng là golden test thiết yếu.

### Bài tập F — Processing chậm nhưng ON_TIME

D06 event10:03:40, processed10:07:30, watermark10:03:00.

**Lời giải:** **ON_TIME** theo window vì watermark <10:05. Delay thực tế **3 phút 50 giây** vẫn phải theo dõi ở SLO.

### Bài tập G — Initial sum W0

W0 nhận đúng hạn amounts100, 200, 400, 600.

**Lời giải:** Initial W0 = **1.300 VND**.

### Bài tập H — Hai revisions muộn

Sau initial1.300, D07 +700 và D09 +900.

**Lời giải:** W0 revision2 **2.000**, revision3 **2.900 VND**. Không SUM tất cả output revisions.

### Bài tập I — Tính W1 và W2

W1 on-time300+500+800+1200, late1300; W2 on-time1100+1500.

**Lời giải:** W1 initial **2.800**, revised **4.100**. W2 **2.600**. Tổng ba windows là **9.600 VND**.

### Bài tập J — Bảo toàn raw deliveries

Có 10 ON_TIME, 3 LATE_ACCEPTED, 2 TOO_LATE, 1 HOLD_INVALID, 1 replay.

**Lời giải:** \(10+3+2+1+1=\mathbf{17}\). Unique event IDs là **16**, accepted logical events **13**.

### Bài tập K — Tổng TOO_LATE

D10 amount1000 và D16 amount1400.

**Lời giải:** **2.400 VND** ở late side output. Không tự cộng vào accepted9.600 mà không có restatement theo nghiệp vụ.

### Bài tập L — Format sai trong window chưa đóng

D12 event time10:08:30, watermark10:07:20, raw amount `oops`. Reference có số dự kiến1200.

**Lời giải:** **HOLD_INVALID**. Không điền1200 vào raw và coi như event đã gửi đúng; yêu cầu source correction hoặc remediation có phê duyệt.

### Bài tập M — Identical replay

D14 là bản giao lại E05, cùng order, event time và amount như D05.

**Lời giải:** **SKIP_IDENTICAL_REPLAY**; nếu cộng thêm500 thì W1 sai. Cần dedup theo source+event ID và payload equality.

### Bài tập N — Conflict cùng event ID

D14 vẫn E05 nhưng amount đổi từ500 sang550.

**Lời giải:** **HOLD_EVENT_CONFLICT** đối với toàn nhóm khi đánh giá snapshot. Với stream online, nếu D05 đã publish, cần incident/correction/retraction, không chọn bản đến cuối.

### Bài tập O — Watermark merged

Partition A watermark10:12, B watermark10:04 và cả hai active.

**Lời giải:** Theo quy tắc min thông dụng, merged watermark là **10:04**. Không lấy max10:12 vì B còn có thể gửi các event cũ.

### Bài tập P — Idle partition

B im lặng20 phút nhưng source chưa xác nhận đã hết events.

**Lời giải:** Có thể đánh dấu idle theo policy để không block processing, nhưng **không** coi nguồn complete. Theo dõi source offset/liveness, resume lateness và source outage riêng.

### Bài tập Q — Timestamp tương lai

Producer đẩy event_at năm2027 trong khi các records khác ở 09/12/2026.

**Lời giải:** Kiểm tra max future skew và source contract trước khi cho tham gia maxSeen watermark. Nếu vượt ngưỡng, **HOLD_FUTURE_TIMESTAMP**, giữ raw; không âm thầm sửa thành processing time.

### Bài tập R — Đổi allowed lateness

Tăng L từ2 lên10 phút giúp một số TOO_LATE trở thành LATE_ACCEPTED trong replay policy mới.

**Lời giải:** Đây là **policy change**, không chứng minh nguồn nhanh hơn. Ghi version/effective time, state cost, decision flips và kết quả as-was-known/restated.

### Bài tập S — Cộng mọi window revisions

Audit W0 có revision sums1300, 2000, 2900. Query `SUM(amount_sum)` cả ba dòng.

**Lời giải:** Trả **6.200**, sai vì cộng ba phiên bản của một window. Current result phải chọn revision cuối **2.900** hoặc xử lý retraction/upsert.

### Bài tập T — Offset đã tiến, watermark chưa tới

D17 đã xử lý, wm_before10:12:30, W2 end10:15.

**Lời giải:** Source checkpoint/offset có thể đã tới D17 nhưng W2 **chưa phát initial result**. Phải có watermark signal tới10:15 trước khi close W2.

### Bài tập U — Mẫu số cho TOO_LATE rate

Có 16 unique observed event IDs, một invalid E12 và hai TOO_LATE.

**Lời giải:** Nếu denominator là **unique valid events có evidence**, nó bằng **15**, rate=**2/15≈13,33%**. Trên physical deliveries, 2/17≈11,76%, là **định nghĩa khác**. Không so chéo khi mẫu số đổi.

### Bài tập V — Watermark nhanh nhưng nguồn thiếu

Dashboard báo watermark lag thấp nhưng một source partition bị outage, chưa có expected manifest.

**Lời giải:** Không thể tuyên bố Completeness100%. Watermark progress không thay source health, offset tracking và đối soát. Trả UNKNOWN/INSUFFICIENT_EVIDENCE theo policy.

## 25. Golden tests và checklist sản xuất

### 25.1. Bộ test hồi quy

| Test | Điều kiện | Kết quả kỳ vọng |
|---|---|---|
| Window end equality | Event10:05:00 | Thuộc W1 |
| WM trước end | W0 WM10:04:59 | ON_TIME |
| WM bằng end | W0 WM10:05:00 | LATE_ACCEPTED |
| WM trước cleanup | W0 WM10:06:59 | LATE_ACCEPTED |
| WM bằng cleanup | W0 WM10:07:00 | TOO_LATE |
| WM W1 end | W1 WM10:10:00 | LATE_ACCEPTED |
| WM W1 cleanup | W1 WM10:12:00 | TOO_LATE |
| D06 delay | Process10:07:30, WM10:03 | ON_TIME |
| D09 accepted late | WM10:06:30 | W0 LATE_ACCEPTED |
| D12 invalid | `oops` | HOLD_INVALID |
| D14 identical | E05 same payload | SKIP, no +500 |
| D14 conflicting | E05 changed amount550 | HOLD conflict |
| Raw count | 17 physical deliveries | 10+3+2+1+1 |
| Unique logical IDs | Duplicate E05 | 16 |
| Accepted count | 10 on-time+3 late | 13 |
| W0 initial | 100+200+400+600 | 1300 |
| W0 updated | +700,+900 | 2000 then 2900 |
| W1 initial/final | 2800,+1300 | 4100 |
| W2 | 1100+1500 | 2600 |
| Total accepted | Three windows | 9600 |
| Total TOO_LATE | D10+D16 | 2400 |
| WM monotone | 17 watermark-before values | No regression |
| WM regression injection | Decrease D15 watermark | Evaluator stops/holds |
| Future event | EventAt far ahead of process time | HOLD_FUTURE_TIMESTAMP |
| Missing event time | NULL | HOLD_INVALID |
| Invalid raw time | `2026-13-40` | Parsing quarantine |
| Reference missing | Valid event, no source reference | HOLD_EVIDENCE |
| Reference outage | Query 503 | ERROR_EVALUATING |
| Two active partitions | A10:12 B10:04 | Merged10:04 |
| Idle partition resume | Old event after resume | Late side output/correction policy |
| WM-only W2 close | WM10:15 | Initial W2=2600 |
| WM-only W2 cleanup | WM10:17 | Cleanup |
| Source checkpoint | D17 consumed | Does not imply W2 closed |
| Same snapshot replay | Same watermark & rule version | Same decisions/sums |
| Changelog revision | W0 rev1,2,3 | Latest2900, not6200 |
| Late restatement | Approved correction | New version and audit |
| Partition offset vector | Multiple partitions | Per-partition positions |
| Side output outage | Cannot persist late event | No silent loss |
| Restart | Restore state, offsets, WM | No duplicate effect |

### 25.2. Checklist triển khai

- [ ] Event/ingestion/processing/source-commit timestamps có ý nghĩa và nguồn rõ.
- [ ] Event timestamp strict parsing, timezone contract, clock skew guards.
- [ ] Source event ID và business order ID phân biệt; event dedup có version/TTL.
- [ ] Window type, size, timezone, boundary `[start,end)` được version hóa.
- [ ] Watermark generator/signal có source, partition, epoch và policy version.
- [ ] Không tính watermark-before bằng max event time của toàn bộ file.
- [ ] Bounded out-of-orderness và allowed lateness được định nghĩa riêng.
- [ ] Kiểm tra toán tử ranh giới tại đúng end và cleanup.
- [ ] Watermark không lùi, có cảnh báo regression và hướng khôi phục.
- [ ] Watermark theo partitions/idle và source-liveness được giám sát riêng.
- [ ] Future timestamps không tự đẩy watermark nhảy xa.
- [ ] Timestamp invalid không tự đổi thành processing time rồi gọi là event time.
- [ ] ON_TIME/LATE_ACCEPTED/TOO_LATE có disposition và reason riêng.
- [ ] HOLD_INVALID, HOLD_EVIDENCE, ERROR_EVALUATING, REPLAY, CONFLICT không bị trộn với TOO_LATE.
- [ ] Side output và quarantine được ghi bền vững có owner/SLA/correction.
- [ ] Window state TTL khác source-event dedup ledger TTL.
- [ ] Initial/update/cleanup được thể hiện bằng keyed revision/upsert/retraction.
- [ ] Consumer không SUM nhiều revisions của cùng một window.
- [ ] Checkpoint/source offsets khác event-time watermark; có atomicity/idempotent sink.
- [ ] Source expected universe và manifest được xác minh độc lập.
- [ ] Không coi watermark progress là chứng nhận completeness.
- [ ] Financial/CDE publication có hard gates và source/reference evidence.
- [ ] Corrections giữ as-was-known và restated results cùng policy version.
- [ ] Dashboard đo latency, late/invalid rate, source coverage, watermark skew cùng nhau.
- [ ] SLI có numerator/denominator/grain, severity, sample size, cutoff và owner.
- [ ] Golden tests có D03/D07/D10/D15/D16 ở đúng các biên.
- [ ] Đã thử event replay, conflict, source outage, idle/resume và restart.
- [ ] Có runbook và retention/backfill khi cửa sổ đã cleanup.
- [ ] Kiểm soát đủ sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**.

## Ghi nhớ

- **Event time chọn cửa sổ nghiệp vụ, processing time đo lúc pipeline xử lý, watermark quyết định thời điểm phát/cập nhật.** Ba loại thông tin không được đánh đồng.
- **Watermark không chứng minh nguồn đã giao đủ.** Phải có offset/manifest và đối soát riêng.
- Với W0 `[10:00,10:05)` và L=2 phút: WM <10:05 là ON_TIME; 10:05≤WM<10:07 là LATE_ACCEPTED; WM≥10:07 là TOO_LATE theo quy ước bài.
- Trên 17 deliveries: **10 ON_TIME, 3 LATE_ACCEPTED, 2 TOO_LATE, 1 HOLD_INVALID, 1 replay**; 13 event contributions tạo các tổng **W0=2.900, W1=4.100, W2=2.600 VND**, tất cả **9.600 VND**. Hai TOO_LATE amount **2.400 VND** cần lưu trong late side output.
- **Không cộng mọi revision cùng một window, không nhân đôi event replay, không tự sửa amount thiếu chứng cứ.** Giữ lineage, watermark history, policy version, source evidence và correction path.
- Một pipeline **DATA_QUALITY** streaming đáng tin kiểm soát cả window correctness, uniqueness, validity, accuracy, completeness, timeliness, checkpoint và publication gates phù hợp rủi ro.












