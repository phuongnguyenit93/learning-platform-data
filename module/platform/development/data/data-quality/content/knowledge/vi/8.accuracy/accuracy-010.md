# Biểu diễn kết quả chưa xác minh được tính chính xác

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **tính chính xác (accuracy)** trả lời câu hỏi: *giá trị dữ liệu có phản ánh đúng sự thật hoặc nguồn có thẩm quyền tại cùng thời điểm nghiệp vụ hay không?* Một giá trị có kiểu đúng, không rỗng, nằm trong miền hợp lệ và không trùng khóa vẫn có thể sai so với chứng từ hoặc nguồn đáng tin cậy.

Điểm khó của bài học thuộc chương **Tính chính xác** là: **khi không có đủ bằng chứng để kiểm chứng, không được tự động kết luận dữ liệu đúng hoặc sai**. Một kết quả `NULL`, `UNKNOWN` hay `NOT_VERIFIED` không phải là `MATCH`; ngược lại, thiếu sổ tham chiếu tạm thời không tự nó chứng minh số tiền nghiệp vụ sai.

Sau bài học, người học có thể:

1. Phân biệt **đã xác minh đúng**, **đã xác minh sai**, **không thuộc phạm vi**, và **chưa xác minh được** bằng các trạng thái rõ ràng.
2. Giải thích nguyên nhân chưa kiểm chứng được: chưa có bản ghi tham chiếu, chưa tới hạn đồng bộ, snapshot cũ, nhiều bằng chứng mâu thuẫn hoặc nguồn thiếu tin cậy.
3. Định nghĩa metric **verification coverage**, **accuracy trên tập đã đối chiếu**, và tỷ lệ dữ liệu chưa có kết luận với tử số/mẫu số đúng.
4. Dùng SQL PostgreSQL và Java 17+ để lưu trạng thái kiểm chứng và thực hiện quality gate.
5. Thiết kế quy trình tái kiểm chứng, giám sát, quarantine và công bố có điều kiện mà không biến **chưa biết** thành **đúng**.
6. Phân biệt accuracy với **đầy đủ, hợp lệ, nhất quán, duy nhất và kịp thời** trong toàn pipeline.

## 1. Vì sao “không xác minh được” không đồng nghĩa với “không chính xác”?

Xem ba đơn hàng đều chứa số tiền dương:

| Đơn | Giá trị trong bảng đơn | Bằng chứng sổ thanh toán | Kết luận tại kỳ đối soát |
| --- | ---: | --- | --- |
| O101 | 120.000 VND | Chứng từ đáng tin xác nhận 120.000 VND | **MATCH** – đã kiểm chứng và khớp. |
| O102 | 90.000 VND | Chứng từ đáng tin xác nhận 85.000 VND | **MISMATCH** – có bằng chứng chênh lệch. |
| O103 | 75.000 VND | Chưa tìm thấy chứng từ tương ứng | **UNMATCHED** – chưa đủ bằng chứng để xác minh giá trị. |

Đối với O103, không được gọi 75.000 VND là **đúng** chỉ vì `amount_vnd > 0`; cũng không được tự gọi là **sai giá trị** nếu sổ thanh toán chưa chốt hoặc quan hệ khóa chưa được xác định. Tuy nhiên, sau hạn phải có chứng từ, trường hợp không tìm thấy có thể là **lỗi đầy đủ hoặc nhất quán giữa hệ thống**, khiến quality gate **BLOCK** mà vẫn không biết giá trị chính xác cần phải là bao nhiêu.

Ba khái niệm cần tách biệt:

- **Validity:** 75.000 VND là số dương và đúng độ chính xác theo chính sách VND.
- **Accuracy:** 75.000 VND có đúng với giao dịch/nguồn xác thực hay không? Phải có bằng chứng.
- **Verification status:** hệ thống đã có đủ bằng chứng tin cậy để ra kết luận accuracy hay chưa?

**Tình trạng kiểm chứng** là một phần của kết quả đo lường, không phải giá trị mặc định của chiều accuracy. Không đo được accuracy là **khoảng trống quan sát**, cần được hiển thị riêng.

## 2. Thiết kế mô hình trạng thái có ngữ nghĩa rõ ràng

### 2.1. Các trạng thái khuyến nghị

| Trạng thái | Điều kiện nhận diện | Có được tính là đã xác minh? | Có được tính là đúng? |
| --- | --- | --- | --- |
| `MATCH` | Giá trị đích bằng giá trị nguồn có thẩm quyền theo quy tắc so sánh hợp lệ | **Có** | **Có, trong phạm vi kiểm chứng** |
| `MISMATCH` | Cùng khóa, snapshot, đơn vị, quy tắc hợp lệ nhưng giá trị khác nguồn có thẩm quyền | **Có** | **Không** |
| `UNMATCHED` | Không tìm được bản ghi tham chiếu đúng khóa/phạm vi | **Không** | **Chưa kết luận** |
| `PENDING_EVIDENCE` | Bằng chứng mới sơ bộ, chưa đến mốc hoàn tất hoặc đang đồng bộ | **Không** | **Chưa kết luận** |
| `STALE_REFERENCE` | Bằng chứng tồn tại nhưng thuộc kỳ/snapshot không phù hợp | **Không** | **Chưa kết luận** |
| `AMBIGUOUS_REFERENCE` | Có nhiều bằng chứng cạnh tranh mà quy tắc chưa chọn được bản có thẩm quyền | **Không** | **Chưa kết luận** |
| `UNTRUSTED_EVIDENCE` | Nguồn/bản ghi tham chiếu chưa được phê duyệt, bị thu hồi hoặc không đủ xuất xứ | **Không** | **Chưa kết luận** |
| `INVALID_REFERENCE` | Bằng chứng tham chiếu thiếu giá trị bắt buộc hoặc không đủ điều kiện so sánh | **Không** | **Chưa kết luận** |
| `INVALID_CANDIDATE` | Giá trị hoặc khóa đầu vào không đạt điều kiện tối thiểu để so sánh | **Không** | **Chưa kết luận accuracy**, nhưng đã có lỗi validity/completeness |
| `NOT_APPLICABLE` | Bản ghi nằm ngoài phạm vi phép đối soát đã công bố | **Không** | **Không áp dụng**, không phải “đúng” |

Một tổ chức có thể dùng ít hoặc nhiều mã trạng thái hơn. Quan trọng là **không gộp tất cả vào boolean `is_accurate`** khiến `NULL` bị chuyển thành `TRUE`/`FALSE` không kiểm soát. Có thể xuất thêm trạng thái tổng `NOT_VERIFIED` cho dashboard, nhưng nên giữ **mã lý do cụ thể** để vận hành.

### 2.2. Tách kết luận giá trị khỏi kết luận quy trình

Một bản ghi `UNMATCHED` có thể đồng thời có:

- `accuracy_verification = UNKNOWN` – chưa biết số tiền đúng hay sai;
- `reference_completeness = FAILED` – sổ bắt buộc còn thiếu sau SLA;
- `gate_status = BLOCK` – chưa được công bố vào báo cáo tài chính.

Ba phát biểu này **không mâu thuẫn**. `BLOCK` là quyết định **có được sử dụng dữ liệu hay không**, còn `MISMATCH` là kết luận cụ thể về **sai khác giá trị đã chứng minh được**.

Tương tự, `MATCH` chỉ khẳng định rằng một phép so khớp có bằng chứng đã đạt. Nếu chính sổ nguồn bị sai hoặc snapshot được duyệt nhưng chưa bao phủ mọi giao dịch, `MATCH` **không bảo đảm chân lý tuyệt đối**. Luôn ghi rõ phạm vi, nguồn có thẩm quyền, mốc chốt và mức tin cậy của nguồn.

### 2.3. Mô hình hai trục

Thay vì một cờ “đúng/sai”, có thể xem kết quả gồm hai trục:

| Trục | Trạng thái có thể có | Dùng để làm gì? |
| --- | --- | --- |
| **Trục bằng chứng** | `VERIFIED`, `UNVERIFIED`, `NOT_APPLICABLE` | Cho biết liệu có cơ sở so sánh hợp lệ. |
| **Trục kết luận giá trị** | `MATCH`, `MISMATCH`, `UNDETERMINED`, `NOT_APPLICABLE` | Cho biết kết luận so sánh. |

Một bản ghi chưa có chứng từ sẽ là `(UNVERIFIED, UNDETERMINED)`; một bản ghi khác tiền trong sổ hợp lệ là `(VERIFIED, MISMATCH)`. **Không cho phép trạng thái `(UNVERIFIED, MATCH)`** trong data contract vì đó là kết luận không có cơ sở.

## 3. Điều kiện để một phép kiểm chứng accuracy hợp lệ

Trước khi nói hai giá trị “khớp”, phải kiểm tra **bằng chứng có thể so sánh được**:

1. **Đúng đối tượng và khóa:** `order_id`, `transaction_id` hoặc khóa có phiên bản đại diện đúng cùng thực thể/giao dịch.
2. **Đúng grain:** một đơn có thể có nhiều lần thanh toán; cần tổng hợp các khoản hoặc đối chiếu từng payment event theo hợp đồng, không JOIN tùy tiện rồi nhân dòng.
3. **Đúng mốc nghiệp vụ:** chứng từ và giao dịch cùng kỳ chốt, timezone, cutoff và bản ghi hiệu lực.
4. **Đúng đơn vị:** số tiền phải cùng currency, gross/net, chính sách phí và hoàn tiền; số lượng phải cùng đơn vị đo.
5. **Đúng nguồn:** nguồn được phê duyệt có thẩm quyền xác nhận sự thật cần so sánh, với lineage và chính sách quản trị.
6. **Đúng trạng thái bằng chứng:** kết quả sơ bộ, bị thu hồi hoặc chưa chốt không được coi là bằng chứng cuối.
7. **Đủ dữ liệu:** nguồn/đích hoàn tất theo watermark và thời gian chờ; nếu đang đồng bộ, kết luận là tạm thời.
8. **Đúng phép so sánh:** so bằng nhau tuyệt đối hay dung sai có định nghĩa theo domain, precision và rounding; không dùng một tolerance tùy tiện để che sai lệch.

Ví dụ hai số tiền `100.00 USD` và `10000 VND` không thể so trực tiếp. Muốn đổi ngoại tệ phải có **tỷ giá được phê duyệt tại đúng kỳ**, còn bản thân quote phải có nguồn và hiệu lực. Nếu không có tỷ giá, trạng thái là **thiếu bằng chứng quy đổi**, không phải tự khớp/sai.

### 3.1. Bằng chứng có thể có phiên bản và tuổi dữ liệu

Một nguồn đáng tin hôm qua không tự động là bằng chứng đúng hôm nay. Nên lưu:

| Metadata | Ví dụ | Giá trị sử dụng |
| --- | --- | --- |
| `reference_system` | `PAYMENT_LEDGER` | Nguồn đối soát được phê duyệt. |
| `source_snapshot_id` | `snap-20261210-v1` | Phiên bản dữ liệu nguồn có thẩm quyền. |
| `verification_status` | `FINAL` hoặc `PRELIMINARY` | Nguồn đã chốt hay chưa. |
| `trusted` / `approval_id` | `true` / mã phê duyệt | Tình trạng tin cậy/xuất xứ. |
| `verified_at` | Thời điểm chứng từ được xác minh | Phục vụ audit và tính kịp thời. |
| `as_of` | Thời điểm gate sử dụng kết quả | Không dùng bằng chứng từ tương lai. |
| `rule_version` | `accuracy.amount@v1` | Có thể tái lập cùng điều kiện so sánh. |
| `comparison_key` | `order_id`, payment ID | Biết đã so cùng đối tượng hay chưa. |

Một **snapshot ID khác** không mặc nhiên luôn cũ nếu contract cho phép tham chiếu lịch sử; bài thực hành sau giả định **chỉ snapshot chính thức đã đăng ký cho batch** mới được dùng. Hệ thống thật phải viết rõ quy tắc chọn snapshot tương thích, thay vì so chuỗi ID tùy tiện.

## 4. Thiết kế metric để không biến “chưa biết” thành “đúng”

Giả sử một lô có:

- \(N\): số dòng nằm trong **phạm vi cần kiểm chứng accuracy**.
- \(V\): số dòng **đã có bằng chứng so sánh hợp lệ**, gồm `MATCH` và `MISMATCH`.
- \(C\): số dòng **MATCH**.
- \(W\): số dòng **MISMATCH**.
- \(U=N-V\): số dòng **chưa xác minh được**.
- \(A\): số dòng **NOT_APPLICABLE** nằm ngoài phạm vi đo.

Khi kết quả phân loại đầy đủ và không chồng lấn:

\[
N = C + W + U,\qquad V = C + W.
\]

Các chỉ số cần báo cáo **đồng thời**:

| Chỉ số | Công thức | Cách đọc |
| --- | --- | --- |
| `verification_coverage_pct` | \(100 \times V/N\) | Bao nhiêu phần trăm đối tượng **cần kiểm chứng** đã có thể kết luận? |
| `verified_accuracy_pct` | \(100 \times C/V\) | Trong **những đối tượng đã xác minh**, tỷ lệ khớp là bao nhiêu? |
| `verified_mismatch_pct` | \(100 \times W/V\) | Trong tập đã xác minh, bao nhiêu đối tượng có sai khác rõ ràng? |
| `unverified_pct` | \(100 \times U/N\) | Bao nhiêu phần trăm đối tượng chưa có kết luận accuracy? |
| `confirmed_match_over_eligible_pct` | \(100 \times C/N\) | Bao nhiêu phần trăm toàn bộ đối tượng trong phạm vi **đã chứng minh khớp**? Không gọi là accuracy toàn tập. |

**Mẫu số bằng 0:** nếu `N=0`, coverage không xác định/không áp dụng và cần kiểm tra riêng xem lô có đáng lẽ phải có dòng hay không. Nếu `V=0`, `verified_accuracy_pct` cũng **không xác định**, không được thay bằng 100% do “không thấy sai lệch”, hoặc 0% do “không thấy khớp”.

**Không có dòng `MISMATCH` không có nghĩa mọi dòng `MATCH`.** Nếu 1.000 bản ghi chưa kiểm tra, tỷ lệ lỗi đã chứng minh có thể bằng 0 nhưng accuracy toàn tập vẫn chưa xác định.

### 4.1. Ví dụ thiếu coverage nhưng tỷ lệ đúng trong tập đã kiểm tra cao

| Đợt | Cần kiểm chứng \(N\) | Đã xác minh \(V\) | Đã khớp \(C\) | Coverage | Accuracy trên tập xác minh |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 100 | 10 | 10 | 10% | 100% |
| B | 100 | 100 | 98 | 100% | 98% |

Không nên kết luận đợt A chính xác hơn đợt B: A chỉ xác minh được **10%**. Hai metric cần xuất hiện cùng nhau trong dashboard, kèm **số lượng tuyệt đối**.

Khi kiểm tra trên mẫu ngẫu nhiên thay vì toàn bộ, cần báo rõ **cỡ mẫu, phương pháp chọn mẫu, độ bất định thống kê** và phần không được kiểm tra. Tỷ lệ đúng trên mẫu **không tự động là tỷ lệ đã xác minh của toàn bộ bảng**. Nếu dùng ước lượng thống kê, hãy đặt tên khác như `estimated_accuracy_pct`, không trộn với `verified_accuracy_pct`.

## 5. Ví dụ PostgreSQL: ghi nhận cả phần chưa xác minh

Các truy vấn dưới đây sử dụng **PostgreSQL**, chạy tuần tự trong **cùng một session** do có bảng tạm. Ví dụ dùng một lô đơn ngày 10/12/2026, với snapshot đối soát đã đăng ký là `snap-20261210-v1` tại thời điểm `2026-12-10 12:00:00+00`.

Để bài thực hành tập trung vào cách biểu diễn trạng thái, ta giả định **một dòng cho mỗi đơn hiện hành** trong `candidate_orders`, với `order_id` là khóa duy nhất. Nếu dữ liệu thật là CDC hoặc một đơn có nhiều thanh toán, phải xác định lại grain và aggregation trước khi sử dụng truy vấn.

### 5.1. Bảng ứng viên và bằng chứng thanh toán

~~~sql
CREATE TEMP TABLE candidate_orders (
    order_id     text PRIMARY KEY,
    order_status text NOT NULL,
    amount_vnd   numeric(14, 2),
    event_at     timestamptz NOT NULL
);

INSERT INTO candidate_orders
    (order_id, order_status, amount_vnd, event_at)
VALUES
    ('O101', 'PAID', 120000, '2026-12-10 08:00+00'),
    ('O102', 'PAID',  90000, '2026-12-10 08:10+00'),
    ('O103', 'PAID',  75000, '2026-12-10 08:20+00'),
    ('O104', 'PAID',  50000, '2026-12-10 08:30+00'),
    ('O105', 'PAID',  66000, '2026-12-10 08:40+00'),
    ('O106', 'PAID',  40000, '2026-12-10 08:50+00'),
    ('O107', 'PAID',  10000, '2026-12-10 09:00+00'),
    ('O108', 'NEW',   30000, '2026-12-10 09:10+00'),
    ('O109', 'PAID',  48000, '2026-12-10 09:20+00'),
    ('O110', 'PAID',   NULL, '2026-12-10 09:30+00');

CREATE TEMP TABLE ledger_evidence (
    evidence_id         bigint PRIMARY KEY,
    order_id            text NOT NULL,
    verified_amount_vnd numeric(14, 2),
    snapshot_id         text NOT NULL,
    verification_status text NOT NULL,
    trusted             boolean NOT NULL,
    verified_at         timestamptz NOT NULL
);

INSERT INTO ledger_evidence
    (evidence_id, order_id, verified_amount_vnd, snapshot_id,
     verification_status, trusted, verified_at)
VALUES
    (1, 'O101', 120000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:00+00'),
    (2, 'O102',  85000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:02+00'),
    (3, 'O104',  50000, 'snap-20261209-v1', 'FINAL', true,
     '2026-12-09 11:00+00'),
    (4, 'O105',  66000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:05+00'),
    (5, 'O105',  67000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:06+00'),
    (6, 'O106',  40000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:08+00'),
    (7, 'O107',  10000, 'snap-20261210-v1', 'FINAL', false,
     '2026-12-10 10:10+00'),
    (8, 'O109',  48000, 'snap-20261210-v1', 'PRELIMINARY', true,
     '2026-12-10 10:12+00'),
    (9, 'O110', 110000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:15+00');
~~~

Dữ liệu bao gồm các tình huống:

- `O101` và `O106`: có bằng chứng cuối, đáng tin và khớp tiền.
- `O102`: có bằng chứng cuối, đáng tin nhưng **lệch tiền 5.000 VND**.
- `O103`: không có dòng đối soát.
- `O104`: nguồn tham chiếu thuộc snapshot khác, không được chấp nhận theo policy mẫu.
- `O105`: hai chứng từ cạnh tranh cho cùng đơn và chưa có quy tắc chọn một.
- `O107`: tham chiếu có cùng số tiền nhưng `trusted = false`.
- `O108`: trạng thái đơn `NEW`, nằm ngoài phạm vi phép đối soát tiền đã trả.
- `O109`: chứng từ `PRELIMINARY`, chưa được xác minh cuối.
- `O110`: ứng viên thiếu amount, không thể thực hiện phép so sánh accuracy dù ledger có số tiền.

### 5.2. Tránh JOIN 1:N gây nhân số dòng

Nếu `candidate_orders` JOIN trực tiếp với `ledger_evidence`, `O105` tạo **hai dòng** và có thể làm sai số đếm, nhất là khi kết hợp với `WHERE amount_vnd = verified_amount_vnd`. Vì vậy, trước tiên xác định **số bằng chứng** trên một khóa, sau đó mới đưa ra kết luận.

~~~sql
CREATE TEMP VIEW evidence_by_order AS
SELECT
    order_id,
    COUNT(*) AS reference_rows,
    MIN(verified_amount_vnd) AS reference_amount,
    MIN(snapshot_id) AS reference_snapshot,
    MIN(verification_status) AS reference_status,
    BOOL_AND(trusted) AS source_trusted,
    MAX(verified_at) AS last_verified_at
FROM ledger_evidence
GROUP BY order_id;
~~~

Trong view này, `MIN(...)` chỉ dùng tạo cột đại diện cho trường hợp **có đúng một bằng chứng**; nếu `reference_rows > 1`, quy tắc phải gắn `AMBIGUOUS_REFERENCE` **trước khi so tiền**, không được suy đoán bản ghi nào đúng từ MIN/MAX.

Nếu dữ liệu thực chứa nhiều lần thanh toán hợp lệ cho một đơn, chính sách phải mô tả cách chọn **payment ID**, số tiền cuối hoặc tổng hợp sổ trước. Bản demo giả định đúng một chứng từ cuối cho mỗi đơn `PAID`.

### 5.3. Phân loại trạng thái theo thứ tự bảo vệ bằng chứng

~~~sql
CREATE TEMP VIEW accuracy_evaluation AS
SELECT
    o.order_id,
    o.order_status,
    o.amount_vnd,
    COALESCE(e.reference_rows, 0) AS reference_rows,
    e.reference_amount,
    e.reference_snapshot,
    e.reference_status,
    e.source_trusted,
    e.last_verified_at,
    CASE
        WHEN o.order_status IS NULL
          OR o.order_status NOT IN ('PAID', 'NEW', 'CANCELLED')
            THEN 'INVALID_CANDIDATE'
        WHEN o.order_status <> 'PAID'
            THEN 'NOT_APPLICABLE'
        WHEN o.amount_vnd IS NULL
            THEN 'INVALID_CANDIDATE'
        WHEN e.reference_rows IS NULL
            THEN 'UNMATCHED'
        WHEN e.reference_rows <> 1
            THEN 'AMBIGUOUS_REFERENCE'
        WHEN e.reference_snapshot
             IS DISTINCT FROM 'snap-20261210-v1'
            THEN 'STALE_REFERENCE'
        WHEN e.reference_status IS DISTINCT FROM 'FINAL'
            THEN 'PENDING_EVIDENCE'
        WHEN e.source_trusted IS DISTINCT FROM TRUE
            THEN 'UNTRUSTED_EVIDENCE'
        WHEN e.reference_amount IS NULL
            THEN 'INVALID_REFERENCE'
        WHEN e.last_verified_at >
             TIMESTAMPTZ '2026-12-10 12:00:00+00'
            THEN 'FUTURE_EVIDENCE'
        WHEN o.amount_vnd = e.reference_amount
            THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS accuracy_status
FROM candidate_orders AS o
LEFT JOIN evidence_by_order AS e
  ON e.order_id = o.order_id;

SELECT
    order_id, amount_vnd, reference_amount,
    reference_rows, accuracy_status
FROM accuracy_evaluation
ORDER BY order_id;
~~~

**Tại sao thứ tự `CASE` quan trọng?**

1. Bản ghi ngoài phạm vi (`NEW`) không được đếm vào mẫu số accuracy của đơn `PAID`.
2. Không so giá trị không có (`NULL`) với ledger rồi mặc định “không khớp”; phải ghi `INVALID_CANDIDATE`.
3. Không có, quá nhiều, sai snapshot, chưa chốt hoặc không tin cậy: **chưa được phép kết luận MATCH/MISMATCH**.
4. Chỉ sau khi hai giá trị đủ điều kiện so sánh mới đánh giá bằng nhau hay khác nhau.

Kết quả mong đợi:

| Đơn | `accuracy_status` | Kết luận nghiệp vụ |
| --- | --- | --- |
| O101 | `MATCH` | Đã xác minh và khớp |
| O102 | `MISMATCH` | Đã xác minh và lệch giá trị |
| O103 | `UNMATCHED` | Chưa có bằng chứng |
| O104 | `STALE_REFERENCE` | Bằng chứng không đúng snapshot yêu cầu |
| O105 | `AMBIGUOUS_REFERENCE` | Nhiều bằng chứng chưa chọn được |
| O106 | `MATCH` | Đã xác minh và khớp |
| O107 | `UNTRUSTED_EVIDENCE` | Giá trị giống nhau nhưng nguồn chưa tin cậy |
| O108 | `NOT_APPLICABLE` | Không phải đơn `PAID` |
| O109 | `PENDING_EVIDENCE` | Bằng chứng chưa cuối |
| O110 | `INVALID_CANDIDATE` | Thiếu giá trị cần so sánh |

Đáng chú ý, `O107` có **cùng số tiền** trong hai bảng nhưng **không được gán `MATCH`** vì tham chiếu chưa được chấp nhận. `O110` có amount thiếu, là lỗi completeness/validity của ứng viên; trạng thái accuracy vẫn là **chưa kết luận**, không gán bằng 0 hay tự điền tiền từ sổ.

Trong hệ thống thực, trường hợp một dòng đồng thời có nhiều vấn đề (ví dụ vừa stale vừa untrusted) nên lưu **tất cả cờ lỗi**, và dùng `accuracy_status` như **lý do chính** theo thứ tự ưu tiên. Không để thứ tự `CASE` vô tình xóa các bằng chứng phụ khi điều tra.

### 5.4. Tính accuracy và verification coverage từ số đếm gốc

~~~sql
WITH summary AS (
    SELECT
        COUNT(*) FILTER (
            WHERE order_status = 'PAID'
        ) AS eligible_rows,
        COUNT(*) FILTER (
            WHERE accuracy_status = 'MATCH'
        ) AS confirmed_matches,
        COUNT(*) FILTER (
            WHERE accuracy_status = 'MISMATCH'
        ) AS confirmed_mismatches,
        COUNT(*) FILTER (
            WHERE accuracy_status = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM accuracy_evaluation
),
metrics AS (
    SELECT
        *,
        confirmed_matches + confirmed_mismatches AS comparable_rows,
        eligible_rows - confirmed_matches - confirmed_mismatches
            AS unverified_rows
    FROM summary
)
SELECT
    *,
    ROUND(
        100.0 * comparable_rows / NULLIF(eligible_rows, 0), 2
    ) AS verification_coverage_pct,
    ROUND(
        100.0 * confirmed_matches / NULLIF(comparable_rows, 0), 2
    ) AS verified_accuracy_pct,
    ROUND(
        100.0 * unverified_rows / NULLIF(eligible_rows, 0), 2
    ) AS unverified_pct,
    ROUND(
        100.0 * confirmed_matches / NULLIF(eligible_rows, 0), 2
    ) AS confirmed_match_over_eligible_pct
FROM metrics;
~~~

Kết quả mẫu:

| Metric | Kết quả |
| --- | ---: |
| Tổng số dòng | 10 |
| Đơn `PAID` cần kiểm chứng – `eligible_rows` | **9** |
| `NOT_APPLICABLE` | **1** |
| `MATCH` | **2** |
| `MISMATCH` | **1** |
| `comparable_rows` | **3** |
| `unverified_rows` | **6** |
| `verification_coverage_pct` | **33,33%** |
| `verified_accuracy_pct` | **66,67%** |
| `unverified_pct` | **66,67%** |
| `confirmed_match_over_eligible_pct` | **22,22%** |

**Không báo “accuracy của cả batch = 66,67%”**: đó chỉ là tỷ lệ khớp **trong 3/9 đơn đã đối chiếu được**. Cũng không gọi `22,22%` là “accuracy batch”: đó là phần đã **chứng minh khớp** trên toàn bộ các đơn cần kiểm chứng.

Một màn hình giám sát nên hiển thị song song: **coverage 33,33%**, **khớp 2/3**, **lệch 1/3**, **chưa xác minh 6/9**, và nhóm nguyên nhân chưa xác minh. Việc thiếu bằng chứng có thể có tác động lớn hơn một tỷ lệ accuracy nhìn rất đẹp.

### 5.5. Phân tích nguyên nhân thiếu bằng chứng

~~~sql
SELECT
    accuracy_status,
    COUNT(*) AS order_count
FROM accuracy_evaluation
GROUP BY accuracy_status
ORDER BY accuracy_status;

SELECT
    order_id,
    accuracy_status,
    reference_rows,
    reference_snapshot,
    reference_status,
    source_trusted
FROM accuracy_evaluation
WHERE accuracy_status NOT IN ('MATCH', 'MISMATCH', 'NOT_APPLICABLE')
ORDER BY order_id;
~~~

Kết quả thứ hai cung cấp đúng **sáu đơn** cần bổ sung dữ liệu hoặc xử lý trước khi kết luận accuracy. Có thể nhóm theo `source_system`, `partition`, `verification_status`, `rule_version` để phát hiện nguồn nào làm giảm coverage.

Đối với màn hình BI hoặc API, nên trả **mã trạng thái có cấu trúc**, chẳng hạn:

~~~json
{
  "order_id": "O103",
  "amount_vnd": 75000,
  "accuracy": {
    "evidence_status": "UNVERIFIED",
    "comparison_result": "UNDETERMINED",
    "reason_code": "UNMATCHED",
    "reference_system": "PAYMENT_LEDGER",
    "source_snapshot_id": "snap-20261210-v1",
    "verified_at": null
  }
}
~~~

`verified_at: null` ở đây có nghĩa **chưa có thời điểm xác minh**, không mang nghĩa “đã kiểm chứng và sai”. Khi thiết kế API, không nên trả `is_accurate: true` chỉ vì `mismatch_count = 0`.

## 6. Phân biệt “chưa kết luận” với sai khác đã được xác minh

### 6.1. Một quy tắc chất lượng có ba kết quả cơ bản

Với một phép kiểm chứng, dạng tư duy hữu ích là:

\[
\operatorname{compare}(x,r)=
\begin{cases}
\text{UNKNOWN} & \text{thiếu bằng chứng hợp lệ},\\
\text{MATCH} & \text{bằng chứng hợp lệ và }x=r,\\
\text{MISMATCH} & \text{bằng chứng hợp lệ và }x\neq r.
\end{cases}
\]

`UNKNOWN` có thể được chia thành các lý do như `UNMATCHED`, `STALE_REFERENCE` và `PENDING_EVIDENCE`. Không nên dùng phép phủ định logic `NOT MATCH` để gộp `UNKNOWN` và `MISMATCH` thành một lỗi accuracy đã chứng minh.

Trong SQL, điều kiện `o.amount_vnd <> e.reference_amount` trả về `UNKNOWN` nếu một bên `NULL`; `WHERE` sẽ loại kết quả đó. Nếu chỉ đếm `COUNT(*) FILTER (WHERE amount_vnd <> reference_amount)`, các dòng không so sánh được **biến mất khỏi lỗi** và có thể tạo cảm giác “không có sai khác”. Phải **đánh dấu trạng thái trước khi tổng hợp**.

### 6.2. Khi bằng chứng xuất hiện sau kỳ kiểm tra

Giả sử `O103` chưa có ledger ở 12:00 nhưng có chứng từ cuối lúc 12:30. Quy trình đúng:

1. Giữ kết quả cũ là `UNMATCHED` **tại `as_of = 12:00`**.
2. Ghi sự kiện bằng chứng đến muộn, tham chiếu `evidence_id` và snapshot mới.
3. Tính lại đối soát theo mốc chốt mới, với quy tắc chọn chứng từ và dữ liệu ứng viên đúng phiên bản.
4. Sinh **kết quả xác minh mới** và giữ audit trail thay vì sửa lén bản ghi lịch sử.
5. Nếu có số liệu đã công bố, đánh giá nhu cầu backfill hoặc công bố phiên bản thay thế.

Một báo cáo thời điểm 12:00 không nên bị thay đổi âm thầm chỉ vì ledger đến lúc 12:30. Với pipeline cần tái lập, lưu `evaluation_run_id`, `as_of`, `input_snapshot`, `reference_snapshot` và `policy_version`.

### 6.3. Khi nguồn tham chiếu chính nó không tin cậy

Nếu các bản ghi sổ bị tranh chấp, có hai bản ghi cùng khóa hoặc đã bị thu hồi:

- Không chọn ngẫu nhiên một dòng bằng `MIN`/`MAX` rồi gán kết luận.
- Không dùng giá trị tự ghi ở hệ thống cần kiểm tra làm “nguồn xác minh” cho chính nó, trừ khi hợp đồng có cơ chế chứng thực độc lập.
- Đánh dấu `UNTRUSTED_EVIDENCE` hoặc `AMBIGUOUS_REFERENCE`, kèm chủ sở hữu hệ thống đối soát.
- Nếu cần nguồn thứ hai, phải ghi rõ hệ thống nào có thẩm quyền quyết định khi hai nguồn khác nhau.
- Đừng tự làm tròn/ép currency để khớp nếu chưa có quy tắc nghiệp vụ và bằng chứng tỷ giá.

**Accuracy là thuộc tính so với một chuẩn được công nhận**, không phải “hai bảng giống nhau là đúng” trong mọi trường hợp. Hai bảng có thể đồng thời sao chép cùng một lỗi.

## 7. Quality gate: quyết định công bố khi accuracy chưa xác minh

Cần phân biệt **trạng thái từng phép kiểm chứng** với **quyết định công bố batch**:

| Tình huống | Trạng thái accuracy | Gate theo ví dụ tài chính |
| --- | --- | --- |
| Mọi đơn `PAID` có bằng chứng cuối, hợp lệ và khớp | `MATCH` | PASS, nếu các chiều chất lượng khác cũng đạt. |
| Một đơn có bằng chứng cuối và lệch tiền | `MISMATCH` | **BLOCK**; yêu cầu điều tra và sửa. |
| Ledger chưa tới hạn đồng bộ và một số đơn chưa có chứng từ | `UNMATCHED / PENDING_EVIDENCE` | **HOLD** đến hạn đối soát; không tự PASS. |
| Đã quá SLA nhưng vẫn thiếu chứng từ bắt buộc | `UNMATCHED` – accuracy chưa kết luận | **BLOCK** do thiếu bằng chứng/coverage, không tự đổi thành `MISMATCH`. |
| Chứng từ không cùng snapshot, chưa đáng tin hoặc nhiều nguồn mâu thuẫn | `STALE / UNTRUSTED / AMBIGUOUS` | HOLD hoặc BLOCK theo thời hạn và policy. |
| Không có đơn nào trong phạm vi `PAID` | `NOT_APPLICABLE` cho các đơn `NEW` | Trả N/A cho phép đo; kiểm tra riêng kỳ vọng có đơn hay không, không tự 100%. |

Không được dùng một điểm “chất lượng tổng” đẹp để bỏ qua **accuracy chưa xác minh đủ coverage**. Với dữ liệu tài chính, ví dụ chính sách bắt buộc có **100% verification coverage** và **0 mismatch** trước khi công bố. Với phân tích khám phá, có thể cho phép partial publish nhưng phải ghi **nhãn thiếu bằng chứng, phạm vi, độ phủ, nguồn và thời hạn xử lý**.

### 7.1. Logic ưu tiên

Khi đồng thời có lỗi đã chứng minh và bằng chứng còn thiếu, nên lưu **tất cả findings**. Chính sách minh họa:

- Có `MISMATCH` đã xác minh → **BLOCK** ngay, không chờ những dòng chưa đủ chứng từ để che lỗi đã biết.
- Không có mismatch nhưng còn `UNVERIFIED` trước deadline → **HOLD**.
- Không có mismatch nhưng còn `UNVERIFIED` sau deadline → **BLOCK** do thiếu coverage/bằng chứng.
- Tất cả đủ bằng chứng và khớp → accuracy gate **PASS** (các gate khác vẫn có thể BLOCK).
- Tập eligible rỗng → accuracy metric **NOT_APPLICABLE**; gate tổng cần xác nhận liệu khoảng dữ liệu rỗng có được kỳ vọng không.

Một trạng thái `HOLD` không được kéo dài vô hạn: hệ thống cần deadline, owner và quy tắc chuyển sang sự cố nếu không có bằng chứng.

## 8. Java 17+: một bộ quyết định giữ nguyên trạng thái UNKNOWN

Ví dụ Java 17+ dưới đây dùng thư viện chuẩn, nhận trạng thái đã phân loại từ SQL. Bộ quyết định phân biệt **sự thật giá trị** (`MATCH/MISMATCH`), **độ phủ xác minh** và **thời hạn xử lý bằng chứng**.

~~~java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

public class AccuracyVerificationGate {
    enum AccuracyStatus {
        MATCH,
        MISMATCH,
        UNMATCHED,
        PENDING_EVIDENCE,
        STALE_REFERENCE,
        AMBIGUOUS_REFERENCE,
        UNTRUSTED_EVIDENCE,
        INVALID_REFERENCE,
        INVALID_CANDIDATE,
        NOT_APPLICABLE
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Evaluation(
        Gate gate,
        long eligibleRows,
        long comparableRows,
        long confirmedMatches,
        long unverifiedRows,
        List<String> findings
    ) {}

    static Evaluation evaluate(
            List<AccuracyStatus> statuses,
            boolean requiredChecksComplete,
            boolean evidenceDeadlinePassed) {

        if (statuses == null) {
            return new Evaluation(
                Gate.HOLD, 0, 0, 0, 0,
                List.of("NO_EVALUATION_RESULTS"));
        }

        Map<AccuracyStatus, Long> counts =
            new EnumMap<>(AccuracyStatus.class);

        for (AccuracyStatus status : statuses) {
            if (status == null) {
                return new Evaluation(
                    Gate.HOLD, 0, 0, 0, 0,
                    List.of("INVALID_STATUS"));
            }
            counts.merge(status, 1L, Long::sum);
        }

        long notApplicable = counts.getOrDefault(
            AccuracyStatus.NOT_APPLICABLE, 0L);
        long eligible = statuses.size() - notApplicable;
        long matches = counts.getOrDefault(
            AccuracyStatus.MATCH, 0L);
        long mismatches = counts.getOrDefault(
            AccuracyStatus.MISMATCH, 0L);
        long comparable = matches + mismatches;
        long unverified = eligible - comparable;

        List<String> findings = new ArrayList<>();

        if (mismatches > 0) {
            findings.add("CONFIRMED_MISMATCH");
        }
        if (unverified > 0) {
            findings.add("ACCURACY_NOT_VERIFIED");
        }
        if (!requiredChecksComplete) {
            findings.add("REQUIRED_CHECKS_INCOMPLETE");
        }
        if (eligible == 0) {
            findings.add("NO_ELIGIBLE_ORDERS");
        }

        Gate gate;
        if (mismatches > 0) {
            gate = Gate.BLOCK; // lỗi đã xác minh không bị che bởi UNKNOWN
        } else if (!requiredChecksComplete || eligible == 0) {
            gate = Gate.HOLD;
        } else if (unverified > 0) {
            gate = evidenceDeadlinePassed ? Gate.BLOCK : Gate.HOLD;
        } else {
            gate = Gate.PASS;
        }

        return new Evaluation(gate, eligible, comparable,
            matches, unverified, List.copyOf(findings));
    }

    public static void main(String[] args) {
        List<AccuracyStatus> batch = List.of(
            AccuracyStatus.MATCH,             // O101
            AccuracyStatus.MISMATCH,          // O102
            AccuracyStatus.UNMATCHED,         // O103
            AccuracyStatus.STALE_REFERENCE,   // O104
            AccuracyStatus.AMBIGUOUS_REFERENCE, // O105
            AccuracyStatus.MATCH,             // O106
            AccuracyStatus.UNTRUSTED_EVIDENCE, // O107
            AccuracyStatus.NOT_APPLICABLE,     // O108
            AccuracyStatus.PENDING_EVIDENCE,   // O109
            AccuracyStatus.INVALID_CANDIDATE   // O110
        );

        System.out.println(evaluate(batch, true, false));
        // BLOCK: có MISMATCH đã xác minh, còn 6 dòng chưa xác minh

        List<AccuracyStatus> pending = List.of(
            AccuracyStatus.MATCH,
            AccuracyStatus.PENDING_EVIDENCE
        );
        System.out.println(evaluate(pending, true, false).gate());
        // HOLD trước deadline

        System.out.println(evaluate(pending, true, true).gate());
        // BLOCK sau deadline, nhưng không biến PENDING thành MISMATCH
    }
}
~~~

**Giới hạn của demo:** Java nhận **danh sách trạng thái đã phân loại**, chưa tự truy cập ledger. Để tránh PASS giả, sản xuất cần chứng minh số trạng thái khớp **số đơn `PAID` trong manifest/snapshot**, mọi check bắt buộc đã hoàn tất, cùng `policy_version` và `as_of`, không mất dòng khi chuyển sang Java. `requiredChecksComplete = true` không được đặt tùy tiện nếu có rule chưa chạy.

Java trả HOLD khi không có đơn đủ điều kiện trong ví dụ; hệ thống có manifest xác nhận khoảng thời gian không phát sinh đơn có thể ghi `NOT_APPLICABLE` thay vì HOLD ở gate accuracy, nhưng gate dữ liệu tổng phải đánh giá completeness của nguồn.

## 9. Thiết kế schema và API để giữ được sự không chắc chắn

### 9.1. Không chỉ lưu một cột boolean

Thay vì:

~~~sql
-- Không nên dùng duy nhất cờ này cho toàn bộ trạng thái:
-- is_accurate BOOLEAN
~~~

Nên lưu một bản ghi kiểm chứng có các trường:

| Thuộc tính | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `entity_type`, `entity_id` | `ORDER`, `O103` | Đối tượng và khóa được kiểm tra. |
| `accuracy_status` | `UNMATCHED` | Trạng thái chi tiết, không gộp UNKNOWN thành lỗi đúng/sai. |
| `evidence_state` | `UNVERIFIED` | Có đủ bằng chứng hợp lệ để kết luận không? |
| `comparison_result` | `UNDETERMINED` | Kết luận giá trị tại thời điểm đánh giá. |
| `reason_code` | `REFERENCE_NOT_FOUND` | Giải thích nguyên nhân. |
| `rule_id` / `rule_version` | `orders.amount_accuracy@v1` | Có thể tái lập phép kiểm tra. |
| `reference_system` | `PAYMENT_LEDGER` | Nguồn có thẩm quyền để so sánh. |
| `reference_snapshot_id` | `snap-20261210-v1` | Ngữ cảnh ảnh chụp nguồn. |
| `as_of` | `2026-12-10T12:00:00Z` | Mốc đánh giá và SLA. |
| `checked_at`, `recheck_due_at` | Thời gian xử lý | Vận hành tự động tái kiểm chứng. |
| `evaluation_run_id`, `evidence_id` | ID lần chạy/chứng từ | Truy vết và audit. |

Với dữ liệu tài chính hoặc thông tin cá nhân, chỉ đưa các nhãn **dataset, rule, partition, status, source_system** vào hệ metric; không đưa số tài khoản, mã khách hàng, payload hoặc giá trị nhạy cảm vào nhãn time series. Bằng chứng chi tiết cần lưu có phân quyền.

### 9.2. Biểu diễn trên dashboard

Một dashboard có thể trình bày:

| Kết quả | Số lượng trong ví dụ | Diễn giải |
| --- | ---: | --- |
| **Đã xác minh và khớp** | 2 | Có bằng chứng cuối được chấp nhận. |
| **Đã xác minh và lệch** | 1 | Có sai khác cần xử lý. |
| **Chưa xác minh** | 6 | Không được gọi là đúng hoặc sai accuracy. |
| **Không áp dụng** | 1 | Đơn `NEW` ngoài phạm vi đối soát. |

Nên có biểu đồ tỷ lệ coverage và drill-down theo **lý do chưa xác minh**, **tuổi của bằng chứng**, **thời gian từ khi ghi nhận đến khi xác minh**, **nguồn**, **phân vùng**, **nhóm nghiệp vụ**. Một `UNKNOWN` tồn tại quá SLA đáng ưu tiên hơn một `UNKNOWN` mới xuất hiện trong cửa sổ đồng bộ bình thường.

**Cảnh báo tỷ lệ:** khi gộp nhiều phân vùng/nguồn, cộng **số đã xác minh** và **số đủ điều kiện** rồi mới chia. Không lấy trung bình `verified_accuracy_pct` của hai nhóm nếu cỡ mẫu khác nhau, và không đưa nhóm `NOT_APPLICABLE` vào mẫu số accuracy.

### 9.3. Kiểm tra API và downstream

Kiểm thử ít nhất các tình huống:

- API trả `UNMATCHED` nhưng downstream có coi là `MATCH` vì thấy `mismatch=false` hay không?
- Consumer có được phân biệt `NOT_APPLICABLE` và `NOT_VERIFIED` không?
- Khi bảng tham chiếu chưa chốt, có ai tự thay `NULL` bằng 0 rồi làm sai phép đối soát?
- Khi reference có nhiều dòng, query có nhân bản bản ghi và làm tăng giả độ phủ không?
- Khi có reference mới, hệ thống có tạo **kết quả evaluation mới** kèm version thay vì âm thầm thay trạng thái lịch sử không?
- Khi policy đổi, dashboard có ghi rõ **rule version** trước/sau và gắn chú thích biến động không?

## 10. Khắc phục các kết quả chưa xác minh

Không nên ép tất cả dòng chưa có kết luận vào cùng một hàng đợi xử lý. Phân loại nguyên nhân để can thiệp đúng nơi:

| Nguyên nhân | Hướng điều tra | Hành động khi quá hạn |
| --- | --- | --- |
| `UNMATCHED` | Sai khóa JOIN, mất sự kiện sổ, chưa đồng bộ, khác partition hoặc khóa thanh toán | Đối chiếu source manifest; replay hoặc bổ sung quan hệ chuẩn; BLOCK nếu bắt buộc. |
| `PENDING_EVIDENCE` | Chứng từ chưa chốt, webhook đang xử lý, watermark chưa qua | Chờ đến SLA, cảnh báo backlog; HOLD → BLOCK nếu quá hạn. |
| `STALE_REFERENCE` | Sai snapshot, cache cũ, chưa cập nhật bảng tham chiếu | Nạp snapshot được duyệt; tái kiểm chứng. |
| `AMBIGUOUS_REFERENCE` | Nhiều chứng từ do retry, thanh toán từng phần hoặc conflict | Xác định grain/transaction ID; đối soát/chọn bản cuối theo policy. |
| `UNTRUSTED_EVIDENCE` | Nguồn chưa được duyệt, chữ ký/chứng thực không đạt, chứng từ bị thu hồi | Liên hệ owner, thay bằng nguồn có thẩm quyền và lưu audit. |
| `INVALID_REFERENCE` | Thiếu giá trị hoặc currency/đơn vị không phù hợp | Sửa upstream và contract, không tự điền. |
| `INVALID_CANDIDATE` | Dữ liệu ứng viên thiếu hoặc sai miền | Quarantine/sửa tại nguồn rồi kiểm tra lại; không tự coi là MISMATCH. |

Quy trình kiểm soát:

1. **Giữ nguyên bằng chứng gốc:** ID, payload có phân quyền, mốc chốt, quy tắc, trạng thái và nguồn chứng thực.
2. **Khoanh vùng:** tìm nhóm/ngày/nguồn làm coverage giảm; so manifest và tính đầy đủ của reference.
3. **Phân loại nguyên nhân:** chưa đến hạn, lỗi kỹ thuật, khác grain, thiếu quan hệ, sai dữ liệu thực sự.
4. **Sửa tại nguồn hoặc khôi phục pipeline:** đồng bộ hoặc replay idempotent theo khóa phù hợp; không sửa số tiền chỉ để làm khớp.
5. **Tái kiểm chứng:** chạy lại cùng hoặc phiên bản policy được duyệt, lưu trạng thái mới và so số lượng theo trước/sau.
6. **Công bố có kiểm soát:** nếu gate đạt, publish snapshot; nếu chưa đạt, tiếp tục HOLD/BLOCK hoặc ngoại lệ đã được phê duyệt với phạm vi và thời hạn.
7. **Giám sát tái diễn:** đo phần trăm chưa xác minh theo tuổi, số lần recheck, nguyên nhân và thời gian khắc phục.

**Đừng tự nâng trạng thái thành MATCH sau khi đơn giản có thêm dòng ledger.** Vẫn phải xác nhận dòng đó đúng khóa, cùng snapshot, đúng đơn vị, đáng tin và đã chốt.

## 11. Bài tập thực hành

Dùng các bảng `candidate_orders`, `ledger_evidence` và view `accuracy_evaluation` ở phần 5:

1. **Phân loại:** giải thích vì sao O103 là `UNMATCHED`, O104 là `STALE_REFERENCE`, O105 là `AMBIGUOUS_REFERENCE` và O107 là `UNTRUSTED_EVIDENCE` dù các dòng có thể mang số tiền dương.
2. **Chạy SQL:** xác nhận `MATCH = 2`, `MISMATCH = 1`, `NOT_APPLICABLE = 1` và `UNVERIFIED = 6`. Tính coverage, accuracy trên tập đã xác minh và tỷ lệ chưa xác minh.
3. **Thiếu bằng chứng:** xóa chứng từ O106 ở bảng tham chiếu trong session thử nghiệm. Trạng thái của O106 thay đổi ra sao? Có được gọi O106 là MISMATCH không?
4. **Nguồn tham chiếu cũ:** đổi O104 sang snapshot đã đăng ký và chạy lại profile. Những điều kiện nào khác vẫn phải kiểm tra trước khi gán MATCH?
5. **Bằng chứng bị tranh chấp:** giữ hai chứng từ O105 có số tiền khác nhau. Chứng minh vì sao `INNER JOIN` + `WHERE amount = ledger_amount` có thể làm O105 “khớp” sai nếu chỉ giữ một bản ghi.
6. **Validity và accuracy:** O110 thiếu amount nhưng ledger có số tiền. Dòng này có lỗi chất lượng nào chắc chắn và accuracy nên biểu diễn ra sao?
7. **Sau hạn đồng bộ:** O103 vẫn `UNMATCHED` sau deadline. Gate có thể BLOCK vì điều gì? Tại sao không đổi `accuracy_status` thành `MISMATCH`?
8. **Java gate:** với lô mẫu, xác định trạng thái. Sau khi sửa O102 để MATCH nhưng vẫn còn 6 dòng chưa xác minh, so kết quả trước và sau deadline.
9. **Công bố có điều kiện:** thiết kế metadata cho báo cáo phân tích cho phép công bố các đơn đã xác minh, trong khi báo cáo tài chính yêu cầu 100% coverage; nêu khác biệt giữa hai quality gate.
10. **Ước lượng từ mẫu:** chỉ kiểm tra ngẫu nhiên 50 trong 10.000 dòng, thấy 49 khớp. Thiết kế cách báo cáo **estimated accuracy** tách biệt với **verified coverage**, không tự kết luận 99% toàn bộ dữ liệu đã được xác minh.

### Đáp án kiểm tra nhanh

Có **10 bản ghi**, gồm **9 đơn PAID** trong phạm vi kiểm chứng và **1 đơn NEW** không áp dụng. Trong 9 đơn PAID: **2 đã khớp**, **1 đã lệch**, **6 chưa xác minh được**. Do đó `verification_coverage_pct = 3/9 = 33,33%`, `verified_accuracy_pct = 2/3 = 66,67%` và `unverified_pct = 6/9 = 66,67%`. Lô vẫn **BLOCK** theo chính sách tài chính vì O102 có sai khác đã được chứng minh, dù một số bằng chứng khác còn thiếu. Nếu mọi mismatch được sửa nhưng vẫn thiếu bằng chứng, gate **HOLD trước hạn** và **BLOCK sau hạn**, không suy diễn các dòng chưa biết thành sai giá trị.

## Ghi nhớ

**Không xác minh được tính chính xác là một kết quả cần biểu diễn minh bạch, không phải khoảng trống để tự điền “đúng” hoặc “sai”.** Hãy giữ riêng **MATCH**, **MISMATCH**, **NOT_APPLICABLE** và các lý do **UNVERIFIED**; luôn báo **coverage cùng với accuracy trên tập đã kiểm chứng**, kèm nguồn, snapshot, đơn vị, trạng thái chứng từ, mốc thời gian và phiên bản luật. Một hệ thống DATA_QUALITY đáng tin không chỉ phát hiện sai lệch đã chứng minh mà còn **biết khi nào mình chưa đủ bằng chứng để kết luận**, kiểm soát công bố và tái kiểm chứng khi bằng chứng mới đến.
