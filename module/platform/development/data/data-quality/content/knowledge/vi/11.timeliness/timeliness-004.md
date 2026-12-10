# Đo độ trễ đầu cuối và độ trễ từng công đoạn

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **độ trễ đầu cuối (end-to-end latency)**, **độ trễ từng công đoạn (stage latency)**, **độ mới của dữ liệu (freshness)** và **tỷ lệ có dữ liệu đúng hạn (timely delivery)**.
2. Định nghĩa rõ **điểm bắt đầu, điểm kết thúc, khóa sự kiện, nguồn thời gian, cutoff, time window và đơn vị đo** trước khi tính latency.
3. Phân rã độ trễ của một sự kiện qua các bước phát sinh → phát đi → broker → raw → xác thực → biến đổi → công bố, tránh cộng những khoảng không cùng đường đi.
4. Sử dụng **p50, p95, p99, maximum, tỷ lệ vượt hạn** và phân tích theo nguồn/công đoạn để nhận diện nút thắt; giải thích các giới hạn của percentile.
5. Phát hiện sai số đo do **clock skew, timezone, event timestamp không đáng tin, retry, bản ghi trùng và các sự kiện chưa đến đích**.
6. Viết truy vấn **PostgreSQL** đối soát với manifest nguồn, tính SLO đúng hạn và latency cho từng stage; thực hành bộ đánh giá bằng **Java 17**.
7. Thiết kế cảnh báo, error budget, quy trình khắc phục và bộ kiểm soát chất lượng phối hợp các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**.

## 1. Vì sao phải đo cả đầu cuối lẫn từng công đoạn?

Trong module **DATA_QUALITY**, dữ liệu đúng định dạng và có đủ trường vẫn có thể **không phục vụ được người dùng** nếu đến quá muộn. Một báo cáo số dư chính xác nhưng chỉ xuất hiện sau thời điểm quyết toán có thể gây quyết định sai.

Giả sử một giao dịch phát sinh lúc 09:00:00 và tới dashboard lúc 09:00:45. Chúng ta biết **độ trễ đầu cuối là 45 giây**, nhưng chưa biết chậm ở nguồn, hàng đợi, bước làm sạch, xử lý nghiệp vụ hay bước công bố.

Nếu pipeline chỉ báo một con số **45 giây**, đội vận hành khó xác định phải tối ưu ở đâu. Ngược lại, nếu chỉ đo thời gian chạy một job biến đổi là **5 giây** thì có thể kết luận nhầm pipeline nhanh, dù dữ liệu đã nằm chờ trong broker **30 giây** trước khi job bắt đầu.

### 1.1. Hai góc nhìn bổ sung nhau

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| **Đầu cuối (E2E)** | Từ thời điểm sự kiện nghiệp vụ xảy ra tới lúc dữ liệu sẵn sàng ở đích mất bao lâu? | `published_at - event_at = 45s` |
| **Theo công đoạn** | Trong tổng độ trễ đó, mỗi bước tiêu tốn bao nhiêu? | Broker → raw: 20s; validated → transformed: 12s |
| **Theo SLO** | Trong số sự kiện **đáng lẽ phải có**, bao nhiêu sự kiện được phục vụ đúng hạn? | 6/8 sự kiện công bố trong 30s |
| **Theo tình trạng hiện tại** | Dữ liệu đang hiển thị đã cập nhật tới đâu? | Dashboard có dữ liệu mới nhất lúc 09:00:10 |

**E2E trả lời người dùng đã phải chờ bao lâu; stage latency trả lời phải điều tra ở đâu.** Hai phép đo không thay thế nhau.

## 2. Từ điển thời điểm trong pipeline

Bài sử dụng mô hình một sự kiện logic có các mốc:

| Ký hiệu | Tên trường | Ý nghĩa |
|---|---|---|
| \(t_0\) | `event_at` | Thời điểm sự kiện thực tế xảy ra, do nguồn xác nhận |
| \(t_1\) | `emitted_at` | Nguồn hoàn tất ghi/phát sự kiện vào luồng xuất |
| \(t_2\) | `broker_at` | Broker xác nhận đã lưu sự kiện |
| \(t_3\) | `raw_at` | Raw/landing zone ghi nhận sự kiện thành công |
| \(t_4\) | `validated_at` | Hoàn thành kiểm tra và chấp nhận bản ghi cho bước tiếp |
| \(t_5\) | `transformed_at` | Biến đổi chuẩn hóa/nghiệp vụ hoàn thành |
| \(t_6\) | `published_at` | Sản phẩm dữ liệu ở đích có thể phục vụ sự kiện đó |

Nếu hệ thống thật có thêm bước CDC, mạng, giải mã, làm giàu, nạp mart, làm mới cache hoặc refresh BI, cần thêm mốc tương ứng. Không đổi tên một mốc thành “published” nếu dữ liệu ở đó **chưa thực sự sẵn sàng** cho người tiêu thụ theo hợp đồng.

### 2.1. Công thức độ trễ đầu cuối

Khi các mốc là **instant đáng tin** của cùng sự kiện và cùng đường xử lý:

\[
L_{\mathrm{E2E}} = t_6-t_0.
\]

Các công đoạn không chồng lấn:

\[
\begin{aligned}
L_{0,1}&=t_1-t_0,\\
L_{1,2}&=t_2-t_1,\\
L_{2,3}&=t_3-t_2,\\
L_{3,4}&=t_4-t_3,\\
L_{4,5}&=t_5-t_4,\\
L_{5,6}&=t_6-t_5.
\end{aligned}
\]

Vì chúng liên tiếp trên **cùng một trace**:

\[
L_{\mathrm{E2E}}
=L_{0,1}+L_{1,2}+L_{2,3}+L_{3,4}+L_{4,5}+L_{5,6}.
\]

Đây là **đẳng thức số học** khi mọi mốc tồn tại và thuộc đúng một chuỗi xử lý. Nó không khẳng định mọi pipeline đều tuần tự: trong hệ thống có nhánh song song, tổng thời gian chạy của các nhánh có thể **lớn hơn** độ trễ đầu cuối. Khi đó cần dùng đường găng (*critical path*) và thời điểm bắt đầu/kết thúc từng span, không cộng mọi span.

### 2.2. Đơn vị và ý nghĩa của mốc

- Một `TIMESTAMPTZ` hoặc Java `Instant` mô tả một thời điểm tuyệt đối; chênh lệch hai instant tạo một duration.
- `UTC` là quy ước thuận tiện để truyền và so thời điểm; múi giờ `Asia/Ho_Chi_Minh` dùng khi **gán ngày nghiệp vụ**, không làm thay đổi độ dài 45 giây.
- Thời điểm **nhận vào raw** khác thời điểm **sẵn sàng tại mart/dashboard**.
- Nếu hệ thống chỉ có `processed_at` mà không có `event_at` đáng tin, bạn đang đo **processing latency từ một mốc kỹ thuật**, không phải E2E theo thời gian sự kiện thực.
- Với luồng batch, `batch_started_at` đến `batch_finished_at` là **runtime của batch**, không đồng nghĩa latency của **mỗi sự kiện**: sự kiện đến trước khi batch chạy còn phải chờ.

## 3. Độ trễ, độ mới và tính kịp thời khác nhau thế nào?

### 3.1. Latency: thời gian di chuyển của một sự kiện

\[
L_i=\operatorname{published\_at}_i-\operatorname{event\_at}_i.
\]

Latency là số đo **theo sự kiện** đã quan sát được hai đầu mốc. Khi một ID chưa được công bố, chưa có `published_at` để tính một latency hoàn chỉnh; phải giữ sự kiện đó ở trạng thái **pending/overdue/missing** và xét riêng về SLO.

### 3.2. Freshness: dữ liệu hiển thị đã mới đến đâu?

Một chỉ số minh họa:

\[
\operatorname{DataAge}(t)
=t-\max\left(\operatorname{event\_at}
\text{ của dữ liệu đã công bố phù hợp phạm vi}\right).
\]

Ví dụ tại 10:00, mart mới có dữ liệu có event time lớn nhất là 09:55 → data age = **5 phút**. Nhưng chỉ số này có thể xanh giả nếu có một sự kiện mới lọt qua trong khi **hàng nghìn sự kiện cũ khác đang thiếu**. Muốn kết luận pipeline khỏe, phải theo dõi thêm **coverage, số sự kiện kỳ vọng chưa đến, backlog và watermark**.

Freshness có thể được đo theo partition, nguồn, tenant hoặc bảng. Không so trực tiếp freshness của hai nguồn nếu chúng có **nhịp phát khác nhau** (nguồn phát mỗi phút và nguồn phát một lần mỗi ngày).

### 3.3. Timeliness: có đáp ứng thời hạn đã cam kết không?

Nếu hợp đồng yêu cầu từng event được công bố **không quá 30 giây** kể từ `event_at`, và thời điểm nguồn được tin cậy:

\[
\operatorname{OnTime}_i =
\begin{cases}
1 & \text{nếu } \operatorname{published\_at}_i\le
\operatorname{event\_at}_i+30s,\\
0 & \text{nếu đã quá hạn và chưa công bố đúng hạn.}
\end{cases}
\]

Đối với **sự kiện chưa đủ tuổi 30 giây**, trạng thái là **PENDING / NOT_MATURED**, không vội tính là lỗi cuối kỳ. Đối với sự kiện **đã quá hạn nhưng chưa có tại đích**, kết quả của SLO đúng hạn là **không đạt**, dù chưa thể tính latency hoàn chỉnh.

### 3.4. Ví dụ cùng một sự kiện

Sự kiện diễn ra lúc 09:00:00, tới raw lúc 09:00:06, tới dashboard lúc 09:00:45:

- **Ingest latency:** 6 giây.
- **E2E publication latency:** 45 giây.
- Với SLA/SLO **30 giây** → **LATE**, dù raw nhận nhanh.
- Nếu nguồn có 100 sự kiện kỳ vọng mà đích chỉ có 99, cần đo **coverage 99%** riêng.
- Nếu lúc 09:02 dashboard hiển thị sự kiện mới nhất từ 09:00:00, độ mới của dashboard ít nhất là **2 phút** theo cách đo data age, nhưng điều này không nói đủ về mọi event còn thiếu.

## 4. Phân rã công đoạn để tìm nút thắt

Một sơ đồ pipeline đơn giản:

~~~mermaid
flowchart LR
    A["Nguồn / event_at"] --> B["Phát sự kiện / emitted_at"]
    B --> C["Broker / broker_at"]
    C --> D["Raw zone / raw_at"]
    D --> E["Validation / validated_at"]
    E --> F["Transform / transformed_at"]
    F --> G["Published / published_at"]
    G --> H["Dữ liệu sẵn sàng cho người dùng"]
~~~

### 4.1. Mỗi khoảng đang đo điều gì?

| Khoảng | Tên gợi ý | Nhóm nguyên nhân trễ thường gặp |
|---|---|---|
| Event → emitted | `source_emit_latency` | Log/transaction nguồn, CDC lag, polling interval |
| Emitted → broker | `transport_latency` | Mạng, retry, producer batching, broker admission |
| Broker → raw | `broker_to_raw_latency` | Queue backlog, consumer lag, pause, quota, lỗi connector |
| Raw → validated | `validation_latency` | Profiling, kiểm tra schema, đối chiếu tham chiếu |
| Validated → transformed | `transform_latency` | SQL/Java CPU, join lớn, I/O, skew partition, khóa tài nguyên |
| Transformed → published | `publication_latency` | Upsert mart, transaction, refresh materialized view/cache/BI |

Một giai đoạn có thời gian lớn **không tự chứng minh lỗi ở bước đó**. Ví dụ broker→raw tăng vì consumer cố tình chờ watermark để gom dữ liệu. Cần kiểm tra **hợp đồng độ trễ, lưu lượng, lượng tồn và nguyên nhân thiết kế** trước khi xác định hành động.

### 4.2. Phân biệt queue wait và execution time

Giả sử `raw_at = 09:00:06`, job biến đổi **bắt đầu** lúc 09:00:35, hoàn tất 09:00:40.

- **Thời gian chờ trước transform:** 29 giây.
- **Thời gian thực thi transform:** 5 giây.
- **Raw → transformed:** 34 giây.

Nếu chỉ lưu `transformed_at` và `raw_at`, bạn biết 34 giây nhưng chưa tách được **chờ tài nguyên** và **thực thi thực tế**. Có thể bổ sung `transform_started_at`, `transform_finished_at`, và nhận dạng job/attempt.

### 4.3. Các hệ thống rẽ nhánh và hội tụ

Một sự kiện có thể chạy đồng thời qua kiểm tra chống gian lận và kiểm tra hợp lệ trước khi hợp nhất. Nếu nhánh A mất 10 giây, nhánh B mất 15 giây và chúng chạy song song hoàn toàn, E2E của đoạn hợp nhất **không phải 25 giây**, mà thường bị chi phối bởi nhánh chậm hơn (cộng overhead hợp nhất).

Để phân tích:

1. Lưu **trace/span ID**, mốc bắt đầu/kết thúc của từng bước.
2. Xác định quan hệ **cha–con, nối tiếp, song song**.
3. Dùng **critical path**, không cộng mọi span.
4. Phân biệt **CPU time** với **wall-clock elapsed time** và thời gian queue.

Trong bài thực hành bên dưới, pipeline được giả định **tuần tự** để tổng các đoạn đúng bằng E2E.

## 5. Clock skew, timezone và chất lượng timestamp

### 5.1. Mốc thời gian giữa các máy phải đáng tin

Nếu producer và consumer có đồng hồ lệch nhau 12 giây, ta có thể quan sát:

~~~text
broker_at = 09:00:05
raw_at    = 09:00:01
broker_to_raw_latency = -4 seconds
~~~

**Latency âm** không nhất thiết chứng minh dữ liệu đi ngược thời gian. Nó có thể do:

- Đồng hồ các máy chưa đồng bộ.
- Chọn nhầm timezone hoặc parse một local date-time như UTC.
- Timestamp gắn tại thời điểm log, nhưng log được gửi bất đồng bộ.
- Một bước ghi đè timestamp từ lần retry khác.
- `event_at` được khai báo sai hoặc cố ý phát lại sự kiện lịch sử.

Không nên âm thầm dùng `ABS(raw_at - broker_at)`, `GREATEST(...,0)` hoặc `COALESCE(invalid_latency,0)` để đưa số âm thành số hợp lệ. Cần **đo riêng `INVALID_CLOCK_ORDER`**, kiểm tra timezone, đồng bộ đồng hồ và trường hợp nguồn có event time chủ động đặt trong tương lai.

### 5.2. Wall clock và đồng hồ monotonic

- **Cross-service:** dùng timestamp theo chuẩn UTC/instant được đồng bộ bằng cơ chế tin cậy, đồng thời theo dõi sai số đồng hồ; không thể kỳ vọng mọi máy không có sai số.
- **Bên trong một tiến trình:** nếu cần đo thời lượng thực thi, sử dụng **đồng hồ monotonic** như `System.nanoTime()` của Java, không lấy `System.currentTimeMillis()` ở hai đầu rồi tin rằng wall clock không nhảy.
- Không so sánh trực tiếp hai giá trị `System.nanoTime()` từ **hai tiến trình/máy**; mốc gốc của đồng hồ monotonic không được định nghĩa để giao tiếp giữa các máy.
- Với các dịch vụ có sai số đáng kể, có thể gắn **độ bất định** hoặc đo latency theo các span trong cùng tiến trình thay vì khẳng định sai số nhỏ tới mức millisecond.

### 5.3. Giữ timestamp gốc và thông tin đo

Một bản ghi quan sát tốt nên có:

~~~text
source_system, event_id, attempt_id, trace_id,
event_at, emitted_at, broker_at, raw_at,
validated_at, transformed_at, published_at,
recorded_by, observed_at, event_time_source,
timestamp_precision, timezone_contract,
clock_health, rule_version, pipeline_version
~~~

Đối với sự kiện pháp lý, nghiệp vụ tài chính hoặc các trường hợp điều chỉnh sau sự cố, nên giữ **timestamp nguồn thô**, kết quả chuẩn hóa và lịch sử sửa. Đừng ghi thời điểm nhận của server thay cho `event_at` rồi gọi đó là thời điểm nghiệp vụ thực xảy ra.

## 6. Retry, dữ liệu đến muộn và phiên bản công bố

### 6.1. Một event ID có thể có nhiều attempt

Ví dụ:

~~~text
event_id = E02
attempt  = initial-1, published_at = 09:00:31
attempt  = retry-2,   raw_at = 09:02:13, published_at = NULL
~~~

Nếu mục tiêu là **thời điểm đầu tiên event sẵn sàng cho người dùng**, có thể lấy **`MIN(published_at)` trên các lần công bố thực sự hợp lệ**. Nhưng để phân rã latency theo từng stage, phải dùng **các mốc cùng một attempt**. Không ghép `MIN(emitted_at)` ở attempt A với `MIN(raw_at)` ở attempt B rồi coi đó là một chuỗi tuần tự thật.

Cũng cần phân biệt:

- **Initial publish:** thời điểm công bố phiên bản đầu tiên có thể sử dụng.
- **Corrected publish:** thời điểm bản sửa được công bố sau khi phát hiện lỗi accuracy/consistency.
- **Final publish:** thời điểm snapshot đáp ứng điều kiện chốt kỳ.
- **Reprocess/replay:** lần chạy lại với cùng event ID; không tự biến thành sự kiện nghiệp vụ mới.

Một sự kiện đã từng trễ **không được tính lại là đúng hạn** chỉ vì xuất hiện ở một snapshot sau; SLA được đánh giá so với **thời hạn gốc**.

### 6.2. Cùng một event có thể đạt raw SLO nhưng trượt publish SLO

Ví dụ:

~~~text
event_at    = 09:00:00
raw_at      = 09:00:06
published_at= 09:00:45
~~~

- Raw ingest trong 10 giây → **PASS** nếu SLO raw ≤10s.
- E2E publish trong 30 giây → **FAIL**.
- Dữ liệu raw vẫn có thể chưa hợp lệ hoặc chưa sẵn sàng cho BI.

Đặt tên SLI phải bao gồm **tầng đích và điểm đầu/cuối**. Chỉ dùng nhãn `latency` dễ dẫn tới các dashboard đo những thứ khác nhau nhưng được so trực tiếp.

### 6.3. Không có `published_at`: đang chờ hay mất?

Một ID chưa công bố có thể đang ở broker, raw, quarantine, hoặc chưa tới hệ thống:

- **Còn trong hạn:** `PENDING`.
- **Đã quá hạn:** `OVERDUE_NOT_PUBLISHED` cho SLO đúng hạn.
- **Nguồn chưa final/manifest không đáng tin:** `UNKNOWN_SOURCE`.
- **Sự kiện ngoài phạm vi đã xác minh:** `NOT_APPLICABLE`.

Không được loại ID chưa công bố khỏi mẫu số SLO bằng một `INNER JOIN` chỉ có các hàng đã tới đích. Những ID chưa đến chính là tín hiệu kịp thời cần nhìn thấy.

## 7. Đo percentile, trung bình và tỷ lệ vượt hạn

### 7.1. Vì sao cần p50/p95/p99?

Giả sử các latency E2E đã công bố là:

~~~text
15, 15, 18, 21, 22, 22, 45 giây
~~~

- **p50 / median = 21 giây**.
- **p95 theo `percentile_cont` của PostgreSQL = 38,1 giây**.
- **Maximum = 45 giây**.
- **Mean ≈ 22,57 giây**.

p50 phản ánh sự kiện điển hình; p95/p99 quan sát phần đuôi chậm. Nhưng percentile có nhiều quy tắc tính khác nhau, chẳng hạn `percentile_cont` nội suy và `percentile_disc` chọn một giá trị quan sát. Khi so hai dashboard, phải thống nhất **phương pháp, mẫu, cửa sổ và điều kiện loại trừ**.

### 7.2. Công thức nội suy của `percentile_cont`

Với \(n=7\), dãy đã sắp tăng dần, \(p=0{,}95\):

\[
r=1+(n-1)p=1+6\cdot0{,}95=6{,}7.
\]

Giá trị thứ 6 là 22, thứ 7 là 45. Nội suy:

\[
p95 = 22 + 0{,}7(45-22)=38{,}1\text{ giây}.
\]

Đây là giá trị **nội suy**, không có nghĩa tồn tại một sự kiện đúng 38,1 giây. Với mẫu nhỏ chỉ bảy event, p95 kém ổn định; phải hiển thị **số lượng mẫu**, max và số sự kiện vi phạm song song.

### 7.3. Vấn đề “survivorship bias” ở percentile

Nếu chỉ đo latency cho **sự kiện đã công bố**, những sự kiện **chưa từng đến** không có giá trị E2E để đưa vào histogram/percentile. Một pipeline chậm có thể làm biến mất các sự kiện tệ nhất khỏi biểu đồ p95, khiến p95 trông **tốt hơn thực tế**.

Do đó:

- **Latency percentile** đo phân bố thời lượng của phần **đã có hai mốc hợp lệ**.
- **Timely delivery rate** đo phần ID **kỳ vọng** đã công bố đúng hạn, bao gồm mất/chưa công bố đã quá hạn như vi phạm.
- **Published coverage** đo phần ID kỳ vọng có ở đích tại cutoff.
- **Pending/unknown rate** theo dõi ID chưa đủ cơ sở để đánh giá.

Một dashboard chỉ có p95 mà không có **coverage và số sự kiện vượt hạn** có thể đánh lừa người dùng.

## 8. Mô hình SLI/SLO cho độ trễ

### 8.1. SLI đầu cuối tính theo manifest nguồn

Đặt:

- \(E_W\): tập event ID nguồn **được kỳ vọng**, thuộc cửa sổ W, đã đủ tuổi để đánh giá.
- \(P_{t}\): tập ID đã được công bố tại đích **không muộn hơn cutoff \(t\)**.
- \(D_i\): hạn cuối của ID i, ví dụ \(\operatorname{event\_at}_i+30s\).

\[
\operatorname{PublishedCoverage}(W,t)
= \frac{|E_W\cap P_t|}{|E_W|}.
\]

\[
\operatorname{TimelyPublicationRate}(W,t)
= \frac{|\{i\in E_W:
\operatorname{published\_at}_i\le D_i
\land \operatorname{published\_at}_i\le t\}|}{|E_W|}.
\]

Điều kiện: các `published_at` phải là **bằng chứng công bố có thật**, nguồn timestamp đủ tin, và mẫu số chỉ bao gồm ID kỳ vọng có thời hạn đo đã qua (hoặc quy tắc cửa sổ đã chốt tương đương).

**Không dùng số hàng đã nhận làm mẫu số của timely publication.** Nếu thiếu 200 sự kiện trong đích, chúng phải xuất hiện ở mẫu số nguồn khi đã quá hạn.

### 8.2. Cửa sổ chưa chín (*maturation*)

Nếu cutoff là 09:00:30, event xảy ra 09:00:20 với hạn 30 giây **chưa tới 09:00:50**. Không nên đánh dấu FAIL vĩnh viễn chỉ vì chưa thấy publish tại 09:00:30.

Có hai cách báo rõ ràng:

1. **Matured cohort:** chỉ đo các ID có `event_at + SLA <= cutoff`; giữ những ID còn trong hạn ở nhóm `PENDING_NOT_MATURED`.
2. **Snapshot toàn kỳ:** hiển thị các trạng thái `ON_TIME / LATE / OVERDUE_NOT_PUBLISHED / PENDING`, rồi chốt khi hết hạn cho mọi ID và manifest final.

Không so tỷ lệ của cửa sổ chưa chín với tỷ lệ của kỳ đã final mà không nói rõ chính sách.

### 8.3. Error budget

Giả sử SLO đúng hạn là **99,5%** trong 30 ngày trên **100.000 ID kỳ vọng đã đủ tuổi**.

- Số vi phạm được phép theo tỷ lệ: \(100.000\times(1-0{,}995)=500\).
- Có 180 sự kiện công bố trễ và 70 sự kiện chưa công bố quá hạn → **250 vi phạm**.
- Error budget đã tiêu thụ: \(250/500=50\%\).
- Error budget còn lại: **250 sự kiện** trong phạm vi giả định.

Trong phép tính này, mỗi ID vi phạm được đếm **một lần**, dù có nhiều retry. Nếu nguồn/đích không thể xác minh danh sách ID, trạng thái đo phải báo **UNKNOWN** chứ không tùy tiện lấy 100.000 làm mẫu số.

**Burn rate** có thể hiểu là tỷ lệ lỗi quan sát trên một cửa sổ chia cho tỷ lệ lỗi được phép theo SLO, với cùng đơn vị và điều kiện đủ tuổi. Ví dụ tỷ lệ lỗi 0,25% và ngân sách lỗi 0,5% thì burn rate = **0,5 lần** trong cửa sổ được xét.

### 8.4. SLO công đoạn có phải cộng vào SLO đầu cuối?

Có thể đặt các ngân sách công đoạn để hỗ trợ xử lý, ví dụ broker→raw ≤10 giây, validate→transform ≤8 giây. Nhưng:

- Sự kiện có thể vượt ngưỡng ở một stage nhưng vẫn đạt E2E nếu các stage khác nhanh.
- Không được cộng **percentile p95 từng stage** và gọi đó là p95 E2E. Percentile không cộng tuyến tính; các stage chậm có thể rơi vào những event khác nhau.
- Nếu hai nhánh song song, cộng thời lượng mọi nhánh **không bằng** E2E.
- Stage SLI nên tính trên cùng loại attempt/hợp đồng, có đánh dấu missing-stage hoặc timestamp invalid riêng.

**SLO người dùng cuối** phải đo tại điểm công bố thật; SLO từng stage là công cụ xác định và giới hạn nơi có nguy cơ trễ.

## 9. Ví dụ tính tay với tám sự kiện

Giả sử nguồn đã xác nhận manifest gồm **8 ID sự kiện phân biệt**, bốn từ `WEB` và bốn từ `POS`. Các mốc dưới dùng ngày **09/12/2026**, theo UTC, và cutoff là **02:03:00Z**. SLO yêu cầu công bố trong **30 giây** từ `event_at`. Tất cả tám sự kiện đã quá thời hạn tại cutoff.

| ID | Nguồn | event_at | published_at | E2E (giây) | Kết quả |
|---|---|---|---|---:|---|
| E01 | WEB | 02:00:00 | 02:00:15 | 15 | ON_TIME |
| E02 | WEB | 02:00:10 | 02:00:31 | 21 | ON_TIME |
| E03 | WEB | 02:00:20 | 02:01:05 | 45 | LATE |
| E04 | WEB | 02:00:30 | 02:00:48 | 18 | ON_TIME |
| E05 | POS | 02:00:40 | 02:00:55 | 15 | ON_TIME |
| E06 | POS | 02:00:50 | 02:01:12 | 22 | ON_TIME |
| E07 | POS | 02:01:00 | 02:01:22 | 22 | ON_TIME |
| E08 | POS | 02:01:10 | Chưa có | — | OVERDUE_NOT_PUBLISHED |

### 9.1. Kết quả toàn pipeline

- **8 ID kỳ vọng**, **7 ID đã công bố**, **1 ID chưa có ở đích**.
- **6 ID ON_TIME**, **1 ID LATE**, **1 ID quá hạn chưa công bố**.
- Published coverage tại cutoff: **7/8 = 87,5%**.
- Timely publication trên ID kỳ vọng: **6/8 = 75%**.
- Pass among published: **6/7 ≈ 85,71%**.
- Trên 7 event đã công bố: **p50 = 21 giây**, **p95 = 38,1 giây** (`percentile_cont`), **max = 45 giây**.

**Không gọi 85,71% là tỷ lệ đúng hạn của toàn bộ nguồn.** Nó loại E08 chưa công bố; 75% mới là tỷ lệ tính trên **tám event kỳ vọng đã đủ tuổi**.

### 9.2. Theo nguồn

| Nguồn | Kỳ vọng | Đã công bố | Đúng hạn | Coverage | Timely rate |
|---|---:|---:|---:|---:|---:|
| WEB | 4 | 4 | 3 | 100% | **75%** |
| POS | 4 | 3 | 3 | 75% | **75%** |
| **Tổng** | **8** | **7** | **6** | **87,5%** | **75%** |

Hai nguồn có cùng timely rate 75% nhưng **nguyên nhân khác nhau**: WEB có một event trễ, POS có một event chưa công bố. Cách xử lý vì thế khác nhau.

### 9.3. Phân rã event chậm E03

| Mốc | Thời điểm UTC | Thời gian từ mốc trước |
|---|---|---:|
| Event xảy ra | 02:00:20 | — |
| Emitted | 02:00:21 | 1s |
| Broker | 02:00:25 | 4s |
| Raw | 02:00:45 | **20s** |
| Validated | 02:00:48 | 3s |
| Transformed | 02:01:00 | **12s** |
| Published | 02:01:05 | 5s |
| **Tổng** | | **45s** |

\[
1+4+20+3+12+5=45s.
\]

Hai khoảng đáng điều tra trước là **broker→raw = 20 giây** và **validated→transformed = 12 giây**. Tuy vậy, không nên kết luận cần tăng CPU của transform chỉ vì 12 giây nếu phần lớn 12 giây là chờ batch hoặc lock: cần mốc bắt đầu thực thi và queue metrics để xác định.

### 9.4. Khi E08 được nạp bù sau cutoff

Giả sử E08 được công bố lúc **02:03:30Z**; event_at của nó là **02:01:10Z**, vậy E2E = **140 giây**.

- Coverage ở thời điểm quan sát mới có thể thành **8/8 = 100%**.
- Timely rate theo SLA gốc vẫn **6/8 = 75%**, vì E03 và E08 trễ.
- Phân bố p95 trên các event đã công bố sẽ thay đổi do giờ đây có E08; phải lưu lại **snapshot, cutoff và phiên bản số liệu**.
- Không được xóa lịch sử sự cố ở snapshot 02:03 khi nạp bù hoặc sửa dữ liệu.

## 10. Thực hành PostgreSQL: manifest và timestamp công đoạn

Ví dụ sử dụng PostgreSQL, `TIMESTAMPTZ`, cửa sổ đã đủ tuổi và hai bảng tạm:

- `source_manifest`: **tập ID kỳ vọng**, khóa `(source_system,event_id)`, và thời điểm nguồn phát sinh sự kiện.
- `pipeline_attempts`: **trace của từng lần xử lý**, có `attempt_id` để tách retry.

### 10.1. Tạo dữ liệu

~~~sql
CREATE TEMP TABLE source_manifest (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_system, event_id)
);

CREATE TEMP TABLE pipeline_attempts (
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    emitted_at TIMESTAMPTZ,
    broker_at TIMESTAMPTZ,
    raw_at TIMESTAMPTZ,
    validated_at TIMESTAMPTZ,
    transformed_at TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    PRIMARY KEY (source_system, event_id, attempt_id)
);

INSERT INTO source_manifest
    (source_system, event_id, event_at)
VALUES
    ('WEB','E01','2026-12-09 02:00:00+00'),
    ('WEB','E02','2026-12-09 02:00:10+00'),
    ('WEB','E03','2026-12-09 02:00:20+00'),
    ('WEB','E04','2026-12-09 02:00:30+00'),
    ('POS','E05','2026-12-09 02:00:40+00'),
    ('POS','E06','2026-12-09 02:00:50+00'),
    ('POS','E07','2026-12-09 02:01:00+00'),
    ('POS','E08','2026-12-09 02:01:10+00');

INSERT INTO pipeline_attempts
    (source_system,event_id,attempt_id,
     emitted_at,broker_at,raw_at,
     validated_at,transformed_at,published_at)
VALUES
    ('WEB','E01','initial',
     '2026-12-09 02:00:01+00',
     '2026-12-09 02:00:03+00',
     '2026-12-09 02:00:06+00',
     '2026-12-09 02:00:08+00',
     '2026-12-09 02:00:12+00',
     '2026-12-09 02:00:15+00'),
    ('WEB','E02','initial',
     '2026-12-09 02:00:11+00',
     '2026-12-09 02:00:14+00',
     '2026-12-09 02:00:19+00',
     '2026-12-09 02:00:22+00',
     '2026-12-09 02:00:28+00',
     '2026-12-09 02:00:31+00'),
    ('WEB','E03','initial',
     '2026-12-09 02:00:21+00',
     '2026-12-09 02:00:25+00',
     '2026-12-09 02:00:45+00',
     '2026-12-09 02:00:48+00',
     '2026-12-09 02:01:00+00',
     '2026-12-09 02:01:05+00'),
    ('WEB','E04','initial',
     '2026-12-09 02:00:31+00',
     '2026-12-09 02:00:35+00',
     '2026-12-09 02:00:39+00',
     '2026-12-09 02:00:41+00',
     '2026-12-09 02:00:45+00',
     '2026-12-09 02:00:48+00'),
    ('POS','E05','initial',
     '2026-12-09 02:00:41+00',
     '2026-12-09 02:00:42+00',
     '2026-12-09 02:00:44+00',
     '2026-12-09 02:00:47+00',
     '2026-12-09 02:00:52+00',
     '2026-12-09 02:00:55+00'),
    ('POS','E06','initial',
     '2026-12-09 02:00:51+00',
     '2026-12-09 02:00:53+00',
     '2026-12-09 02:00:58+00',
     '2026-12-09 02:01:02+00',
     '2026-12-09 02:01:07+00',
     '2026-12-09 02:01:12+00'),
    ('POS','E07','initial',
     '2026-12-09 02:01:02+00',
     '2026-12-09 02:01:04+00',
     '2026-12-09 02:01:10+00',
     '2026-12-09 02:01:12+00',
     '2026-12-09 02:01:16+00',
     '2026-12-09 02:01:22+00'),
    -- Replay đã đi tới raw nhưng chưa công bố lại.
    ('WEB','E02','retry-2',
     '2026-12-09 02:02:10+00',
     '2026-12-09 02:02:11+00',
     '2026-12-09 02:02:13+00',
     NULL,NULL,NULL);
~~~

**Điều kiện của ví dụ:** manifest đã được xác minh final, mọi ID nguồn thuộc kỳ đo, mọi `event_at` có thể tin cậy, và `published_at` phản ánh lần công bố thật sự tại tầng phục vụ. Trong hệ thống thực, cần thêm `source_snapshot_id`, `pipeline_version`, `rule_version`, trạng thái hiệu lực của sự kiện và quyền xác nhận nguồn.

Một hàng `retry-2` làm tổng số hàng pipeline_attempts là **8**, nhưng số **ID đã công bố** vẫn là **7**. Không lấy `COUNT(*)` của attempt làm số sự kiện logic.

### 10.2. Kiểm tra timestamp thiếu/sai thứ tự

~~~sql
SELECT
    t.source_system, t.event_id, t.attempt_id,
    CASE
      WHEN m.event_id IS NULL THEN 'UNEXPECTED_ATTEMPT'
      WHEN t.published_at IS NULL THEN 'PARTIAL_OR_UNPUBLISHED'
      WHEN t.emitted_at IS NULL OR t.broker_at IS NULL
        OR t.raw_at IS NULL OR t.validated_at IS NULL
        OR t.transformed_at IS NULL
        THEN 'INCOMPLETE_TRACE'
      WHEN t.emitted_at < m.event_at
        OR t.broker_at < t.emitted_at
        OR t.raw_at < t.broker_at
        OR t.validated_at < t.raw_at
        OR t.transformed_at < t.validated_at
        OR t.published_at < t.transformed_at
        THEN 'INVALID_CLOCK_ORDER'
      ELSE 'VALID_TRACE'
    END AS trace_quality
FROM pipeline_attempts AS t
LEFT JOIN source_manifest AS m
  ON m.source_system = t.source_system
 AND m.event_id = t.event_id
ORDER BY t.source_system, t.event_id, t.attempt_id;
~~~

Với dữ liệu mẫu, bảy attempt `initial` có đủ chuỗi timestamp theo thứ tự; `retry-2` là `PARTIAL_OR_UNPUBLISHED`. Đây **không phải lỗi về cùng một sự kiện chưa đến**, vì E02 đã công bố thành công ở lần đầu.

Trong hệ thống thật, nếu `published_at` tồn tại nhưng các công đoạn trước đó thiếu, có thể vẫn đo E2E theo mốc đáng tin, nhưng **stage attribution** là `UNKNOWN_INCOMPLETE_TRACE`. Đừng tự điền mốc thiếu bằng giá trị của attempt khác.

## 11. PostgreSQL: tính E2E, published coverage và timely SLO

### 11.1. Xác định lần công bố sớm nhất của mỗi event

Thay vì lấy `MIN` của **từng timestamp công đoạn**, chọn **một attempt được công bố sớm nhất** theo `published_at`:

~~~sql
CREATE TEMP VIEW dq_latency_classified AS
WITH published_attempts AS (
    SELECT
        t.source_system, t.event_id, t.attempt_id,
        t.published_at,
        ROW_NUMBER() OVER (
            PARTITION BY t.source_system, t.event_id
            ORDER BY t.published_at, t.attempt_id
        ) AS rn
    FROM pipeline_attempts AS t
    WHERE t.published_at IS NOT NULL
      AND t.published_at <=
          TIMESTAMPTZ '2026-12-09 02:03:00+00'
),
first_published AS (
    SELECT *
    FROM published_attempts
    WHERE rn = 1
)
SELECT
    m.source_system,
    m.event_id,
    m.event_at,
    p.attempt_id,
    p.published_at,
    CASE
       WHEN p.published_at IS NULL
         THEN 'OVERDUE_NOT_PUBLISHED'
       WHEN p.published_at < m.event_at
         THEN 'INVALID_CLOCK_ORDER'
       WHEN p.published_at <=
            m.event_at + INTERVAL '30 seconds'
         THEN 'ON_TIME'
       ELSE 'LATE'
    END AS outcome,
    CASE
       WHEN p.published_at >= m.event_at
       THEN EXTRACT(
           EPOCH FROM (p.published_at - m.event_at)
       )
    END AS e2e_seconds
FROM source_manifest AS m
LEFT JOIN first_published AS p
  ON p.source_system = m.source_system
 AND p.event_id = m.event_id;
~~~

Trong ví dụ, tất cả sự kiện đã qua hạn 30 giây vào cutoff. Nếu dùng query này cho cửa sổ chưa chín, phải thêm cờ `m.event_at + INTERVAL '30 seconds' <= cutoff` và không gán `OVERDUE_NOT_PUBLISHED` cho event chưa tới hạn.

**Chú ý các điều kiện nền:** `published_at` đáng tin và cùng ngữ nghĩa, không có bản “công bố” chỉ để thử nghiệm; việc chọn attempt đầu tiên theo mốc publish phải được quản trị theo event identity. Khi có correction version hoặc rollback, nên lưu loại publication riêng.

### 11.2. Xem từng ID và kết quả

~~~sql
SELECT
    source_system, event_id, event_at, published_at,
    e2e_seconds, outcome
FROM dq_latency_classified
ORDER BY source_system, event_id;
~~~

Kết quả:

~~~text
WEB / E01: 15s, ON_TIME
WEB / E02: 21s, ON_TIME
WEB / E03: 45s, LATE
WEB / E04: 18s, ON_TIME
POS / E05: 15s, ON_TIME
POS / E06: 22s, ON_TIME
POS / E07: 22s, ON_TIME
POS / E08: NULL, OVERDUE_NOT_PUBLISHED
~~~

Query bắt đầu từ `source_manifest` và `LEFT JOIN`, nên **E08 vẫn được tính**. Nếu bắt đầu từ `pipeline_attempts` và `INNER JOIN` với những ID đã publish, E08 biến mất và tỷ lệ SLO có thể bị thổi phồng.

### 11.3. Đếm toàn bộ và nhóm theo nguồn

~~~sql
SELECT
    source_system,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE published_at IS NOT NULL
    ) AS published_events,
    COUNT(*) FILTER (
        WHERE outcome = 'ON_TIME'
    ) AS on_time_events,
    COUNT(*) FILTER (
        WHERE outcome = 'LATE'
    ) AS late_events,
    COUNT(*) FILTER (
        WHERE outcome = 'OVERDUE_NOT_PUBLISHED'
    ) AS overdue_unpublished,
    COUNT(*) FILTER (
        WHERE outcome = 'INVALID_CLOCK_ORDER'
    ) AS invalid_clock_events,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE published_at IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS published_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'ON_TIME'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS timely_pct_of_expected
FROM dq_latency_classified
GROUP BY source_system
ORDER BY source_system;
~~~

Kỳ vọng: **WEB 4/4 published, 3/4 on time**; **POS 3/4 published, 3/4 on time**. Để lấy tổng toàn pipeline, bỏ `source_system` khỏi `SELECT`, `GROUP BY` và `ORDER BY`; tính tổng bằng **tổng tử / tổng mẫu**, không trung bình các tỷ lệ nhóm nếu thể tích không bằng nhau.

### 11.4. Tính p50, p95 và mean của phần đã công bố

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE e2e_seconds IS NOT NULL
    ) AS valid_published_samples,
    ROUND(AVG(e2e_seconds), 2) AS mean_seconds,
    ROUND((
      percentile_cont(0.50) WITHIN GROUP (
          ORDER BY e2e_seconds::double precision
      )
    )::numeric, 2) AS p50_seconds,
    ROUND((
      percentile_cont(0.95) WITHIN GROUP (
          ORDER BY e2e_seconds::double precision
      )
    )::numeric, 2) AS p95_seconds,
    MAX(e2e_seconds) AS max_seconds
FROM dq_latency_classified
WHERE e2e_seconds IS NOT NULL;
~~~

Kết quả mong đợi:

~~~text
valid_published_samples = 7
mean_seconds             = 22.57
p50_seconds              = 21.00
p95_seconds              = 38.10
max_seconds              = 45
~~~

**Giới hạn:** p95 này chỉ phản ánh **bảy event đã công bố**. E08 chưa có E2E hoàn chỉnh nên không nằm trong phép tính percentile; nó **vẫn là vi phạm SLO** ở cutoff. Khi có latency âm hoặc timestamp invalid, báo riêng số lượng bị loại và lý do.

### 11.5. Đếm theo ngày nghiệp vụ và cửa sổ event time

Để phân tích theo ngày địa phương Việt Nam:

~~~sql
SELECT
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    source_system,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE outcome = 'ON_TIME'
    ) AS timely_events
FROM dq_latency_classified
GROUP BY business_date, source_system
ORDER BY business_date, source_system;
~~~

Với các cửa sổ 15 phút theo instant, PostgreSQL 14+ có `date_bin`:

~~~sql
SELECT
    date_bin(
        INTERVAL '15 minutes',
        event_at,
        TIMESTAMPTZ '2000-01-01 00:00:00+00'
    ) AS event_window,
    source_system,
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (WHERE outcome = 'ON_TIME')
        AS timely_events
FROM dq_latency_classified
GROUP BY event_window, source_system
ORDER BY event_window, source_system;
~~~

**Không nhóm theo `published_at`** nếu mục tiêu là đánh giá những sự kiện *phát sinh trong cửa sổ* có được công bố đúng hạn hay không: E08 sẽ không có `published_at`, và event đến muộn sẽ bị chuyển sang cửa sổ khác làm sai mẫu số.

Nếu một ô thời gian không có event nguồn, `COUNT(*) = 0` thường không xuất hiện trong kết quả. Muốn phân biệt **không có event được kỳ vọng** với **manifest/heartbeat bị mất**, cần một registry nguồn và lịch hoạt động độc lập.

## 12. PostgreSQL: phân rã latency từng công đoạn

Chỉ tổng hợp stage durations trên **những trace hoàn chỉnh, có thứ tự mốc hợp lệ**, và chọn đúng **một attempt được công bố đầu tiên** của mỗi ID.

~~~sql
WITH published AS (
    SELECT
        t.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY published_at, attempt_id
        ) AS rn
    FROM pipeline_attempts AS t
    WHERE published_at IS NOT NULL
      AND published_at <=
          TIMESTAMPTZ '2026-12-09 02:03:00+00'
),
selected AS (
    SELECT
        m.event_at, p.source_system, p.event_id, p.attempt_id,
        p.emitted_at, p.broker_at, p.raw_at,
        p.validated_at, p.transformed_at, p.published_at
    FROM published AS p
    JOIN source_manifest AS m
      ON m.source_system = p.source_system
     AND m.event_id = p.event_id
    WHERE p.rn = 1
),
trusted AS (
    SELECT *
    FROM selected
    WHERE emitted_at IS NOT NULL
      AND broker_at IS NOT NULL
      AND raw_at IS NOT NULL
      AND validated_at IS NOT NULL
      AND transformed_at IS NOT NULL
      AND event_at <= emitted_at
      AND emitted_at <= broker_at
      AND broker_at <= raw_at
      AND raw_at <= validated_at
      AND validated_at <= transformed_at
      AND transformed_at <= published_at
),
stage_durations AS (
    SELECT
        t.source_system, t.event_id,
        v.stage_name, v.seconds_elapsed
    FROM trusted AS t
    CROSS JOIN LATERAL (
        VALUES
          ('event_to_emit',
              EXTRACT(EPOCH FROM
                  (t.emitted_at - t.event_at))),
          ('emit_to_broker',
              EXTRACT(EPOCH FROM
                  (t.broker_at - t.emitted_at))),
          ('broker_to_raw',
              EXTRACT(EPOCH FROM
                  (t.raw_at - t.broker_at))),
          ('raw_to_validate',
              EXTRACT(EPOCH FROM
                  (t.validated_at - t.raw_at))),
          ('validate_to_transform',
              EXTRACT(EPOCH FROM
                  (t.transformed_at - t.validated_at))),
          ('transform_to_publish',
              EXTRACT(EPOCH FROM
                  (t.published_at - t.transformed_at)))
    ) AS v(stage_name, seconds_elapsed)
)
SELECT
    stage_name,
    COUNT(*) AS measured_events,
    ROUND(AVG(seconds_elapsed), 2) AS mean_seconds,
    MAX(seconds_elapsed) AS max_seconds
FROM stage_durations
GROUP BY stage_name
ORDER BY stage_name;
~~~

Truy vấn này sẽ:

1. Giữ một attempt **thực sự được công bố** cho mỗi ID, tránh tính replay như event mới.
2. Loại trace thiếu hoặc thứ tự không hợp lệ **chỉ khỏi phép phân tích stage**; không làm chúng biến mất khỏi hệ thống giám sát.
3. Chia một chuỗi timestamp nhất quán thành các khoảng **không chồng lấn**.
4. Cho biết khoảng nào có mean/max lớn để điều tra, nhưng chưa chứng minh **nguyên nhân gốc** nếu chưa có queue/CPU/network metrics.

**Điều quan trọng:** nếu thiếu timestamp ở một stage, cần báo `stage_observability_coverage` và số `INCOMPLETE_TRACE` riêng. Một pipeline có p95 stage thấp nhưng chỉ đo được 20% sự kiện chưa đủ bằng chứng về hiệu năng toàn bộ.

### 12.1. Tìm công đoạn chậm ở E03

Dùng phần CTE `published`, `selected`, `trusted`, `stage_durations` ở trên, thay `SELECT` cuối bằng:

~~~sql
SELECT stage_name, seconds_elapsed
FROM stage_durations
WHERE source_system = 'WEB' AND event_id = 'E03'
ORDER BY seconds_elapsed DESC;
~~~

Kết quả E03: `broker_to_raw = 20`, `validate_to_transform = 12`, `transform_to_publish = 5`, `emit_to_broker = 4`, `raw_to_validate = 3`, `event_to_emit = 1` (giây). Tổng đúng 45 giây.

**Không nên cộng p95 từng stage** để dự báo p95 E2E. Để phân tích nguồn gây trễ cho từng event, cần trace gốc và mối quan hệ nhân quả giữa những công đoạn.

### 12.2. Phân rã “thời gian chờ” và “thời gian thực thi”

Nếu ứng dụng đo thêm:

~~~text
transform_queued_at
transform_started_at
transform_finished_at
~~~

thì:

\[
L_{\mathrm{wait}} =
\operatorname{transform\_started\_at}
-\operatorname{transform\_queued\_at}
\]

\[
L_{\mathrm{execution}} =
\operatorname{transform\_finished\_at}
-\operatorname{transform\_started\_at}.
\]

Nếu \(L_{\mathrm{wait}}\) tăng, tối ưu code xử lý đơn lẻ chưa chắc hiệu quả bằng tăng worker hoặc giảm backlog. Nếu \(L_{\mathrm{execution}}\) tăng, cần xem skew dữ liệu, query plan, external call, GC, I/O và chi phí kiểm tra DQ.

## 13. Java 17: tính latency và timely rate theo ID kỳ vọng

Ví dụ Java lưu manifest, trace theo từng attempt, chọn lần công bố sớm nhất trước cutoff, rồi tính số lượng `ON_TIME`, `LATE`, `OVERDUE_NOT_PUBLISHED` và percentile ở các sự kiện đã có E2E hợp lệ.

Chương trình giả định manifest **đã chốt**, và toàn bộ ID đã quá hạn 30 giây tại cutoff. Nó không tự truy vấn broker hoặc xác minh source of truth.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class PipelineLatencyEvaluator {
    static final Duration SLO_LIMIT = Duration.ofSeconds(30);

    record EventKey(String sourceSystem, String eventId) {}

    record Expected(
            EventKey key, Instant eventAt
    ) {}

    record Trace(
            EventKey key,
            String attemptId,
            Instant emittedAt,
            Instant brokerAt,
            Instant rawAt,
            Instant validatedAt,
            Instant transformedAt,
            Instant publishedAt
    ) {}

    enum Outcome {
        ON_TIME, LATE, OVERDUE_NOT_PUBLISHED, INVALID_CLOCK
    }

    static Instant t(String clock) {
        return Instant.parse("2026-12-09T" + clock + "Z");
    }

    static Expected exp(String source, String id, String clock) {
        return new Expected(new EventKey(source, id), t(clock));
    }

    static Trace trace(
            String source, String id, String attempt,
            String emitted, String broker, String raw,
            String validated, String transformed, String published
    ) {
        return new Trace(
            new EventKey(source, id), attempt,
            emitted == null ? null : t(emitted),
            broker == null ? null : t(broker),
            raw == null ? null : t(raw),
            validated == null ? null : t(validated),
            transformed == null ? null : t(transformed),
            published == null ? null : t(published)
        );
    }

    static boolean orderedStages(Expected e, Trace t) {
        Instant[] stamps = {
            e.eventAt(), t.emittedAt(), t.brokerAt(),
            t.rawAt(), t.validatedAt(),
            t.transformedAt(), t.publishedAt()
        };
        for (int i = 1; i < stamps.length; i++) {
            if (stamps[i] == null
                    || stamps[i].isBefore(stamps[i - 1])) {
                return false;
            }
        }
        return true;
    }

    static double percentileCont(List<Long> millis, double p) {
        if (millis.isEmpty()) return Double.NaN;
        List<Long> sorted = new ArrayList<>(millis);
        sorted.sort(Long::compare);
        double rank = (sorted.size() - 1) * p;
        int lo = (int) Math.floor(rank);
        int hi = (int) Math.ceil(rank);
        return sorted.get(lo)
                + (sorted.get(hi) - sorted.get(lo)) * (rank - lo);
    }

    static void evaluate(
            List<Expected> manifest,
            List<Trace> attempts,
            Instant cutoff
    ) {
        Set<EventKey> seen = new HashSet<>();
        for (Expected e : manifest) {
            if (!seen.add(e.key())) {
                throw new IllegalArgumentException(
                        "Duplicate expected event: " + e.key());
            }
            if (e.eventAt().plus(SLO_LIMIT).isAfter(cutoff)) {
                throw new IllegalArgumentException(
                        "Unmatured SLO cohort: " + e.key());
            }
        }

        Comparator<Trace> firstPublishedOrder =
                Comparator.comparing(Trace::publishedAt)
                    .thenComparing(Trace::attemptId);

        Map<EventKey, Trace> firstPublished = new HashMap<>();
        for (Trace attempt : attempts) {
            if (attempt.publishedAt() == null
                    || attempt.publishedAt().isAfter(cutoff)) {
                continue;
            }
            firstPublished.merge(
                attempt.key(), attempt,
                (a, b) -> firstPublishedOrder.compare(a, b) <= 0
                        ? a : b
            );
        }

        Map<Outcome, Long> counts = new EnumMap<>(Outcome.class);
        for (Outcome value : Outcome.values()) counts.put(value, 0L);
        List<Long> deliveredMillis = new ArrayList<>();
        long validStageTraces = 0L;

        for (Expected expected : manifest) {
            Trace attempt = firstPublished.get(expected.key());
            Outcome outcome;

            if (attempt == null) {
                outcome = Outcome.OVERDUE_NOT_PUBLISHED;
            } else if (attempt.publishedAt()
                    .isBefore(expected.eventAt())) {
                outcome = Outcome.INVALID_CLOCK;
            } else {
                Duration elapsed = Duration.between(
                        expected.eventAt(), attempt.publishedAt());
                deliveredMillis.add(elapsed.toMillis());
                outcome = elapsed.compareTo(SLO_LIMIT) <= 0
                        ? Outcome.ON_TIME : Outcome.LATE;
                if (orderedStages(expected, attempt)) {
                    validStageTraces++;
                }
            }

            counts.put(outcome, counts.get(outcome) + 1);
            System.out.println(expected.key() + " => " + outcome);
        }

        long expectedCount = manifest.size();
        long publishedCount = deliveredMillis.size();
        long onTimeCount = counts.get(Outcome.ON_TIME);
        double timelyRate = expectedCount == 0
                ? Double.NaN
                : 100.0 * onTimeCount / expectedCount;

        System.out.println("Expected: " + expectedCount);
        System.out.println("Valid published: " + publishedCount);
        System.out.println("Outcomes: " + counts);
        System.out.printf(java.util.Locale.ROOT,
                "Timely: %.2f%%%n", timelyRate);
        System.out.printf(java.util.Locale.ROOT,
                "p50: %.2fs, p95: %.2fs%n",
                percentileCont(deliveredMillis, 0.50) / 1000.0,
                percentileCont(deliveredMillis, 0.95) / 1000.0);
        System.out.println(
                "Complete stage traces: " + validStageTraces);
    }

    public static void main(String[] args) {
        List<Expected> expected = List.of(
            exp("WEB", "E01", "02:00:00"),
            exp("WEB", "E02", "02:00:10"),
            exp("WEB", "E03", "02:00:20"),
            exp("WEB", "E04", "02:00:30"),
            exp("POS", "E05", "02:00:40"),
            exp("POS", "E06", "02:00:50"),
            exp("POS", "E07", "02:01:00"),
            exp("POS", "E08", "02:01:10")
        );

        List<Trace> attempts = List.of(
            trace("WEB","E01","initial",
                  "02:00:01","02:00:03","02:00:06",
                  "02:00:08","02:00:12","02:00:15"),
            trace("WEB","E02","initial",
                  "02:00:11","02:00:14","02:00:19",
                  "02:00:22","02:00:28","02:00:31"),
            trace("WEB","E03","initial",
                  "02:00:21","02:00:25","02:00:45",
                  "02:00:48","02:01:00","02:01:05"),
            trace("WEB","E04","initial",
                  "02:00:31","02:00:35","02:00:39",
                  "02:00:41","02:00:45","02:00:48"),
            trace("POS","E05","initial",
                  "02:00:41","02:00:42","02:00:44",
                  "02:00:47","02:00:52","02:00:55"),
            trace("POS","E06","initial",
                  "02:00:51","02:00:53","02:00:58",
                  "02:01:02","02:01:07","02:01:12"),
            trace("POS","E07","initial",
                  "02:01:02","02:01:04","02:01:10",
                  "02:01:12","02:01:16","02:01:22"),
            trace("WEB","E02","retry-2",
                  "02:02:10","02:02:11","02:02:13",
                  null,null,null)
        );

        evaluate(expected, attempts, t("02:03:00"));
    }
}
~~~

Kết quả cốt lõi, thứ tự in theo danh sách manifest:

~~~text
E01 ON_TIME
E02 ON_TIME
E03 LATE
E04 ON_TIME
E05 ON_TIME
E06 ON_TIME
E07 ON_TIME
E08 OVERDUE_NOT_PUBLISHED
Expected: 8
Valid published: 7
ON_TIME=6, LATE=1, OVERDUE_NOT_PUBLISHED=1, INVALID_CLOCK=0
Timely: 75.00%
p50: 21.00s, p95: 38.10s
Complete stage traces: 7
~~~

Ở phần output trên, các nhãn kết quả được viết gọn để dễ đọc; Java sẽ in record key dạng `EventKey[sourceSystem=..., eventId=...]`, và `EnumMap` hiển thị các cặp `Outcome` như `{ON_TIME=6, ...}`.

### 13.1. Điều chương trình bảo đảm và chưa bảo đảm

- Dùng **manifest** làm mẫu số, không dựa chỉ vào những trace xuất hiện.
- Đếm mỗi event ID một lần, chọn earliest published attempt; retry chưa công bố của E02 không nhân tử số.
- Không tính event chưa đủ tuổi: ví dụ sẽ **từ chối** cohort chứa event có hạn sau cutoff thay vì âm thầm kết luận.
- Đếm E08 như sự kiện **quá hạn** dù không có published timestamp.
- Chỉ tính percentile trên các event có E2E không âm và đã công bố.
- Theo dõi số trace có đủ mốc tuần tự để biết độ bao phủ quan sát công đoạn.
- Chưa tự xác minh manifest là final, clock source chuẩn hay tính chính xác của nội dung công bố; những bước đó cần kiểm soát upstream.
- Với dữ liệu rất lớn, không giữ cả manifest và attempt history trong RAM; dùng SQL hoặc stream processor phân vùng theo logical ID với checkpoint, xử lý trạng thái thời gian và retry đúng contract.

**Phân tích stage chi tiết nên dùng cùng attempt đã chọn** và các span có đủ dữ liệu. Không lấy MIN từng timestamp từ các lần thử khác nhau.

## 14. Giám sát pipeline, dashboard và phát hiện bất thường

### 14.1. Các chỉ số nên có

| Metric | Định nghĩa | Vì sao quan trọng |
|---|---|---|
| `expected_event_count` | Số ID nguồn kỳ vọng đã đủ tuổi | Mẫu số SLO tin cậy |
| `published_event_count` | Số ID đã công bố tại cutoff | Độ bao phủ công bố |
| `on_time_event_count` | Số ID đúng hạn | Tử số của SLI kịp thời |
| `overdue_unpublished_count` | ID quá hạn chưa công bố | Tránh p95 đẹp giả vì event mất |
| `late_published_count` | ID đã công bố nhưng trễ | Phân biệt chậm với thiếu |
| `e2e_latency_p50/p95/p99` | Percentile trên những E2E hợp lệ | Theo dõi tail latency |
| `stage_latency_p95` | Percentile theo công đoạn cùng trace | Khoanh vùng nút thắt |
| `incomplete_trace_count` | Sự kiện không có đủ mốc/attempt phù hợp | Kiểm soát chất lượng đo |
| `negative_latency_count` | Mốc thời gian không theo thứ tự | Clock skew hoặc lỗi nguồn |
| `broker_lag`, `queue_depth` | Độ tồn hàng chờ và backlog | Nguyên nhân gây chậm |
| `processing_errors`, `retry_count` | Thất bại và xử lý lại | Phân biệt lỗi với tải tăng |
| `freshness_age` | Tuổi của dữ liệu mới nhất đã công bố | Người dùng thấy dữ liệu mới đến đâu |
| `source_heartbeat_missing` | Nguồn dự kiến hoạt động nhưng không phát dấu hiệu | Tránh “0 event nên đạt 100%” |
| `correction_count` | Số công bố sửa sau kỳ final | Giám sát tác động nạp bù |

Nên phân tích theo **source, tenant, partition, khu vực nghiệp vụ, event window, phiên bản deploy**. Không gắn `event_id` làm label cho từng chuỗi metric có cardinality rất cao; lưu định danh chi tiết trong **trace/log có giới hạn quyền truy cập** và dùng metric aggregate cho dashboard.

### 14.2. Phân biệt event time window và processing time window

Một event phát sinh 09:00:00 nhưng đến đích 09:05:00 có thể xuất hiện ở:

- Cửa sổ **09:00** khi nhóm theo `event_at`.
- Cửa sổ **09:05** khi nhóm theo `published_at`.

Để đánh giá **sự kiện phát sinh lúc 09:00 có được công bố đúng hạn không**, mẫu số phải lấy từ **event time của nguồn**. Nhóm theo thời điểm công bố là thước đo **lưu lượng xuất bản**, không phải tỷ lệ hoàn thành đúng hạn của cohort nguồn.

Khi dữ liệu đến muộn, dashboard cần phân biệt các cửa sổ **OPEN / PROVISIONAL / FINAL / CORRECTED** và lưu cutoff để tái lập phép đo.

### 14.3. Watermark không thay manifest

Watermark thể hiện tiến độ event time theo cơ chế xử lý; nhưng một watermark đã tiến qua 09:00 **không tự chứng minh không còn ID nào bị mất**. Nếu mục tiêu là kiểm soát completeness/timeliness, cần một manifest hoặc tín hiệu nguồn độc lập cho biết các ID/kỳ kỳ vọng. Khi một nguồn hoàn toàn ngừng gửi sự kiện, chỉ nhìn dòng nhận được có thể cho p95 rất đẹp vì không có dữ liệu xấu để đo.

### 14.4. Cảnh báo theo cả tỷ lệ và số lượng

Ví dụ chính sách minh họa:

- Báo động khi tỷ lệ đúng hạn trên cohort final **dưới 99,5%**.
- Báo động sớm nếu **`broker_to_raw_p95`** tăng mạnh so với baseline theo source.
- Báo động nếu **`overdue_unpublished_count`** tăng liên tục.
- Báo riêng nếu **thiếu manifest hoặc mất heartbeat**.
- Báo lỗi **`INVALID_CLOCK_ORDER`**, kể cả khi latency p95 không tăng.
- Với thanh toán trọng yếu, chặn công bố ở một số điều kiện dữ liệu chưa kiểm chứng dù SLO tổng vẫn đạt.

Đây là ngưỡng minh họa; mỗi tổ chức cần phê duyệt theo nhu cầu người dùng, ảnh hưởng nghiệp vụ, khả năng nguồn, chi phí và độ nhạy cảnh báo.

## 15. Quy trình phản ứng khi latency tăng

### 15.1. Từ tín hiệu tới nguyên nhân

1. **Xác minh con số:** đang đo E2E hay runtime job; điểm cuối thực sự là raw hay dashboard; timezone và unit có đúng không?
2. **Kiểm tra tình trạng nguồn:** manifest final, số ID kỳ vọng, heartbeat, event time đáng tin, clock skew.
3. **Xác định phạm vi ảnh hưởng:** ngày/giờ event time, source, tenant, nhóm nghiệp vụ, số ID và tuổi tồn đọng.
4. **Đối chiếu published coverage:** ID chưa xuất hiện có nằm trong mẫu số không? Có event bị quarantine?
5. **Phân rã stage:** với các trace hợp lệ, xem queue wait, broker→raw, validate, transform và publish.
6. **Xem thay đổi gần nhất:** deploy, schema, job config, số partition, dữ liệu skew, rate limit, batch schedule, external dependency.
7. **Khắc phục đúng lớp:** tăng consumer, sửa query, tăng partition hợp lý, xử lý dead-letter, sửa mapper hoặc nạp bù có idempotency.
8. **Đo lại:** so số ID đã phục hồi, p95 stage, E2E, SLO đúng hạn và ảnh hưởng xuống các báo cáo.
9. **Lưu lịch sử:** giữ run ID, cutoff, version, root cause, thời điểm sửa và người phê duyệt; không xóa dấu hiệu vi phạm SLA đã xảy ra.

### 15.2. Đừng tối ưu stage latency bằng cách làm hỏng chiều chất lượng khác

| “Giải pháp nhanh” | Nguy cơ | Cách cân bằng |
|---|---|---|
| Bỏ qua validation để giảm 5 giây | Validity/accuracy suy giảm | Tối ưu quy tắc, cache nguồn chuẩn có kiểm soát, không bỏ hard gate |
| Xóa sự kiện lỗi thay vì chờ sửa | Completeness mất, p95 đẹp giả | Quarantine có manifest và kiểm soát tuổi tồn đọng |
| Chỉ lấy event mới nhất | Bỏ qua event cũ chưa đến | Theo dõi ID kỳ vọng, đối soát source–target |
| Tăng retry vô hạn | Tắc broker, tạo duplicate | Backoff, dead-letter, idempotency, giới hạn retry |
| Ghép timestamp từ nhiều attempt | Stage latency âm/sai | Bảo toàn trace ID và attempt ID |
| Đổi `event_at` thành thời điểm ingest | E2E nhỏ giả | Giữ sự kiện nguồn và kiểm tra độ tin cậy đồng hồ |
| Chỉ nhìn p95 event đã có | Không thấy sự kiện bị mất | SLO trên manifest, overdue count và coverage |
| Tăng batch để giảm chi phí | Thời gian chờ batch tăng | Đo queue wait và hiệu quả đầu cuối, cân nhắc mục tiêu latency |

Một cải thiện latency được coi là thực sự thành công khi **người dùng nhận dữ liệu kịp hơn** mà không phải trả giá bằng việc thiếu bản ghi, trùng lặp, sai số tiền hoặc mất khả năng kiểm toán.

## 16. Bài tập thực hành có lời giải

### Bài tập A — E2E và tỷ lệ đúng hạn

Cho tám sự kiện ở mục 9, SLO công bố không muộn hơn 30 giây từ event time, cutoff **02:03:00Z**.

**Yêu cầu:**

1. Bao nhiêu ID nguồn kỳ vọng, bao nhiêu ID đã công bố, bao nhiêu ID đúng hạn?
2. Tính published coverage, timely rate trên nguồn và timely rate trên phần đã công bố.
3. Vì sao E08 không nằm trong percentile latency nhưng phải nằm trong mẫu số SLO?
4. Nếu E08 công bố ở 02:03:30Z, độ trễ của E08 là bao nhiêu và timely rate đổi không?

**Đáp án:**

1. **8 kỳ vọng, 7 đã công bố, 6 đúng hạn**.
2. Coverage = **7/8 = 87,5%**; timely trên nguồn = **6/8 = 75%**; timely trong phần đã công bố = **6/7 ≈ 85,71%**.
3. E08 thiếu mốc `published_at` nên chưa có E2E hoàn chỉnh, nhưng hạn `02:01:40Z` đã qua cutoff → **không đạt SLO**.
4. `02:03:30 - 02:01:10 = 140s`. Coverage snapshot mới có thể là **100%**, nhưng E08 vẫn trễ nên timely rate **6/8 = 75%**.

### Bài tập B — Khoanh vùng stage E03

Chuỗi timestamp của E03:

~~~text
event       02:00:20
emitted     02:00:21
broker      02:00:25
raw         02:00:45
validated   02:00:48
transformed 02:01:00
published   02:01:05
~~~

**Yêu cầu:**

1. Tính sáu stage latency và xác nhận tổng bằng E2E.
2. Hai stage lớn nhất là gì?
3. Có đủ chứng cứ để kết luận transform chạy SQL chậm 12 giây không?
4. Nếu transform thực thi mất 3 giây nhưng chờ tài nguyên 9 giây, nên tối ưu khâu nào trước?

**Đáp án:**

1. **1, 4, 20, 3, 12, 5 giây**, tổng **45 giây**.
2. **broker→raw 20 giây** và **validated→transformed 12 giây**.
3. **Chưa.** 12 giây có thể gồm chờ hàng đợi, batch hoặc khóa tài nguyên. Cần thêm `transform_started_at` và `transform_finished_at`.
4. Cần điều tra **9 giây chờ tài nguyên** (queue, worker availability, scheduling) trước khi chỉ tối ưu code chạy trong 3 giây.

### Bài tập C — Percentile và sai lệch mẫu

Dãy latency đã công bố: `15, 15, 18, 21, 22, 22, 45` giây.

**Yêu cầu:**

1. Tính p50 và p95 theo `percentile_cont`.
2. Nếu một event chưa công bố từ nhiều phút trước bị thiếu khỏi dữ liệu quan sát, p95 có nhất thiết tăng không?
3. Có được cộng p95 broker→raw với p95 transform→publish để ra p95 E2E không?

**Đáp án:**

1. p50 = **21s**; p95 = **38,1s** với nội suy ở vị trí 6,7.
2. **Không**. Event chưa công bố không có E2E hoàn chỉnh để tính percentile; p95 có thể trông tốt dù SLO rất xấu.
3. **Không**. Percentile của các tổng không bằng tổng percentile các thành phần; lại càng sai khi các stage chạy song song hoặc mẫu khác nhau.

### Bài tập D — Clock skew và timezone

Broker ghi timestamp 09:00:05+07, raw ghi 09:00:01+07 cho cùng attempt, trong khi log hệ thống cho biết đồng hồ máy raw chậm 8 giây so với đồng hồ chuẩn.

**Yêu cầu:**

1. Phép trừ trực tiếp cho kết quả bao nhiêu?
2. Có nên dùng `ABS` để biến số âm thành latency hợp lệ?
3. Nên làm gì trước khi dùng số liệu để đánh giá SLO?

**Đáp án:**

1. **−4 giây**, không hợp lệ nếu các mốc yêu cầu tăng dần.
2. **Không**, vì biến thành 4 giây sẽ che lỗi đồng hồ và không chứng minh độ trễ thật.
3. Kiểm tra đồng bộ clock, nguồn timestamp, độ chính xác của offset/múi giờ, trace ID; đánh dấu **INVALID_CLOCK_ORDER** và đo thời gian bằng clock monotonic trong một tiến trình khi có thể. Không thay đổi event time thô mà không có bằng chứng.

### Bài tập E — Tính error budget

SLO ≥99,5% đúng hạn trên 100.000 ID kỳ vọng đã đủ tuổi; có 180 ID công bố trễ và 70 ID chưa công bố quá hạn. Mỗi ID chỉ được đếm một lần.

**Yêu cầu:**

1. Tổng số vi phạm, số vi phạm được phép và error budget còn lại?
2. Tỷ lệ lỗi thực tế và burn rate so với tỷ lệ lỗi cho phép?
3. Nếu 70 ID được công bố trễ vào ngày sau, error budget của kỳ đã chốt có được “hoàn lại” không?

**Đáp án:**

1. Vi phạm **250 ID**, ngân sách **500 ID**, còn **250 ID**.
2. Tỷ lệ lỗi = **250/100.000 = 0,25%**; tỷ lệ cho phép 0,5%; burn rate = **0,25/0,5 = 0,5 lần**.
3. **Không**. Việc công bố muộn có thể khôi phục completeness ở snapshot mới nhưng không thay đổi sự thật đã trượt SLA kịp thời của kỳ được đánh giá.

### Bài tập F — Chọn mẫu số đúng

Một dashboard dùng `COUNT(*)` từ bảng published events làm cả tử và mẫu để hiển thị “100% on time”. Nguồn phát 5.000 ID nhưng hệ thống chỉ có 4.800 ID ở đích, trong đó 4.700 đúng hạn.

**Câu hỏi:** tỷ lệ nào phải được công bố?

**Đáp án:**

- Coverage = **4.800/5.000 = 96%**.
- Timely trên ID kỳ vọng = **4.700/5.000 = 94%**.
- Timely trong phần đã công bố = **4.700/4.800 ≈ 97,92%**; đây là **metric phụ**, không thay thế SLO đúng hạn theo nguồn.
- 200 ID chưa có phải được đối soát và xử lý. Nếu manifest chưa final hoặc thời hạn chưa qua, cần giữ trạng thái tương ứng thay vì vội quy lỗi.

## 17. Checklist khi triển khai đo độ trễ

- [ ] Đã xác định **event time, điểm đích sẵn sàng, stage boundaries và SLA** theo nhu cầu người dùng.
- [ ] Có `source_system`, `event_id`, `attempt_id` và trace/span ID để tách sự kiện logic khỏi retry.
- [ ] Mốc thời gian lưu ở dạng instant có thể so sánh, đơn vị thống nhất; timezone dùng rõ cho ngày nghiệp vụ.
- [ ] Theo dõi đồng hồ, precision và clock skew; không làm đẹp latency âm bằng ABS hoặc clamp 0.
- [ ] Có **source manifest / expected IDs**, heartbeat và trạng thái final để nhận ra event chưa tới.
- [ ] Chỉ đánh giá SLO chính thức trên **cohort đủ tuổi** và cutoff/version rõ ràng.
- [ ] Công bố **published coverage, timely rate, late count, overdue missing count, p50/p95/p99** với mẫu số rõ.
- [ ] Không dùng **percentile chỉ trên event đã công bố** thay thế tỷ lệ đúng hạn toàn nguồn.
- [ ] Với stage latency, dùng các mốc thuộc **cùng attempt/trace**, không ghép MIN từ nhiều attempt.
- [ ] Kiểm tra **mốc thiếu, timestamp ngược chiều, số trace không đủ quan sát**, song song với các stage histogram.
- [ ] Nếu có nhánh song song, phân tích critical path; **không cộng tất cả span**.
- [ ] Phân biệt **queue wait, execution time, broker lag, publication wait** và freshness.
- [ ] Đếm theo **event-time window** nếu mục tiêu là đánh giá sự kiện của kỳ nguồn.
- [ ] Có metric theo nguồn, tenant, partition, phiên bản deploy; không gắn event ID làm metric label cardinality cao.
- [ ] Có cảnh báo khi **nguồn mất manifest/heartbeat**, không gọi không có sự kiện là 100% khỏe.
- [ ] Nạp bù/sửa có idempotency, audit và giữ lại lịch sử SLO đã trượt.
- [ ] Đối chiếu các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất** khi tối ưu latency.

## Ghi nhớ

- **Độ trễ đầu cuối** là thời gian từ sự kiện nghiệp vụ đến khi thực sự sẵn sàng cho người dùng; **độ trễ công đoạn** giúp tìm vị trí tắc nghẽn nhưng không thay thế E2E.
- Phân rã thời lượng phải dùng **các timestamp đáng tin của cùng một attempt/đường xử lý**. Pipeline song song cần phân tích đường găng.
- **p50/p95/p99 chỉ mô tả phân bố các sự kiện có hai mốc đo hợp lệ**; những sự kiện chưa đến đích phải được phản ánh trong **SLO trên manifest**, không bị ẩn khỏi mẫu số.
- **Coverage, freshness, latency và timeliness** là bốn câu hỏi khác nhau. Dữ liệu đến muộn có thể làm coverage tăng ở lần đo sau nhưng không sửa được một vi phạm hạn chót đã xảy ra.
- PostgreSQL và Java 17 hỗ trợ đo, phân nhóm và cảnh báo; chất lượng thật sự cần **timestamp tin cậy, snapshot/cutoff đúng, đối soát nguồn–đích, xử lý retry và giám sát sáu chiều DATA_QUALITY**.
