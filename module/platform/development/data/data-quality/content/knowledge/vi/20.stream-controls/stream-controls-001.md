# Đặc điểm kiểm tra chất lượng trên dữ liệu liên tục

## Mục tiêu bài học

Trong module **DATA_QUALITY**, chất lượng dữ liệu không dừng ở việc kiểm tra định dạng của một trường. Dữ liệu phải được đánh giá theo **độ đầy đủ, tính hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Những yêu cầu này đặc biệt khó với **dữ liệu liên tục (streaming data)** vì hệ thống xử lý khi nguồn **vẫn đang phát sự kiện**, các bản ghi có thể đến **sai thứ tự, trùng do retry, đến muộn, bị sửa/thu hồi**, và số liệu ở thời điểm hiện tại có thể là **kết quả tạm thời**.

Bài thuộc chương **Kiểm soát luồng**, chủ đề **“Đặc điểm kiểm tra chất lượng trên dữ liệu liên tục”**. Người học sẽ thực hành thiết kế kiểm tra trực tuyến thay vì bê nguyên cách đối soát batch sang stream; phân biệt **event time**, **processing/ingestion time**, **watermark**, **window**, **state**, **late data**, và kiểm soát nguồn–đích có **lineage**.

Mục tiêu cụ thể:

1. Phân biệt kiểm tra chất lượng **từng sự kiện**, **từng cửa sổ**, **toàn luồng** và **trạng thái công bố**.
2. Định nghĩa rõ **event time, ingestion time, processing time**, watermark, allowed lateness và quy tắc cập nhật kết quả.
3. Xử lý **duplicate delivery**, out-of-order events, sự kiện đến quá muộn, CDC correction/tombstone và kiểm tra idempotency.
4. Tính các chỉ số với **mẫu số đúng**; không nhầm số lần nhận raw với số event nghiệp vụ hoặc số event đủ điều kiện.
5. Dùng PostgreSQL 14+ mô phỏng **12 event nguồn, 2 lần retry, 2 cửa sổ 5 phút, 3 checkpoint**, phân loại **9 ACCEPT + 3 QUARANTINE**.
6. Viết Java 17 kiểm tra **source completeness, bảo toàn số dòng/giá trị và quality gate** trên snapshot cửa sổ.
7. Thiết kế cảnh báo, replay, observability, quality gate và kiểm thử lỗi trong hệ thống streaming.

**Phạm vi bài:** Các mốc thời gian, số sự kiện, manifest và doanh thu đều là **dữ liệu giả định để luyện tập**, không phải dữ liệu của một hệ thống đang chạy.

---

## 1. Kiểm tra streaming khác kiểm tra batch ở điểm nào?

**Batch control** thường chạy trên một tập dữ liệu đã có biên rõ: partition ngày, manifest, source snapshot và một thời điểm chốt. **Streaming control** phải chấp nhận rằng **tập sự kiện tiếp tục thay đổi** trong khi đang kiểm tra.

| Khía cạnh | Batch đã chốt | Dữ liệu streaming |
| --- | --- | --- |
| Phạm vi | Một tập/partition đã xác định. | Theo sự kiện, cửa sổ, partition nguồn, checkpoint và watermark. |
| Thời điểm | Có thể đối soát sau khi nguồn đã hoàn tất. | Thường quan sát ở trạng thái **PROVISIONAL** trước khi đóng cửa sổ. |
| Thứ tự đến | Có thể sắp xếp lại toàn bộ để tính. | Phải xử lý sai thứ tự ngay khi event đến. |
| Duplicate | Thường thấy được sau đợt nhận. | Retry có thể đến bất kỳ lúc nào; state/idempotency cần liên tục. |
| Late data | Bổ sung phân vùng/backfill. | Có thể cập nhật kết quả đã phát, side output hoặc quarantine. |
| Khóa/identity | Có snapshot đầy đủ để đối chiếu. | State có thời hạn; key có thể tái xuất hiện sau TTL. |
| Reference/lookup | Có thể dùng reference snapshot phiên bản đã chốt. | Dimension/reference cũng có thể cập nhật bất đồng bộ. |
| Metric | Thường tính sau khi tập đã chốt. | Phải kèm **as_of, window state và coverage evidence**. |
| Publish | Chốt sau reconciliation. | Có thể có **early result**, **final result**, **correction/retraction**. |
| Phục hồi | Rerun batch/backfill. | Restore checkpoint, replay offset, chống side effects lặp. |

Một dịch vụ trả lời yêu cầu SQL thành công hay một consumer đã **commit offset** không chứng minh sự kiện hợp lệ hoặc được ghi đúng xuống mọi sink. Quality gate phải có **bằng chứng data-level**, không chỉ thông tin về job/infra.

### 1.1. Bốn tầng kiểm tra độc lập

**Tầng A – Per-event:** schema, parse, required fields, miền giá trị, source identity, event time, số tiền, reference.

**Tầng B – Per-key/stateful:** duplicate event ID, phiên bản mới/cũ, uniqueness, chuỗi CDC, quan hệ tham chiếu, mâu thuẫn payload.

**Tầng C – Per-window:** số lượng, tỷ lệ NULL, amount reconciliation, coverage, drift, số event đến muộn, tình trạng cửa sổ.

**Tầng D – Delivery/consumer:** đã có manifest hay source-finalization chưa, deadline, source–sink reconciliation, snapshot có version, consumer có được dùng dữ liệu hay không.

Một kết luận từ tầng A như “event có `amount_vnd > 0`” **không chứng minh** tầng C đã nhận đủ nguồn hoặc tầng D đã publish đúng hạn.

## 2. Ba loại thời gian không thể đánh đồng

| Thời gian | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Event time** `event_at` | Sự kiện xảy ra khi nào theo nghiệp vụ? | Giao dịch lúc 10:01:30. |
| **Ingestion time** `received_at` | Pipeline/sink nhận được lần giao này khi nào? | Event 10:01:30 tới lúc 10:09. |
| **Processing time** `processed_at` | Worker thực thi logic trên record khi nào? | Record được đánh giá lúc 10:09:02. |
| **Business date** | Kỳ/bảng nào cần ghi nhận sự kiện? | Ngày 09/12 theo múi giờ VN. |
| **Source committed time** | Producer/CDC chốt thay đổi khi nào? | Offset/LSN của transaction nguồn. |
| **As-of** | Tại mốc này hệ thống đã biết điều gì? | Snapshot chất lượng lúc 10:10:30. |
| **Readiness deadline** | Consumer cần kết quả ở mốc nào? | Báo cáo cần trước 10:20. |

**Không lấy `received_at` thay `event_at` khi tính phân bố nghiệp vụ theo thời gian.** Một đơn lúc 10:01 có thể chỉ tới hệ thống lúc 10:09. Nếu group theo ingestion time, đơn sẽ lọt vào cửa sổ 10:05–10:10 và làm sai phân bố thời điểm mua hàng.

Ngược lại, không thể dùng event time một mình để tuyên bố dữ liệu được công bố kịp thời; phải đo **thời điểm nhận/xử lý/publish** và deadline.

### 2.1. Độ trễ cần đo theo từng đoạn

\[
L_{\mathrm{ingest}}=\mathrm{received\_at}-\mathrm{event\_at},
\]

\[
L_{\mathrm{process}}=\mathrm{processed\_at}-\mathrm{received\_at},
\]

\[
L_{\mathrm{publish}}=\mathrm{published\_at}-\mathrm{processed\_at}.
\]

Các độ trễ có thể âm nếu clock nguồn lệch hoặc event time là ngày dự kiến tương lai. Khi `event_at > received_at`, cần ghi **CLOCK_SKEW_OR_FUTURE_EVENT**, không tự ép latency về 0.

Báo cáo thường theo dõi **p50/p95/p99**, số event vượt hạn và tuổi event chưa được xử lý. Chỉ số latency trung bình có thể che một nhóm bị trì hoãn lâu.

## 3. Window và watermark: biết khi nào kết quả được xem là hoàn chỉnh

### 3.1. Cửa sổ theo event time

Một **tumbling window 5 phút** chia thời gian thành các khoảng không chồng nhau:

- `W1=[10:00,10:05)`.
- `W2=[10:05,10:10)`.

Dấu `[start,end)` nghĩa là **bao gồm start, loại end**. Sự kiện đúng 10:05:00 thuộc **W2**, không thuộc W1; điều kiện so sánh phải nhất quán giữa Java/SQL và các consumer.

Ngoài tumbling windows còn có:

- **Sliding window:** một sự kiện có thể thuộc nhiều cửa sổ; `sum(count per window)` không bằng số event unique toàn kỳ nếu các cửa sổ chồng.
- **Session window:** ranh giới do khoảng ngắt hoạt động của từng key; có thể **gộp hai session cũ** khi event đến muộn.
- **Global/keyed state:** dùng cho các luật uniqueness, sequence, tỷ lệ và chuỗi event không đóng theo thời gian cố định.

### 3.2. Watermark là tín hiệu tiến độ event time, không phải manifest

**Watermark** là mốc event time mà hệ thống dùng để đánh giá tiến độ của luồng. Với một chính sách cửa sổ, có thể coi cửa sổ `[start,end)` **đủ điều kiện đóng** khi:

\[
\mathrm{watermark}\ge\mathrm{window\_end}
\]

nếu **allowed lateness bổ sung bằng 0** theo chính sách của bài.

Watermark **không phải** lời chứng thực rằng đã nhận đủ mọi event từng phát. Producer có thể phát sai watermark, partition bị im lặng hoặc lỗi delivery làm mất dữ liệu. **Đóng theo watermark** và **đủ theo manifest đáng tin** là **hai điều kiện khác nhau**.

Ví dụ:

- Lúc 10:09, watermark là **10:04:30**. W1 kết thúc lúc 10:05 nên **chưa đóng**.
- Lúc 10:10:30, watermark là **10:08**. W1 đã đóng; W2 chưa.
- Lúc 10:16, watermark là **10:12**. Cả W1 và W2 đều đóng.

### 3.3. Khi nào một event bị coi là quá muộn?

Với quy tắc **không nhận lại cửa sổ đã đóng**, một event đến khi watermark **đã bằng hoặc vượt window_end** được phân loại **TOO_LATE**:

\[
\text{TOO\_LATE}
\iff
\mathrm{arrival\_watermark}\ge\mathrm{window\_end}.
\]

Đây là quy tắc **window-admission** cho fixture, **không** phải quy tắc phổ quát cho mọi framework. Nhiều engine hỗ trợ **allowed lateness**, late firings, cập nhật kết quả hoặc retractions. Khi ấy mốc cuối có thể là `window_end + allowed_lateness` và semantics phải được công bố.

**Không nhầm `event_at < watermark` với việc cửa sổ bắt buộc đóng.** Một event có thời gian sự kiện trước watermark vẫn có thể được chấp nhận nếu **cửa sổ của nó chưa đóng**. Ví dụ W1 ở 10:09 có watermark 10:04:30: sự kiện lúc 10:01:30 vẫn có thể được thêm vào W1 vì 10:05 chưa bị watermark vượt qua.

### 3.4. Watermark phải xét theo partition

Nếu có nhiều Kafka partitions hoặc nhiều upstream streams, mỗi partition có thể tiến độ khác nhau. Với phép toán cần đủ dữ liệu từ nhiều partition, **watermark tổng hợp thường bị chi phối bởi nguồn/partition chậm nhất còn hoạt động**; chiến lược **idle partition detection** phải có timeout/contract rõ, không tự gạt một nguồn chậm làm như đã đủ.

Một watermark lỗi hoặc tiến quá nhanh có thể đẩy hàng loạt sự kiện hợp lệ vào late side output. Chất lượng của **watermark policy** cũng cần được giám sát và kiểm thử, không chỉ số event đi qua.

## 4. At-least-once, exactly-once và bài toán duplicate

Một message broker hoặc stream engine có thể cung cấp các bảo đảm delivery khác nhau:

| Cơ chế | Điều bảo đảm trong phạm vi phù hợp | Điều **không** tự bảo đảm |
| --- | --- | --- |
| **At-most-once** | Có thể xử lý tối đa một lần, chấp nhận nguy cơ mất. | Không đảm bảo event không bị mất. |
| **At-least-once** | Có thể phát lại khi chưa nhận ACK. | Không đảm bảo downstream không trùng. |
| **Exactly-once processing** trong engine | Kiểm soát state/transaction theo cơ chế và ranh giới được hỗ trợ. | Không tự chứng minh nguồn không phát hai business events, sink ngoài transaction idempotent hoặc chất lượng giá trị. |
| **Idempotent sink** | Retry cùng key/version không tạo thêm tác động nghiệp vụ. | Không phát hiện nguồn thiếu event nếu không có evidence. |

**Exactly-once không có nghĩa “đúng dữ liệu”**. Producer có thể phát hai event IDs khác nhau cho cùng một giao dịch; cả hai được xử lý “đúng một lần” nhưng vẫn tạo business duplicate nếu grain không được kiểm tra.

### 4.1. Khóa định danh và phạm vi dedupe

Trong bài, một sự kiện được nhận diện bằng **`(tenant_id, source_event_id)`**. Hai lần giao có cùng khóa và **cùng payload** được xem là **exact retry**; chỉ một bản được tính vào số canonical events.

Ngược lại:

- **Cùng event ID, khác payload** → `CONFLICTING_RETRY`, cần HOLD/BLOCK.
- **Cùng business order ID, khác CDC version** → có thể là update hợp lệ.
- **Khác event ID, cùng business order ID** → cần rule business identity riêng.
- **Cùng event ID nhưng khác tenant** → không tự gộp nếu namespace của nguồn phân theo tenant.
- **Event ID NULL** → không thể gom tất cả NULL thành một sự kiện.

Dedupe state có **TTL**: nếu event trùng đến sau khi khóa đã bị xóa khỏi state, hệ thống có thể tính lại lần hai. Chọn TTL cần dựa trên **retry horizon, retention, lateness policy và chi phí state**, không tự đặt 5 phút chỉ vì cửa sổ là 5 phút.

### 4.2. Checkpoint và side effects ngoài engine

Sau khi checkpoint/transaction trong engine thành công, một email, HTTP call hoặc database write ở sink khác có thể đã thực thi rồi nhưng ACK bị mất. Replay sẽ chạy lại. Vì vậy:

- Sink cần **idempotency key** hoặc transactional/outbox pattern.
- Offset commit/state snapshot phải được phối hợp theo thiết kế.
- Dữ liệu đã publish cần **version**, upsert/retraction semantics.
- Metrics số lần **đã nhận raw** và số lần **đã tác động nghiệp vụ** phải tách biệt.
- Không tuyên bố end-to-end exactly-once nếu có sink không thuộc giao thức bảo đảm đó.

## 5. Quy tắc chất lượng tức thời và quy tắc cần state

### 5.1. Per-event validation

Các kiểm tra thường chạy ngay khi nhận:

- Schema version, deserialization, kiểu dữ liệu và field presence.
- `tenant_id`, `source_event_id`, event time và timezone.
- Null/blank theo hợp đồng; không coi `0` hoặc `false` tự là missing.
- `quantity > 0`, `unit_price >= 0` theo miền nghiệp vụ.
- Tổng `quantity × unit_price` so `reported_amount` khi đã hiểu thuế/giảm giá.
- Mã tiền tệ/đơn vị đo/country đúng.
- Khóa tham chiếu theo **nguồn, tenant và thời gian hiệu lực**.
- Dữ liệu cá nhân/masking/authorization hợp lệ.
- Clock skew, event time tương lai và age khi tiếp nhận.

Sự kiện lỗi nên có **reason codes** và đi tới **quarantine/dead-letter path** phù hợp, không tự biến mất khỏi luồng và các metric.

### 5.2. Stateful validation

Các kiểm tra cần giữ trạng thái:

- Duplicate source event ID, event version và payload hash.
- Chuỗi `ORDER_CREATED → PAID → REFUNDED` hợp lệ theo domain.
- Tổng thanh toán không vượt đơn gốc trong cùng currency.
- Referential integrity với nguồn dimension đến bất đồng bộ.
- Tỷ lệ missing/invalid trên cửa sổ hoặc rolling window.
- Volume drift, sudden drop, spike, sự kiện thiếu sequence.
- Join cardinality và version của reference.
- Đếm số event bị rơi vì watermark hoặc state expiration.

Một `JOIN` stream–stream hoặc stream–dimension có thể chờ dữ liệu khác nguồn. Không nên tự đánh dấu foreign key “không tồn tại” ngay khi stream tham chiếu chưa tới, nếu contract cho phép **grace period**; có thể dùng `UNKNOWN_REFERENCE_WAITING` rồi chuyển FAIL khi đã hết hạn.

### 5.3. Tách trạng thái chưa biết và lỗi đã xác minh

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **PASS** | Có bằng chứng và đáp ứng rule. | `quantity=2`, amount khớp. |
| **FAIL** | Có bằng chứng vi phạm. | `customer_id=NULL` khi bắt buộc. |
| **UNKNOWN** | Chưa đủ bằng chứng. | Catalog service chưa phản hồi. |
| **NOT_APPLICABLE** | Rule không áp theo domain. | Trường refund của event không phải refund. |
| **TOO_LATE** | Event vượt quy tắc nhận vào cửa sổ. | Arrives sau khi watermark đóng cửa sổ. |
| **CONFLICT** | Cùng key/version nhưng payload khác. | Hai bản retry không thể xác định bản đúng. |

Các trạng thái này **không thể tùy tiện gộp thành một boolean `valid`**. Một event `TOO_LATE` có thể hợp lệ về tiền/khách hàng nhưng không thể đưa vào **kết quả cửa sổ đã đóng** nếu sink không hỗ trợ correction.

## 6. Chỉ số trong luồng và mẫu số không ổn định

### 6.1. Đừng lấy raw deliveries làm mẫu số chất lượng nghiệp vụ

\[
\text{retry\_rate}
=\frac{\text{extra exact raw deliveries}}
       {\text{all raw deliveries}},
\]

\[
\text{invalid\_event\_rate}
=\frac{\text{canonical events lỗi field}}
       {\text{canonical events được đánh giá}},
\]

\[
\text{accepted\_rate}
=\frac{\text{accepted canonical events}}
       {\text{canonical observed events}}.
\]

Các tỷ lệ này **trả lời các câu hỏi khác nhau**. Trong fixture cuối:

- `raw_deliveries=14`, `distinct_source_events=12`, `exact_retries=2`.
- `accepted=9`, `quarantine=3` (2 lỗi field + 1 TOO_LATE).
- `retry_rate=2/14≈14,29%`.
- `accepted_rate=9/12=75,00%`.
- `quarantine_rate=3/12=25,00%`.

Nếu đo **field-validation error rate** cho cả 12 source events, có **hai sự kiện** thiếu khách/sai tiền: `2/12≈16,67%`. Sự kiện TOO_LATE không nhất thiết sai về nội dung; phải theo dõi riêng **lateness/rejection**.

### 6.2. Provisional denominator và closed-window denominator

Trước khi cửa sổ đóng, `COUNT` và missing-rate có thể thay đổi khi sự kiện đến muộn. Một hệ thống nên lưu:

- `window_start/end` và `event_time_timezone`.
- `as_of` và `watermark_at_as_of`.
- `observed_distinct_count`, `expected_count` **chỉ khi có manifest hợp lệ**.
- `valid_count`, `quarantine_count`, `too_late_count`.
- `window_state = PROVISIONAL/CLOSED_BY_WATERMARK`.
- `manifest_state = NOT_FINAL/FINALIZED`.
- `publish_gate` và `policy_version`.

**Window đóng theo watermark không chứng minh completeness theo manifest**. Ngược lại, manifest báo đủ số nguồn không chứng minh mọi record đủ rule để công bố.

### 6.3. Streaming drift

Các tín hiệu drift có thể dùng:

- Số event/phút theo tenant/partition, so với baseline theo giờ/ngày tương đương.
- Tỷ lệ thiếu field trong từng window và trên rolling windows.
- Tỷ lệ event vượt SLA, event-time lag và watermark lag.
- Tỷ lệ too-late, duplicate, conflicting event ID.
- Phân bố số tiền, mã trạng thái, country, source và schema version.
- Tỷ lệ accepted/quarantine/held và độ tuổi backlog.
- Cỡ mẫu hiệu dụng tối thiểu trước khi kết luận drift.

Một spike trong 30 event không nhất thiết có ý nghĩa như spike trong 300.000 event. Các ngưỡng nên xét **cỡ mẫu, seasonality, composition shift và mức rủi ro consumer**, không đặt một mức cố định tùy tiện cho mọi cửa sổ.

## 7. Thực hành PostgreSQL 14+: 12 events, 2 retries, 2 windows

Các SQL sau **mô phỏng một luồng từ nhật ký đầu vào và các checkpoint**; PostgreSQL không tự biến thành streaming engine khi dùng view. Mục tiêu là hiểu chính xác **ngữ nghĩa kiểm soát**, có thể kiểm lại từng dòng mà không cần Kafka/Flink/Spark đang chạy.

**Thời gian:** Ngày 09/12/2026, múi giờ Việt Nam (UTC+07), hai cửa sổ:

- `W1=[2026-12-09 10:00:00+07, 10:05:00+07)`.
- `W2=[2026-12-09 10:05:00+07, 10:10:00+07)`.

**Các checkpoint `as_of`:**

- **10:05:30:** cả hai cửa sổ chưa đóng.
- **10:10:30:** W1 đã đóng; W2 chưa đóng.
- **10:16:00:** cả hai đóng; manifest nguồn đã chốt.

**Dữ liệu cài sẵn:**

- E02 và E08 có một retry y hệt payload.
- E05 có `event_at=10:01:30` nhưng **đến lúc 10:09**, trước khi W1 đóng.
- E12 thuộc W2, `event_at=10:08:30`, nhưng đến lúc **10:14**, sau khi watermark đã đóng W2.
- E04 thiếu `customer_id` và E10 sai phép tính amount.
- Ngoài ba sự kiện có vấn đề, chín sự kiện khác là ACCEPT theo luật minh họa.

### 7.1. Lịch cửa sổ được biết độc lập

~~~sql
CREATE TEMP TABLE scheduled_windows (
    window_start timestamptz PRIMARY KEY
);

INSERT INTO scheduled_windows VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07');

-- Source manifest chỉ được phép dùng sau finalized_at.
CREATE TEMP TABLE source_window_manifests (
    window_start timestamptz PRIMARY KEY,
    expected_source_events bigint NOT NULL
        CHECK (expected_source_events >= 0),
    expected_reported_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_reported_amount_vnd >= 0),
    finalized_at timestamptz NOT NULL,
    manifest_version text NOT NULL,
    FOREIGN KEY (window_start)
        REFERENCES scheduled_windows(window_start)
);

INSERT INTO source_window_manifests VALUES
    (TIMESTAMPTZ '2026-12-09 10:00:00+07',
     6,1100000,TIMESTAMPTZ '2026-12-09 10:10:15+07',
     'source-v1'),
    (TIMESTAMPTZ '2026-12-09 10:05:00+07',
     6,1480000,TIMESTAMPTZ '2026-12-09 10:15:00+07',
     'source-v1');
~~~

**Quan trọng:** `scheduled_windows` là **lịch cửa sổ được biết trước**, không chứa số expected. `source_window_manifests` là **bằng chứng nguồn giả định độc lập**; query `as_of` sau đây chỉ để lộ expected **khi manifest đã finalized**. Không suy số event kỳ vọng từ số event đã nhận.

Trong production, manifest phải có source snapshot/version, quyền sở hữu, source offsets hoặc checksum và xác nhận đầy đủ từng partition/tenant. Một nguồn không có manifest vẫn cần hiện thành `MISSING_MANIFEST`, không được rơi khỏi scope.

### 7.2. Watermark thay đổi theo processing-time

~~~sql
CREATE TEMP TABLE watermark_progress (
    observed_at timestamptz PRIMARY KEY,
    watermark_at timestamptz NOT NULL
);

INSERT INTO watermark_progress VALUES
    (TIMESTAMPTZ '2026-12-09 09:59:00+07',
     TIMESTAMPTZ '2026-12-09 09:58:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:08:30+07',
     TIMESTAMPTZ '2026-12-09 10:04:30+07'),
    (TIMESTAMPTZ '2026-12-09 10:10:00+07',
     TIMESTAMPTZ '2026-12-09 10:08:00+07'),
    (TIMESTAMPTZ '2026-12-09 10:13:00+07',
     TIMESTAMPTZ '2026-12-09 10:12:00+07');
~~~

Fixture dùng một **watermark logic đã tổng hợp** cho cả stream. Trong hệ thống phân vùng thật phải kiểm soát **watermark từng partition, idle detection, monotonicity và nguồn phát**, không lấy `MAX(watermark)` của các partition để kết luận tất cả đã đi qua mốc đó.

E05 đến lúc 10:09, watermark khi nhận là **10:04:30**, nhỏ hơn `W1.window_end=10:05` nên W1 vẫn nhận E05. E12 đến 10:14, watermark đã là **10:12:00**, lớn hơn `W2.window_end=10:10` nên bị phân loại **TOO_LATE** theo policy.

### 7.3. Sinh raw deliveries

~~~sql
CREATE TEMP TABLE raw_stream_events (
    raw_delivery_id bigint
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_event_id text NOT NULL,
    tenant_id text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    customer_id text,
    quantity integer,
    unit_price_vnd numeric(18,0),
    reported_amount_vnd numeric(18,0)
);

INSERT INTO raw_stream_events (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
)
VALUES
    ('E01','A','2026-12-09 10:00:30+07','2026-12-09 10:00:40+07',
     'C01',1,100000,100000),
    ('E02','A','2026-12-09 10:01:10+07','2026-12-09 10:01:20+07',
     'C02',2,100000,200000),
    ('E03','B','2026-12-09 10:02:00+07','2026-12-09 10:02:10+07',
     'C03',1,150000,150000),
    ('E04','A','2026-12-09 10:03:00+07','2026-12-09 10:03:12+07',
     NULL,2,150000,300000),
    ('E05','B','2026-12-09 10:01:30+07','2026-12-09 10:09:00+07',
     'C05',1,250000,250000),
    ('E06','B','2026-12-09 10:04:30+07','2026-12-09 10:04:45+07',
     'C06',1,100000,100000),
    ('E07','A','2026-12-09 10:05:10+07','2026-12-09 10:05:20+07',
     'C07',2,200000,400000),
    ('E08','B','2026-12-09 10:06:00+07','2026-12-09 10:06:10+07',
     'C08',1,120000,120000),
    ('E09','A','2026-12-09 10:07:30+07','2026-12-09 10:07:40+07',
     'C09',1,200000,200000),
    ('E10','B','2026-12-09 10:08:00+07','2026-12-09 10:08:10+07',
     'C10',2,130000,280000),
    ('E11','A','2026-12-09 10:09:10+07','2026-12-09 10:09:20+07',
     'C11',3,100000,300000),
    ('E12','B','2026-12-09 10:08:30+07','2026-12-09 10:14:00+07',
     'C12',1,180000,180000);

-- Hai lần giao lại cùng event ID và payload.
INSERT INTO raw_stream_events (
    source_event_id, tenant_id, event_at, received_at,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
)
SELECT
    source_event_id, tenant_id, event_at,
    CASE source_event_id
        WHEN 'E02' THEN
            TIMESTAMPTZ '2026-12-09 10:01:40+07'
        ELSE
            TIMESTAMPTZ '2026-12-09 10:06:30+07'
    END,
    customer_id, quantity, unit_price_vnd,
    reported_amount_vnd
FROM raw_stream_events
WHERE source_event_id IN ('E02','E08');

SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(DISTINCT (tenant_id,source_event_id))
        AS distinct_source_events,
    SUM(reported_amount_vnd) AS raw_deliveries_amount
FROM raw_stream_events;
~~~

Kết quả **14 raw deliveries**, **12 unique source events**, `raw_deliveries_amount=2.900.000 VND`. Tổng raw bị tăng do retry E02 **200.000** và E08 **120.000**; không được xem 2.900.000 là tổng nghiệp vụ của 12 event.

### 7.4. Kiểm tra duplicate payload trước dedupe

~~~sql
CREATE TEMP VIEW delivery_integrity AS
SELECT
    tenant_id,
    source_event_id,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        event_at, customer_id, quantity,
        unit_price_vnd, reported_amount_vnd
    )) AS distinct_payloads
FROM raw_stream_events
GROUP BY tenant_id, source_event_id;

SELECT *
FROM delivery_integrity
WHERE raw_copies > 1
ORDER BY tenant_id, source_event_id;
~~~

Kết quả có **E02 và E08**, mỗi nhóm `raw_copies=2, distinct_payloads=1`. Nếu `distinct_payloads>1`, phải **HOLD/BLOCK toàn bộ khóa** cho tới khi xác minh identity, source version và payload có thẩm quyền; không tự chọn bản đến đầu/cuối để làm kết quả biến mất xung đột.

Trong fixture không có CDC update và source event ID là bất biến; production cần dedupe theo **namespace, source transaction/version, event ID và loại thao tác**, không dựa vào `order_id` đơn thuần.

### 7.5. Canonical event và watermark ở thời điểm nhận đầu tiên

~~~sql
CREATE TEMP VIEW first_stream_events AS
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.tenant_id, r.source_event_id
            ORDER BY r.received_at, r.raw_delivery_id
        ) AS arrival_rank
    FROM raw_stream_events r
)
SELECT
    r.tenant_id,
    r.source_event_id,
    r.event_at,
    r.received_at AS first_received_at,
    r.customer_id,
    r.quantity,
    r.unit_price_vnd,
    r.reported_amount_vnd,
    DATE_BIN(
        INTERVAL '5 minutes',
        r.event_at,
        TIMESTAMPTZ '2026-12-09 10:00:00+07'
    ) AS window_start,
    (
        SELECT MAX(p.watermark_at)
        FROM watermark_progress p
        WHERE p.observed_at <= r.received_at
    ) AS watermark_at_first_arrival
FROM ranked r
WHERE r.arrival_rank = 1;
~~~

`DATE_BIN` yêu cầu PostgreSQL 14+. Trong production, nên đưa **origin, timezone, window type và allowed lateness** vào policy version; không tự tính cửa sổ địa phương bằng timezone máy chủ rồi gộp kết quả của các vùng khác nhau.

Trong fixture, E05 được gán W1 theo **event_at**, cho dù `first_received_at=10:09`; E12 thuộc W2 dù chỉ đến 10:14.

### 7.6. Phân loại vừa theo nội dung vừa theo tính kịp thời của cửa sổ

~~~sql
CREATE TEMP VIEW classified_stream_events AS
SELECT
    e.*,
    e.window_start + INTERVAL '5 minutes'
        AS window_end,
    CASE
        WHEN e.watermark_at_first_arrival IS NULL
            THEN 'UNKNOWN_WATERMARK'
        WHEN e.watermark_at_first_arrival
             >= e.window_start + INTERVAL '5 minutes'
            THEN 'TOO_LATE'
        WHEN NULLIF(BTRIM(e.customer_id), '') IS NULL
            THEN 'MISSING_CUSTOMER'
        WHEN e.quantity IS NULL OR e.quantity <= 0
          OR e.unit_price_vnd IS NULL
          OR e.unit_price_vnd <= 0
          OR e.reported_amount_vnd IS NULL
          OR e.reported_amount_vnd < 0
            THEN 'INVALID_DOMAIN'
        WHEN e.reported_amount_vnd
             IS DISTINCT FROM
             (e.quantity * e.unit_price_vnd)
            THEN 'AMOUNT_MISMATCH'
        ELSE 'ACCEPT'
    END AS outcome
FROM first_stream_events e;
~~~

**Thứ tự ưu tiên của fixture:** trường hợp **TOO_LATE** được đưa vào quarantine dù có thể hợp lệ về các field khác; E04 và E10 chỉ có một lỗi mỗi event. Production nên lưu **tất cả findings** theo `(source_event_id,rule_id,policy_version)`, không chỉ một outcome chính. Nếu event đến quá muộn và thiếu khách hàng, cần ghi được **cả hai lý do** cho điều tra và chất lượng nguồn.

~~~sql
SELECT
    window_start,
    source_event_id,
    first_received_at,
    watermark_at_first_arrival,
    outcome,
    reported_amount_vnd
FROM classified_stream_events
ORDER BY window_start, source_event_id;

SELECT
    window_start,
    outcome,
    COUNT(*) AS unique_events,
    SUM(reported_amount_vnd) AS reported_amount_vnd
FROM classified_stream_events
GROUP BY window_start, outcome
ORDER BY window_start, outcome;
~~~

Kết quả:

| Window | Outcome | Events | Tổng tiền nguồn báo |
| --- | --- | ---: | ---: |
| W1 | ACCEPT: E01, E02, E03, E05, E06 | **5** | **800.000 VND** |
| W1 | MISSING_CUSTOMER: E04 | **1** | **300.000 VND** |
| W2 | ACCEPT: E07, E08, E09, E11 | **4** | **1.020.000 VND** |
| W2 | AMOUNT_MISMATCH: E10 | **1** | **280.000 VND** |
| W2 | TOO_LATE: E12 | **1** | **180.000 VND** |
| **Tổng** | ACCEPT | **9** | **1.820.000 VND** |
| **Tổng** | QUARANTINE | **3** | **760.000 VND** |

**Bảo toàn:** `1.820.000 + 760.000 = 2.580.000 VND` trên 12 event unique. Tổng này là **reported amount gốc**, không chứng minh E10 có amount đúng.

### 7.7. Chụp ba thời điểm quan sát (as-of snapshots)

Câu lệnh tạo view bắt đầu từ **lịch cửa sổ**, không từ dữ liệu có thể chưa tới. `expected_source_events` chỉ hiển thị khi manifest đã chốt tại mốc đánh giá.

~~~sql
CREATE TEMP VIEW streaming_window_snapshots AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-09 10:05:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:10:30+07'),
        (TIMESTAMPTZ '2026-12-09 10:16:00+07')
),
scope AS (
    SELECT
        c.as_of,
        w.window_start,
        w.window_start + INTERVAL '5 minutes' AS window_end,
        (
            SELECT MAX(p.watermark_at)
            FROM watermark_progress p
            WHERE p.observed_at <= c.as_of
        ) AS current_watermark,
        m.expected_source_events,
        m.expected_reported_amount_vnd,
        m.manifest_version
    FROM checkpoints c
    CROSS JOIN scheduled_windows w
    LEFT JOIN source_window_manifests m
      ON m.window_start = w.window_start
     AND m.finalized_at <= c.as_of
),
canonical_counts AS (
    SELECT
        s.as_of,
        s.window_start,
        COUNT(*) AS unique_events,
        COUNT(*) FILTER (WHERE e.outcome = 'ACCEPT')
            AS accepted_events,
        COUNT(*) FILTER (WHERE e.outcome <> 'ACCEPT')
            AS quarantined_events,
        COUNT(*) FILTER (WHERE e.outcome = 'TOO_LATE')
            AS too_late_events,
        COALESCE(SUM(e.reported_amount_vnd),0)
            AS canonical_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome = 'ACCEPT'),0)
            AS accepted_amount,
        COALESCE(SUM(e.reported_amount_vnd)
            FILTER (WHERE e.outcome <> 'ACCEPT'),0)
            AS quarantined_amount
    FROM scope s
    JOIN classified_stream_events e
      ON e.window_start = s.window_start
     AND e.first_received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
),
raw_counts AS (
    SELECT
        s.as_of,
        s.window_start,
        COUNT(*) AS raw_deliveries
    FROM scope s
    JOIN first_stream_events e
      ON e.window_start = s.window_start
    JOIN raw_stream_events r
      ON r.tenant_id = e.tenant_id
     AND r.source_event_id = e.source_event_id
     AND r.received_at <= s.as_of
    GROUP BY s.as_of, s.window_start
)
SELECT
    s.as_of, s.window_start, s.window_end,
    s.current_watermark,
    s.expected_source_events,
    s.expected_reported_amount_vnd,
    COALESCE(r.raw_deliveries,0) AS raw_deliveries,
    COALESCE(c.unique_events,0) AS unique_events,
    COALESCE(r.raw_deliveries,0)
        - COALESCE(c.unique_events,0)
        AS exact_retry_copies,
    COALESCE(c.accepted_events,0) AS accepted_events,
    COALESCE(c.quarantined_events,0) AS quarantined_events,
    COALESCE(c.too_late_events,0) AS too_late_events,
    COALESCE(c.canonical_amount,0) AS canonical_amount,
    COALESCE(c.accepted_amount,0) AS accepted_amount,
    COALESCE(c.quarantined_amount,0) AS quarantined_amount,
    CASE
        WHEN s.current_watermark IS NULL
            THEN 'UNKNOWN_WATERMARK'
        WHEN s.current_watermark >= s.window_end
            THEN 'CLOSED_BY_WATERMARK'
        ELSE 'PROVISIONAL'
    END AS window_state,
    CASE
        WHEN s.expected_source_events IS NULL
            THEN 'MANIFEST_NOT_FINAL'
        WHEN COALESCE(c.unique_events,0)
             < s.expected_source_events
            THEN 'UNDER_SOURCE_EXPECTED'
        WHEN COALESCE(c.unique_events,0)
             > s.expected_source_events
            THEN 'OVER_SOURCE_EXPECTED'
        WHEN COALESCE(c.canonical_amount,0)
             <> s.expected_reported_amount_vnd
            THEN 'SOURCE_AMOUNT_MISMATCH'
        ELSE 'SOURCE_RECONCILED'
    END AS source_state
FROM scope s
LEFT JOIN canonical_counts c
  ON c.as_of = s.as_of
 AND c.window_start = s.window_start
LEFT JOIN raw_counts r
  ON r.as_of = s.as_of
 AND r.window_start = s.window_start;
~~~

**Điểm cần chú ý:** một event chưa nhận lúc checkpoint tương lai **không được xuất hiện** trong kết quả quá khứ. Query trên lọc `received_at <= as_of` và `first_received_at <= as_of`, đồng thời chỉ dùng manifest sau `finalized_at`. Chỉ số watermark áp dụng cho các record tại **thời điểm chúng vào luồng**, không retroactively chuyển E05 thành TOO_LATE vì watermark sau đó đã tăng.

### 7.8. Bảng kết quả ba checkpoint

~~~sql
SELECT
    as_of, window_start,
    raw_deliveries, unique_events,
    accepted_events, quarantined_events,
    too_late_events, canonical_amount,
    expected_source_events,
    window_state, source_state
FROM streaming_window_snapshots
ORDER BY as_of, window_start;
~~~

| As-of | Window | Raw | Unique | ACCEPT | Quarantine | Too late | Manifest expected | Window state |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10:05:30 | W1 | **6** | **5** | **4** | **1** | 0 | N/A | PROVISIONAL |
| 10:05:30 | W2 | **1** | **1** | **1** | **0** | 0 | N/A | PROVISIONAL |
| 10:10:30 | W1 | **7** | **6** | **5** | **1** | 0 | **6** | CLOSED_BY_WATERMARK |
| 10:10:30 | W2 | **6** | **5** | **4** | **1** | 0 | N/A | PROVISIONAL |
| 10:16:00 | W1 | **7** | **6** | **5** | **1** | 0 | **6** | CLOSED_BY_WATERMARK |
| 10:16:00 | W2 | **7** | **6** | **4** | **2** | **1** | **6** | CLOSED_BY_WATERMARK |

Khi đã có manifest và đầy đủ event source ở checkpoint cuối, cả hai window có trạng thái **SOURCE_RECONCILED**, nhưng vẫn còn **ba event quarantine**. Nếu consumer bắt buộc đủ và hợp lệ 100%, **không thể publish full window** chỉ vì source count bằng manifest.

### 7.9. Tổng kết số liệu ba thời điểm

~~~sql
SELECT
    as_of,
    SUM(raw_deliveries) AS total_raw,
    SUM(unique_events) AS total_unique,
    SUM(exact_retry_copies) AS total_retry,
    SUM(accepted_events) AS total_accepted,
    SUM(quarantined_events) AS total_quarantine,
    SUM(too_late_events) AS total_too_late,
    SUM(canonical_amount) AS canonical_amount,
    SUM(accepted_amount) AS accepted_amount,
    SUM(quarantined_amount) AS quarantine_amount,
    COUNT(*) FILTER (
        WHERE expected_source_events IS NULL
    ) AS windows_without_final_manifest
FROM streaming_window_snapshots
GROUP BY as_of
ORDER BY as_of;
~~~

| Checkpoint | Raw | Unique | Retry | ACCEPT | Quarantine | Amount canonical | Manifest chưa chốt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10:05:30** | **7** | **6** | **1** | **5** | **1** | **1.250.000 VND** | 2 |
| **10:10:30** | **13** | **11** | **2** | **9** | **2** | **2.400.000 VND** | 1 |
| **10:16:00** | **14** | **12** | **2** | **9** | **3** | **2.580.000 VND** | 0 |

**Giải thích quan trọng:** số accepted **không tăng từ 10:10:30 đến 10:16** dù total unique tăng 11 → 12 vì event đến sau cùng (E12) đã **vượt mốc đóng cửa sổ** và phải đi vào quarantine/late side output theo chính sách. Đếm riêng **observed**, **accepted**, **too-late** và **source expected** mới mô tả đúng chất lượng luồng.

## 8. Đối soát theo cửa sổ: ba loại kết luận khác nhau

### 8.1. Đối soát nguồn (source completeness)

Ở checkpoint **10:16**:

- W1 manifest expected **6**, observed distinct **6**.
- W2 manifest expected **6**, observed distinct **6**.
- Tổng reported amounts canonical **2.580.000 VND**, bằng tổng manifest **1.100.000 + 1.480.000**.

Nguồn đã **khớp số event và tổng tiền được báo** theo fixture. Nhưng E04 thiếu customer, E10 sai amount, E12 quá muộn; **source completeness PASS không phải source validity/accuracy PASS**.

Nếu có 6 event IDs nhưng một event bị thay thế bằng ID sai, count và sum có thể vẫn trùng. Production cần **set equality/source sequence/checksum hoặc per-event evidence** khi yêu cầu reconciliation chặt chẽ, không chỉ count/sum.

### 8.2. Bảo toàn sau phân loại

\[
N_{\mathrm{unique}}=N_{\mathrm{accepted}}+
N_{\mathrm{quarantine}}
\]

và

\[
A_{\mathrm{canonical}}
=A_{\mathrm{accepted}}+A_{\mathrm{quarantine}}
\]

với điều kiện các nhánh không chồng key, không mất event, không quy đổi currency hoặc biến đổi amount.

Trong fixture cuối: **12 = 9 + 3** và **2.580.000 = 1.820.000 + 760.000 VND**.

**Một event có thể có nhiều findings**, nhưng chỉ nên được tính **một lần** trong số event quarantine. Nếu cộng số rule violations, con số đó có thể lớn hơn số event bị giữ.

### 8.3. Gate công bố (consumer readiness)

| Tình huống | Cách đánh giá đúng |
| --- | --- |
| W1 lúc 10:05:30 | **PROVISIONAL**; chưa có manifest chốt, watermark chưa đóng. |
| W1 lúc 10:10:30 | Source reconciled/closed; **HOLD_QUALITY** vì E04 thiếu customer. |
| W2 lúc 10:10:30 | Manifest chưa chốt, window chưa đóng; **HOLD_WAITING**. |
| W2 lúc 10:16 | Source reconciled/closed; **HOLD_QUALITY** do E10 và E12. |
| Consumer cho phép chỉ accepted subset | Chỉ phát hành **partial snapshot có phê duyệt** và metadata coverage. |
| Consumer yêu cầu đủ 100% event hợp lệ | **BLOCK/HOLD full publication** cho đến khi dữ liệu được sửa hoặc có exception được duyệt. |

Một cảnh báo stream cần giữ **watermark/manifest/window evidence** bên cạnh **quality findings**, tránh việc một chỉ số `ready=true` che các trạng thái chưa chứng minh đủ dữ liệu.

## 9. State, TTL, recovery và thứ tự phiên bản

### 9.1. State cần cho những gì?

Một processor streaming thường lưu:

- Source event IDs đã thấy và payload fingerprints.
- Source versions mới nhất trên mỗi business key.
- Window aggregates và số event theo status.
- Pending foreign-key joins, retry queues và event IDs chờ nguồn tham chiếu.
- Watermark/offset/checkpoint metadata.
- Quarantine/retraction/correction ledger.
- Thời điểm hết hạn của dedupe state.

**State phải có scope**: `(tenant_id,source_system,event_id)` khác `(business_order_id,cdc_version)`. Không dùng một khóa chung “order ID” cho mọi loại kiểm tra.

### 9.2. TTL không thể chọn tùy tiện

Nếu dedupe TTL ngắn hơn **khoảng thời gian producer có thể retry**, một exact retry muộn có thể trở thành bản ghi “mới” sau khi state đã hết hạn. Nếu TTL quá dài, state lớn, tốn bộ nhớ/checkpoint và tăng độ trễ restore.

Chọn TTL nên dựa trên:

- Max retry horizon có hợp đồng.
- Allowed lateness/window retention.
- Source log retention và khả năng replay.
- Event ID tái sử dụng hay không.
- Chi phí quản lý state và checkpoint.
- Quy tắc quyền riêng tư/xóa dữ liệu.
- Yêu cầu idempotency của sink sau checkpoint restore.

**Window được đóng không có nghĩa state dedupe của toàn doanh nghiệp có thể xóa ngay**; có thể còn replay hoặc correction theo policy khác.

### 9.3. CDC và dữ liệu có thể sửa

Một luồng CDC có thể phát:

~~~text
offset=100  order=O17  operation=INSERT  version=1
offset=101  order=O17  operation=UPDATE  version=2
offset=102  order=O17  operation=DELETE  version=3
~~~

Không được gom cả ba thành “ba đơn” hoặc khử cả hai bản mới như duplicate. Cần giữ **order, source version, operation và tombstone**; kiểm tra thứ tự và quyết định current-state/snapshot đúng mục đích.

Nếu một event update đến sau khi cửa sổ đã xuất kết quả, các lựa chọn bao gồm:

1. **Update/upsert** kết quả đã phát nếu sink hỗ trợ.
2. **Retraction + replacement** nếu phép tổng hợp cho phép điều chỉnh.
3. **Corrected snapshot** có version, giữ lịch sử cũ.
4. **Quarantine/manual repair** nếu chính sách không cho hồi tố.

Không âm thầm thay đổi bảng tổng đang được consumer dùng mà không có **chính sách correction và audit**.

## 10. Stateful JOIN và rủi ro nhân bản dữ liệu

Một phép join stream–dimension phải xác định:

- Khóa tham chiếu đủ namespace/tenant/source chưa?
- Thời gian lấy reference theo event effective time hay processing time?
- Có nhiều phiên bản reference cùng hiệu lực không?
- Có yêu cầu một-một, một-nhiều hay có thể không match?
- Một stream đến trước stream kia có được chờ đến grace period không?
- Khi bản ghi reference đến muộn, output trước đó được sửa thế nào?

### 10.1. Đừng coi INNER JOIN làm biến mất record là kiểm tra hợp lệ

Nếu 12 event vào, 2 event không tìm thấy product và `INNER JOIN` chỉ tạo 10 row, không được viết “10 event đã xử lý thành công” rồi bỏ hai event khỏi mọi metric. Phải lưu **NO_REFERENCE/UNKNOWN_REFERENCE** trong HOLD hoặc quarantine, cùng root cause.

### 10.2. Fanout trong streaming nguy hiểm hơn vì tạo side effects

Nếu một order match hai product descriptions (locale `vi`/`en`), join có thể tạo **hai output rows** và hai message xuống sink. Khi downstream tổng hợp số tiền, kết quả có thể **nhân đôi**, không thể sửa bằng `COUNT(DISTINCT order_id)` đơn thuần nếu side effects đã phát.

Các kiểm tra cần có:

- `matches_per_event` và cardinality policy.
- `fanout_ratio = output_rows / input_unique_events`.
- Accepted key uniqueness ở sink.
- Source/sink value totals cùng grain.
- Reconciliation sau correction/replay.
- Lịch sử retractions/updates và idempotency.

**Một phép join tạo output tăng có thể hoàn toàn hợp lệ** nếu là relation một-nhiều đúng nghiệp vụ; khi đó cần ghi rõ grain mới `(order_id,item_id)` và dùng công thức aggregate phù hợp. Không mặc định tất cả fanout đều là lỗi.

## 11. Java 17+: quality gate theo cửa sổ với bằng chứng as-of

Đoạn Java độc lập dưới đây **không triển khai Kafka/Flink**; nó nhận các **profile cửa sổ đã tính và có provenance**. Mục đích là chứng minh vì sao phải tách:

- **Bảo toàn trong pipeline**: unique = accepted + quarantine, reported amount được phân luồng đầy đủ.
- **Watermark/window state**: cửa sổ đã đóng hay provisional.
- **Manifest evidence**: kỳ vọng nguồn đã được xác nhận tại checkpoint chưa.
- **Publication gate**: có dữ liệu bị quarantine mà consumer yêu cầu đủ không.

Các số tiền dùng `BigDecimal`; mỗi cửa sổ có **một manifest được nguồn độc lập chốt** theo policy. Với thiếu manifest, không tự đặt expected bằng observed.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public class StreamingWindowQualityGate {
    enum Gate {
        PASS_FULL,
        HOLD_WINDOW_OPEN,
        HOLD_MANIFEST,
        HOLD_SOURCE_GAP,
        HOLD_QUALITY,
        BLOCK_INVARIANT
    }

    record WindowProfile(
        String windowId,
        Instant windowEnd,
        Instant asOf,
        Instant watermark,
        Instant manifestFinalizedAt,
        Long expectedUniqueEvents,
        BigDecimal expectedReportedAmount,
        long rawDeliveries,
        long uniqueEvents,
        long acceptedEvents,
        long quarantinedEvents,
        long tooLateEvents,
        BigDecimal canonicalAmount,
        BigDecimal acceptedAmount,
        BigDecimal quarantinedAmount,
        long conflictingRetryKeys
    ) {}

    record Result(
        String windowId,
        Gate gate,
        String reason,
        boolean windowClosed,
        boolean manifestVisible,
        long uniqueEvents,
        long acceptedEvents,
        long quarantinedEvents
    ) {}

    static boolean equalAmount(
        BigDecimal a, BigDecimal b
    ) {
        return a != null && b != null && a.compareTo(b) == 0;
    }

    static Result evaluate(WindowProfile p) {
        if (p == null) {
            return new Result(
                "UNKNOWN", Gate.BLOCK_INVARIANT,
                "MISSING_WINDOW_PROFILE", false, false, 0, 0, 0
            );
        }

        boolean closed = p.watermark() != null
            && p.windowEnd() != null
            && !p.watermark().isBefore(p.windowEnd());
        boolean manifestVisible = p.manifestFinalizedAt() != null
            && p.asOf() != null
            && !p.manifestFinalizedAt().isAfter(p.asOf());

        if (p.windowId() == null || p.windowId().isBlank()
                || p.windowEnd() == null || p.asOf() == null
                || p.watermark() == null
                || p.rawDeliveries() < 0
                || p.uniqueEvents() < 0
                || p.acceptedEvents() < 0
                || p.quarantinedEvents() < 0
                || p.tooLateEvents() < 0
                || p.conflictingRetryKeys() < 0
                || p.rawDeliveries() < p.uniqueEvents()
                || p.uniqueEvents() !=
                    p.acceptedEvents() + p.quarantinedEvents()
                || p.tooLateEvents() > p.quarantinedEvents()
                || p.conflictingRetryKeys() > 0
                || p.canonicalAmount() == null
                || p.acceptedAmount() == null
                || p.quarantinedAmount() == null
                || !equalAmount(
                    p.canonicalAmount(),
                    p.acceptedAmount().add(p.quarantinedAmount())
                )) {
            return new Result(
                p.windowId(), Gate.BLOCK_INVARIANT,
                "CONFLICT_OR_NON_CONSERVATION",
                closed, manifestVisible,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (!closed) {
            return new Result(
                p.windowId(), Gate.HOLD_WINDOW_OPEN,
                "WINDOW_PROVISIONAL",
                false, manifestVisible,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (!manifestVisible || p.expectedUniqueEvents() == null
                || p.expectedReportedAmount() == null) {
            return new Result(
                p.windowId(), Gate.HOLD_MANIFEST,
                "SOURCE_MANIFEST_NOT_FINAL",
                true, false,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (p.expectedUniqueEvents() < 0
                || p.uniqueEvents() > p.expectedUniqueEvents()) {
            return new Result(
                p.windowId(), Gate.BLOCK_INVARIANT,
                "SOURCE_EVENT_COUNT_EXCEEDS_OR_INVALID_EXPECTATION",
                true, true,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        if (p.uniqueEvents() < p.expectedUniqueEvents()
                || !equalAmount(
                    p.canonicalAmount(), p.expectedReportedAmount()
                )) {
            return new Result(
                p.windowId(), Gate.HOLD_SOURCE_GAP,
                "SOURCE_COUNT_OR_AMOUNT_NOT_RECONCILED",
                true, true,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }

        // Strict consumer contract: không phát full window khi còn lỗi.
        if (p.quarantinedEvents() > 0) {
            return new Result(
                p.windowId(), Gate.HOLD_QUALITY,
                "SOURCE_RECONCILED_BUT_QUARANTINE_REMAINS",
                true, true,
                p.uniqueEvents(), p.acceptedEvents(),
                p.quarantinedEvents()
            );
        }
        return new Result(
            p.windowId(), Gate.PASS_FULL,
            "FULL_WINDOW_QUALITY_GATE_PASSED",
            true, true,
            p.uniqueEvents(), p.acceptedEvents(),
            p.quarantinedEvents()
        );
    }

    static BigDecimal vnd(long value) {
        return BigDecimal.valueOf(value);
    }

    public static void main(String[] args) {
        Instant w1End = Instant.parse("2026-12-09T03:05:00Z");
        Instant w2End = Instant.parse("2026-12-09T03:10:00Z");
        Instant at1030 = Instant.parse("2026-12-09T03:10:30Z");
        Instant at1600 = Instant.parse("2026-12-09T03:16:00Z");
        Instant watermark1030 =
            Instant.parse("2026-12-09T03:08:00Z");
        Instant watermark1600 =
            Instant.parse("2026-12-09T03:12:00Z");
        Instant manifestW1 =
            Instant.parse("2026-12-09T03:10:15Z");
        Instant manifestW2 =
            Instant.parse("2026-12-09T03:15:00Z");

        List<WindowProfile> profiles = List.of(
            new WindowProfile(
                "W1-10:10:30", w1End, at1030, watermark1030,
                manifestW1, 6L, vnd(1100000),
                7, 6, 5, 1, 0,
                vnd(1100000), vnd(800000), vnd(300000), 0
            ),
            new WindowProfile(
                "W2-10:10:30", w2End, at1030, watermark1030,
                manifestW2, null, null,
                6, 5, 4, 1, 0,
                vnd(1300000), vnd(1020000), vnd(280000), 0
            ),
            new WindowProfile(
                "W1-10:16:00", w1End, at1600, watermark1600,
                manifestW1, 6L, vnd(1100000),
                7, 6, 5, 1, 0,
                vnd(1100000), vnd(800000), vnd(300000), 0
            ),
            new WindowProfile(
                "W2-10:16:00", w2End, at1600, watermark1600,
                manifestW2, 6L, vnd(1480000),
                7, 6, 4, 2, 1,
                vnd(1480000), vnd(1020000), vnd(460000), 0
            )
        );

        for (WindowProfile p : profiles) {
            System.out.println(evaluate(p));
        }
        // W1 10:10:30: HOLD_QUALITY
        // W2 10:10:30: HOLD_WINDOW_OPEN
        // W1 10:16:00: HOLD_QUALITY
        // W2 10:16:00: HOLD_QUALITY
    }
}
~~~

### 11.1. Ranh giới của ví dụ Java

- Java **không** kiểm tra event ID, payload conflict, source offset, source signatures hoặc data lineage từ raw; các con số đầu vào phải được tạo từ profiling đáng tin.
- `manifestVisible` dựa trên timestamp chốt được truyền vào, **không** xác minh manifest có đầy đủ các partition bắt buộc. Production cần manifest lookup/source evidence riêng.
- `HOLD_SOURCE_GAP` không chỉ ra chính xác event IDs bị thiếu; cần drill-down bằng source IDs/offsets và kiểm tra manifest đúng grain.
- `HOLD_WINDOW_OPEN` có thể xuất hiện dù mọi event source hiện có đã đến; chưa đủ điều kiện gọi kết quả final.
- `HOLD_QUALITY` giữ trạng thái vì **strict consumer contract**; chính sách partial publish có thể khác và phải có approval, coverage metadata và exception.
- `reportedAmount` là tổng **nguồn báo**, không tự chứng minh E10 đúng công thức.
- Quá hạn consumer là một trục **timeliness riêng**; Java không tự biến kết quả khôi phục muộn thành đúng hạn.
- Framework thật có thể có **late firing, retraction, changelog/upsert sink và event-time timers**; cách xử lý TOO_LATE của fixture là một trong nhiều policy hợp lệ.

## 12. Đối soát source → stream → sink

Một pipeline streaming nên có **ba lớp bằng chứng**:

### 12.1. Nguồn có phát đủ không?

Nguồn có thể cung cấp:

- Manifest hoặc source-finalized partitions/windows.
- Danh sách event IDs, producer sequence hoặc CDC LSN.
- Số event và checksum theo phạm vi.
- Source offsets từng partition và retention bounds.
- Source transaction IDs/version hoặc trạng thái tombstone.

Watermark/offset tiến đều chỉ là **tín hiệu tiến độ**, không tự chứng nhận mọi business event hợp lệ đều đã phát và được nhận. Nếu manifest chỉ có sau khi nguồn chốt, trước thời điểm đó báo **UNKNOWN/PROVISIONAL**, không lấy count hôm trước làm expected hôm nay.

### 12.2. Processor có bảo toàn dữ liệu không?

Với một policy phân loại không nhân dòng:

\[
N_{\mathrm{raw}}
=N_{\mathrm{unique}}+N_{\mathrm{exact\ retries}},
\]

\[
N_{\mathrm{unique}}
=N_{\mathrm{accepted}}+
N_{\mathrm{quarantined}}+
N_{\mathrm{held}}.
\]

Nếu engine cho phép **state update/retraction**, phương trình phải dùng **snapshot state đúng thời điểm**, không cộng tất cả emission messages như các business events mới.

### 12.3. Sink có nhận đúng kết quả không?

Một sink dạng current-state có thể yêu cầu:

- Mỗi `(tenant,event_id,policy_version)` có tối đa một bản canonical.
- Event không bị đổi amount/source version khi retry.
- Output accepted không có event bị rule critical FAIL.
- Quarantine ghi đủ reason, payload reference và timestamp.
- Aggregate per-window theo event time khớp event-level accepted output.
- Downstream nhận correction/retraction đủ version.
- Snapshot publish không bị chồng lẫn giữa các lần replay.

**Một offset đã commit không phải bằng chứng một bản ghi đã được publish chính xác**. Sink kiểm tra idempotency, transaction và đối soát theo business keys vẫn cần thiết.

## 13. Quality gate online và chính sách công bố

### 13.1. Các trạng thái vận hành nên phân biệt

| Trạng thái | Bằng chứng | Hành động |
| --- | --- | --- |
| **PROVISIONAL** | Window chưa đóng hoặc input source chưa final. | Có thể xem metric tạm, không dùng như số cuối. |
| **HOLD_MANIFEST** | Không có expected độc lập/nguồn chưa chốt. | Chờ nguồn hoặc escalation theo SLA. |
| **HOLD_REFERENCE** | Chưa biết lookup kết quả, còn grace. | Pending state, retry join có hạn. |
| **HOLD_QUALITY** | Đã đủ nguồn nhưng có failed/late events. | Quarantine và điều tra, hoặc partial publish được duyệt. |
| **BLOCK_INTEGRITY** | Conflict payload, fanout ngoài contract, mất khóa, amount không bảo toàn. | Dừng publish, mở incident. |
| **PASS_PARTIAL** | Consumer chấp thuận chỉ accepted subset và metadata. | Publish có version, nêu thiếu và ngoại lệ. |
| **PASS_FULL** | Đã chứng minh nguồn đủ, window final, mọi critical rule đạt. | Publish trusted snapshot. |
| **RECOVERED_LATE** | Đã phục hồi sau deadline. | Ghi rõ breach và corrected snapshot, không xóa lịch sử. |

Hình thức streaming chỉ thay **khi nào có bằng chứng**, không miễn kiểm tra completeness và correctness.

### 13.2. Luồng kiểm soát

~~~mermaid
flowchart TD
    A["Producer / CDC / source offsets"] --> B["Raw intake + event identity"]
    B --> C{"Exact retry / payload conflict?"}
    C -->|Conflict| X["BLOCK + evidence"]
    C -->|Exact retry| D["Dedupe with bounded state"]
    C -->|New event| D
    D --> E["Event time + watermark at arrival"]
    E --> F{"Window still accepts event?"}
    F -->|No| Q["TOO_LATE side output / quarantine"]
    F -->|Yes| G["Validate fields + reference"]
    G -->|FAIL / UNKNOWN| Q
    G -->|PASS| H["Stateful window aggregation"]
    H --> I["Manifest, counts, amounts, offsets"]
    Q --> I
    I --> J{"Watermark + evidence + quality gate"}
    J -->|PASS_FULL| K["Versioned trusted publish"]
    J -->|PROVISIONAL/HOLD| L["Keep pending / diagnose"]
    J -->|BLOCK| M["Incident / stop publish"]
    L --> N["Late correction / replay / review"]
    M --> N
    N --> E
~~~

Đường từ quarantine vào đối soát **không** có nghĩa dữ liệu lỗi được tính vào doanh thu accepted. Nó chỉ bảo đảm nguồn gốc và giá trị raw có thể được kiểm toán.

## 14. Observability: điều gì phải giám sát liên tục?

| Metric | Grain và công thức/ý nghĩa | Khi nào cần chú ý |
| --- | --- | --- |
| `raw_delivery_rate` | Raw messages/giây theo partition | Spike/retry storm. |
| `unique_event_rate` | Distinct source IDs/giây, theo TTL/scope | Giảm đột ngột hoặc duplicate tăng. |
| `retry_rate` | Exact retries / raw | Đánh giá delivery churn. |
| `conflicting_event_id_count` | Cùng key/version, payload khác | Critical. |
| `event_time_lag_p95` | Receive − event time | Delay của dữ liệu nghiệp vụ. |
| `processing_lag_p95` | Process − receive | Backpressure/worker chậm. |
| `watermark_lag` | Current processing clock − watermark | Nguồn/partition bị chậm hoặc idle. |
| `window_finalization_lag` | Final publish − window_end | Consumer biết kết quả sau bao lâu. |
| `late_after_close_count` | Events đến khi window đã đóng | Cần side output/correction. |
| `accepted_event_count` | Canonical pass per window | Chỉ số usable output. |
| `quarantine_event_count` | Canonical blocked/held per window | Không được mất từ audit. |
| `missing_customer_rate` | Missing / canonical eligible | Phải tách late/out-of-scope. |
| `amount_mismatch_count` | Vi phạm công thức tiền | Đối chiếu theo currency. |
| `source_manifest_coverage` | Canonical / expected khi manifest final | Không suy từ raw deliveries. |
| `state_size / state_TTL_evictions` | Dedupe/join state | Kiểm soát mất dedupe sau eviction. |
| `checkpoint_age / restore_duration` | Tình trạng state recovery | Khả năng phục hồi khi lỗi. |
| `dead_letter_backlog_age` | Tuổi event cần xử lý | Quarantine quá hạn. |
| `sink_idempotency_conflicts` | Key/version ghi đè mâu thuẫn | Data integrity. |
| `correction_retractions_count` | Số kết quả được sửa/rút lại | Ảnh hưởng consumer. |
| `schema_version_share` | Tỷ trọng producer versions | Phát hiện deployment đổi cấu trúc. |

### 14.1. Tỷ lệ nào không nên tính khi mẫu còn quá ít?

Ví dụ một window chỉ có 2 event, một event thiếu customer → missing-rate 50%. Đó là quan sát đúng của **hai event**, nhưng không đủ để khẳng định quality drift của hệ thống. Nên hiển thị **tử/mẫu và trạng thái provisional**, kết hợp minimum volume, baseline theo giờ/ngày tương đương và ngưỡng critical rule.

Với dữ liệu định danh bắt buộc, chỉ **một event critical FAIL** vẫn có thể cần HOLD/BLOCK event đó; không nhất thiết chờ đủ số mẫu để xác minh lỗi cụ thể.

### 14.2. Alert nên ghép các bằng chứng

~~~text
DATA_QUALITY / STREAM_CONTROLS
dataset=orders_event_stream
source=demo_single_logical_stream
business_date=2026-12-09
as_of=2026-12-09T10:16:00+07:00
window=W2:[10:05,10:10)
watermark_at_as_of=2026-12-09T10:12:00+07:00
window_state=CLOSED_BY_WATERMARK
manifest_version=source-v1
manifest_expected_events=6
observed_unique_events=6
raw_deliveries=7
exact_retry_copies=1
accepted_events=4
quarantined_events=2
too_late_events=1
canonical_reported_amount_vnd=1480000
accepted_amount_vnd=1020000
quarantine_reported_amount_vnd=460000
source_state=SOURCE_RECONCILED
publish_gate=HOLD_QUALITY
reason=AMOUNT_MISMATCH_AND_TOO_LATE
next_action=investigate_E10_and_late_policy_for_E12
~~~

Đây là **số liệu giả định**. Metric/log sản xuất không nên chứa tên khách, số điện thoại hay payload nhạy cảm; lưu reference được bảo vệ và quyền truy cập thích hợp.

## 15. Incident, quarantine và replay có trách nhiệm

Khi một cửa sổ không qua gate:

1. **Xác định scope:** stream/tenant/partition, `event_at` range, checkpoint, watermark, policy version.
2. **Kiểm tra nguồn:** manifest/sequence/offset, producer gửi đủ, backlog, retries, source retention và source snapshot.
3. **Kiểm tra thời gian:** event time, receive/process time, clock skew, watermark per partition và allowed lateness.
4. **Kiểm tra identity:** duplicate exact, same ID different payload, source version, CDC update/tombstone.
5. **Kiểm tra các rule field:** null/blank, validity, money, reference as-of, schema drift.
6. **Kiểm tra phân nhánh:** accepted/quarantine/hold có bảo toàn event keys và reported values không?
7. **Kiểm tra sink:** idempotency, upsert/retraction, fanout, missing output, side effects.
8. **Quarantine có bằng chứng:** reason codes, source reference, policy, timestamp và owner; không làm biến mất event.
9. **Khắc phục đúng nơi:** sửa producer/mapping/reference, hoặc backfill/correction theo hợp đồng.
10. **Replay có kiểm soát:** cố định source version, offset range, policy, idempotency; tránh ghi lại business action đã thành công.
11. **Đối soát sau sửa:** key set, counts, amount per currency/tenant/window, event-level findings và downstream.
12. **Publish correction:** snapshot/version mới, nêu sự khác nhau, giữ kết luận đã biết tại checkpoint trước đó.
13. **Đo hồi phục:** tuổi DLQ, lag, timeliness breach, số lượng cửa sổ đã hết lỗi.
14. **Phòng ngừa:** test watermark policy, state TTL, backpressure, alert thresholds và runbook.

**Không xóa dấu vết trễ sau khi bổ sung E12.** Nếu production quyết định phát lại E12 vào W2 bằng **late correction**, phải ghi đây là **kết quả đã hiệu chỉnh** với version mới, không sửa trạng thái cũ “đã đến đúng lúc”.

### 15.1. Backpressure và khả năng vận hành

Khi producer phát 10.000 event/giây mà processor xử lý được 8.000:

- Queue lag tăng, memory pressure cao, checkpoint chậm.
- Watermark có thể chậm; các cửa sổ chưa đóng nên metric giữ PROVISIONAL lâu.
- Retry storm làm tăng raw delivery mà không tăng unique events.
- State TTL có thể hết hạn trước khi dữ liệu cũ được xử lý lại.
- Consumer nhận kết quả muộn dù event time chính xác.

**Không khắc phục bằng cách đẩy watermark tiến nhanh** chỉ để đóng các cửa sổ nếu chưa xét partition chậm: việc đó có thể làm tăng `TOO_LATE` và gây mất dữ liệu khỏi kết quả nghiệp vụ.

## 16. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng processing time để nhóm giao dịch khi contract cần event time | Sai cửa sổ và tổng theo giờ. | Event-time windows có timezone/policy. |
| Gọi watermark là source completeness | Đóng dù thiếu event. | Manifest/source sequence + quality gate riêng. |
| Coi `event_at < watermark` là luôn quá muộn | Loại event khi window còn mở. | Xét `window_end` và allowed-lateness policy. |
| Dedupe theo business order ID mọi event | Xóa CDC updates hợp lệ. | Phân biệt source event ID và business key/version. |
| Gộp NULL event IDs để “unique” | Nhiều event thiếu ID biến thành một. | Quarantine identity unknown. |
| Dedupe TTL quá ngắn | Retry cũ trở thành event mới. | TTL theo retry horizon và state recovery. |
| Chỉ tin “exactly-once” của engine | Sink ngoài transaction có side effects lặp. | End-to-end idempotency/outbox và reconcile. |
| Tính NULL rate từ accepted | Bản thiếu bị loại, tỷ lệ đẹp giả. | Canonical eligible denominator. |
| Dùng raw count để tính doanh thu | Retry nhân tiền. | Canonical event keys. |
| INNER JOIN reference thiếu | Event biến mất khỏi monitoring. | Left/lookup outcomes, HOLD/QUARANTINE. |
| JOIN locale một-nhiều vào order | Fanout và double-count. | Cardinality policy và chọn grain. |
| Không lưu as-of/window state | Báo cáo không tái lập được. | Version snapshot, watermark và manifest state. |
| Chấm dữ liệu chưa tới là PASS | Không phát hiện missing source. | UNKNOWN/PROVISIONAL trước finalized. |
| Tự sửa amount lỗi bằng phép nhân | Che nguyên nhân nghiệp vụ. | Giữ source value, reason và owner. |
| Quarantine không có replay/deadline | Dữ liệu lỗi tồn vô hạn. | DLQ ledger, SLA, escalation và reprocess. |
| Không xét clock skew | Latency sai và window lệch. | Time sanity rules theo source. |
| Coi count recovery xóa SLA breach | Lịch sử kịp thời không trung thực. | Giữ recovered-late incident. |
| Một threshold giống nhau cho mọi tenant | False alarms hoặc bỏ sót nhóm rủi ro. | Phân khúc, baseline và rule versions. |

## 17. Bài tập thực hành

Sử dụng các bảng `scheduled_windows`, `source_window_manifests`, `watermark_progress`, `raw_stream_events` và các view `delivery_integrity`, `first_stream_events`, `classified_stream_events`, `streaming_window_snapshots`:

1. **Khái niệm:** nêu khác biệt giữa kiểm tra quality trên một batch đã chốt và trên stream chưa kết thúc.
2. **Ba thời gian:** với E05, phân biệt event_at và received_at; tại sao dùng ingestion time sẽ gán sai cửa sổ?
3. **Window boundary:** một event xảy ra đúng `10:05:00+07` thuộc W1 hay W2? Vì sao?
4. **Watermark:** tại 10:09 watermark 10:04:30, E05 có được thêm vào W1 không? Vì sao so event_at với watermark là chưa đủ?
5. **Too late:** E12 có window_end 10:10, đến lúc 10:14 với watermark 10:12. Phân loại gì?
6. **Raw/unique:** tính raw=14, distinct=12, retries=2; vì sao tổng raw amount 2.900.000 không phải doanh thu canonical?
7. **Dedupe conflict:** thay reported amount của một retry E02 nhưng giữ event ID và version; tại sao không được tự chọn bản đầu tiên?
8. **Manifest:** vì sao expected W2 phải để N/A tại 10:10:30 dù fixture có cấu hình source eventual expected=6?
9. **Checkpoint sớm:** lúc 10:05:30 có bao nhiêu raw, unique, accepted, quarantine? Có được gọi là final không?
10. **Checkpoint trung gian:** lúc 10:10:30 vì sao W1 closed nhưng W2 provisional?
11. **Checkpoint cuối:** kiểm tra W1 6 unique và W2 6 unique đều khớp source manifest.
12. **Field validation:** E04 thiếu customer; vì sao không đi vào accepted dù amount khớp?
13. **Accuracy/consistency:** E10 reported 280.000, qty×unit 260.000; liệu có thể tự sửa thành 260.000 không?
14. **Tách timeliness:** E12 bị TOO_LATE có chắc số tiền/khách hàng của nó sai không?
15. **Per-window reconciliation:** tính W1 ACCEPT 800.000 + quarantine 300.000 và W2 1.020.000 + 460.000.
16. **Global reconciliation:** chứng minh 12 = 9 + 3 và 2.580.000 = 1.820.000 + 760.000.
17. **Các mẫu số:** tính retry rate, accepted rate và field-invalid rate theo định nghĩa riêng.
18. **Window vs source:** vì sao watermark đóng và count manifest=expected vẫn chưa đủ để PASS_FULL?
19. **Multi-partition:** nếu hai partition có watermark 10:12 và 10:03, có được lấy max10:12 để đóng mọi window join hai nguồn không?
20. **State TTL:** producer có thể retry sau 7 ngày; điều gì xảy ra nếu dedupe TTL chỉ 10 phút?
21. **CDC:** mô tả cách xử lý INSERT v1 → UPDATE v2 → DELETE v3 cho cùng order mà không gọi mỗi bản là đơn mới.
22. **Exactly once:** nêu một trường hợp engine exactly-once nhưng HTTP sink vẫn gửi thông báo trùng.
23. **Reference join:** khi dimension đến muộn, lựa chọn HOLD/timeout và retraction thế nào?
24. **Side output:** đề xuất trường lưu khi quarantine E12, E04 và E10 để hỗ trợ backfill không làm lộ PII.
25. **Java:** chạy `StreamingWindowQualityGate`, đối chiếu trạng thái W1/W2 ở 10:10:30 và 10:16.
26. **Thử lỗi Java:** sửa `unique=6,accepted=5,quarantine=2`; vì sao phải BLOCK?
27. **Thử lỗi Java:** source manifest W2 expected=7 nhưng observed=6; gate phải làm gì?
28. **Streaming drift:** thiết kế cảnh báo latency p95, missing-rate và too-late rate theo tenant, kèm điều kiện sample size.
29. **Incident:** một deployment làm watermark tăng quá nhanh và E12 bị loại. Đề xuất cách điều tra, khắc phục và công bố correction.
30. **Backpressure:** phân biệt watermark lag do partition chậm và processing lag do consumer quá tải.
31. **Publication:** thiết kế chính sách partial publish cho W2 khi consumer chấp nhận chỉ bốn event đạt, với metadata và approval.
32. **Sáu chiều chất lượng:** cho ví dụ một luồng đạt schema validity nhưng thất bại uniqueness, completeness hoặc timeliness.

### Đáp án kiểm tra nhanh

- **Hai cửa sổ:** W1 `[10:00,10:05)`, W2 `[10:05,10:10)` theo **event time**, không theo ingestion time.
- **E05:** event_at 10:01:30, received 10:09, watermark khi nhận 10:04:30 ⇒ W1 **chưa đóng**, được chấp nhận nếu các rule khác đạt.
- **E12:** event_at 10:08:30, received 10:14, watermark khi nhận 10:12 ⇒ W2 đã đóng ⇒ **TOO_LATE**.
- **Raw=14**, **unique=12**, **exact retry=2** (E02, E08); `raw_amount=2.900.000 VND` gồm tiền của bản retry.
- **W1:** 6 unique, **5 ACCEPT / 800.000**, **1 quarantine / 300.000**, source manifest 6 / 1.100.000.
- **W2:** 6 unique, **4 ACCEPT / 1.020.000**, **2 quarantine / 460.000**, source manifest 6 / 1.480.000.
- **Toàn luồng cuối:** 12 unique, **9 ACCEPT / 1.820.000**, **3 quarantine / 760.000**, tổng reported amount **2.580.000 VND**.
- **10:05:30:** 7 raw / 6 unique / 5 accepted / 1 quarantine; cả hai window PROVISIONAL, chưa có final manifest.
- **10:10:30:** 13 raw / 11 unique / 9 accepted / 2 quarantine; W1 CLOSED, W2 PROVISIONAL; W2 manifest chưa finalized.
- **10:16:** 14 raw / 12 unique / 9 accepted / 3 quarantine; source count khớp manifest, **publish vẫn HOLD_QUALITY** nếu consumer yêu cầu đủ mọi event hợp lệ.
- **Watermark ≠ completeness proof**; cần source manifest/offset evidence và đối soát dữ liệu. **Exactly-once scope ≠ business uniqueness hoặc correctness**.
- Bất kỳ replay/correction nào sau thời điểm công bố phải có **version, audit và chính sách ảnh hưởng downstream**; không biến một sự kiện trễ thành “đúng hạn” trong lịch sử.

## Ghi nhớ

**Kiểm tra chất lượng trên dữ liệu liên tục phải xử lý cả nội dung sự kiện lẫn tính bất định do thứ tự và thời điểm đến.** Hãy phân biệt **event time, ingestion/processing time, watermark và as-of**; chọn đúng grain/khóa cho dedupe và state; kiểm tra **window provisional/closed, manifest finalization, source completeness, accepted/quarantine, latency và sink idempotency**. Một cửa sổ đóng không chứng minh đã đủ dữ liệu, và một event đến đủ không chứng minh hợp lệ hoặc kịp thời. Chỉ công bố kết quả theo **policy, snapshot và quality gate có bằng chứng**, đồng thời giữ cơ chế replay/correction và audit để hệ thống streaming đáng tin cậy qua các lần phục hồi.
