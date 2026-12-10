# Xác định thời hạn sẵn sàng theo nhu cầu nghiệp vụ

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **tính kịp thời (timeliness)** không đơn giản là “pipeline chạy nhanh” hoặc “dữ liệu vừa mới đến”. Một lô dữ liệu có thể được nạp trong vài giây nhưng **chưa sẵn sàng** nếu thiếu phân vùng, chưa kiểm tra tính hợp lệ hoặc chưa đối soát nguồn. Ngược lại, dữ liệu được cập nhật một lần mỗi ngày vẫn có thể hoàn toàn đáp ứng nhu cầu nếu người sử dụng chỉ cần ra quyết định vào đầu giờ sáng hôm sau.

Bài học thuộc chương **Tính kịp thời** trình bày cách xác định **thời hạn sẵn sàng của dữ liệu (data readiness deadline)** dựa trên thời điểm sử dụng, mức độ quan trọng và ràng buộc nghiệp vụ; sau đó biến thời hạn đó thành hợp đồng đo lường, quality gate và cảnh báo có thể vận hành bằng **SQL/Java**.

Sau bài học, người học có thể:

1. Phân biệt **event latency**, **ingestion lag**, **data freshness**, **availability** và **readiness**.
2. Tính hạn sẵn sàng từ **thời điểm ra quyết định của consumer**, độ trễ chuẩn bị phía người dùng và các bước xử lý bắt buộc.
3. Thiết lập SLO/SLA có **múi giờ, lịch nghiệp vụ, ngày dữ liệu, mốc chốt và điều kiện đạt** rõ ràng.
4. Tách kết luận **đạt quality gate** khỏi kết luận **đúng hạn**, bao gồm trường hợp công bố muộn nhưng đã khôi phục.
5. Dùng PostgreSQL và Java 17 đánh giá nhiều nguồn dữ liệu tại những mốc cố định, phát hiện nguyên nhân trễ và mức độ ảnh hưởng.
6. Thiết kế cảnh báo sớm, phương án dự phòng, replay và báo cáo vi phạm thời hạn có thể kiểm toán.

## 1. “Sẵn sàng” phải được định nghĩa từ người sử dụng dữ liệu

Giả sử bộ phận tài chính cần xem **báo cáo doanh thu của ngày hôm trước lúc 08:30 sáng, giờ Việt Nam** để quyết định đối soát và xử lý sai khác. Nhóm dữ liệu phải hỏi:

- Báo cáo cần dùng để **ra quyết định lúc mấy giờ**, không chỉ “job chạy lúc mấy giờ”?
- Người sử dụng cần bao nhiêu phút để **mở, kiểm tra và đọc kết quả** trước cuộc họp?
- Báo cáo phải bao phủ những nguồn, phân vùng, đơn vị tiền tệ và giao dịch nào?
- Những quy tắc chất lượng nào phải **đạt trước khi công bố**?
- Nếu dữ liệu thiếu hoặc đến muộn, báo cáo có được dùng một phần không, hay phải chặn?
- Tình trạng đến muộn có tạo chi phí, rủi ro hoặc nghĩa vụ thông báo gì?

Từ đó, có thể thiết kế **deadline công bố 08:15** nếu consumer cần **15 phút** chuẩn bị trước khi ra quyết định lúc 08:30.

\[
\text{readiness\_deadline}
=
\text{business\_decision\_time}
-
\text{consumer\_preparation\_buffer}.
\]

Trong ví dụ: **08:30 − 15 phút = 08:15 (Asia/Ho_Chi_Minh)**.

Đây mới là **thời hạn cuối**; để đạt được nó, các bước upstream như nhận manifest, transform, kiểm tra luật, đối soát và publish cần có **mốc hoàn thành sớm hơn**.

### 1.1. So sánh các nhu cầu nghiệp vụ

| Consumer / dữ liệu | Nhu cầu sử dụng | Mốc sẵn sàng ví dụ | Vì sao không dùng chung một SLA? |
| --- | --- | --- | --- |
| Bộ phận tài chính – doanh thu ngày | Họp, đối soát lúc 08:30 giờ Việt Nam | 08:15 của ngày làm việc báo cáo | Cần đủ các nguồn và đối soát số tiền trước cuộc họp. |
| Vận hành kho – trạng thái tồn | Quyết định nhập/xuất trong ca | Trước mốc cấp phát hàng của từng ca | Có thể chấp nhận độ trễ vài phút nhưng cần đầy đủ SKU quan trọng. |
| Phát hiện giao dịch bất thường | Quyết định theo sự kiện | Vài giây hoặc phút sau giao dịch, tùy chính sách rủi ro | Đòi hỏi hệ thống near-real-time, khác báo cáo ngày. |
| Theo dõi xu hướng chiến dịch | Phân tích định kỳ | Sau khi nguồn quảng cáo chốt cửa sổ | Có thể ưu tiên độ đầy đủ hơn cập nhật tức thì. |
| Báo cáo tuân thủ | Nộp tại hạn pháp lý hoặc hợp đồng | Trước hạn công bố có thời gian phê duyệt | Yêu cầu dấu vết, phiên bản và người ký duyệt. |

Các mốc trên chỉ nhằm **minh họa cách suy luận từ nghiệp vụ**. Không có một ngưỡng chung như “5 phút” hay “24 giờ” phù hợp cho mọi loại dữ liệu.

## 2. Phân biệt độ mới, độ trễ và khả năng sử dụng

Một pipeline thường có nhiều “đồng hồ”; cần đặt tên chính xác trước khi thiết kế metric.

| Khái niệm | Mốc đo | Ví dụ |
| --- | --- | --- |
| **Event time** | Khi sự kiện thực sự phát sinh trong nghiệp vụ | Đơn hàng được tạo lúc 09:00. |
| **Source commit time** | Khi nguồn ghi nhận thay đổi và có thể phát CDC | Giao dịch được commit lúc 09:01. |
| **Ingestion time** | Khi hệ thống tiếp nhận ghi sự kiện vào raw | Nhận lúc 09:03. |
| **Processing/validation time** | Khi transform và kiểm tra hoàn tất | Kiểm tra xong lúc 09:06. |
| **Publish time** | Khi snapshot đạt điều kiện được công bố cho consumer | Công bố lúc 09:08. |
| **Business decision time** | Khi consumer cần sử dụng dữ liệu | Họp lúc 09:30. |
| **Readiness deadline** | Muộn nhất consumer cần nhận được dữ liệu đủ điều kiện | Hạn lúc 09:15 nếu cần 15 phút chuẩn bị. |
| **As-of/evaluation time** | Mốc cố định để hỏi “đến lúc này đã sẵn sàng chưa?” | Đánh giá lúc 09:10. |

Một số công thức:

\[
\begin{aligned}
\text{ingestion\_lag} &= \text{ingested\_at}-\text{source\_committed\_at},\\
\text{processing\_lag} &= \text{checks\_completed\_at}-\text{ingested\_at},\\
\text{publish\_lag} &= \text{published\_at}-\text{checks\_completed\_at},\\
\text{publication\_delay} &= \text{published\_at}-\text{readiness\_deadline}.
\end{aligned}
\]

**Publication delay dương** nghĩa là công bố **sau hạn**; âm hoặc 0 nghĩa là công bố không muộn. Phải đo trên **snapshot cuối cùng được chấp thuận** và kiểm tra trước đó tất cả nguồn/luật bắt buộc đã đạt.

**Freshness** lại là tuổi của dữ liệu mà consumer nhìn thấy, ví dụ:

\[
\text{freshness\_age}
=
\text{as\_of} - \max(\text{event\_time trong snapshot công bố}).
\]

Đơn hàng có timestamp mới không chứng minh dữ liệu đã đầy đủ: chỉ cần một sự kiện mới được nạp thành công, trong khi cả nghìn sự kiện cũ của một nguồn vẫn mất. Vì vậy nên đánh giá **freshness cùng coverage, validity, accuracy, consistency và uniqueness**.

### 2.1. Ready khác với job success

Một lần chạy ETL trả exit code 0 có thể vẫn:

- Chưa nhận đủ số sự kiện so với manifest.
- Chưa có khóa hoặc phân vùng bắt buộc.
- Có dòng sai đơn vị tiền tệ, số tiền âm hoặc mã trạng thái không hợp lệ.
- Chưa đối soát với hệ thống có thẩm quyền.
- Chưa hoàn thành tất cả **required rule checks**.
- Đã tạo bảng staging nhưng chưa công bố **snapshot nhất quán**.

Đối với consumer tài chính, `READY` nên có nghĩa:

> Snapshot của ngày dữ liệu và các nguồn được yêu cầu đã đủ theo contract, vượt các quality gate bắt buộc, được đối soát ở snapshot tương thích và đã **publish thành công** để consumer truy cập.

Không được coi `received_rows = expected_rows` hoặc `checks_failed = 0` là READY nếu chưa chứng minh **các phép kiểm tra bắt buộc đã thực sự chạy**.

## 3. Suy ra deadline từ quyết định nghiệp vụ

### 3.1. Đi từ thời điểm sử dụng ngược về upstream

Giả sử báo cáo ngày `2026-12-09` phục vụ cuộc họp lúc **08:30 ngày 10/12/2026, giờ Việt Nam**. Thiết kế lịch minh họa:

| Mốc | Giờ VN (UTC+07) | Điều kiện chấp nhận |
| --- | --- | --- |
| Nguồn chốt và cung cấp manifest | 07:40 | Có đủ manifest/snapshot của mọi nguồn bắt buộc. |
| Nhận dữ liệu thô xong | 07:50 | Đã nhận đủ theo manifest hoặc ghi rõ phần chưa nhận. |
| Transform/chuẩn hóa hoàn tất | 08:00 | Không mất dòng/khóa ngoài biến đổi được mô tả. |
| Đối soát và quality gate hoàn tất | 08:10 | Các kiểm tra bắt buộc đủ bằng chứng và đạt. |
| **Dữ liệu sẵn sàng, đã publish** | **08:15** | Consumer đọc được một phiên bản dữ liệu hợp lệ. |
| Consumer xem trước kết quả | 08:15–08:30 | Dành 15 phút kiểm tra trước quyết định. |
| Quyết định nghiệp vụ | 08:30 | Báo cáo phải sẵn sàng để sử dụng. |

Các mốc trung gian là **internal target/checkpoint**; 08:15 là **consumer-facing readiness deadline**. Nên để một khoảng đệm cho phát hiện bất thường, retry hoặc sự cố hạ tầng. Không phân bổ toàn bộ thời gian còn lại cho transform mà bỏ quên đối soát và publish.

Có thể mô hình hóa:

\[
D_{\mathrm{ready}}
= D_{\mathrm{decision}} - B_{\mathrm{consumer}}
\]

và với từng công đoạn \(i\):

\[
D_i
\leq
D_{\mathrm{ready}}
-
\sum_{j\in\text{công đoạn còn lại}}
\left(T_{j,\mathrm{budget}} + B_j\right),
\]

trong đó \(T_{j,\mathrm{budget}}\) là thời lượng dự trù cho công đoạn còn lại và \(B_j\) là khoảng đệm. Với DAG có nhiều nhánh song song, phải tính theo **đường găng (critical path)**, không đơn giản cộng thời gian của tất cả nhánh.

~~~mermaid
flowchart LR
    A["07:40 Nguồn chốt manifest"] --> B["07:50 Raw đủ theo nguồn"]
    B --> C["08:00 Transform"]
    C --> D["08:10 Quality gate"]
    D --> E["08:15 Publish atomic"]
    E --> F["08:30 Quyết định nghiệp vụ"]
    X["Nguồn phụ: đồng bộ độc lập"] --> D
    D -->|BLOCK / HOLD| Q["Quarantine + điều tra"]
    Q --> R["Replay / tái kiểm tra"]
    R --> D
~~~

Điểm quan trọng: **bắt đầu từ nhu cầu ra quyết định**, chứ không đặt SLA tùy tiện bằng thời gian job hiện đang chạy được. Sau khi có mục tiêu, nhóm vận hành có thể đối chiếu lịch sử p95/p99 runtime, backlog và số lần retry để biết kiến trúc hiện tại có đáp ứng hay cần cải tiến.

### 3.2. Xác định ai chịu trách nhiệm mốc nào

Một hợp đồng timeliness có thể phân tách:

- **Producer:** chốt và cung cấp sự kiện, manifest, watermark trước mốc thỏa thuận.
- **Ingestion:** nhận đủ và lưu dữ liệu có thể truy vết.
- **Transformation:** xử lý đúng phiên bản schema, không mất sự kiện.
- **Data quality:** chạy đủ luật về đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và độ trễ.
- **Publisher:** publish atomic snapshot và cung cấp cách kiểm tra tính khả dụng.
- **Consumer owner:** xác nhận thời điểm sử dụng, mức độ thiếu dữ liệu có thể chấp nhận và quy trình dự phòng.

SLA với consumer khác **SLO nội bộ**: có thể đặt mục tiêu nội bộ nghiêm hơn để tạo buffer, còn hậu quả của vi phạm SLA cần được thỏa thuận giữa các bên. Trong một số tổ chức, **SLA** là cam kết hợp đồng; **SLO** là mục tiêu dịch vụ; không nên dùng hai từ thay thế nếu quy trình quản trị đã phân biệt.

### 3.3. Mốc giờ, lịch làm việc và múi giờ

Không lưu deadline dưới dạng chuỗi `"08:15"` thiếu ngữ cảnh. Cần ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| `business_date` | Ngày dữ liệu phản ánh, không nhất thiết là ngày publish. |
| `consumer_timezone` | Ví dụ `Asia/Ho_Chi_Minh`. |
| `decision_local_time` | Ví dụ `08:30` giờ địa phương. |
| `calendar_id` | Lịch ngày làm việc, ngày nghỉ, lịch chốt sổ hoặc lịch vận hành. |
| `target_business_day_rule` | Ngày hôm sau, ngày làm việc kế tiếp, T+1 hay T+N. |
| `consumer_buffer_minutes` | Khoảng chuẩn bị trước quyết định, ví dụ 15 phút. |
| `readiness_deadline_at` | Một timestamp có timezone, tính từ các quy tắc trên. |
| `policy_version` | Phiên bản lịch/điều kiện được sử dụng. |

Tại ví dụ ngày 10/12/2026:

- `2026-12-10 08:30:00+07` tương ứng `2026-12-10 01:30:00+00`.
- Hạn 08:15+07 tương ứng **01:15 UTC**.

Với múi giờ có **DST (đổi giờ mùa hè)**, “mỗi ngày lúc 08:15” phải được tính bằng thư viện múi giờ/lịch địa phương, rồi chuyển thành `Instant` riêng cho từng ngày. Không cộng cứng 24 giờ cho mọi ngày và không giả định cuối tuần/ngày lễ được xử lý giống nhau.

**Ngày giao dữ liệu rỗng:** nếu consumer không có cuộc họp hoặc nguồn nghiệp vụ đóng cửa, lịch phải nêu **không có kỳ báo cáo** hoặc **kỳ rỗng được xác nhận**; không biến việc thiếu manifest thành kỳ rỗng hợp lệ.

## 4. Mô hình trạng thái tách độ sẵn sàng khỏi đúng hạn

Một dữ liệu chỉ được gọi **READY** khi đã đạt các điều kiện quality và đã publish. Còn đúng hạn là **một trục khác**.

| Trạng thái readiness | Ý nghĩa | Hành động |
| --- | --- | --- |
| `READY` | Có dữ liệu nguồn và bằng chứng chất lượng cần thiết; snapshot đã publish. | Consumer có thể dùng theo contract. |
| `WAITING_FOR_MANIFEST` | Thiếu manifest hoặc kỳ nguồn chưa chốt. | HOLD và yêu cầu nguồn cung cấp bằng chứng. |
| `WAITING_FOR_COMPLETE_FEED` | Nhận chưa đúng số/tập sự kiện kỳ vọng. | Kiểm tra thiếu phân vùng, retry và replay. |
| `WAITING_FOR_CHECKS` | Kiểm tra bắt buộc chưa chạy hoặc chưa hoàn thành. | Không công bố; theo dõi job/timeout. |
| `BLOCKED_BY_QUALITY` | Có vi phạm hard rule đã đo được. | BLOCK hoặc quarantine, xử lý lỗi. |
| `WAITING_FOR_PUBLICATION` | Dữ liệu đã qua kiểm tra nhưng chưa công bố. | Kiểm tra giao dịch publish, quyền đọc, phiên bản. |
| `INVALID_EVIDENCE` | Các timestamp/snapshot/metric mâu thuẫn hoặc không hợp lệ. | Không tự PASS, điều tra nguồn bằng chứng. |

Với mỗi trạng thái readiness, đánh giá riêng **deadline outcome**:

| Trạng thái đúng hạn | Điều kiện | Diễn giải |
| --- | --- | --- |
| **ON_TIME** | READY, `published_at <= readiness_deadline` | Đã công bố không muộn. |
| **LATE_RECOVERED** | READY, `published_at > readiness_deadline` | Đã khôi phục khả dụng nhưng **đã vi phạm hạn**. |
| **NOT_DUE** | Chưa READY và `as_of < readiness_deadline` | Vẫn còn thời gian, nhưng không có nghĩa quality đạt. |
| **MISSED_DEADLINE** | Chưa READY và `as_of >= readiness_deadline` | Hạn đã tới/qua và dữ liệu vẫn chưa sẵn sàng. |

**Deadline outcome không thay thế quality gate.** Ví dụ đã biết một hard rule sai lúc 08:00 nhưng hạn publish 08:15 chưa đến: trạng thái SLA có thể là `NOT_DUE`, song quality gate vẫn phải **BLOCK** ngay việc công bố dữ liệu lỗi.

### 4.1. Không xóa vi phạm khi dữ liệu đến muộn

Nếu app cung cấp dữ liệu lúc 08:20 thay vì 08:15:

- Tại 08:10: `WAITING_FOR_PUBLICATION + NOT_DUE`.
- Tại 08:30: `READY + LATE_RECOVERED`.

Tình trạng hiện hành đã phục hồi, nhưng **hạn đã vi phạm 5 phút**. Không sửa lịch sử thành `ON_TIME` chỉ vì bây giờ đã có dữ liệu. Lưu `first_ready_at`, `deadline_at`, `published_snapshot_id`, thời điểm phát hiện và `recovered_at` để đo mức trễ và tác động.

## 5. Thực hành PostgreSQL: sáu nguồn, hai mốc kiểm tra

Ví dụ sau chạy trên **PostgreSQL** trong **cùng một session**, vì sử dụng bảng tạm và view. Các timestamp được viết cố định để chạy lại cho cùng kết quả. Mọi giờ trong SQL là UTC hoặc có offset được chỉ rõ.

Nhu cầu nghiệp vụ: báo cáo **FINANCE_DAILY** cho dữ liệu ngày `2026-12-09`, cuộc họp lúc **08:30+07 ngày 10/12/2026**, yêu cầu **cả sáu nguồn** đều sẵn sàng trước **08:15+07 (01:15 UTC)**. Trong ví dụ **không cho partial publish**.

### 5.1. Tạo phạm vi kỳ vọng từ consumer contract

~~~sql
CREATE TEMP TABLE required_feeds (
    business_date date NOT NULL,
    feed text NOT NULL,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO required_feeds VALUES
    ('2026-12-09', 'WEB'),
    ('2026-12-09', 'APP'),
    ('2026-12-09', 'STORE'),
    ('2026-12-09', 'PARTNER'),
    ('2026-12-09', 'B2B'),
    ('2026-12-09', 'EXPORT');

CREATE TEMP TABLE source_manifests (
    business_date date NOT NULL,
    feed text NOT NULL,
    source_snapshot_id text NOT NULL,
    expected_events bigint NOT NULL CHECK (expected_events >= 0),
    finalized_at timestamptz,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO source_manifests
    (business_date, feed, source_snapshot_id,
     expected_events, finalized_at)
VALUES
    ('2026-12-09', 'WEB',     'src-web-v1',     100,
     '2026-12-10 00:30+00'),
    ('2026-12-09', 'APP',     'src-app-v1',      80,
     '2026-12-10 00:35+00'),
    ('2026-12-09', 'STORE',   'src-store-v1',    50,
     '2026-12-10 00:40+00'),
    ('2026-12-09', 'PARTNER', 'src-partner-v1',  30,
     '2026-12-10 00:45+00'),
    ('2026-12-09', 'B2B',     'src-b2b-v1',      40,
     '2026-12-10 00:47+00');

-- EXPORT là feed bắt buộc nhưng chưa có manifest.
-- Không được suy expected_events=0 hay tự bỏ EXPORT khỏi phạm vi.
~~~

Với năm nguồn có manifest, tổng kỳ vọng là **300 sự kiện**. Tuy nhiên toàn bộ sản phẩm còn yêu cầu **EXPORT** chưa có manifest, nên **không được tuyên bố tổng kỳ vọng của sáu nguồn là 300**.

### 5.2. Mô phỏng trạng thái tại từng nguồn

~~~sql
CREATE TEMP TABLE feed_runs (
    business_date date NOT NULL,
    feed text NOT NULL,
    source_snapshot_id text NOT NULL,
    received_events bigint NOT NULL CHECK (received_events >= 0),
    hard_failed_rows bigint,
    checks_completed_at timestamptz,
    published_at timestamptz,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO feed_runs
    (business_date, feed, source_snapshot_id,
     received_events, hard_failed_rows,
     checks_completed_at, published_at)
VALUES
    ('2026-12-09','WEB','src-web-v1',
     100,0,'2026-12-10 00:59+00','2026-12-10 01:05+00'),
    ('2026-12-09','APP','src-app-v1',
     80,0,'2026-12-10 01:08+00','2026-12-10 01:20+00'),
    ('2026-12-09','STORE','src-store-v1',
     48,0,'2026-12-10 01:01+00',NULL),
    ('2026-12-09','PARTNER','src-partner-v1',
     30,1,'2026-12-10 01:03+00',NULL),
    ('2026-12-09','B2B','src-b2b-v1',
     40,0,'2026-12-10 01:04+00',NULL),
    ('2026-12-09','EXPORT','src-export-v1',
     20,0,'2026-12-10 01:06+00',NULL);
~~~

Các vấn đề đã được cố tình thiết kế:

- **WEB:** hoàn thành và publish lúc 01:05 UTC, tức **08:05 giờ Việt Nam**.
- **APP:** vượt kiểm tra nhưng publish lúc 01:20 UTC, tức **08:20**, muộn hơn deadline 5 phút.
- **STORE:** manifest yêu cầu 50 sự kiện, chỉ nhận 48.
- **PARTNER:** nhận đủ 30 nhưng có một dòng vi phạm hard rule.
- **B2B:** đã nhận đủ/kiểm tra đạt nhưng chưa publish.
- **EXPORT:** có 20 dòng raw nhưng **thiếu manifest**, nên không có bằng chứng về số lượng kỳ vọng.

Trong hệ thống thật, `hard_failed_rows=0` phải đến từ một tập kết quả kiểm tra có **run ID, rule set version và trạng thái hoàn tất**. Đoạn SQL đơn giản hóa bằng `checks_completed_at` để mô tả sự khác biệt readiness và deadline; vẫn cần kiểm tra từng rule bắt buộc khi triển khai.

### 5.3. Tính deadline theo quyết định nghiệp vụ và kiểm tra as-of

Ta đánh giá ở hai thời điểm:

- **01:10 UTC = 08:10 giờ Việt Nam**, còn 5 phút trước deadline.
- **01:30 UTC = 08:30 giờ Việt Nam**, đã qua deadline 15 phút.

~~~sql
CREATE TEMP VIEW feed_deadline_assessments AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 01:10:00+00'),
        (TIMESTAMPTZ '2026-12-10 01:30:00+00')
),
contracts AS (
    SELECT
        'FINANCE_DAILY'::text AS consumer,
        DATE '2026-12-09' AS business_date,
        TIMESTAMPTZ '2026-12-10 08:30:00+07' AS decision_at,
        INTERVAL '15 minutes' AS preparation_buffer
),
scope AS (
    SELECT
        c.consumer,
        c.business_date,
        r.feed,
        p.as_of,
        c.decision_at,
        c.decision_at - c.preparation_buffer
            AS readiness_deadline
    FROM contracts c
    JOIN required_feeds r
      ON r.business_date = c.business_date
    CROSS JOIN checkpoints p
),
classified AS (
    SELECT
        s.*,
        m.expected_events,
        m.source_snapshot_id AS expected_snapshot_id,
        m.finalized_at,
        f.received_events,
        f.hard_failed_rows,
        f.checks_completed_at,
        f.published_at,
        CASE
            WHEN m.source_snapshot_id IS NULL
              OR m.finalized_at IS NULL
              OR m.finalized_at > s.as_of
                THEN 'WAITING_FOR_MANIFEST'
            WHEN f.source_snapshot_id IS NULL
              OR f.source_snapshot_id <> m.source_snapshot_id
                THEN 'INVALID_EVIDENCE'
            WHEN f.received_events IS NULL
              OR f.received_events <> m.expected_events
                THEN 'WAITING_FOR_COMPLETE_FEED'
            WHEN f.checks_completed_at IS NULL
              OR f.checks_completed_at > s.as_of
              OR f.hard_failed_rows IS NULL
                THEN 'WAITING_FOR_CHECKS'
            WHEN f.hard_failed_rows < 0
              OR f.hard_failed_rows > f.received_events
                THEN 'INVALID_EVIDENCE'
            WHEN f.hard_failed_rows > 0
                THEN 'BLOCKED_BY_QUALITY'
            WHEN f.published_at IS NOT NULL
              AND f.published_at < f.checks_completed_at
                THEN 'INVALID_EVIDENCE'
            WHEN f.published_at IS NULL
              OR f.published_at > s.as_of
                THEN 'WAITING_FOR_PUBLICATION'
            ELSE 'READY'
        END AS readiness_state
    FROM scope s
    LEFT JOIN source_manifests m
      ON m.business_date = s.business_date
     AND m.feed = s.feed
    LEFT JOIN feed_runs f
      ON f.business_date = s.business_date
     AND f.feed = s.feed
)
SELECT
    *,
    CASE
        WHEN readiness_state = 'READY'
         AND published_at <= readiness_deadline
            THEN 'ON_TIME'
        WHEN readiness_state = 'READY'
            THEN 'LATE_RECOVERED'
        WHEN as_of < readiness_deadline
            THEN 'NOT_DUE'
        ELSE 'MISSED_DEADLINE'
    END AS deadline_state
FROM classified;
~~~

**Tại sao phải xuất phát từ `required_feeds`?** Nếu bắt đầu từ bảng `feed_runs` hoặc `source_manifests`, nguồn **EXPORT** thiếu manifest có thể biến mất khỏi phép đánh giá, khiến kết quả trông “đạt hết”. Tập cần kiểm tra phải xuất phát từ **hợp đồng với consumer**.

**Tại sao phải giới hạn `published_at <= as_of`?** Khi đánh giá ở 01:10, sự kiện APP được ghi publish lúc 01:20 **chưa xảy ra trong thế giới quan sát tại thời điểm 01:10**. Một truy vấn hồi cứu không được dùng bằng chứng tương lai để báo READY sớm.

### 5.4. Đọc kết quả

~~~sql
SELECT
    as_of,
    feed,
    readiness_deadline,
    expected_events,
    received_events,
    hard_failed_rows,
    published_at,
    readiness_state,
    deadline_state
FROM feed_deadline_assessments
ORDER BY as_of, feed;
~~~

| Nguồn | Readiness lúc 08:10 | Deadline lúc 08:10 | Readiness lúc 08:30 | Deadline lúc 08:30 |
| --- | --- | --- | --- | --- |
| **WEB** | READY | ON_TIME | READY | ON_TIME |
| **APP** | WAITING_FOR_PUBLICATION | NOT_DUE | READY | LATE_RECOVERED |
| **STORE** | WAITING_FOR_COMPLETE_FEED | NOT_DUE | WAITING_FOR_COMPLETE_FEED | MISSED_DEADLINE |
| **PARTNER** | BLOCKED_BY_QUALITY | NOT_DUE | BLOCKED_BY_QUALITY | MISSED_DEADLINE |
| **B2B** | WAITING_FOR_PUBLICATION | NOT_DUE | WAITING_FOR_PUBLICATION | MISSED_DEADLINE |
| **EXPORT** | WAITING_FOR_MANIFEST | NOT_DUE | WAITING_FOR_MANIFEST | MISSED_DEADLINE |

Tại **08:30** có **1 nguồn sẵn sàng đúng hạn**, **1 nguồn đến muộn nhưng đã khôi phục**, và **4 nguồn vẫn chưa sẵn sàng sau hạn**. Chỉ **WEB** đáp ứng hạn 08:15 trong ví dụ này.

APP minh họa một điều quan trọng: chất lượng dữ liệu có thể đã đạt nhưng **timeliness vẫn thất bại**. STORE, PARTNER và EXPORT cho thấy tình huống ngược: hoàn thành transform nhanh không có ý nghĩa nếu dữ liệu **chưa đủ hoặc chưa đáng tin để sử dụng**.

### 5.5. Tính metric timeliness trên đúng phạm vi yêu cầu

~~~sql
SELECT
    as_of,
    COUNT(*) AS required_feed_count,
    COUNT(*) FILTER (
        WHERE readiness_state = 'READY'
    ) AS ready_feeds,
    COUNT(*) FILTER (
        WHERE deadline_state = 'ON_TIME'
    ) AS on_time_feeds,
    COUNT(*) FILTER (
        WHERE deadline_state = 'LATE_RECOVERED'
    ) AS late_recovered_feeds,
    COUNT(*) FILTER (
        WHERE deadline_state = 'MISSED_DEADLINE'
    ) AS still_missed_feeds,
    COUNT(*) FILTER (
        WHERE readiness_state = 'BLOCKED_BY_QUALITY'
    ) AS quality_blocked_feeds,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE deadline_state = 'ON_TIME'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS observed_on_time_pct
FROM feed_deadline_assessments
GROUP BY as_of
ORDER BY as_of;
~~~

Kết quả:

| Metric | 08:10 (trước deadline) | 08:30 (sau deadline) |
| --- | ---: | ---: |
| `required_feed_count` | 6 | 6 |
| `ready_feeds` | 1 | 2 |
| `on_time_feeds` | 1 | 1 |
| `late_recovered_feeds` | 0 | 1 |
| `still_missed_feeds` | 0 | 4 |
| `quality_blocked_feeds` | 1 | 1 |
| `observed_on_time_pct` | 16,67% | 16,67% |

**Lưu ý quan trọng:** tại 08:10, 5 nguồn còn thời gian để hoàn thành nên `observed_on_time_pct` **mới là số đã ghi nhận**, **chưa phải tỷ lệ tuân thủ SLA cuối cùng**. Chỉ đánh giá kết quả cuối cho một kỳ khi deadline đã qua, hoặc báo trạng thái **provisional/in progress** trước hạn. Không kết luận 83,33% nguồn đã vi phạm vào lúc 08:10.

Tại 08:30, tỷ lệ nguồn đạt đúng hạn của kỳ đã chốt là:

\[
\text{feed\_on\_time\_rate}
=
\frac{1}{6}\times100
\approx16.67\%.
\]

Chỉ số trên là **theo nguồn**, mỗi feed một trọng số. Đối với metric theo giao dịch, phải dùng mẫu số số sự kiện và định nghĩa khác; không mặc định các feed có quy mô/rủi ro bằng nhau.

### 5.6. Gate ở cấp sản phẩm dữ liệu, không chỉ cấp nguồn

Consumer yêu cầu **tất cả sáu feed**. Vì vậy, việc WEB và APP có thể đọc được không làm `FINANCE_DAILY` trở thành READY.

~~~sql
WITH grouped AS (
    SELECT
        consumer,
        business_date,
        as_of,
        MIN(readiness_deadline) AS readiness_deadline,
        COUNT(*) AS required_feeds,
        COUNT(*) FILTER (
            WHERE readiness_state = 'READY'
        ) AS ready_feeds,
        COUNT(*) FILTER (
            WHERE readiness_state = 'BLOCKED_BY_QUALITY'
               OR readiness_state = 'INVALID_EVIDENCE'
        ) AS known_hard_blockers,
        MAX(published_at) FILTER (
            WHERE readiness_state = 'READY'
        ) AS latest_confirmed_publish
    FROM feed_deadline_assessments
    GROUP BY consumer, business_date, as_of
)
SELECT
    *,
    CASE
        WHEN ready_feeds = required_feeds THEN 'PRODUCT_READY'
        ELSE 'PRODUCT_NOT_READY'
    END AS product_readiness,
    CASE
        WHEN known_hard_blockers > 0 THEN 'BLOCK'
        WHEN ready_feeds = required_feeds THEN 'PASS'
        WHEN as_of >= readiness_deadline THEN 'BLOCK'
        ELSE 'HOLD'
    END AS quality_gate,
    CASE
        WHEN ready_feeds = required_feeds
         AND latest_confirmed_publish <= readiness_deadline
            THEN 'ON_TIME'
        WHEN ready_feeds = required_feeds
            THEN 'LATE_RECOVERED'
        WHEN as_of < readiness_deadline
            THEN 'NOT_DUE'
        ELSE 'MISSED_DEADLINE'
    END AS product_deadline_outcome
FROM grouped
ORDER BY as_of;
~~~

Trong ví dụ, tại **cả hai mốc** sản phẩm đều `PRODUCT_NOT_READY`. Gate ở mức `BLOCK` ngay từ 08:10 vì PARTNER đã có lỗi hard rule đã chứng minh; tại 08:30 sản phẩm còn **MISSED_DEADLINE**.

Biểu thức `MAX(published_at)` phía trên chỉ được dùng để xác định mốc nguồn cuối **nếu tất cả feed đều READY**. Khi chưa đủ, không được coi timestamp của feed đã sẵn sàng là thời điểm sản phẩm có thể công bố.

Một sản phẩm thực tế thường còn cần **bước publish cuối** (gộp các feed thành một dataset và đổi con trỏ atomic). Khi đó **`product_ready_at` phải là mốc publish dataset cuối**, không chỉ là max publish của các nguồn. Ví dụ SQL đang minh họa *điều kiện cần* của sản phẩm theo hợp đồng sáu feed; cần kiểm tra thêm final-product publish trong hệ thống thật.

## 6. Xác định SLA/SLO có thể kiểm toán

Một câu như “dữ liệu phải được cập nhật hàng ngày” là **chưa đủ** làm hợp đồng quality.

Thay vào đó, mô tả:

> Với mỗi ngày nghiệp vụ được yêu cầu theo lịch tài chính, báo cáo FINANCE_DAILY cho ngày T−1 phải được công bố ở một snapshot có đủ các nguồn bắt buộc, đáp ứng quality gates đã phê duyệt và truy cập được trước 08:15 giờ Asia/Ho_Chi_Minh của ngày ra quyết định. Các trường hợp chưa đến hạn, chưa đủ bằng chứng hoặc khôi phục sau hạn phải được ghi nhận riêng.

Các tham số tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| `consumer_id / data_product_id` | Ai sử dụng và sản phẩm dữ liệu nào. |
| `business_date / partition` | Kỳ dữ liệu; cách tính múi giờ. |
| `required_sources` | Tập nguồn, phân vùng, nhóm nghiệp vụ bắt buộc. |
| `decision_at / deadline_at` | Thời điểm quyết định và hạn sẵn sàng. |
| `calendar_id / timezone` | Lịch làm việc và múi giờ có version. |
| `quality_policy_version` | Các hard rules, thresholds, phạm vi kiểm tra. |
| `source_snapshot_id / dataset_version` | Bằng chứng và phiên bản công bố. |
| `first_ready_at / published_at` | Thời gian sẵn sàng đã xác minh. |
| `evaluation_as_of` | Thời điểm chụp trạng thái để kiểm toán. |
| `deadline_outcome` | ON_TIME / LATE_RECOVERED / MISSED_DEADLINE / NOT_DUE. |
| `owner / escalation_policy` | Trách nhiệm khi có rủi ro vi phạm. |

### 6.1. Chọn mục tiêu theo rủi ro và độ biến động

Trước khi thỏa thuận một SLO như **“99,5% số kỳ sẵn sàng đúng hạn”**, cần trả lời:

- Mỗi “kỳ” là ngày, giờ, phút hay mỗi event?
- Có bao nhiêu kỳ và phân vùng đủ điều kiện trong một tháng?
- Loại trừ giờ bảo trì/ngày lễ theo chính sách nào?
- Một kỳ dữ liệu rỗng được nguồn xác nhận có tính là thành công không?
- Nếu một feed critical trễ 1 phút nhưng feed khác đạt, toàn sản phẩm có được xem thành công không?
- Vi phạm có được bù trừ bằng một kỳ trước đến sớm không? Thông thường **không** nếu SLA theo kỳ.
- Có cần mục tiêu riêng theo severity, business segment hoặc thời điểm cao điểm không?

Ví dụ, đối với 200 kỳ bắt buộc đã kết thúc deadline, có 198 kỳ đã **sẵn sàng trước hoặc đúng hạn**:

\[
\text{on\_time\_period\_rate} =
\frac{198}{200}\times100 = 99\%.
\]

Nếu chính sách đặt SLO **99,5%**, kết quả 99% **không đạt**, dù 2 kỳ bị trễ cuối cùng đã được backfill. Không nên xóa lịch sử chậm để làm đẹp SLO.

### 6.2. Deadline khác threshold phát cảnh báo

Deadline 08:15 là **mốc vi phạm SLA cuối**. Hệ thống nên có các **ngưỡng cảnh báo trước hạn**:

- 07:40: nếu producer chưa chốt manifest → cảnh báo nguồn; dữ liệu chưa thể coi là complete.
- 07:50: nếu source coverage thấp hoặc có partition còn thiếu → cảnh báo ingest.
- 08:00: nếu transform còn đang chạy → đánh giá critical path và thời gian dự kiến còn lại.
- 08:10: nếu hard quality gate còn fail → mở incident, không publish.
- 08:15: nếu product chưa READY → ghi **MISSED_DEADLINE** và escalation đến owner.
- Sau 08:15: tiếp tục đo **time to recovery**, giữ kết quả late và thông báo consumer khi có phiên bản hợp lệ.

Các cảnh báo sớm là **mốc dự báo rủi ro**, không tự kết luận vi phạm SLA khi thời hạn chưa đến. Tuy nhiên hard quality failure đã biết vẫn phải **BLOCK** việc publish trước deadline.

## 7. Java 17+: đánh giá readiness và deadline độc lập

Một dịch vụ rule engine có thể dùng kết quả PostgreSQL/metric store để đánh giá từng feed. Ví dụ sau dùng **Java 17+**, thư viện chuẩn, đồng nhất các trạng thái với chính sách SQL minh họa.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public class ReadinessDeadlineGate {
    enum Readiness {
        READY,
        WAITING_FOR_MANIFEST,
        WAITING_FOR_COMPLETE_FEED,
        WAITING_FOR_CHECKS,
        BLOCKED_BY_QUALITY,
        WAITING_FOR_PUBLICATION,
        INVALID_EVIDENCE
    }

    enum DeadlineState {
        ON_TIME, LATE_RECOVERED, NOT_DUE, MISSED_DEADLINE
    }

    record FeedEvidence(
        String feed,
        Long expectedEvents,
        Long receivedEvents,
        Long hardFailedRows,
        Instant manifestFinalizedAt,
        Instant checksCompletedAt,
        Instant publishedAt,
        boolean snapshotAligned
    ) {}

    record Result(
        Readiness readiness,
        DeadlineState deadline,
        boolean mayPublish,
        String finding
    ) {}

    static Result evaluate(
        FeedEvidence evidence,
        Instant asOf,
        Instant readinessDeadline
    ) {
        if (evidence == null || asOf == null || readinessDeadline == null) {
            throw new IllegalArgumentException("Missing evaluation inputs");
        }

        Readiness state;
        if (evidence.expectedEvents() == null
                || evidence.manifestFinalizedAt() == null
                || evidence.manifestFinalizedAt().isAfter(asOf)) {
            state = Readiness.WAITING_FOR_MANIFEST;
        } else if (!evidence.snapshotAligned()
                || evidence.receivedEvents() == null
                || evidence.receivedEvents() < 0
                || evidence.expectedEvents() < 0) {
            state = Readiness.INVALID_EVIDENCE;
        } else if (!evidence.receivedEvents()
                .equals(evidence.expectedEvents())) {
            state = Readiness.WAITING_FOR_COMPLETE_FEED;
        } else if (evidence.checksCompletedAt() == null
                || evidence.checksCompletedAt().isAfter(asOf)
                || evidence.hardFailedRows() == null) {
            state = Readiness.WAITING_FOR_CHECKS;
        } else if (evidence.hardFailedRows() < 0
                || evidence.hardFailedRows() > evidence.receivedEvents()) {
            state = Readiness.INVALID_EVIDENCE;
        } else if (evidence.hardFailedRows() > 0) {
            state = Readiness.BLOCKED_BY_QUALITY;
        } else if (evidence.publishedAt() != null
                && evidence.publishedAt().isBefore(
                    evidence.checksCompletedAt())) {
            state = Readiness.INVALID_EVIDENCE;
        } else if (evidence.publishedAt() == null
                || evidence.publishedAt().isAfter(asOf)) {
            state = Readiness.WAITING_FOR_PUBLICATION;
        } else {
            state = Readiness.READY;
        }

        DeadlineState outcome;
        if (state == Readiness.READY
                && !evidence.publishedAt().isAfter(readinessDeadline)) {
            outcome = DeadlineState.ON_TIME;
        } else if (state == Readiness.READY) {
            outcome = DeadlineState.LATE_RECOVERED;
        } else if (asOf.isBefore(readinessDeadline)) {
            outcome = DeadlineState.NOT_DUE;
        } else {
            outcome = DeadlineState.MISSED_DEADLINE;
        }

        return new Result(
            state,
            outcome,
            state == Readiness.READY,
            state.name()
        );
    }

    public static void main(String[] args) {
        Instant decisionAt = Instant.parse("2026-12-10T01:30:00Z");
        Instant deadline = decisionAt.minus(Duration.ofMinutes(15));
        Instant before = Instant.parse("2026-12-10T01:10:00Z");

        FeedEvidence web = new FeedEvidence(
            "WEB", 100L, 100L, 0L,
            Instant.parse("2026-12-10T00:30:00Z"),
            Instant.parse("2026-12-10T00:59:00Z"),
            Instant.parse("2026-12-10T01:05:00Z"),
            true
        );
        FeedEvidence app = new FeedEvidence(
            "APP", 80L, 80L, 0L,
            Instant.parse("2026-12-10T00:35:00Z"),
            Instant.parse("2026-12-10T01:08:00Z"),
            Instant.parse("2026-12-10T01:20:00Z"),
            true
        );
        FeedEvidence exportFeed = new FeedEvidence(
            "EXPORT", null, 20L, 0L,
            null,
            Instant.parse("2026-12-10T01:06:00Z"),
            null,
            true
        );

        System.out.println(evaluate(web, before, deadline));
        // READY / ON_TIME

        System.out.println(evaluate(app, before, deadline));
        // WAITING_FOR_PUBLICATION / NOT_DUE

        System.out.println(evaluate(app, decisionAt, deadline));
        // READY / LATE_RECOVERED

        System.out.println(evaluate(exportFeed, decisionAt, deadline));
        // WAITING_FOR_MANIFEST / MISSED_DEADLINE

        List<FeedEvidence> feeds = List.of(web, app, exportFeed);
        boolean allReady = feeds.stream().allMatch(f ->
            evaluate(f, decisionAt, deadline).readiness()
                == Readiness.READY
        );
        System.out.println(allReady); // false
    }
}
~~~

Trong Java, `mayPublish` ở cấp feed có nghĩa **bằng chứng của feed này đã đủ để xem là READY** theo demo, không phải quyền công bố toàn bộ `FINANCE_DAILY`. Product gate cần kiểm tra **đủ toàn bộ required feeds** và thao tác publish cuối cùng.

**Giới hạn:** ví dụ dùng một mốc `checksCompletedAt` đại diện cho việc mọi hard checks đã hoàn tất. Hệ thống thật cần đối chiếu danh sách `required_rule_ids`, kết quả/status từng rule, snapshot ID, owner, retry history và bằng chứng nguồn. Không được đánh dấu `checksCompletedAt` chỉ vì luồng Java không ném exception.

Nếu dữ liệu nguồn đến muộn hoặc manifest thay đổi, phải tạo lần đánh giá mới gắn với **source snapshot/contract version**; không để kết quả cũ bị viết đè rồi biến vi phạm quá hạn thành đúng hạn.

## 8. Chọn deadline cho những kiểu pipeline khác nhau

### 8.1. Batch theo ngày và ngày làm việc

Với báo cáo `T+1`, cần hiểu:

- `T` là **ngày nghiệp vụ** hay ngày lịch?
- Nếu T là thứ Sáu, consumer đọc thứ Bảy hay **ngày làm việc kế tiếp**?
- Nếu có ngày lễ, lịch do ai quản lý, phiên bản nào?
- Nếu nguồn ở nhiều múi giờ, khi nào nguồn được coi là chốt xong?
- Nếu có dữ liệu điều chỉnh hồi tố, hạn cho **bản chốt đầu tiên** và hạn cho **bản sửa** khác nhau thế nào?

Một timestamp cụ thể nên được tính trước cho từng kỳ và lưu vào **deadline schedule** thay vì chỉ tính lại từ `NOW()` khi chạy pipeline. Tính lại động có thể khiến đánh giá hôm nay khác kết quả lịch sử nếu lịch ngày nghỉ thay đổi.

### 8.2. Streaming và quyết định theo sự kiện

Với luồng phát hiện gian lận, không có một deadline chung cho toàn ngày. Mỗi sự kiện có thể có:

\[
D_{\mathrm{ready},e}
=
\text{source\_commit\_at}_e
+
\text{allowed\_latency}.
\]

Nhưng lựa chọn bắt đầu từ `event_at` hay `source_commit_at` phải được định nghĩa theo việc nguồn **có thể quan sát được sự kiện** và SLA trách nhiệm. Nếu nguồn ghi `event_at` sai hoặc gửi sự kiện hồi tố, một phép đo dựa trên event time có thể báo trễ dù consumer không có cơ hội nhận trước đó.

Trong streaming, cần tách:

- **Processing-time SLA:** thời gian từ lúc hệ thống nhận/commit event đến lúc consumer đọc được kết quả.
- **Event-time lateness:** dữ liệu có đến sau watermark/cửa sổ xử lý không?
- **Window completeness:** cửa sổ đã hết hạn nhận sự kiện và đủ dữ liệu để chốt chưa?
- **Reprocessing timeliness:** khi late event làm thay đổi tổng hợp đã công bố, bản sửa được publish trong bao lâu?

Watermark là **tín hiệu tiến độ event time**, không tự chứng minh mọi event đã đến; cần contract nguồn, manifest/offset, chính sách sự kiện trễ và cơ chế dedupe để đánh giá đầy đủ.

### 8.3. Dữ liệu phục vụ ML và quyết định tự động

Đối với scoring hoặc feature store, readiness có thể gồm:

- Feature hiện tại không vượt **maximum feature age**.
- Khóa entity có đủ feature bắt buộc.
- Giá trị vượt các luật validity và consistency.
- Snapshot feature không dùng dữ liệu **sau** thời điểm dự đoán (tránh leakage).
- Tính năng online và offline áp dụng cùng định nghĩa và version.

Một feature được cập nhật lúc 08:14 nhưng lấy dữ liệu quá khứ thiếu một nguồn quan trọng không tự đạt completeness. Ngược lại, feature lưu cache cũ 30 phút có thể vẫn phù hợp nếu contract cho phép và mô hình đã được kiểm định cho độ trễ đó.

## 9. Monitoring: từ phát hiện trễ đến xử lý nguyên nhân gốc

Timeliness nên được giám sát ở cả **mức nguyên nhân** và **mức tác động tới consumer**.

| Metric | Grain / định nghĩa | Mục đích |
| --- | --- | --- |
| `deadline_at` | Consumer × partition × policy version | Mốc cam kết để so sánh. |
| `first_ready_at` | Data product × partition/snapshot | Khi sản phẩm lần đầu đủ điều kiện và truy cập được. |
| `on_time_period_rate` | Kỳ đúng hạn / số kỳ đến hạn | Đo SLO đã chốt. |
| `late_recovered_count` | Kỳ trễ nhưng đã khôi phục | Không xóa vi phạm khi đã khắc phục. |
| `still_missed_count` | Kỳ quá hạn, chưa READY | Backlog cần ưu tiên. |
| `publication_delay_minutes` | `published_at − deadline_at` | Độ trễ so với hạn, có thể âm. |
| `source_manifest_lag` | Mốc manifest thực tế − mốc nội bộ kỳ vọng | Xác định tắc ở producer. |
| `ingestion_lag_p95` | Phân vị độ trễ từ commit đến ingest | Phát hiện nghẽn truyền tải/consumer. |
| `validation_duration` | Thời gian các required checks cần thực hiện | Theo dõi bước kiểm soát chất lượng. |
| `publish_duration` | Từ quality pass đến snapshot công bố | Phát hiện nghẽn ở publish. |
| `missing_required_feeds` | Số feed bắt buộc chưa có bằng chứng | Không để một nguồn “biến mất” khỏi phép đo. |
| `hard_failed_rows` | Tập dòng đã đo trên từng feed | Tách nguyên nhân chất lượng khỏi độ trễ hạ tầng. |
| `data_freshness_age` | Tuổi dữ liệu mới nhất được consumer nhìn thấy | Phát hiện bảng không cập nhật sau khi publish. |

Một lỗi phổ biến là lấy **trung bình p95 từ các nguồn** để tính p95 tổng. Phân vị không có tính cộng/tổng hợp đơn giản; cần lấy phân bố thô/histogram tương thích hoặc tính lại đúng trên tập quan sát gốc.

### 9.1. Không làm mất trạng thái của kỳ chưa đến hạn

Trên dashboard, nên tách:

- **NOT_DUE:** kỳ vẫn đang mở; có thể hiển thị dự báo xác suất trễ hoặc thời gian còn lại.
- **ON_TIME:** kỳ đã READY và thời điểm công bố không quá deadline.
- **MISSED_DEADLINE:** kỳ quá hạn nhưng chưa đạt readiness.
- **LATE_RECOVERED:** kỳ từng vi phạm, hiện đã khôi phục.
- **NOT_SCHEDULED:** lịch nghiệp vụ khẳng định không cần sản phẩm trong kỳ đó.

**NOT_SCHEDULED khác với thiếu dữ liệu.** Nếu schedule không có nhưng consumer lại có nghĩa vụ nhận báo cáo, đó là lỗi định nghĩa lịch/contract chứ không phải tự động PASS.

### 9.2. Một cảnh báo có thể hành động

~~~text
DATA_QUALITY / TIMELINESS
consumer=FINANCE_DAILY
business_date=2026-12-09
timezone=Asia/Ho_Chi_Minh
deadline_at=2026-12-10T08:15:00+07:00
evaluated_at=2026-12-10T08:30:00+07:00
product_state=PRODUCT_NOT_READY
deadline_state=MISSED_DEADLINE
blocked_feed=PARTNER
reason=BLOCKED_BY_QUALITY
hard_failed_rows=1
missing_feed_manifest=EXPORT
owner=data-platform-oncall
next_action=quarantine_partner_and_request_export_manifest
~~~

Khi nguồn/tập dữ liệu vẫn có nhiều finding, không chỉ giữ một nguyên nhân được liệt kê đầu tiên. Một incident có thể liên quan đồng thời manifest thiếu, rule lỗi và publish muộn; cần lưu các bằng chứng riêng và theo dõi người xử lý.

## 10. Khôi phục sau deadline và công bố có điều kiện

Khi dữ liệu không sẵn sàng vào hạn, có thể xảy ra ba lựa chọn nghiệp vụ:

1. **Dừng quyết định hoặc dùng quy trình dự phòng:** với dữ liệu tài chính/tuân thủ, nếu thiếu dữ liệu trọng yếu thì không công bố bản chưa đủ.
2. **Công bố một phần có nhãn:** chỉ khi consumer chấp nhận, báo rõ các feed/partition thiếu, version, độ phủ và khả năng thay đổi số liệu.
3. **Sử dụng snapshot trước:** chỉ khi chính sách cho phép dữ liệu cũ, thời điểm dữ liệu và rủi ro phải được hiển thị, không gắn nhãn “đã cập nhật hôm nay”.

Nếu chọn partial publish, phải có:

| Metadata | Ý nghĩa |
| --- | --- |
| `quality_status=PARTIAL` | Consumer nhận biết không phải dữ liệu hoàn chỉnh. |
| `missing_sources / missing_partitions` | Phạm vi chưa đủ, không chỉ một con số phần trăm. |
| `source_expected_count` và `received_count` | Bằng chứng đo completeness. |
| `readiness_deadline_at / actual_published_at` | Giữ lịch sử SLA. |
| `as_of / watermark` | Kỳ dữ liệu đã chốt đến đâu. |
| `approved_exception_id`, `expires_at` | Ai cho phép và đến khi nào. |
| `recheck/recovery_plan` | Điều kiện mở lại và cách bổ sung dữ liệu. |

**Không biến `BLOCK` thành `PASS` chỉ bằng cách loại tất cả dòng lỗi khỏi bảng.** Nếu bản ghi bị quarantine, phải tính và công bố phần thiếu, chứng minh consumer cho phép dùng tập chưa đủ; các báo cáo tổng hợp như doanh thu có thể không còn đúng khi loại dòng.

### 10.1. Quy trình xử lý một vi phạm timeliness

1. **Xác định tác động:** consumer, quyết định bị ảnh hưởng, deadline, mức thiếu và trạng thái nguồn.
2. **Giữ bằng chứng:** manifest, source snapshot, run ID, rule version, timestamps, job logs và lần đánh giá trước hạn.
3. **Khoanh vùng đường găng:** nguồn chưa chốt, ingest backlog, transform chậm, quality fail, reference lag hay publish lỗi.
4. **Sửa nguyên nhân:** bù sự kiện thiếu, xử lý lỗi mapping, khôi phục đối soát, bổ sung tài nguyên hoặc sửa transaction publish.
5. **Replay idempotent:** xử lý lại theo event/source snapshot/partition mà không tạo bản sao nghiệp vụ.
6. **Tái chạy quality gate:** xác minh đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và các kiểm tra timeliness; không tự coi job chạy xong là đạt.
7. **Công bố snapshot mới có kiểm soát:** atomic nếu có thể; ghi `first_ready_at` và `recovered_at`.
8. **Thông báo consumer:** nêu rõ kết quả đã khôi phục nhưng đã trễ, có cần tính lại báo cáo hoặc quyết định bị ảnh hưởng không.
9. **Phòng ngừa:** đo thời gian từng công đoạn, điều chỉnh buffer, cải thiện alert hoặc kiến trúc theo dữ liệu lịch sử.

Vi phạm SLA là một **sự kiện lịch sử**. Khi dữ liệu đến muộn, kết quả mới phải phản ánh **LATE_RECOVERED**, không được sửa lại thành **ON_TIME**.

## 11. Các lỗi thiết kế deadline thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách phòng tránh |
| --- | --- | --- |
| Định nghĩa “đến trước 08:00” nhưng không biết người dùng cần gì | Có thể quá sớm gây tốn chi phí hoặc quá muộn để ra quyết định | Xuất phát từ decision time và consumer buffer. |
| Chỉ đo `max(event_at)` | Dữ liệu mới có thể có mặt dù nhiều sự kiện cũ vẫn mất | Kết hợp manifest, coverage, required rules và publish. |
| Dùng thời điểm ingest làm thời điểm sẵn sàng | Dữ liệu chưa transform, validate hoặc publish | Định nghĩa READY sau quality gate và publish atomic. |
| Gộp chưa đến hạn vào vi phạm | Làm sai báo cáo SLO khi kỳ chưa kết thúc | Tách NOT_DUE, MISSED_DEADLINE và LATE_RECOVERED. |
| Xóa vi phạm khi khôi phục | Làm đẹp SLO giả và che tác động kinh doanh | Lưu first_ready_at, deadline_at, incident và recovery. |
| Không nêu múi giờ/lịch nghiệp vụ | Sai hạn vào cuối tuần, ngày lễ hoặc khi đổi giờ | Lưu timezone, calendar ID và thời hạn UTC cụ thể từng kỳ. |
| Bỏ feed không có manifest khỏi mẫu số | Pipeline báo đủ dù cả nguồn mất | Bắt đầu từ contract required-feeds/partitions. |
| SLA chỉ tính thời gian job, không tính availability | Pipeline success nhưng consumer không truy cập được | Đo từ góc nhìn consumer và snapshot publish. |
| Dùng một deadline cho mọi consumer | Hoặc lãng phí, hoặc bỏ lỡ tác vụ rủi ro cao | Phân hạng service theo nhu cầu và mức độ quan trọng. |
| Tự giả định deadline được gia hạn khi nguồn trễ | Che vi phạm và làm SLA không kiểm toán được | Chỉ thay deadline qua thay đổi contract/ngoại lệ được phê duyệt. |

## 12. Bài tập thực hành

Dùng các bảng và view PostgreSQL của bài, cùng `ReadinessDeadlineGate` trong Java:

1. **Từ nhu cầu đến deadline:** consumer cần quyết định lúc 09:00 giờ Việt Nam và 20 phút chuẩn bị. Tính readiness deadline và chuyển sang UTC.
2. **Đọc tình trạng:** vì sao APP có `READY` tại 08:30 nhưng không đạt `ON_TIME`? Độ trễ so deadline là bao nhiêu?
3. **Thiếu manifest:** EXPORT có 20 sự kiện raw. Giải thích vì sao không được tự suy số kỳ vọng là 20 hay 0.
4. **Giới hạn quality:** PARTNER nhận đúng 30 sự kiện. Vì sao vẫn không READY? Tại 08:10, khi chưa đến deadline, quality gate phải làm gì?
5. **Nhóm nguồn:** tính số nguồn ON_TIME, LATE_RECOVERED và MISSED_DEADLINE lúc 08:30. Nếu B2B publish lúc 08:12, kết quả nào thay đổi?
6. **Mức sản phẩm:** tại 08:30, hai feed đã READY. Vì sao FINANCE_DAILY vẫn không READY nếu consumer yêu cầu toàn bộ sáu nguồn?
7. **Thời điểm nhìn lại:** chạy đánh giá 08:10. Vì sao không được sử dụng timestamp APP publish lúc 08:20 để nói APP đã READY ở 08:10?
8. **Lịch nghiệp vụ:** nếu công ty chỉ họp vào ngày làm việc, mô tả cách tính deadline sau kỳ dữ liệu rơi vào ngày cuối tuần; ai là owner của lịch?
9. **Streaming:** một quyết định rủi ro cho phép độ trễ xử lý 2 phút kể từ `source_committed_at`. Viết công thức deadline cho mỗi event và nêu trường hợp event time khác commit time.
10. **Java:** chạy ba trường hợp WEB, APP và EXPORT. Thêm một feed có `checksCompletedAt` sau `publishedAt`; trạng thái phải phản ánh lỗi bằng chứng thay vì PASS.
11. **Incident:** STORE thiếu 2 sự kiện, PARTNER có một lỗi hard và B2B chưa publish. Lập thứ tự điều tra theo đường găng và dự báo nguy cơ trễ; thiết kế một thông báo gửi consumer.
12. **SLO:** trong tháng có 200 kỳ đến hạn và 198 kỳ đạt đúng hạn. Tính tỷ lệ và so với SLO 99,5%. Các kỳ khôi phục sau hạn có được tính lại là on time không?
13. **Partial publish:** đề xuất metadata tối thiểu khi consumer đồng ý sử dụng WEB và APP nhưng thiếu STORE, PARTNER, B2B, EXPORT; nêu lý do báo cáo doanh thu tài chính có thể không được phép làm như vậy.

### Đáp án tham khảo

- Hạn cho quyết định **09:00+07** với buffer 20 phút là **08:40+07 = 01:40 UTC** cùng ngày.
- APP publish **08:20**, trễ **5 phút** so hạn **08:15**; kết quả là **LATE_RECOVERED**, không phải ON_TIME.
- Tại **08:30**, trong 6 nguồn bắt buộc: **1 ON_TIME** (WEB), **1 LATE_RECOVERED** (APP), **4 MISSED_DEADLINE** (STORE, PARTNER, B2B, EXPORT).
- Nếu B2B publish đúng quy tắc lúc **08:12**, B2B chuyển thành **ON_TIME** ở mốc đánh giá 08:30; tuy nhiên sản phẩm vẫn thiếu STORE, PARTNER và EXPORT.
- PARTNER có lỗi hard rule nên bị chặn **ngay khi phát hiện**, không phải chờ deadline mới chặn công bố.
- EXPORT chưa có manifest nên **không thể kết luận nhận đủ sự kiện**, ngay cả khi raw đã có dữ liệu.
- Tỷ lệ **198/200 = 99%**, không đạt mục tiêu **99,5%**; các kỳ khôi phục sau hạn vẫn là vi phạm SLA.
- Với FINANCE_DAILY bắt buộc toàn bộ sáu nguồn, **không thể suy ra PRODUCT_READY từ một vài feed đã READY**.

## Ghi nhớ

**Thời hạn sẵn sàng phải xuất phát từ nhu cầu ra quyết định của người sử dụng dữ liệu**, sau đó được cụ thể hóa bằng **lịch nghiệp vụ, múi giờ, ngày dữ liệu, tập nguồn bắt buộc, các quality gate và mốc công bố**. Hãy đo **readiness** và **deadline outcome** như hai trục khác nhau: dữ liệu đến đúng hạn, đến muộn đã khôi phục, chưa tới hạn hay đã quá hạn mà vẫn chưa sử dụng được. Một pipeline đáng tin không chỉ chạy nhanh; nó phải **đủ, hợp lệ, chính xác, nhất quán, duy nhất, và sẵn sàng kịp thời** cho quyết định quan trọng.
