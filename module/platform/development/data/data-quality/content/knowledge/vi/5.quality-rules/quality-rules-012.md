# Thiết kế cửa kiểm soát chất lượng (quality gate)

## Mục tiêu bài học

Trong module **DATA_QUALITY**, một pipeline chạy xong về mặt kỹ thuật chưa bảo đảm dữ liệu đủ tin cậy để phục vụ báo cáo, ứng dụng hoặc mô hình phân tích. Dữ liệu có thể thiếu, không hợp lệ, không chính xác, mâu thuẫn giữa các nguồn, trùng lặp hoặc đến muộn. **Quality gate (cửa kiểm soát chất lượng)** là điểm quyết định dựa trên các phép đo và quy tắc đã định nghĩa: dữ liệu được phép đi tiếp, được đi tiếp kèm cảnh báo, phải chờ đủ bằng chứng, hay bị chặn để xử lý.

Bài học thuộc chương **Quy tắc chất lượng** hướng dẫn xây dựng gate có thể giải thích, kiểm toán và vận hành bằng SQL/Java. Sau bài học, người học có thể:

1. Xác định mục tiêu, phạm vi và nơi đặt quality gate trong pipeline.
2. Chuyển sáu chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** thành luật, metric và tiêu chí quyết định rõ ràng.
3. Phân biệt **lỗi bắt buộc chặn**, **cảnh báo**, **bất thường cần điều tra** và **trạng thái chưa đủ bằng chứng**.
4. Xây dựng tập dữ liệu kiểm thử, tính số đo bằng PostgreSQL, đánh giá policy bằng Java.
5. Thiết kế cơ chế cách ly, replay, đối soát, quản lý ngoại lệ và công bố dữ liệu an toàn.
6. Tránh các sai sót như gate báo PASS trên bảng rỗng, che lỗi bằng điểm số trung bình hoặc dùng sai mẫu số.

## 1. Quality gate là gì và quyết định điều gì?

Một **quality gate** kết hợp **bằng chứng đo được** và **chính sách chấp nhận dữ liệu** tại một ranh giới xử lý. Đầu vào gồm hồ sơ dữ liệu (profiling), kết quả kiểm tra quy tắc, đối soát nguồn và ngữ cảnh thời gian; đầu ra là quyết định có lý do và hành động tiếp theo.

Ví dụ, với bảng đơn hàng:

- Một dòng thiếu mã đơn hoặc có số tiền âm trong loại đơn thu tiền: **không được đưa vào bảng dữ liệu đáng tin**.
- Bảng raw có đủ số dòng theo manifest nhưng hai dòng cùng `order_id`: **vẫn có nguy cơ tính trùng doanh thu**.
- Số tiền đơn hàng hợp lệ về định dạng nhưng khác sổ thanh toán: **phải đối soát trước khi công bố tài chính**.
- Sự kiện đến sau 30 phút: có thể **cảnh báo và tính lại cửa sổ** theo chính sách, không mặc nhiên xóa dữ liệu.
- Manifest nguồn chưa chốt hoặc job kiểm tra chưa chạy: **chưa đủ bằng chứng để PASS**.

### 1.1. Trạng thái và hành động

| Trạng thái | Ý nghĩa | Hành động minh họa |
| --- | --- | --- |
| **PASS** | Có đủ bằng chứng, mọi điều kiện bắt buộc và SLA được đáp ứng. | Cho phép chuyển dữ liệu qua ranh giới đã định. |
| **WARN** | Điều kiện chặn đều đạt, nhưng có cảnh báo nằm trong giới hạn được chấp thuận. | Có thể đi tiếp theo policy, đồng thời ghi cảnh báo, giám sát và xử lý. |
| **BLOCK** | Có vi phạm nghiêm trọng, thiếu dữ liệu đã đến hạn hoặc vượt ngưỡng bắt buộc. | Không công bố phần bị chặn; giữ bằng chứng và kích hoạt khắc phục. |
| **HOLD / PENDING** | Dữ liệu hoặc phép đo chưa hoàn tất, chưa đến thời điểm chốt hoặc thiếu bằng chứng. | Chờ manifest/kiểm tra/đối soát; đến hạn thì chuyển sang cảnh báo hoặc BLOCK theo policy. |

**HOLD không phải PASS**. Một job dừng trước bước đối soát không được coi là dữ liệu đạt chuẩn chỉ vì chưa ghi nhận lỗi. Trong thực tế có thể có nhiều trạng thái nội bộ (ví dụ `EVALUATING`, `TIMEOUT`, `ERROR`), nhưng việc **cho phép công bố** phải luôn dựa trên kết quả gate hợp lệ.

### 1.2. Cần đặt gate ở đâu?

~~~mermaid
flowchart TD
    S["Nguồn dữ liệu + contract + manifest"] --> I["Ingest: lưu raw và metadata"]
    I --> G1{"Gate 1: schema / trường bắt buộc"}
    G1 -->|đạt| T["Transform / chuẩn hóa"]
    G1 -->|lỗi| Q["Quarantine + bằng chứng"]
    T --> G2{"Gate 2: khóa / quan hệ / số lượng"}
    G2 -->|đạt| R["Đối soát nguồn thẩm quyền"]
    G2 -->|lỗi| Q
    R --> G3{"Gate 3: tính chính xác / SLA / hoàn tất"}
    G3 -->|PASS hoặc WARN được phép| P["Publish atomic tới dữ liệu tin cậy"]
    G3 -->|BLOCK hoặc HOLD| Q
    Q --> F["Điều tra, sửa, replay, kiểm tra lại"]
    F --> G2
    G1 --> M["Metric store / giám sát"]
    G2 --> M
    G3 --> M
~~~

Có thể triển khai nhiều gate với trách nhiệm khác nhau:

- **Gate tại ingest:** phát hiện thay đổi schema, trường thiếu, payload sai hoặc lỗi giải mã; giữ raw để truy vết.
- **Gate trước curated:** kiểm tra khóa, tính duy nhất, quan hệ tham chiếu, phân vùng và số lượng theo nguồn.
- **Gate trước publish:** đối soát giá trị có thẩm quyền, đánh giá SLA, tổng hợp chính sách và quyết định công bố.
- **Gate sau publish:** theo dõi độ mới, sai lệch phát sinh muộn và phát tín hiệu yêu cầu sửa/tính lại nếu cần. Đây là cơ chế giám sát sau công bố, không thay thế gate trước publish.

Một đơn vị triển khai cụ thể phải chọn **đơn vị chặn**: dòng, nhóm nghiệp vụ, phân vùng/ngày, bảng, batch hoặc toàn bộ pipeline. Chặn toàn batch khi chỉ một dòng bị thiếu trường mô tả có thể quá nghiêm; cho phép công bố một phần trong báo cáo doanh thu bắt buộc đủ giao dịch lại có thể gây sai kết quả. Chính sách này do **mục đích sử dụng và data owner** quyết định.

## 2. Thiết kế hợp đồng chất lượng trước khi viết câu lệnh

Một gate có thể kiểm toán khi policy trả lời được các câu hỏi sau:

| Thuộc tính | Câu hỏi | Ví dụ cho đơn hàng |
| --- | --- | --- |
| **Consumer và mức rủi ro** | Dữ liệu phục vụ ai, sai lệch gây hậu quả gì? | Báo cáo doanh thu chốt ngày cần đối soát nghiêm ngặt. |
| **Scope và grain** | Đếm sự kiện nhận vào, bản ghi hiện hành hay giao dịch duy nhất? | Một dòng raw là một lần nhận; `order_id` là khóa đơn. |
| **Thời gian** | Partition theo ngày nào, múi giờ nào, khi nào chốt? | Ngày sự kiện UTC; chỉ đánh giá cuối khi manifest đã finalized. |
| **Rule set/version** | Luật cụ thể nào đang có hiệu lực? | `AMOUNT_POSITIVE@v1`, `UNIQUE_ORDER@v1`. |
| **Chỉ số** | Tử số và mẫu số của từng metric là gì? | `hard_failed_rows / checked_rows`. |
| **Ngưỡng/severity** | Bao nhiêu lỗi thì BLOCK hoặc WARN? | Lỗi mã đơn và tiền của đơn thu tiền phải bằng 0. |
| **Bằng chứng bắt buộc** | Kiểm tra nào phải có kết quả, từ snapshot nào? | Source manifest, đối soát ledger, batch ID. |
| **Hành động và chủ sở hữu** | Ai điều tra, có cho partial publish không? | Data steward duyệt ngoại lệ; nhóm pipeline thực hiện replay. |
| **Thời hạn/ngoại lệ** | Bao lâu chờ dữ liệu đến muộn, ai được cấp waiver? | HOLD đến deadline; ngoại lệ có thời hạn và phạm vi. |

### 2.1. Liên hệ sáu chiều chất lượng với quality gate

| Chiều | Metric/luật minh họa | Điều kiện gate cần chú ý |
| --- | --- | --- |
| **Đầy đủ (completeness)** | Số dòng thiếu trường bắt buộc; số sự kiện/partition thiếu so với manifest | Kiểm tra **cả giá trị và tập dữ liệu kỳ vọng**; 0 giá trị `NULL` không chứng minh nhận đủ nguồn. |
| **Hợp lệ (validity)** | Giá trị tiền dương, trạng thái thuộc miền, sự kiện có timestamp hợp lệ | Gắn điều kiện theo loại giao dịch; đừng áp luật “tiền dương” cho mọi giao dịch hoàn tiền. |
| **Chính xác (accuracy)** | Số tiền khớp ledger đã xác minh tại cùng kỳ | Phân biệt `MATCH`, `MISMATCH` và `UNMATCHED`; ghi coverage của phép đối soát. |
| **Nhất quán (consistency)** | `customer_id` tồn tại trong danh mục; trạng thái trùng khớp giữa các hệ thống | Snapshot và độ trễ đồng bộ phải được thống nhất trước khi kết luận. |
| **Duy nhất (uniqueness)** | Số nhóm mã đơn trùng, số dòng trùng dư | Chọn khóa đúng grain. Với CDC, nhiều version của một `order_id` có thể hợp lệ. |
| **Kịp thời (timeliness)** | Số sự kiện đến sau SLA, p95 latency, freshness của bảng công bố | Khác biệt giữa độ trễ sự kiện và độ mới của đích; chỉ chốt theo watermark/deadline. |

**Không gộp mọi chiều thành một điểm duy nhất để quyết định công bố.** Ví dụ các chiều đạt 99–100% nhưng đối soát tiền chỉ đúng 80% thì dữ liệu tài chính vẫn phải bị chặn theo chính sách bắt buộc. Có thể dùng điểm tổng hợp cho dashboard, nhưng các **hard gate** phải có quyền ưu tiên độc lập.

## 3. Phân loại quy tắc, severity và ngưỡng

### 3.1. Hard rule, warning và kiểm tra quan sát

- **Hard rule (BLOCK):** vi phạm trực tiếp điều kiện bắt buộc của consumer. Ví dụ thiếu khóa đơn, số tiền không hợp lệ, bản ghi trùng không được giải thích bởi phiên bản, sai ledger hoặc thiếu phân vùng đã đến hạn.
- **Warning rule (WARN):** rủi ro có thể chấp nhận trong policy. Ví dụ sự kiện đến muộn hơn 30 phút nhưng pipeline hỗ trợ backfill, hoặc tỷ lệ `NULL` ở trường tùy chọn tăng nhẹ.
- **Observe/Investigate:** số lượng giảm 40%, phân bố khách hàng thay đổi hoặc giá trị đơn tăng đột biến chưa chứng minh lỗi. Cần so với lịch hoạt động, mùa vụ và nguồn xác minh trước khi nâng severity.

Threshold nên mô tả **giới hạn tuyệt đối**, **tỷ lệ** và **cửa sổ thời gian** rõ ràng. Ví dụ:

| Rule | Ngưỡng minh họa | Chỉ số và mẫu số | Quyết định |
| --- | --- | --- | --- |
| `ORDER_ID_REQUIRED` | 0 lỗi | Số dòng thiếu mã / dòng thuộc phạm vi đơn hàng | Có lỗi → BLOCK dòng hoặc batch theo policy. |
| `AMOUNT_POSITIVE` | 0 lỗi ở đơn thu tiền | Số dòng không dương/thiếu tiền / dòng thuộc phạm vi | Có lỗi → BLOCK. |
| `UNIQUE_ORDER` | 0 nhóm khóa trùng ngoài CDC hợp lệ | Số khóa trùng theo tập/batch đã chốt | Có lỗi → BLOCK. |
| `SOURCE_COVERAGE` | Số sự kiện đích khớp manifest nguồn | Dòng đích / số sự kiện nguồn theo cùng grain | Không khớp khi đã chốt → BLOCK. |
| `LEDGER_MATCH` | 100% dòng thanh toán đủ điều kiện khớp tiền | Số khớp / số có nguồn đối soát; phải kiểm tra unmatched riêng | Có sai tiền hoặc thiếu đối soát quá hạn → BLOCK. |
| `LATE_ARRIVAL` | Cảnh báo khi có sự kiện trễ trên 30 phút | Dòng trễ / dòng đủ timestamp | Có trễ → WARN trong ví dụ; có thể BLOCK nếu SLA bắt buộc. |
| `VOLUME_DRIFT` | Cảnh báo khi lệch trên 30% với baseline tương đương | Độ lệch so với số kỳ vọng | Điều tra trước khi kết luận lỗi. |

Ngưỡng ở đây **chỉ là ví dụ học tập**, không phải SLA áp dụng chung. Với nhóm có vài dòng, một dòng thay đổi có thể tạo tỷ lệ dao động lớn; nên kết hợp điều kiện **số lượng tuyệt đối**, lịch sử và minimum sample size.

### 3.2. Phép tổng hợp quyết định

Có thể hình dung:

\[
\operatorname{Gate} =
\begin{cases}
\mathrm{HOLD} & \text{thiếu bằng chứng bắt buộc hoặc kỳ chưa chốt},\\
\mathrm{BLOCK} & \text{có lỗi hard rule vượt ngưỡng},\\
\mathrm{WARN} & \text{hard rules đạt nhưng có cảnh báo được phép},\\
\mathrm{PASS} & \text{đầy đủ bằng chứng, không có vi phạm}.
\end{cases}
\]

Thứ tự đánh giá ở trên là **quy ước cho lúc chưa có đủ bằng chứng**: thiếu kết quả kiểm tra có thể khiến gate HOLD ngay cả khi các phép đo khác ghi nhận lỗi, nhưng **không được mất lý do BLOCK đã biết**. Trong hệ thống vận hành, lưu **toàn bộ findings**, chọn trạng thái cho phép công bố theo chính sách bảo thủ, và có thể hiển thị đồng thời `BLOCK_KNOWN` và `EVIDENCE_MISSING`. Không được chuyển HOLD → PASS chỉ vì một phép kiểm tra lỗi hoặc timeout.

Trạng thái `HOLD` phải có cơ chế xử lý quá hạn. Ví dụ sau watermark và grace period mà manifest vẫn không đến, policy chuyển thành `BLOCK: MANIFEST_TIMEOUT` và gửi sự cố đến chủ sở hữu. Giữ HOLD vô thời hạn khiến pipeline ngừng âm thầm cũng là một vấn đề vận hành.

## 4. Thiết kế kiểm tra SQL trên một batch thực hành

Các ví dụ chạy trong **PostgreSQL**, theo thứ tự, trong **cùng một session** vì dùng bảng tạm. Đặt ngày và thời điểm minh họa cố định để kết quả tái lập. Phạm vi ở đây là các sự kiện đơn hàng của batch `b001`, không phải tất cả đơn hàng của hệ thống.

### 4.1. Tạo dữ liệu raw, manifest và ledger

Ta quy ước: mỗi sự kiện nguồn được ghi thành một dòng raw; trong batch này, mỗi `order_id` chỉ được phép xuất hiện một lần. Số tiền dương ở mọi loại đơn trong mẫu; `PAID` phải được đối soát với ledger. Nếu hệ thống có CDC, hoàn tiền hoặc nhiều lần thanh toán, phải đổi grain và luật trước khi dùng.

~~~sql
CREATE TEMP TABLE gate_raw_orders (
    row_id        bigint PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    amount_vnd    numeric(14, 2),
    status        text,
    event_at      timestamptz,
    ingested_at   timestamptz
);

INSERT INTO gate_raw_orders
    (row_id, batch_id, order_id, customer_id, amount_vnd,
     status, event_at, ingested_at)
VALUES
    (1, 'b001', 'O101', 'C01', 120000, 'PAID',
     '2026-12-10 08:00+00', '2026-12-10 08:03+00'),
    (2, 'b001', 'O102', 'C02',  80000, 'PAID',
     '2026-12-10 08:02+00', '2026-12-10 08:04+00'),
    (3, 'b001', 'O103', 'C03',   NULL, 'PAID',
     '2026-12-10 08:05+00', '2026-12-10 08:06+00'),
    (4, 'b001', 'O104', 'C04',   -500, 'PAID',
     '2026-12-10 08:07+00', '2026-12-10 08:08+00'),
    (5, 'b001', 'O105', 'C05',  60000, 'PAID',
     '2026-12-10 08:10+00', '2026-12-10 08:12+00'),
    (6, 'b001', 'O105', 'C05',  60000, 'PAID',
     '2026-12-10 08:10+00', '2026-12-10 08:13+00'),
    (7, 'b001', 'O106', 'C06',  90000, 'PAID',
     '2026-12-10 08:20+00', '2026-12-10 08:22+00'),
    (8, 'b001', 'O107', 'C07',  45000, 'NEW',
     '2026-12-10 08:30+00', '2026-12-10 09:15+00');

CREATE TEMP TABLE source_manifest (
    batch_id        text PRIMARY KEY,
    expected_events bigint NOT NULL CHECK (expected_events >= 0),
    finalized_at    timestamptz
);

INSERT INTO source_manifest
VALUES ('b001', 8, '2026-12-10 10:00+00');

CREATE TEMP TABLE paid_ledger (
    order_id     text PRIMARY KEY,
    amount_vnd   numeric(14, 2) NOT NULL
);

INSERT INTO paid_ledger
VALUES
    ('O101', 120000),
    ('O102',  80000),
    ('O106',  95000);
~~~

Trong mẫu có **8 dòng raw**, một dòng thiếu số tiền (3), một dòng có tiền âm (4), hai dòng trùng `O105` (5–6), một dòng sai tiền khi so ledger (7), và một sự kiện đến muộn 45 phút (8). Manifest khai báo **8 sự kiện** và đã chốt, nên kiểm tra khối lượng raw so manifest sẽ đạt **8/8 = 100%**, dù bộ dữ liệu vẫn có lỗi cần chặn.

### 4.2. Đánh dấu hard rules và cảnh báo ở cấp dòng

~~~sql
CREATE TEMP VIEW checked_orders AS
WITH keyed AS (
    SELECT
        r.*,
        NULLIF(UPPER(BTRIM(r.order_id)), '') AS order_key,
        COUNT(*) OVER (
            PARTITION BY
                r.batch_id, NULLIF(UPPER(BTRIM(r.order_id)), '')
        ) AS same_order_in_batch
    FROM gate_raw_orders r
)
SELECT
    k.*,
    (
        order_key IS NULL
        OR NULLIF(BTRIM(customer_id), '') IS NULL
        OR amount_vnd IS NULL
        OR amount_vnd <= 0
        OR (status IN ('NEW', 'PAID', 'CANCELLED')) IS NOT TRUE
        OR event_at IS NULL
        OR ingested_at IS NULL
        OR (order_key IS NOT NULL AND same_order_in_batch > 1)
    ) AS hard_failed,
    (
        event_at IS NOT NULL AND ingested_at IS NOT NULL
        AND ingested_at - event_at > INTERVAL '30 minutes'
    ) AS late_warning
FROM keyed k;

SELECT
    row_id, order_id, amount_vnd, hard_failed, late_warning
FROM checked_orders
ORDER BY row_id;
~~~

Kết quả: dòng **3, 4, 5, 6** có `hard_failed = true`; dòng **8** có `late_warning = true` nhưng không có lỗi hard. Các dòng còn lại vượt kiểm tra nội bộ. Cần lưu mã lỗi chi tiết trong hệ thống thật để biết *vì sao* một dòng bị chặn; boolean tổng hợp chỉ tiện cho ví dụ gate.

Có hai cách diễn giải lỗi trùng khác nhau: **2 dòng thuộc nhóm khóa trùng** (`O105`), nhưng chỉ **1 dòng dư** nếu chính sách cho phép đúng một dòng đại diện trong batch. Việc xác định dòng nào được giữ phải dựa trên khóa event/version hoặc bằng chứng từ nguồn, không xóa ngẫu nhiên.

### 4.3. Đối soát để phát hiện lỗi chính xác

Các dòng đạt hard rules và có `status='PAID'` phải có ledger tương ứng. Đơn `NEW` chưa đủ điều kiện đối soát tiền đã trả nên được gắn `NOT_APPLICABLE` theo policy.

~~~sql
CREATE TEMP VIEW reconciliation AS
SELECT
    c.row_id,
    c.batch_id,
    c.order_key,
    c.status,
    c.amount_vnd,
    p.amount_vnd AS ledger_amount_vnd,
    CASE
        WHEN c.status <> 'PAID' THEN 'NOT_APPLICABLE'
        WHEN p.order_id IS NULL THEN 'UNMATCHED'
        WHEN c.amount_vnd = p.amount_vnd THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS result
FROM checked_orders c
LEFT JOIN paid_ledger p
  ON p.order_id = c.order_key
WHERE NOT c.hard_failed;

SELECT result, COUNT(*) AS rows
FROM reconciliation
GROUP BY result
ORDER BY result;
~~~

Kết quả: **2 MATCH** (`O101`, `O102`), **1 MISMATCH** (`O106`: raw 90.000, ledger 95.000), **1 NOT_APPLICABLE** (`O107`), **0 UNMATCHED**. Tỷ lệ khớp tiền của các dòng có ledger là **2/3 ≈ 66,67%**, khác với tỷ lệ dòng đủ điều kiện cuối cùng **3/8 = 37,5%**.

Khi tính accuracy, **không coi `NOT_APPLICABLE` là MATCH** và không loại bỏ `UNMATCHED` khỏi chỉ số coverage. Nếu ledger là bảng nhiều dòng cho một đơn (thanh toán từng phần, hoàn tiền), phải tổng hợp ledger đúng cấp giao dịch, loại tiền và mốc chốt trước khi đối soát.

### 4.4. Lập báo cáo metric và ra quyết định gate

Đo số lượng theo **cùng batch**; trong hệ thống thật có bảng quản lý `run_id` để batch không có manifest vẫn được đánh giá. CTE `target_batch` giúp không biến batch có manifest thiếu thành “không có dòng” trong kết quả.

~~~sql
WITH target_batch AS (
    SELECT 'b001'::text AS batch_id
),
metrics AS (
    SELECT
        t.batch_id,
        m.expected_events,
        m.finalized_at,
        (SELECT COUNT(*)
         FROM gate_raw_orders r
         WHERE r.batch_id = t.batch_id) AS received_events,
        (SELECT COUNT(*)
         FROM checked_orders c
         WHERE c.batch_id = t.batch_id
           AND c.hard_failed) AS hard_failed_rows,
        (SELECT COUNT(*)
         FROM checked_orders c
         WHERE c.batch_id = t.batch_id
           AND c.late_warning) AS late_rows,
        (SELECT COUNT(*)
         FROM reconciliation r
         WHERE r.batch_id = t.batch_id
           AND r.result = 'MISMATCH') AS mismatch_rows,
        (SELECT COUNT(*)
         FROM reconciliation r
         WHERE r.batch_id = t.batch_id
           AND r.result = 'UNMATCHED') AS unmatched_rows,
        (SELECT COUNT(*)
         FROM reconciliation r
         WHERE r.batch_id = t.batch_id
           AND r.result IN ('MATCH', 'NOT_APPLICABLE'))
            AS ready_rows
    FROM target_batch t
    LEFT JOIN source_manifest m
      ON m.batch_id = t.batch_id
)
SELECT
    *,
    ROUND(
        100.0 * received_events / NULLIF(expected_events, 0), 2
    ) AS source_coverage_pct,
    ROUND(
        100.0 * ready_rows / NULLIF(received_events, 0), 2
    ) AS ready_pct,
    CASE
        WHEN finalized_at IS NULL THEN 'HOLD'
        WHEN expected_events <> received_events
          OR hard_failed_rows > 0
          OR mismatch_rows > 0
          OR unmatched_rows > 0 THEN 'BLOCK'
        WHEN late_rows > 0 THEN 'WARN'
        ELSE 'PASS'
    END AS gate_status
FROM metrics;
~~~

Kết quả kỳ vọng:

| Metric | Giá trị | Diễn giải |
| --- | ---: | --- |
| `expected_events` | 8 | Manifest đã chốt khai báo 8 sự kiện. |
| `received_events` | 8 | Nhận đủ số sự kiện về số lượng. |
| `source_coverage_pct` | 100% | **Chưa chứng minh** đủ khóa duy nhất hoặc đúng nội dung. |
| `hard_failed_rows` | 4 | Dòng 3, 4, 5, 6 không qua hard rules. |
| `late_rows` | 1 | Dòng 8 đến muộn, theo policy minh họa là WARN. |
| `mismatch_rows` | 1 | Dòng 7 lệch tiền với ledger. |
| `unmatched_rows` | 0 | Không thiếu ledger cho các dòng PAID đã qua hard rules. |
| `ready_rows` | 3 | Dòng 1, 2, 8 đủ điều kiện chuẩn bị công bố theo các phép đo ở ví dụ. |
| `ready_pct` | 37,5% | Tỷ lệ dữ liệu có thể xét công bố, **không phải số đã thực sự publish**. |
| **`gate_status`** | **BLOCK** | Còn lỗi hard rule và sai đối soát. |

Chính sách của ví dụ là **batch phải toàn vẹn**: tuy có 3 dòng sẵn sàng, **chưa công bố dòng nào của batch này** cho báo cáo tài chính. Nếu consumer cho phép partial publish, cần khai báo rõ cách đánh dấu tập chưa hoàn chỉnh, tách dòng lỗi và đối soát các tổng hợp downstream.

**Giới hạn của ví dụ:** truy vấn chỉ mô tả một batch và giả định mọi phép đo đã chạy thành công. Trong sản xuất phải có trạng thái job/metric, hạn chốt, `run_id` và kiểm tra các kết quả bắt buộc đã đủ, đúng phiên bản trước khi chạy policy. Nếu manifest không tồn tại, `HOLD`; khi quá hạn phải chuyển thành `BLOCK` theo hợp đồng, tránh kẹt vô hạn.

## 5. Xây policy engine bằng Java

SQL tạo metric và bằng chứng; Java có thể chuẩn hóa quyết định cho nhiều pipeline. Nên tách **thu thập số liệu** khỏi **quyết định**, để cùng một rule set áp dụng nhất quán trên các lần chạy.

Ví dụ sau dùng **Java 17+**, thư viện chuẩn. Các metric đầu vào được giả định đã đo trên **cùng run/snapshot**. Trạng thái HOLD được dùng khi manifest chưa chốt, dữ liệu metric không hợp lệ hoặc bước đối soát bắt buộc chưa hoàn thành.

~~~java
import java.util.ArrayList;
import java.util.List;

public class DataQualityGate {
    enum State { PASS, WARN, BLOCK, HOLD }

    record Metrics(
        long expectedEvents,
        long receivedEvents,
        long hardFailedRows,
        long mismatchRows,
        long unmatchedRows,
        long lateRows,
        boolean manifestFinalized,
        boolean validationComplete,
        boolean reconciliationComplete
    ) {}

    record Evaluation(State state, List<String> findings) {
        boolean mayPublish() {
            return state == State.PASS || state == State.WARN;
        }
    }

    static Evaluation evaluate(Metrics m) {
        List<String> findings = new ArrayList<>();

        if (!m.manifestFinalized()
                || !m.validationComplete()
                || !m.reconciliationComplete()) {
            findings.add("EVIDENCE_INCOMPLETE");
            return new Evaluation(State.HOLD, List.copyOf(findings));
        }

        if (m.expectedEvents() < 0 || m.receivedEvents() < 0
                || m.hardFailedRows() < 0 || m.mismatchRows() < 0
                || m.unmatchedRows() < 0 || m.lateRows() < 0
                || m.hardFailedRows() > m.receivedEvents()
                || m.lateRows() > m.receivedEvents()) {
            findings.add("INVALID_METRICS");
            return new Evaluation(State.HOLD, List.copyOf(findings));
        }

        State state = State.PASS;

        if (m.expectedEvents() != m.receivedEvents()) {
            findings.add("SOURCE_COUNT_MISMATCH");
            state = State.BLOCK;
        }
        if (m.hardFailedRows() > 0) {
            findings.add("HARD_RULE_FAILURE");
            state = State.BLOCK;
        }
        if (m.mismatchRows() > 0) {
            findings.add("LEDGER_MISMATCH");
            state = State.BLOCK;
        }
        if (m.unmatchedRows() > 0) {
            findings.add("UNMATCHED_LEDGER");
            state = State.BLOCK;
        }
        if (m.lateRows() > 0) {
            findings.add("LATE_ARRIVAL");
            if (state == State.PASS) state = State.WARN;
        }
        return new Evaluation(state, List.copyOf(findings));
    }

    public static void main(String[] args) {
        Metrics batch = new Metrics(
            8, 8, 4, 1, 0, 1,
            true, true, true
        );
        Evaluation result = evaluate(batch);
        System.out.println(result.state());     // BLOCK
        System.out.println(result.findings());  // các lý do cụ thể
        System.out.println(result.mayPublish()); // false

        Metrics warningOnly = new Metrics(
            8, 8, 0, 0, 0, 1,
            true, true, true
        );
        System.out.println(evaluate(warningOnly).state()); // WARN
    }
}
~~~

Logic Java trên là **bộ quyết định minh họa**, chưa phải hệ thống quản lý rule hoàn chỉnh. Nếu một kiểm tra nghiệp vụ quan trọng không được chạy nhưng lại gửi `0 errors`, chỉ kiểm tra số đếm sẽ tạo PASS giả. Hệ thống thật cần một **manifest kết quả kiểm tra**: danh sách `required_rule_ids`, phiên bản, trạng thái hoàn thành, số dòng được đánh giá, snapshot nguồn và watermark. Chỉ khi tất cả kết quả bắt buộc có đủ và hợp lệ mới đánh giá PASS/WARN/BLOCK.

Trong hệ thống yêu cầu chặn khi thiếu bằng chứng, xử lý timeout/ngoại lệ cũng phải rõ: sau deadline, `EVIDENCE_INCOMPLETE` không được giữ mãi ở HOLD hoặc tự chuyển PASS. Cần quyết định có chính sách timeout → BLOCK, cảnh báo vận hành và cơ chế retry idempotent.

## 6. Quality gate gắn với quy trình công bố an toàn

### 6.1. Tách đánh giá và công bố

Nên tính toán trên một **phiên bản/snapshot staging cụ thể**, sau đó công bố có kiểm soát. Một quy trình điển hình:

1. **Chuẩn bị:** gắn `run_id`, batch, partition, source snapshot, schema version và rule set version.
2. **Đóng đầu vào:** xác định watermark/grace period; nhận manifest nguồn hoặc xác nhận kỳ đã chốt. Dữ liệu đến sau thời điểm này đi theo chính sách late event.
3. **Đo và lưu bằng chứng:** profiling, rule failures, uniqueness, kiểm tra quan hệ, đối soát, độ trễ. Không chỉ lưu tỷ lệ; lưu tử số và mẫu số.
4. **Đánh giá gate:** cùng một policy version sinh trạng thái và danh sách findings có mức độ nghiêm trọng.
5. **Công bố:** khi policy cho phép, thực hiện thao tác công bố **atomic** nếu hạ tầng hỗ trợ (ví dụ transaction hoặc thay con trỏ sang snapshot đã chuẩn bị). Người đọc không nhìn thấy bảng đang được cập nhật dở.
6. **Giám sát sau công bố:** lưu thời điểm, snapshot được publish, gate decision, owner; tiếp tục quan sát late event và lỗi phát hiện muộn.

**Tính idempotent:** khi chạy lại cùng sự kiện sau lỗi mạng, hệ thống không được tạo bản ghi trùng. Chọn khóa `event_id` hoặc `(business_id, version)` phù hợp; tránh suy luận trùng chỉ từ `order_id` nếu dữ liệu là CDC.

**Tính nhất quán snapshot:** không dùng metric đo bảng A ở run 17 để chấp thuận dữ liệu bảng B ở run 18. Bằng chứng và dataset được publish phải gắn với cùng version hoặc cùng tiêu chuẩn snapshot đã được kiểm chứng.

### 6.2. Partial publish và quarantine

Một số sản phẩm cho phép công bố các dòng hợp lệ và cách ly dòng lỗi. Đây là **lựa chọn nghiệp vụ**, phải có điều kiện:

| Tiêu chí | Khi có thể xem xét partial publish | Khi nên chặn toàn batch/partition |
| --- | --- | --- |
| Mục đích sử dụng | Phân tích khám phá có nhãn rõ độ phủ hoặc dữ liệu thử nghiệm | Báo cáo tài chính chốt kỳ cần tổng đầy đủ và chính xác |
| Phạm vi lỗi | Lỗi giới hạn ở dòng có thể tách riêng; không ảnh hưởng đến tổng hợp còn lại | Khóa trùng, sai bảng tham chiếu, mất phân vùng hoặc lỗi làm thay đổi kết quả tổng |
| Bằng chứng | Biết chính xác số dòng tốt/xấu, có manifest và lineage để replay | Không xác nhận được tập dòng còn thiếu hoặc nguyên nhân |
| Downstream | Consumer chấp nhận bản phát hành chưa hoàn chỉnh, có watermark và phiên bản | Consumer giả định dữ liệu luôn đầy đủ, không hỗ trợ điều chỉnh hồi tố |

Nếu cho partial publish, phải công bố **cùng metadata**: `quality_status=PARTIAL`, `source_expected_count`, `accepted_count`, `quarantined_count`, khoảng thời gian thiếu, `run_id`, thời điểm chốt và thời điểm backfill dự kiến nếu có. Một dòng bị quarantine phải giữ payload gốc hoặc tham chiếu bất biến và `rule_code`, chứ không bị xóa âm thầm để tăng tỷ lệ PASS.

### 6.3. Quản lý ngoại lệ có thời hạn

Ngoại lệ (`waiver`) không nên biến thành sửa trực tiếp metric hoặc thay `BLOCK` thành `PASS` tùy ý. Cần tối thiểu:

- `waiver_id`, `rule_id/version`, scope (dataset/partition/group), lý do, mức rủi ro và consumer ảnh hưởng.
- Người đề nghị, người phê duyệt có thẩm quyền, `approved_at` và `expires_at`.
- Điều kiện tạm chấp nhận (ví dụ giảm khả năng dùng cho tài chính), kiểm tra thay thế và kế hoạch khắc phục.
- Audit log về việc quyết định gate có sử dụng ngoại lệ nào.

Trên dashboard nên hiển thị **BLOCK_WITH_APPROVED_EXCEPTION** hoặc trạng thái tương đương, tùy chính sách, để người dùng biết có vi phạm đã được chấp nhận có điều kiện. Phải kiểm tra ngoại lệ đã hết hạn trước mỗi lần áp dụng.

## 7. Chọn ngưỡng và thiết kế gate chống báo động giả

Một gate quá lỏng sẽ bỏ lọt dữ liệu sai, còn gate quá nhạy có thể khiến pipeline liên tục bị chặn. Để đạt cân bằng, cần quan sát:

- **Độ tin cậy của baseline:** so cùng thứ trong tuần, mùa vụ, khung giờ, sản phẩm và cách chọn partition. Ngày lễ hoặc chiến dịch bán hàng có thể tạo volume drift hợp lệ.
- **Sample size:** tỷ lệ 50% trên 2 dòng khác với 50% trên 20.000 dòng. Xem cả số lỗi tuyệt đối, tỷ lệ và khoảng thời gian liên tục.
- **Độ hoàn thành dữ liệu:** không so ngày đang nhận dữ liệu với ngày đã đóng; xác nhận watermark và các nguồn bất đồng bộ đã tới hạn.
- **Hạn mức khả dụng:** quy định retry, backoff, cách tránh cảnh báo lặp lại và ai xử lý sự cố ngoài giờ.
- **Mức độ nghiêm trọng theo consumer:** một trường mô tả thiếu có thể chỉ WARN trong báo cáo tổng quan nhưng BLOCK khi nó là khóa liên kết nghiệp vụ.
- **Đổi định nghĩa luật:** phiên bản schema/rule mới có thể làm tăng số lỗi dù dữ liệu không đổi; cần ghi lịch sử policy để so sánh đúng.

Ví dụ một chính sách có điều kiện:

| Tình huống | Kết luận hợp lý |
| --- | --- |
| `amount_vnd <= 0` cho đơn thu tiền, dù chỉ một dòng | **BLOCK** dòng hoặc kỳ tùy yêu cầu nghiệp vụ. |
| Không nhận được manifest khi chưa quá deadline | **HOLD**, phát tín hiệu thiếu bằng chứng. |
| Không nhận được manifest sau deadline | **BLOCK** + cảnh báo chủ sở hữu nguồn. |
| Số đơn tăng 200% trong một ngày khuyến mại đã xác minh | Không tự động BLOCK; đánh giá theo baseline/kế hoạch phù hợp. |
| p95 latency tăng nhưng tất cả sự kiện vẫn trong SLA bắt buộc | Có thể WARN hoặc MONITOR theo policy. |
| Đối soát tiền còn `UNMATCHED` vì đồng bộ chưa đến hạn | HOLD cho phần chưa chốt; quá hạn thì BLOCK nếu policy yêu cầu. |

## 8. Theo dõi gate như một sản phẩm vận hành

Chỉ số chất lượng của dữ liệu và **sức khỏe của cơ chế kiểm soát chất lượng** là hai nhóm cần giám sát riêng.

| Nhóm | Metric gợi ý | Câu hỏi |
| --- | --- | --- |
| **Dữ liệu** | `hard_failed_rows`, `invalid_pct`, `duplicate_excess_rows` | Dữ liệu đang sai ở đâu và nghiêm trọng thế nào? |
| **Độ phủ** | `received_events / expected_events`, `missing_partitions` | Có mất cả sự kiện/partition mà rule trên dòng không phát hiện? |
| **Đối soát** | `match_pct`, `unmatched_rows`, `ledger_snapshot_age` | Có đủ nguồn thẩm quyền và kết quả có khớp? |
| **Thời gian** | `late_event_pct`, `published_freshness_minutes`, `on_time_publish_pct` | Dữ liệu có tới và được công bố đúng hạn không? |
| **Gate** | Số quyết định PASS/WARN/BLOCK/HOLD; `gate_evaluation_duration` | Gate có ổn định, bị kẹt hoặc chặn quá nhiều không? |
| **Khắc phục** | Thời gian đến lúc phát hiện, thời gian xử lý, số replay và lỗi tái phát | Từ cảnh báo đến dữ liệu phục hồi mất bao lâu? |

Mỗi kết quả gate nên lưu: `gate_id`, `policy_version`, `dataset`, `run_id`, `batch_id`, `partition`, `source_snapshot_id`, `evaluated_at`, `decision`, `findings`, tử số/mẫu số của metric, `watermark`, người chịu trách nhiệm và tham chiếu bằng chứng/quarantine.

Khi hiển thị các tỷ lệ tổng, **cộng tử số và mẫu số của các nhóm không chồng lấn rồi mới chia**. Không lấy trung bình phần trăm từ các nhóm có kích thước khác nhau. Đồng thời đừng cộng lượt vi phạm của nhiều luật thành số bản ghi lỗi: một dòng sai cả tiền và trạng thái chỉ được tính **một lần** trong `affected_rows`.

Không dùng `order_id`, mã khách hàng hoặc payload nhạy cảm làm nhãn metric theo thời gian: gây nổ cardinality và có thể lộ thông tin. Chỉ lưu nhận diện chi tiết trong kho bằng chứng có phân quyền.

### 8.1. Khi gate bị BLOCK, xử lý như thế nào?

Quy trình xử lý đủ dấu vết:

1. **Khoanh vùng:** xác định rule, batch/partition, phiên bản policy, nhóm bị ảnh hưởng và consumer đang sử dụng dữ liệu.
2. **Giữ nguyên bằng chứng:** lưu raw, manifest, kết quả đối soát, metric và mẫu lỗi có kiểm soát; không sửa dữ liệu gốc trực tiếp.
3. **Phân loại nguyên nhân:** lỗi nguồn, schema, mapping, retry/CDC, thiếu đối tượng tham chiếu, trễ đồng bộ hay sai tiền thật.
4. **Sửa đúng nơi:** ưu tiên sửa nguồn có thẩm quyền hoặc logic transform; không tự dùng `ABS(amount)` hay tùy tiện chọn một bản sao.
5. **Replay an toàn:** nạp lại theo event/batch với khóa idempotent, giữ lineage và áp đúng rule/policy version.
6. **Đo lại:** đối soát số lượng/khóa/tổng tiền, chạy toàn bộ hard rules và kiểm tra timeliness trên dữ liệu đã sửa.
7. **Công bố và đóng sự cố:** cập nhật snapshot atomic nếu gate cho phép; ghi dữ liệu trước/sau, người phê duyệt và biện pháp phòng ngừa tái diễn.

Nếu dữ liệu lỗi đã được publish trước khi gate được bổ sung, cần đánh giá **tác động đến downstream** (dashboard, báo cáo, dữ liệu huấn luyện, API) và lập kế hoạch tính lại/thông báo theo quy trình của tổ chức.

## 9. Bài tập thực hành

Dùng dữ liệu PostgreSQL và Java đã có ở phần 4–5.

1. **Đọc số đo:** xác định vì sao `source_coverage_pct = 100%` nhưng `gate_status = BLOCK`. Nêu cụ thể các dòng hard-failed và dòng khác ledger.
2. **Đổi severity:** giả sử lateness trên 30 phút là điều kiện bắt buộc của báo cáo thời gian thực. Sửa policy SQL và Java để `late_rows > 0` tạo BLOCK. Giải thích ảnh hưởng đến dòng 8.
3. **Kiểm tra HOLD:** cho `finalized_at = NULL` trong manifest. Gate phải trả trạng thái gì? Chỉ ra thay đổi cần thêm để HOLD chuyển thành BLOCK sau deadline.
4. **Thử trường hợp WARN:** sửa nguồn/lỗi amount, loại bản sao retry hợp lệ và đối soát lại ledger để không còn hard failures/mismatch, nhưng giữ một sự kiện đến muộn. Trong trường hợp policy cho phép cảnh báo, gate sẽ trả trạng thái nào?
5. **Mất manifest:** xóa manifest trong session giả lập và chạy lại truy vấn. Vì sao không được tự coi `expected_events = received_events` khi không có manifest?
6. **Sai hạt dữ liệu:** giả sử manifest báo 8 **đơn duy nhất**, còn raw có 8 **lần nhận sự kiện**. Phép tính coverage còn đáng tin không? Cần chuyển sang khóa hoặc đại lượng nào?
7. **Partial publish:** một consumer phân tích cho phép công bố 3 dòng đủ điều kiện, còn báo cáo tài chính yêu cầu toàn bộ batch. Thiết kế metadata và hai chính sách gate tương ứng.
8. **Kiểm thử policy:** đề xuất các tình huống đầu vào cho Java để xác nhận thứ tự ưu tiên PASS/WARN/BLOCK/HOLD, kể cả thiếu metric và số đếm không hợp lệ. Đảm bảo không có trường hợp thiếu bằng chứng được PASS.
9. **Giám sát:** định nghĩa metric và cảnh báo cho ba sự cố: pipeline không nhận manifest, số lượng bị thiếu nhưng mọi dòng nhận được đều hợp lệ, dữ liệu raw mới nhưng bảng công bố đã cũ.

### Đáp án tham khảo

Với bộ mẫu ban đầu: có **8 dòng nhận vào**, **4 dòng không đạt hard rules** (3, 4, 5, 6), **1 dòng sai số tiền với ledger** (7), **1 dòng chỉ đến muộn** (8). Hai dòng PAID đối soát khớp và một dòng NEW không thuộc phạm vi ledger tạo **3 dòng sẵn sàng**, nhưng **gate batch vẫn BLOCK** theo hợp đồng toàn vẹn. Khi tất cả hard rules và accuracy đạt, còn cảnh báo muộn được chấp nhận, trạng thái là **WARN**. Nếu manifest/đối soát bắt buộc chưa hoàn tất, hệ thống phải **HOLD** cho đến khi đủ bằng chứng hoặc hết thời hạn được quy định.

## Ghi nhớ

Một quality gate đáng tin phải trả lời được: **dữ liệu nào**, **dùng vào việc gì**, **đo theo luật nào**, **tại thời điểm nào**, **bằng chứng có đầy đủ không** và **vi phạm phải dẫn đến hành động gì**. Hãy tách **PASS, WARN, BLOCK, HOLD**, dùng chỉ số có mẫu số và phạm vi rõ ràng, đối soát với nguồn có thẩm quyền, gắn quyết định với phiên bản dữ liệu/policy và giữ đường khắc phục **quarantine → sửa → replay → đối soát → publish**. Gate tốt ngăn dữ liệu lỗi lọt đến người sử dụng và cho phép giải thích, xử lý, giám sát mỗi quyết định.
