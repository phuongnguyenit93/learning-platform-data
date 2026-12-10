# Nhất quán theo thời gian và trình tự sự kiện nghiệp vụ

Trong một pipeline **DATA_QUALITY**, các dòng dữ liệu có thể đúng định dạng, không NULL và không trùng khóa nhưng vẫn tạo ra một lịch sử **không hợp lý**. Ví dụ, đơn hàng có thể được ghi nhận **SHIPPED trước PAID**, trạng thái **DELIVERED rồi quay lại CREATED**, hoặc sự kiện số thứ tự 3 xuất hiện trong kho trước sự kiện số 2. Các trường hợp này có nguyên nhân khác nhau: vi phạm trình tự nghiệp vụ, đồng hồ sai, nguồn gửi thiếu sự kiện hoặc chỉ đơn giản là **dữ liệu đến không đúng thứ tự**.

Bài học thuộc chương **Tính nhất quán** hướng dẫn kiểm tra hai lớp quan hệ: **trình tự trạng thái theo nghiệp vụ** và **tính nhất quán thời gian của các sự kiện**. Người học sẽ xác định thứ tự đáng tin cậy, mô hình hóa vòng đời đối tượng, phân biệt `event_at` với `ingested_at`, xử lý sự kiện đến muộn và lặp, tính chỉ số chất lượng, viết ví dụ **PostgreSQL/Java 17**, rồi thiết kế giám sát pipeline mà không kết luận sai chỉ vì thứ tự nhận dữ liệu khác thứ tự phát sinh.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **thứ tự nghiệp vụ**, **event time**, **ingestion time** và **processing time**.
2. Xây **máy trạng thái (state machine)** xác định các chuyển trạng thái được phép, trạng thái đầu/cuối và ngoại lệ hợp lệ.
3. Kiểm tra **thứ tự sự kiện, tính đơn điệu của timestamp, lỗ hổng sequence, trùng sự kiện và quan hệ thời gian liên nguồn**.
4. Giải thích vì sao **out-of-order arrival** không tự động là lỗi nhất quán dữ liệu.
5. Chấm **PASS / FAIL / UNKNOWN / NOT_APPLICABLE** theo mức độ đầy đủ của lịch sử, độ tin cậy của thứ tự và mốc đánh giá.
6. Dùng **PostgreSQL** với `LAG`, `COUNT ... FILTER` và quy tắc chuyển trạng thái; triển khai kiểm tra tương đương bằng **Java 17**.
7. Xây chính sách watermark, grace period, phiên bản kết quả và cơ chế xử lý lỗi phục vụ giám sát.

## 2. Nhất quán theo thời gian là gì?

**Tính nhất quán (consistency)** đánh giá việc các giá trị hoặc sự kiện có tuân theo **những quan hệ không mâu thuẫn với nhau** trong cùng một ngữ cảnh hay không. Với dữ liệu có lịch sử, các quan hệ thường phụ thuộc vào thời gian.

| Kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **Trạng thái tuần tự** | Chuyển từ trạng thái trước sang trạng thái sau có được phép? | `PAID → SHIPPED` hợp lệ; `CREATED → DELIVERED` không hợp lệ trong quy trình mẫu |
| **Thứ tự nhân quả** | Sự kiện phụ thuộc có xảy ra sau điều kiện tiên quyết? | Hoàn thành giao hàng phải sau thời điểm bàn giao vận chuyển |
| **Tính đơn điệu thời gian** | Timestamp có đi tiến theo thứ tự đáng tin cậy? | `event_at(seq=3) < event_at(seq=2)` cần kiểm tra |
| **Tính đầy đủ thứ tự** | Có thiếu hoặc trùng sequence trong một luồng đã đánh số? | Có seq 1 và 3 nhưng chưa có seq 2 |
| **Nhất quán liên nguồn** | Các nguồn có mô tả cùng sự kiện tại cùng thời điểm hiệu lực không? | Order service báo PAID, payment service báo FAILED ở cùng snapshot được căn chỉnh |
| **Duy trì ràng buộc dài hạn** | Đối tượng có tiến triển đúng điều kiện xuyên thời gian? | Đơn CANCELLED không được SHIPPED nếu không có sự kiện khôi phục được hợp đồng cho phép |

Không phải tất cả các kiểm tra trên đều thuộc một chỉ số chung. **Thiếu sự kiện** có thể là vấn đề **completeness**; **đến muộn** là **timeliness**; **trùng event_id** là **uniqueness**; **trạng thái hoặc timestamp vô lý so với các sự kiện khác** là kiểm tra **consistency**. Chúng có liên hệ nhưng phải đo riêng để tránh đếm lỗi sai nguyên nhân.

**Đúng trình tự không chứng minh đúng sự thật:** một chuỗi `CREATED → PAID → SHIPPED` hợp lệ về mặt logic vẫn có thể ghi sai số tiền thanh toán, địa chỉ người nhận hoặc thời điểm thực tế. Đánh giá **accuracy** vẫn cần nguồn chứng cứ đủ thẩm quyền.

## 3. Bốn mốc thời gian và một thứ tự nghiệp vụ

Một event streaming system thường có:

| Trường | Nghĩa | Có nên dùng để suy trình tự nghiệp vụ? |
|---|---|---|
| `event_at` | Thời điểm sự kiện nghiệp vụ được ghi nhận là xảy ra | Có thể dùng nếu đồng hồ nguồn đáng tin, đủ độ phân giải và theo định nghĩa nghiệp vụ |
| `ingested_at` | Thời điểm hệ thống nhận/nạp sự kiện | **Không** mặc định; sự kiện có thể đến lệch thứ tự |
| `processed_at` | Thời điểm một bước xử lý chạy hoặc lưu kết quả | Không; phụ thuộc tải, retry, backfill |
| `effective_at` | Thời điểm một trạng thái hoặc chính sách **có hiệu lực** | Quan trọng cho trạng thái lịch sử và tham chiếu hai trục thời gian |
| `event_seq` / `entity_version` | Số thứ tự do nguồn **có thẩm quyền** cấp trong phạm vi một đối tượng | Thường tốt để dựng thứ tự **nếu** tính duy nhất, tính liên tục và ý nghĩa đã được xác nhận |

**Thứ tự đến (arrival order) khác thứ tự xảy ra (business occurrence order).** Nếu `event_seq=3` đến lúc 09:07 còn `event_seq=2` đến lúc 09:10, sự kiện 3 xuất hiện trong kho trước sự kiện 2. Chỉ vì vậy **không thể kết luận** nghiệp vụ đã xảy ra ngược thứ tự.

Không phải mọi `event_seq` đều đáng tin. Một sequence từ Kafka partition có thể phản ánh **thứ tự của thông điệp trong partition**, không nhất thiết là số thứ tự vòng đời của đơn hàng; khi cùng đối tượng bị phân tán qua nhiều partition, không thể suy ra thứ tự toàn cục. Sequence của bài minh họa sau là **số thứ tự theo từng order_id do producer quản lý**, không phải offset Kafka.

### 3.1. Trường hợp hai event có cùng timestamp

Hai sự kiện có `event_at` bằng nhau không nhất thiết trùng hoặc sai: hệ thống nguồn có thể chỉ ghi độ chính xác đến giây, trong khi hai hành động phát sinh trong cùng một giây. Nếu hợp đồng yêu cầu timestamp **không giảm**, dùng `current_event_at >= previous_event_at`. Nếu yêu cầu **tăng nghiêm ngặt**, dùng `>`, nhưng phải chứng minh độ phân giải timestamp đủ để làm điều đó.

Không dùng `ORDER BY event_at` rồi mặc nhiên áp state machine khi có timestamp bằng nhau hoặc đồng hồ nguồn lệch. Phải có một **tie-breaker có ý nghĩa nghiệp vụ**; nếu thiếu, kết luận thứ tự có thể là **UNKNOWN**.

## 4. Mô hình hóa quy trình bằng máy trạng thái

Giả sử vòng đời **đơn hàng đơn giản** được thống nhất như sau:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: xác nhận thanh toán
    PAID --> SHIPPED: bàn giao vận chuyển
    SHIPPED --> DELIVERED: giao thành công
    DELIVERED --> [*]
~~~

Bảng chuyển trạng thái:

| Trạng thái trước | Trạng thái sau được phép | Một số chuyển trạng thái không hợp lệ theo quy trình mẫu |
|---|---|---|
| **CREATED** | PAID | SHIPPED, DELIVERED |
| **PAID** | SHIPPED | CREATED, DELIVERED |
| **SHIPPED** | DELIVERED | PAID, CREATED |
| **DELIVERED** | Không có trạng thái tiếp theo trong mô hình này | Trở về bất kỳ trạng thái nào |

**Đây là một mô hình học tập**, không phải quy tắc chung của thương mại điện tử. Hệ thống thật có thể cho phép `CREATED → CANCELLED`, `PAID → REFUNDED`, giao hàng nhiều phần, chuyển trả, mở lại đơn hoặc thao tác sửa sai. Nếu nghiệp vụ có những nhánh đó, catalog quy tắc phải mô tả rõ **loại đơn, kênh bán, phiên bản workflow, thời gian hiệu lực và điều kiện ngoại lệ**.

### 4.1. Điều kiện dành cho sự kiện đầu tiên

Nếu nguồn cam kết lưu **toàn bộ vòng đời** từ lúc tạo đơn, sự kiện đầu tiên của mỗi đơn phải là **CREATED** với `event_seq=1`. Nhưng nếu kho chỉ nhận dữ liệu từ khi đơn **PAID**, sự kiện đầu tiên quan sát được có thể là PAID mà không sai hợp đồng. Do đó:

- **Full-history contract:** thiếu CREATED hoặc sequence đầu tiên không bằng 1 là ứng viên lỗi completeness/ordering.
- **Partial-history contract:** chưa đủ chứng cứ để kiểm tra chuyển trạng thái từ trước mốc bắt đầu; kết quả tương ứng là UNKNOWN hoặc NOT_APPLICABLE.
- **Migration/backfill:** cần ghi mốc khởi tạo dữ liệu và nguồn lịch sử đã được nạp trước đó.

Không lấy quy tắc “phải bắt đầu từ CREATED” áp cho mọi nguồn mà không có thỏa thuận.

### 4.2. Idempotency và chuyển trạng thái lặp

Một hệ thống có thể phát lại sự kiện PAID với **cùng event_id** vì cơ chế *at-least-once delivery*. Hai bản tin cùng event_id **có thể là một sự kiện được gửi lại**; nên de-duplicate theo hợp đồng trước khi kiểm tra state machine. Nhưng hai sự kiện PAID có **event_id khác nhau** có thể là trùng nghiệp vụ hoặc hai giao dịch thanh toán riêng; cần xác minh `payment_attempt_id` và quy tắc. Không tự cho rằng mọi lần lặp trạng thái là lỗi hay hợp lệ.

## 5. Hợp đồng kiểm tra nhất quán theo thời gian

Ví dụ một **rule contract** cho luồng `order_events`:

| Thành phần | Định nghĩa minh họa |
|---|---|
| `rule_id / version` | `dq.orders.temporal_sequence.v1` |
| **Mục tiêu** | Phát hiện chuyển trạng thái hoặc timestamp đi ngược thứ tự nghiệp vụ |
| **Entity / grain** | Một sự kiện đơn hàng; sequence **theo order_id** |
| **Tập áp dụng** | Bản ghi có schema hợp lệ và thuộc workflow phiên bản v1 |
| **Canonical ordering** | `event_seq` do order service cấp, tăng từng đơn vị bắt đầu từ 1 |
| **State rule** | `CREATED→PAID`, `PAID→SHIPPED`, `SHIPPED→DELIVERED` |
| **Time rule** | `event_at` **không giảm** giữa các sự kiện kế nhau theo sequence |
| **Null / gap policy** | Thiếu sequence/timestamp hoặc có lỗ hổng chưa xử lý → UNKNOWN ở phép kiểm tra phụ thuộc |
| **Duplicate policy** | Bản ghi retry cùng event_id được xác định và khử theo policy trước khi chấm |
| **Evaluated at** | Snapshot/chốt theo watermark và `evaluated_at` có lưu phiên bản |
| **Output** | Transition PASS/FAIL/UNKNOWN, gap count, temporal regression count, arrival inversion count |
| **Owner / action** | Chủ quy trình đơn hàng xác nhận state machine; đội pipeline xử lý lệch thứ tự và thiếu sự kiện |

**Thứ tự đáng tin cậy là tiền đề.** Nếu không có sequence mà chỉ có `ingested_at`, không nên chấm chuyển trạng thái theo thứ tự nhận. Có thể tạm sắp theo event time nhưng phải công bố giả định đồng hồ và trường hợp tie; khi thiếu bằng chứng về thứ tự, kết quả là UNKNOWN.

## 6. Tách ba loại kiểm tra để không quy trách nhiệm sai

Giả sử hệ thống nhận các sự kiện của cùng một đơn:

- CREATED: `event_seq=1`, `event_at=09:00`.
- PAID: `event_seq=2`, `event_at=09:04`, **nhận lúc 09:10**.
- SHIPPED: `event_seq=3`, `event_at=09:06`, **nhận lúc 09:07**.

| Phép kiểm tra | Kết quả | Lý do |
|---|---|---|
| **State transition** | PASS | CREATED → PAID → SHIPPED đúng workflow |
| **Event-time monotonicity** | PASS | 09:00 ≤ 09:04 ≤ 09:06 |
| **Arrival-order inversion** | Có dấu hiệu đảo thứ tự | `seq=3` đến trước `seq=2` |
| **Timeliness** | Cần quy tắc SLA riêng | PAID mất 6 phút đến nơi; chỉ lỗi nếu vượt SLA tương ứng |

Nếu một chương trình duyệt event theo `ingested_at` và kết luận CREATED → SHIPPED là lỗi nghiệp vụ, nó đã **nhầm thứ tự dữ liệu đến với thứ tự nghiệp vụ**. Giải pháp là kiểm tra theo sequence sau khi đã đủ kỳ, hoặc dùng xử lý có **buffer/watermark**.

Nếu sự kiện SHIPPED có `event_at=08:59` nhưng sequence đứng sau CREATED lúc 09:00, khi đó có **mâu thuẫn giữa timestamp và thứ tự tin cậy**. Nguyên nhân có thể là đồng hồ sai, semantic timestamp khác nhau, hoặc producer gán sequence sai; cần điều tra, không tự sửa timestamp.

## 7. Bộ dữ liệu mẫu: bốn đơn, mười hai sự kiện

Để có thể kiểm chứng thủ công và bằng code, xét 12 sự kiện trong ngày **09/12/2026**, múi giờ **Asia/Ho_Chi_Minh (UTC+07)**. Mỗi order_id có sequence bắt đầu từ 1, tăng từng đơn vị và không bị trùng. Toàn bộ sự kiện đã được nạp trước thời điểm đánh giá **10/12/2026 02:00+07**.

| ID | order_id | seq | state | event_at (09/12) | ingested_at (09/12) |
|---|---|---:|---|---|---|
| A1 | O101 | 1 | CREATED | 09:00 | 09:01 |
| A2 | O101 | 2 | PAID | 09:05 | 09:06 |
| A3 | O101 | 3 | SHIPPED | 10:00 | 10:01 |
| A4 | O101 | 4 | DELIVERED | 11:00 | 11:02 |
| B1 | O102 | 1 | CREATED | 09:00 | 09:01 |
| B2 | O102 | 2 | SHIPPED | 09:10 | 09:11 |
| B3 | O102 | 3 | PAID | 09:12 | 09:13 |
| C1 | O103 | 1 | CREATED | 09:00 | 09:01 |
| C2 | O103 | 2 | PAID | 09:04 | **09:10** |
| C3 | O103 | 3 | SHIPPED | 09:06 | **09:07** |
| D1 | O104 | 1 | CREATED | 09:00 | 09:01 |
| D2 | O104 | 2 | PAID | **08:59** | 09:02 |

### 7.1. Đọc kết quả theo từng đơn

- **O101:** ba chuyển trạng thái hợp lệ; timestamp không giảm. **3/3** cặp kế nhau đạt cả hai quy tắc.
- **O102:** CREATED → SHIPPED và SHIPPED → PAID **không được phép** trong workflow mẫu; cả hai cặp vẫn có timestamp không giảm. **0/2** cặp đạt kết hợp.
- **O103:** hai chuyển trạng thái và timestamp đều hợp lệ theo `seq`; riêng `C3` đến pipeline **trước** `C2`. Đây là **đảo thứ tự nhận**, không phải lỗi state/time trong lịch sử chuẩn. **2/2** cặp đạt kết hợp.
- **O104:** CREATED → PAID hợp lệ về trạng thái, nhưng `event_at` của PAID **08:59** nhỏ hơn CREATED **09:00** dù seq=2. **0/1** cặp đạt kết hợp; cần điều tra đồng hồ/semantics.

### 7.2. Kết quả kiểm tra theo cặp sự kiện

Mỗi đơn có một sự kiện đầu tiên **không có tiền nhiệm**: không tính vào mẫu số **cặp chuyển trạng thái**, dù phải kiểm tra điều kiện đầu tiên riêng.

| Đơn | Cặp seq | State transition | Event time không giảm? | Đảo thứ tự nhận? | Cặp đạt cả hai? |
|---|---|---|---|---|---|
| O101 | 1→2 | PASS | PASS | Không | PASS |
| O101 | 2→3 | PASS | PASS | Không | PASS |
| O101 | 3→4 | PASS | PASS | Không | PASS |
| O102 | 1→2 | **FAIL** | PASS | Không | FAIL |
| O102 | 2→3 | **FAIL** | PASS | Không | FAIL |
| O103 | 1→2 | PASS | PASS | Không | PASS |
| O103 | 2→3 | PASS | PASS | **Có** | PASS |
| O104 | 1→2 | PASS | **FAIL** | Không | FAIL |

Tổng hợp:

| Chỉ số | Tử số | Mẫu số | Kết quả |
|---|---:|---:|---:|
| **State transition pass rate** | 6 | 8 | **75,00%** |
| **Event-time monotonicity pass rate** | 7 | 8 | **87,50%** |
| **Combined temporal consistency pass rate** (cả hai PASS) | 5 | 8 | **62,50%** |
| **Arrival inversion count** | 1 | 8 cặp | **1 cặp** (không mặc định là lỗi nghiệp vụ) |
| **First-event CREATED coverage** | 4 | 4 đơn | **100%** |

**Không lấy trung bình 75% và 87,5% để tạo tỷ lệ kết hợp**: các lỗi có thể chồng lắp. Phải chấm **từng cặp** và đếm chính xác cặp đạt cả hai điều kiện. Tỷ lệ kết hợp 62,50% ở đây là **5/8**.

Đơn vị đo cũng quan trọng: bảng trên đo **cặp sự kiện kế nhau**, không phải tỷ lệ đơn hàng hoàn toàn hợp lệ. Nếu tính tỷ lệ đơn có **mọi** chuyển trạng thái và timestamp đạt, chỉ **O101 và O103**, tức **2/4 = 50%**. Hai tỷ lệ trả lời hai câu hỏi nghiệp vụ khác nhau.

## 8. Thực hành PostgreSQL: kiểm tra thứ tự và trạng thái

Ví dụ dùng **PostgreSQL**, `timestamptz` có offset rõ ràng. Truy vấn giả định dữ liệu nguồn đã được:

1. Kiểm tra cấu trúc và enum state.
2. Khử sự kiện retry được xác minh cùng `event_id`.
3. Kiểm tra `event_seq` **duy nhất cho mỗi order_id** trước khi dùng hàm cửa sổ.
4. Xác định `event_seq` là thứ tự canonical được producer cam kết.

Nếu một trong các tiền đề này không đúng, phải chuyển các cặp bị ảnh hưởng sang **UNKNOWN** hoặc bước điều tra, không dùng kết quả SQL mẫu làm kết luận chắc chắn.

~~~sql
WITH events (
    event_id, order_id, event_seq, state, event_at, ingested_at
) AS (
    VALUES
        ('A1','O101',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('A2','O101',2,'PAID',
         TIMESTAMPTZ '2026-12-09 09:05+07', TIMESTAMPTZ '2026-12-09 09:06+07'),
        ('A3','O101',3,'SHIPPED',
         TIMESTAMPTZ '2026-12-09 10:00+07', TIMESTAMPTZ '2026-12-09 10:01+07'),
        ('A4','O101',4,'DELIVERED',
         TIMESTAMPTZ '2026-12-09 11:00+07', TIMESTAMPTZ '2026-12-09 11:02+07'),

        ('B1','O102',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('B2','O102',2,'SHIPPED',
         TIMESTAMPTZ '2026-12-09 09:10+07', TIMESTAMPTZ '2026-12-09 09:11+07'),
        ('B3','O102',3,'PAID',
         TIMESTAMPTZ '2026-12-09 09:12+07', TIMESTAMPTZ '2026-12-09 09:13+07'),

        ('C1','O103',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('C2','O103',2,'PAID',
         TIMESTAMPTZ '2026-12-09 09:04+07', TIMESTAMPTZ '2026-12-09 09:10+07'),
        ('C3','O103',3,'SHIPPED',
         TIMESTAMPTZ '2026-12-09 09:06+07', TIMESTAMPTZ '2026-12-09 09:07+07'),

        ('D1','O104',1,'CREATED',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:01+07'),
        ('D2','O104',2,'PAID',
         TIMESTAMPTZ '2026-12-09 08:59+07', TIMESTAMPTZ '2026-12-09 09:02+07')
),
ordered AS (
    SELECT
        *,
        LAG(event_seq)   OVER w AS previous_seq,
        LAG(state)       OVER w AS previous_state,
        LAG(event_at)    OVER w AS previous_event_at,
        LAG(ingested_at) OVER w AS previous_ingested_at
    FROM events
    WINDOW w AS (PARTITION BY order_id ORDER BY event_seq)
),
checks AS (
    SELECT
        event_id, order_id, event_seq, state,
        previous_seq, previous_state,
        CASE
            WHEN previous_seq IS NULL THEN NULL
            WHEN event_seq <> previous_seq + 1 THEN NULL
            WHEN (previous_state = 'CREATED' AND state = 'PAID')
              OR (previous_state = 'PAID' AND state = 'SHIPPED')
              OR (previous_state = 'SHIPPED' AND state = 'DELIVERED')
                THEN TRUE
            ELSE FALSE
        END AS state_ok,
        CASE
            WHEN previous_seq IS NULL THEN NULL
            WHEN event_seq <> previous_seq + 1
              OR previous_event_at IS NULL OR event_at IS NULL
                THEN NULL
            ELSE event_at >= previous_event_at
        END AS time_ok,
        CASE
            WHEN previous_seq IS NULL THEN NULL
            WHEN event_seq <> previous_seq + 1
              OR previous_ingested_at IS NULL OR ingested_at IS NULL
                THEN NULL
            ELSE ingested_at < previous_ingested_at
        END AS arrival_inverted
    FROM ordered
)
SELECT
    order_id, event_seq, previous_state, state,
    state_ok, time_ok, arrival_inverted,
    CASE
        WHEN previous_seq IS NULL THEN 'NOT_APPLICABLE'
        WHEN state_ok IS NULL OR time_ok IS NULL THEN 'UNKNOWN'
        WHEN state_ok AND time_ok THEN 'PASS'
        ELSE 'FAIL'
    END AS combined_outcome
FROM checks
ORDER BY order_id, event_seq;
~~~

Các dòng đầu tiên của mỗi đơn có `previous_seq IS NULL`, nên kết quả chuyển trạng thái là **NOT_APPLICABLE**, không phải PASS. Những dòng còn lại có kết quả:

| order_id | event_seq | state_ok | time_ok | arrival_inverted | combined_outcome |
|---|---:|---|---|---|---|
| O101 | 2 | true | true | false | PASS |
| O101 | 3 | true | true | false | PASS |
| O101 | 4 | true | true | false | PASS |
| O102 | 2 | false | true | false | FAIL |
| O102 | 3 | false | true | false | FAIL |
| O103 | 2 | true | true | false | PASS |
| O103 | 3 | true | true | **true** | PASS |
| O104 | 2 | true | **false** | false | FAIL |

### 8.1. Tổng hợp mẫu số và tỷ lệ

Giữ nguyên các CTE qua `checks`, rồi thay câu SELECT cuối bằng:

~~~sql
SELECT
    COUNT(*) AS all_events,
    COUNT(*) FILTER (WHERE previous_seq IS NOT NULL) AS transition_candidates,
    COUNT(*) FILTER (WHERE state_ok IS NOT NULL) AS state_eligible,
    COUNT(*) FILTER (WHERE state_ok IS TRUE) AS state_passed,
    COUNT(*) FILTER (WHERE time_ok IS NOT NULL) AS time_eligible,
    COUNT(*) FILTER (WHERE time_ok IS TRUE) AS time_passed,
    COUNT(*) FILTER (
        WHERE state_ok IS NOT NULL AND time_ok IS NOT NULL
    ) AS combined_eligible,
    COUNT(*) FILTER (
        WHERE state_ok IS TRUE AND time_ok IS TRUE
    ) AS combined_passed,
    COUNT(*) FILTER (
        WHERE arrival_inverted IS TRUE
    ) AS arrival_inversions,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE state_ok IS TRUE AND time_ok IS TRUE
        ) / NULLIF(COUNT(*) FILTER (
            WHERE state_ok IS NOT NULL AND time_ok IS NOT NULL
        ), 0), 2
    ) AS combined_pass_pct
FROM checks;
~~~

Kết quả mong đợi: `all_events=12`, `transition_candidates=8`, `state_eligible=8`, `state_passed=6`, `time_eligible=8`, `time_passed=7`, `combined_eligible=8`, `combined_passed=5`, `arrival_inversions=1`, `combined_pass_pct=62.50`.

**Quan trọng:** phép kiểm tra timestamp không tự nói sự kiện nào sai; nó nói **cặp sequence và timestamp mâu thuẫn** với hợp đồng. Khi điều tra O104, hãy kiểm tra đồng hồ máy tạo sự kiện, timezone khi parse, mốc `event_at` có thực sự là thời điểm nghiệp vụ hay chỉ giờ ghi log, và việc cấp sequence có đúng không.

### 8.2. Kiểm tra sequence trùng và thiếu trước khi dùng LAG

Nếu `event_seq` bị trùng trong cùng order_id, `ORDER BY event_seq` không tạo thứ tự duy nhất. Nên thực hiện kiểm tra riêng:

~~~sql
-- Thay "order_events" bằng bảng nguồn đã chuẩn hóa có snapshot.
SELECT
    order_id, event_seq, COUNT(*) AS occurrences
FROM order_events
GROUP BY order_id, event_seq
HAVING COUNT(*) > 1;
~~~

Đây là **ứng viên trùng sequence**; phải phân biệt retry hợp lệ cùng `event_id` với hai sự kiện khác nhau nhưng được gán cùng số thứ tự.

Để tìm lỗ hổng thứ tự trong dữ liệu đã loại retry và có sequence duy nhất:

~~~sql
WITH seq AS (
    SELECT
        order_id, event_seq,
        LAG(event_seq) OVER (
            PARTITION BY order_id ORDER BY event_seq
        ) AS prev_seq
    FROM order_events
)
SELECT
    order_id, prev_seq + 1 AS first_missing_seq,
    event_seq - 1 AS last_missing_seq
FROM seq
WHERE prev_seq IS NOT NULL
  AND event_seq > prev_seq + 1;
~~~

Một khoảng `seq=2..4` chưa quan sát được có thể do sự kiện chưa đến hoặc bị mất, **chưa phải** bằng chứng workflow sai. Nếu kiểm tra cặp `seq=1` và `seq=5` như hai sự kiện kế nhau, sẽ dễ báo lỗi chuyển trạng thái giả. Khi phát hiện gap, nên đánh dấu phần kết quả phụ thuộc là UNKNOWN, đồng thời đo **completeness của sequence** riêng.

Ngoài gap nội bộ, kiểm tra **sequence đầu** và **sequence cuối kỳ vọng** khi nguồn có hợp đồng. Nếu mới nhận seq 1,2,3 nhưng thực tế còn seq 4 chưa đến, kiểm tra gap nội bộ sẽ **không tìm được** seq 4; cần manifest, watermark, checkpoint hoặc trạng thái đóng luồng.

## 9. Thực hành Java 17: dựng thứ tự chuẩn, không tin arrival order

Mã Java 17 sau dùng cùng 12 sự kiện của mục 7. Dù danh sách chứa `C3` trước `C2` để mô phỏng thứ tự nhận, chương trình **sắp xếp theo event_seq được nguồn xác nhận** trước khi đánh giá trạng thái và thời gian. Đồng thời đếm các cặp có `ingested_at` bị đảo so với thứ tự sequence.

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class TemporalConsistencyExample {
    enum State { CREATED, PAID, SHIPPED, DELIVERED }
    record Event(
        String id, String orderId, int seq, State state,
        Instant eventAt, Instant ingestedAt
    ) {}

    static Instant at(String localWithOffset) {
        return OffsetDateTime.parse(localWithOffset).toInstant();
    }

    static Event event(
            String id, String orderId, int seq, State state,
            String eventTime, String ingestedTime) {
        return new Event(
            id, orderId, seq, state,
            at(eventTime), at(ingestedTime));
    }

    static boolean allowed(State prev, State current) {
        return (prev == State.CREATED && current == State.PAID)
            || (prev == State.PAID && current == State.SHIPPED)
            || (prev == State.SHIPPED && current == State.DELIVERED);
    }

    public static void main(String[] args) {
        List<Event> input = List.of(
            event("A1","O101",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            event("A2","O101",2,State.PAID,
                "2026-12-09T09:05:00+07:00", "2026-12-09T09:06:00+07:00"),
            event("A3","O101",3,State.SHIPPED,
                "2026-12-09T10:00:00+07:00", "2026-12-09T10:01:00+07:00"),
            event("A4","O101",4,State.DELIVERED,
                "2026-12-09T11:00:00+07:00", "2026-12-09T11:02:00+07:00"),

            event("B1","O102",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            event("B2","O102",2,State.SHIPPED,
                "2026-12-09T09:10:00+07:00", "2026-12-09T09:11:00+07:00"),
            event("B3","O102",3,State.PAID,
                "2026-12-09T09:12:00+07:00", "2026-12-09T09:13:00+07:00"),

            event("C1","O103",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            // C3 được liệt kê trước C2 như một luồng đến lệch thứ tự.
            event("C3","O103",3,State.SHIPPED,
                "2026-12-09T09:06:00+07:00", "2026-12-09T09:07:00+07:00"),
            event("C2","O103",2,State.PAID,
                "2026-12-09T09:04:00+07:00", "2026-12-09T09:10:00+07:00"),

            event("D1","O104",1,State.CREATED,
                "2026-12-09T09:00:00+07:00", "2026-12-09T09:01:00+07:00"),
            event("D2","O104",2,State.PAID,
                "2026-12-09T08:59:00+07:00", "2026-12-09T09:02:00+07:00")
        );

        Map<String, List<Event>> byOrder = input.stream().collect(
            Collectors.groupingBy(
                Event::orderId, TreeMap::new, Collectors.toList()));

        long transitionCandidates = 0;
        long statePassed = 0;
        long timePassed = 0;
        long combinedPassed = 0;
        long arrivalInversions = 0;
        long unknownPairs = 0;

        for (var entry : byOrder.entrySet()) {
            List<Event> history = new ArrayList<>(entry.getValue());
            history.sort(Comparator.comparingInt(Event::seq));

            // Mẫu yêu cầu lịch sử đầy đủ, seq bắt đầu từ 1.
            if (history.get(0).seq() != 1
                    || history.get(0).state() != State.CREATED) {
                System.out.println(entry.getKey()
                    + " FIRST_EVENT_NEEDS_REVIEW");
            }

            for (int i = 1; i < history.size(); i++) {
                Event prev = history.get(i - 1);
                Event current = history.get(i);
                transitionCandidates++;

                if (current.seq() != prev.seq() + 1
                        || prev.eventAt() == null
                        || current.eventAt() == null) {
                    unknownPairs++;
                    System.out.println(current.id()
                        + " UNKNOWN_SEQUENCE_OR_TIME");
                    continue;
                }

                boolean stateOk = allowed(prev.state(), current.state());
                boolean timeOk =
                    !current.eventAt().isBefore(prev.eventAt());
                boolean inverted =
                    current.ingestedAt() != null
                    && prev.ingestedAt() != null
                    && current.ingestedAt().isBefore(prev.ingestedAt());

                if (stateOk) statePassed++;
                if (timeOk) timePassed++;
                if (stateOk && timeOk) combinedPassed++;
                if (inverted) arrivalInversions++;

                System.out.printf(
                    "%s %s->%s state=%s time=%s arrival_inverted=%s%n",
                    current.id(), prev.state(), current.state(),
                    stateOk, timeOk, inverted);
            }
        }

        long eligible = transitionCandidates - unknownPairs;
        System.out.printf(
            "events=%d transition_candidates=%d eligible=%d "
            + "state_pass=%d time_pass=%d combined_pass=%d "
            + "arrival_inversions=%d unknown_pairs=%d%n",
            input.size(), transitionCandidates, eligible,
            statePassed, timePassed, combinedPassed,
            arrivalInversions, unknownPairs);
    }
}
~~~

Một phần đầu ra kiểm tra:

~~~text
B2 CREATED->SHIPPED state=false time=true arrival_inverted=false
B3 SHIPPED->PAID state=false time=true arrival_inverted=false
C3 PAID->SHIPPED state=true time=true arrival_inverted=true
D2 CREATED->PAID state=true time=false arrival_inverted=false
events=12 transition_candidates=8 eligible=8 state_pass=6 time_pass=7 combined_pass=5 arrival_inversions=1 unknown_pairs=0
~~~

**Giới hạn của ví dụ:** chương trình đã giả định sequence duy nhất; với dữ liệu thật, cần kiểm tra trùng `(order_id, event_seq)` và idempotency trước khi sort. Nếu state hoặc timestamp thiếu, các phép kiểm tra tương ứng phải có trạng thái UNKNOWN riêng thay vì làm giảm mọi mẫu số đồng loạt. Ngoài ra, việc tổng hợp nên lưu các `reason_code` như `INVALID_STATE_TRANSITION`, `EVENT_TIME_REGRESSION`, `SEQUENCE_GAP` và `ARRIVAL_INVERSION` để điều tra độc lập.

## 10. Watermark và thời hạn chờ: khi nào được chấm FINAL?

Trong streaming, sự kiện xảy ra lúc 09:00 có thể đến kho lúc 09:15. Nếu khi đồng hồ xử lý tới 09:05 mà chưa có bản ghi, việc kết luận **“không có sự kiện”** có thể quá sớm.

Một cơ chế phổ biến là sử dụng **event-time watermark** và **allowed lateness/grace period** theo hợp đồng:

- **Watermark** biểu thị tiến độ event time mà hệ thống cho rằng hầu hết sự kiện cũ đã đến; nó **không bảo đảm** không còn sự kiện muộn trong mọi mô hình.
- **Allowed lateness** là khoảng thời gian hệ thống tiếp tục tiếp nhận/cập nhật trạng thái sau mốc watermark hoặc cửa sổ tương ứng, tùy engine và cấu hình.
- **Finalization** là quyết định nghiệp vụ khi đủ điều kiện chốt kết quả; có thể dùng thêm manifest, checkpoint hoặc tín hiệu đóng luồng thay vì chỉ dựa vào watermark.

Ví dụ policy minh họa: lịch sử đơn được chấm **PROVISIONAL** khi chưa có dấu hoàn tất, và **FINAL** khi nhận manifest xác nhận mọi sequence đến số cuối đã được nạp hoặc sau thời hạn quy định kèm điều kiện nghiệp vụ. Nếu event seq=3 đến trước seq=2, bộ xử lý có thể giữ seq=3 trong buffer; khi seq=2 tới thì dựng lại chuỗi đúng.

### 10.1. Không đánh đồng lateness với lỗi consistency

Một sự kiện đến muộn có thể:

- Vẫn tạo trình tự nghiệp vụ **hợp lệ**.
- Vi phạm **timeliness SLA** vì trễ so với event time.
- Khiến kết quả **PROVISIONAL** ban đầu thay đổi nếu tính lại sau khi có thêm sự kiện.

Đây là ba vấn đề khác nhau. Chỉ số consistency nên dùng thứ tự chuẩn đã được xác minh; chỉ số timeliness dùng `ingested_at - event_at` theo SLA và chính sách đồng hồ. Nếu timestamp nạp sớm hơn event time do clock skew, cần cờ riêng thay vì tự coi độ trễ âm là đạt.

### 10.2. Khi sự kiện đến sau thời điểm chốt

Giả sử tại `evaluated_at=10:00`, đơn có seq 1 và 3 nhưng thiếu seq 2, nên một số kiểm tra là UNKNOWN. Lúc 10:10, seq 2 đến, hoàn thiện chuỗi. Có thể:

1. Lưu kết quả 10:00 là `PROVISIONAL/UNKNOWN`.
2. Tính lại trên snapshot có seq 2, xuất bản `RESTATED` hoặc `FINAL` mới có phiên bản.
3. Lưu tham chiếu `supersedes_result_id`, lý do dữ liệu đến muộn và các cặp kiểm tra đã thay đổi.

Không sửa ngầm giá trị lịch sử để tạo ảo giác rằng pipeline **chưa từng thiếu dữ liệu**.

## 11. Quan hệ thời gian phức tạp hơn một chuỗi trạng thái

Ngoài máy trạng thái đơn giản, nhiều nghiệp vụ cần quan hệ giữa **các loại sự kiện** hoặc **nhiều nguồn**.

### 11.1. Quan hệ tiên quyết giữa hai hệ thống

Ví dụ:

- **Warehouse** phát `PICKED` khi lấy hàng.
- **Carrier** phát `HANDOVER_ACCEPTED` khi nhận hàng.

Quy tắc có thể yêu cầu `PICKED` xảy ra **không sau** `HANDOVER_ACCEPTED` đối với cùng `shipment_id`, nhưng sự kiện từ carrier có thể đến pipeline trước sự kiện warehouse. Không chấm FAIL chỉ vì thứ tự đến.

Cần liên kết cùng **lần bàn giao** (`handover_id`), căn `event_at`, kiểm soát timezone, nguồn thời gian và grace period. Nếu không có sự kiện PICKED sau hạn đối soát, đây có thể là **missing predecessor** hoặc vi phạm nghiệp vụ; việc kết luận phụ thuộc vào cam kết tính đầy đủ của các nguồn.

### 11.2. Ràng buộc khoảng thời gian

Một số bài toán cần xét:

\[
t_{\text{created}} \le t_{\text{paid}} \le
t_{\text{shipped}} \le t_{\text{delivered}}
\]

Ngoài thứ tự, có thể có giới hạn:

\[
0 \le t_{\text{shipped}} - t_{\text{paid}}
\le 48\text{ giờ}
\]

Điều kiện `t_shipped >= t_paid` là ràng buộc **consistency/causal ordering**. Điều kiện `t_shipped - t_paid <= 48 giờ` có thể là SLA nghiệp vụ hoặc **timeliness**; cần ghi rõ chiều và mức độ lỗi. Nếu giờ source không cùng độ phân giải hoặc lệch đồng hồ, hợp đồng phải cho biết có cho phép dung sai hay yêu cầu điều tra.

### 11.3. Thực thể có nhiều nhánh song song

Đơn hàng có nhiều kiện; một kiện giao thành công không có nghĩa **toàn đơn** đã DELIVERED. Không thể dùng một state machine tuyến tính cho mọi hệ thống. Cần xác định:

- Grain: đơn hàng, kiện hàng hay dòng hàng?
- Quan hệ song song: tất cả kiện phải giao trước khi đơn hoàn thành?
- Trạng thái tổng hợp: được tính từ nguồn nào, tại mốc nào?
- Quy tắc chốt: cho phép kiện bị trả lại hay giao từng phần không?

Một quy tắc không phản ánh workflow thật có thể tạo hàng loạt **false positive**, làm giảm giá trị giám sát.

## 12. Thiết kế kết quả, chỉ số và ngưỡng giám sát

Nên lưu kết quả **theo từng cặp hoặc từng điều kiện**, không chỉ một nhãn “order_invalid”:

| Trường | Ý nghĩa |
|---|---|
| `run_id, rule_id, rule_version, workflow_version` | Phiên bản kiểm tra và máy trạng thái |
| `order_id, event_id, previous_event_id` | Thực thể và cặp đang được chấm |
| `event_seq, previous_seq, sequence_source` | Thứ tự được tin cậy và nguồn cấp |
| `event_at, ingested_at, evaluated_at` | Thời gian nghiệp vụ, thời gian nhận và mốc đánh giá |
| `event_snapshot_id, watermark, window_start/end` | Khả năng tái lập và trạng thái dữ liệu |
| `outcome, reason_code, evidence_ref` | PASS/FAIL/UNKNOWN/N/A và bằng chứng |
| `finalization_status, result_version` | PROVISIONAL/FINAL/RESTATED |
| `owner, severity, remediation_status` | Người phụ trách và tiến độ xử lý |

Các chỉ số nên tách:

| Chỉ số | Công thức gợi ý | Cách diễn giải |
|---|---|---|
| **Transition validity rate** | Số cặp có chuyển trạng thái hợp lệ / số cặp đủ điều kiện chấm | Đo logic state machine |
| **Event-time monotonicity rate** | Số cặp không giảm timestamp / số cặp đủ điều kiện chấm | Đo quan hệ timestamp với canonical order |
| **Combined sequence consistency rate** | Số cặp đạt cả hai / số cặp đủ điều kiện chấm cả hai | Không được tính bằng trung bình các tỷ lệ con |
| **Sequence gap count** | Số vị trí hoặc đoạn sequence còn thiếu | Liên quan completeness; có thể tính theo đối tượng |
| **Duplicate event count** | Số event_id hoặc sequence trùng theo hợp đồng | Liên quan uniqueness |
| **Arrival inversion count** | Số cặp sequence có ingestion time đảo chiều | Chỉ số vận hành streaming; chưa tự là FAIL nghiệp vụ |
| **Verified first-event rate** | Số thực thể bắt đầu đúng trạng thái / số thực thể có đầy đủ lịch sử bắt đầu | Phụ thuộc full-history contract |
| **Evaluation coverage** | PASS+FAIL / (PASS+FAIL+UNKNOWN) | Cho biết bao nhiêu cặp thực sự chấm được |

Ngưỡng có thể là: **bất kỳ chuyển trạng thái không được phép trong giao dịch thanh toán** → cảnh báo nghiêm trọng; **arrival inversion** tăng cao → điều tra vận hành; **UNKNOWN do gap sequence** kéo dài vượt thời hạn → ưu tiên truy tìm sự kiện thiếu. Ngưỡng cần do chủ dữ liệu thống nhất theo rủi ro, không mặc định mọi cảnh báo đều phải dừng toàn pipeline.

**Đừng đo 100% consistency chỉ từ những cặp đã chấm khi còn nhiều UNKNOWN.** Một nhóm có 50/50 cặp đã xác minh đạt nhưng 950 cặp chưa thể kiểm tra chỉ có pass rate 100% **trong nhóm đã chấm**, còn coverage = 50/1.000 = **5%**. Cần công bố cả hai.

## 13. Xử lý bản ghi lỗi và điều tra nguyên nhân

| Phát hiện | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| `INVALID_STATE_TRANSITION` | Producer bỏ bước nghiệp vụ, dùng workflow cũ, mapping sai trạng thái | Kiểm tra chính sách state machine và chuỗi nguồn; cách ly quyết định nhạy cảm |
| `EVENT_TIME_REGRESSION` | Clock skew, timestamp sai timezone, event_at dùng nghĩa khác, gán sequence sai | Đối chiếu log nguồn, clock sync, contract thời gian |
| `SEQUENCE_GAP` | Thiếu event, đến muộn, lọc sai hoặc phân vùng stream không đồng bộ | Tra manifest/checkpoint, buffer, backfill, UNKNOWN trước chốt |
| `DUPLICATE_EVENT_ID` | Retry, consumer xử lý lặp, producer gửi lại | Dùng idempotency, phân biệt bản sao với sự kiện mới |
| `ARRIVAL_INVERSION` | Network jitter, partition khác nhau, retry, xử lý bất đồng bộ | Reorder theo nguồn tin cậy; giám sát độ trễ, không tự báo lỗi nghiệp vụ |
| `STATE_REFERENCE_CONFLICT` | Hai hệ thống có trạng thái khác nhau tại cùng mốc | Căn valid time/as-of, kiểm tra nguồn có thẩm quyền và SLA đồng bộ |
| `UNKNOWN_WORKFLOW_VERSION` | Producer triển khai quy trình mới nhưng rule cũ | Phiên bản hóa quy tắc, tạm dừng kết luận phụ thuộc |

Một luồng xử lý có kiểm soát:

~~~mermaid
flowchart TD
    A["Raw events và metadata"] --> B["Kiểm tra schema, ID, state, seq"]
    B --> C{"Đủ và không trùng sequence?"}
    C -- "Không" --> D["UNKNOWN / truy gap, dedup và chờ thêm dữ liệu"]
    C -- "Có" --> E["Sắp theo canonical order"]
    E --> F["Kiểm tra máy trạng thái và timestamp"]
    F --> G{"Có vi phạm?"}
    G -- "Có" --> H["FAIL / reason code / quarantine hoặc review"]
    G -- "Không" --> I["PASS có chứng cứ"]
    D --> J["Lưu kết quả + metrics theo snapshot"]
    H --> J
    I --> J
    J --> K["Theo dõi watermark, late events, bản phát hành lại"]
~~~

Khi sửa dữ liệu, **không tự đổi SHIPPED thành PAID** chỉ để làm chuỗi đạt. Nếu nguồn thật đã giao hàng khi chưa thanh toán, đây là sự cố nghiệp vụ cần xử lý. Nếu nguồn chỉ gửi thiếu sự kiện PAID, cần phục hồi event gốc hoặc bổ sung một **correction event** đã được phê duyệt với provenance, tránh tạo lịch sử giả.

## 14. Các sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách xử lý |
|---|---|---|
| Sắp theo `ingested_at` để chấm vòng đời | Dữ liệu đến lệch thứ tự | Dùng canonical order và buffer/watermark |
| Sắp theo `event_at` bất kể nguồn | Timestamp có thể bằng nhau, lệch đồng hồ hoặc không cùng semantics | Xác thực timestamp, dùng sequence/phiên bản có thẩm quyền |
| `LAG` bỏ qua lỗ hổng sequence | Ghép hai event không thực sự kế nhau | Kiểm tra `seq = prev_seq + 1`; gap → UNKNOWN |
| Đánh dấu mọi event nhận muộn là state FAIL | Đến muộn chủ yếu liên quan timeliness | Đo timeliness và consistency riêng |
| Chỉ đo state machine mà bỏ qua timestamp | Có thể PAID có event time trước CREATED | Kiểm tra cả trạng thái và time monotonicity |
| Đếm sự kiện đầu tiên là transition PASS | Không có cặp để chuyển trạng thái | NOT_APPLICABLE; kiểm tra quy tắc first-event riêng |
| Gán seq toàn cục cho nhiều đơn là trình tự từng đơn | Thứ tự business phụ thuộc entity | Chia `PARTITION BY order_id` và xác minh contract |
| Cho phép PAID → PAID chỉ vì cùng trạng thái | Có thể retry hợp lệ hoặc thanh toán trùng thật | Kiểm tra event_id/idempotency và quy trình trước |
| Coi số lỗi = 0 khi còn nhiều UNKNOWN | Thiếu event hoặc chưa đủ watermark | Báo độ phủ, số gap và trạng thái FINAL |
| Thay đổi quy tắc giữa các kỳ mà không ghi phiên bản | Kết quả lịch sử mất khả năng so sánh | Workflow/rule version, source snapshot, result version |
| Tự sửa event_at để đạt ràng buộc | Làm mất sự thật và provenance | Điều tra, correction event có phê duyệt |

## 15. Bài tập thực hành

Một luồng vận chuyển có state machine đơn giản:

`REGISTERED → PICKED_UP → IN_TRANSIT → DELIVERED`.

Nguồn cam kết cấp **sequence theo từng shipment_id bắt đầu từ 1**, không nhảy số khi có đủ lịch sử. Kiểm tra **timestamp không giảm** theo sequence. Mọi event có `event_at` và `ingested_at` theo giờ Việt Nam; khoảng đánh giá đã đủ thời gian chờ.

| Event | shipment_id | seq | state | event_at | ingested_at |
|---|---|---:|---|---|---|
| S1 | PK1 | 1 | REGISTERED | 08:00 | 08:01 |
| S2 | PK1 | 2 | PICKED_UP | 08:15 | 08:20 |
| S3 | PK1 | 3 | IN_TRANSIT | 08:30 | 08:18 |
| S4 | PK1 | 4 | DELIVERED | 09:00 | 09:02 |
| S5 | PK2 | 1 | REGISTERED | 08:00 | 08:01 |
| S6 | PK2 | 3 | IN_TRANSIT | 08:20 | 08:22 |
| S7 | PK3 | 1 | REGISTERED | 10:00 | 10:01 |
| S8 | PK3 | 2 | DELIVERED | 10:30 | 10:31 |
| S9 | PK4 | 1 | REGISTERED | 11:00 | 11:01 |
| S10 | PK4 | 2 | PICKED_UP | **10:58** | 11:02 |

**Câu hỏi**

1. Với PK1, chuyển trạng thái và event time có hợp lệ không? Sự kiện nào đến lệch thứ tự?
2. Với PK2, có thể dùng `REGISTERED → IN_TRANSIT` để kết luận vi phạm state machine ngay không? Vì sao?
3. Với PK3, kết luận về `REGISTERED → DELIVERED` là gì?
4. Với PK4, điều gì đúng và điều gì sai giữa trạng thái và thời gian?
5. Nếu dữ liệu PK2 được chấm lần đầu trước khi `seq=2` đến, cần đánh dấu trạng thái nào và điều kiện nào cho phép chốt FINAL?
6. Nếu hệ thống lấy `MAX(event_at)` làm trạng thái gần nhất, có thể mắc lỗi gì?
7. Hãy định nghĩa tử số/mẫu số cho **tỷ lệ chuyển trạng thái hợp lệ**, **tỷ lệ timestamp không giảm**, **tỷ lệ kết hợp** và **độ phủ**.
8. Gợi ý các `reason_code` và ít nhất tám metadata cần lưu để có thể điều tra, chạy lại sau backfill.

### Đáp án gợi ý

1. PK1 có ba cặp chuyển trạng thái hợp lệ; event time tăng dần. `S3` (seq=3) được nhận lúc **08:18**, trước `S2` (seq=2, nhận 08:20), nên có **arrival inversion**. Nó không làm state transition sai.
2. **Chưa được kết luận FAIL**: seq=2 bị thiếu nên cặp seq=1→3 **không phải hai sự kiện kế nhau**. Ghi `SEQUENCE_GAP/UNKNOWN`, tìm hoặc chờ sự kiện cần thiết.
3. PK3 có một cặp kế nhau seq=1→2 nhưng `REGISTERED → DELIVERED` không được phép; **FAIL của state transition**.
4. PK4 có `REGISTERED → PICKED_UP` hợp lệ về state; `event_at` giảm từ 11:00 xuống 10:58 nên **FAIL của time monotonicity**.
5. Giữ trạng thái **PROVISIONAL/UNKNOWN** cho cặp liên quan. Chốt FINAL chỉ khi nguồn đủ chứng cứ (manifest/checkpoint/watermark và chính sách), đồng thời lưu snapshot/as-of; nếu seq=2 đến sau, phát hành kết quả phiên bản mới.
6. Một sự kiện timestamp sai hoặc đến muộn có thể khiến lựa chọn “trạng thái mới nhất” không đúng canonical sequence; có thể bỏ qua sự kiện có seq cao hơn nhưng timestamp cũ hơn.
7. Chỉ tính các **cặp kề nhau và đủ bằng chứng**; các cặp gap thuộc UNKNOWN. Pass rate = số cặp PASS/số cặp PASS+FAIL; coverage = số cặp chấm được/(cặp chấm được + cặp UNKNOWN) theo hợp đồng; cặp đầu mỗi đối tượng NOT_APPLICABLE.
8. `INVALID_STATE_TRANSITION`, `EVENT_TIME_REGRESSION`, `SEQUENCE_GAP`, `ARRIVAL_INVERSION`, `DUPLICATE_EVENT_ID`; metadata gồm `event_id`, `shipment_id`, `event_seq`, `event_at`, `ingested_at`, `evaluated_at`, `source_system`, `schema_version`, `workflow_version`, `rule_version`, `snapshot_id`, `watermark`, `outcome`, `reason_code`, `result_version`.

## 16. Ghi nhớ

- **Trình tự nghiệp vụ** phải dựa trên thứ tự được xác nhận, không phải thứ tự event được nạp vào hệ thống.
- **Máy trạng thái** kiểm tra chuyển đổi hợp lệ; **tính đơn điệu event time** kiểm tra quan hệ timestamp. Hai phép đo có thể cho kết quả khác nhau.
- Sự kiện đến **muộn hoặc lệch thứ tự** thường là vấn đề vận hành/timeliness; chỉ kết luận lỗi consistency sau khi đã dựng đúng thứ tự và có đủ chứng cứ.
- Lỗ hổng sequence, timestamp thiếu hoặc thiếu lịch sử làm một số phép kiểm tra **UNKNOWN**; không được chấm PASS/FAIL giả.
- Với PostgreSQL dùng `LAG` **sau khi kiểm tra khóa thứ tự**, với Java dùng danh sách per-entity và sort theo sequence; cả hai cần hợp đồng workflow và thời gian chung.
- Lưu **số cặp chấm được, số lỗi, coverage, watermark, as-of snapshot và rule version** để tái lập kiểm tra và cải thiện pipeline.

Trong **DATA_QUALITY**, kiểm soát nhất quán theo thời gian và trình tự sự kiện giúp phát hiện lịch sử vô lý mà kiểm tra kiểu dữ liệu hoặc định dạng không nhìn thấy được. Khi kết hợp kiểm tra state machine, thời gian, completeness/uniqueness của luồng sự kiện và chiến lược xử lý late arrival, đội dữ liệu có thể phân biệt lỗi nghiệp vụ thật với bất thường do vận chuyển thông điệp, từ đó xử lý bản ghi lỗi và giám sát chất lượng theo cách có thể giải thích, kiểm chứng và tái lập.
