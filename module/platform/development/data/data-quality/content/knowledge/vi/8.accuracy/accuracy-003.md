# Đánh giá độ mới và độ tin cậy của dữ liệu tham chiếu

## 1. Một nguồn đối soát “đúng định dạng” vẫn có thể dẫn tới kết luận sai

Giả sử pipeline doanh thu nhận đơn hàng từ `WEB` và `PARTNER`. Nhóm vận hành muốn xác minh `gross_amount` trên mỗi đơn bằng bảng hóa đơn `verified_invoices` do bộ phận tài chính phát hành. Hai nguồn dữ liệu có đủ cột, giá trị số có thể parse được và phép JOIN trả về kết quả. Nhưng điều đó **chưa chứng minh đối soát là đáng tin cậy**:

- Danh sách hóa đơn mới tải về có thể chỉ chứa **70%** hóa đơn của kỳ hiện tại.
- Một phiên bản đã được tải đủ có thể **chưa được chủ dữ liệu phê duyệt**.
- Hóa đơn có thể đã được điều chỉnh sau khi bảng tham chiếu được chụp.
- JOIN có thể khớp **nhầm phiên bản** hóa đơn hoặc nhân dòng do khoảng thời gian hiệu lực chồng nhau.
- Bảng tham chiếu có thể được **sao chép từ chính bảng đơn hàng** đang kiểm tra: hai bên khớp nhau nhưng không cung cấp chứng cứ độc lập về tính chính xác.

Trong module **DATA_QUALITY**, **tính chính xác (accuracy)** yêu cầu dữ liệu phản ánh đúng đối tượng, sự kiện hoặc giá trị thực tế theo bằng chứng phù hợp. **Dữ liệu tham chiếu** là một trong những nguồn bằng chứng đó; tuy nhiên **độ mới (freshness)** và **độ tin cậy (trustworthiness)** của chính nguồn tham chiếu phải được đánh giá trước khi sử dụng.

Điểm then chốt:

> **Tham chiếu mới không đương nhiên đúng; tham chiếu được phê duyệt không đương nhiên còn cập nhật; và một phép đối chiếu thành công không đương nhiên chứng minh tính chính xác nếu hai phía không độc lập hoặc không cùng ngữ nghĩa.**

Bài học thuộc chương **Tính chính xác**, nhưng liên hệ với năm chiều còn lại: **đầy đủ** của tập tham chiếu, **hợp lệ** của schema và miền mã, **nhất quán** của ánh xạ, **duy nhất** của bản ghi hiệu lực và **kịp thời** của lần cập nhật. Từng chiều giải quyết một điều kiện để sử dụng tham chiếu làm bằng chứng accuracy.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **tuổi dữ liệu tham chiếu**, **watermark**, **thời gian hiệu lực nghiệp vụ** và **thời gian phát hành phiên bản**.
2. Đánh giá độ tin cậy qua **thẩm quyền nguồn, lineage, độc lập đối soát, phê duyệt, tính toàn vẹn và độ bao phủ**.
3. Chọn đúng bản tham chiếu **as-of** cho giao dịch và cố định `reference_version` theo lần chạy.
4. Phân loại kết quả `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED` cùng nguyên nhân nguồn tham chiếu.
5. Viết SQL PostgreSQL và Java 17 để kiểm tra release, độ mới, tra cứu có hiệu lực và so sánh giá trị.
6. Tính các chỉ số reference readiness, lookup/audit coverage, accuracy rate và đưa vào quality gate, quarantine, cảnh báo pipeline.

## 2. Độ mới không phải một con số duy nhất

Hệ thống thường có ít nhất **bốn mốc thời gian** liên quan một bản dữ liệu tham chiếu:

| Mốc thời gian | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| `valid_from` / `valid_to` | **Hiệu lực nghiệp vụ** của một giá trị/mối quan hệ. | Mã, giá hoặc hóa đơn nào áp dụng tại thời điểm giao dịch? |
| `source_watermark` | Mốc mà nguồn xác nhận đã bao phủ những thay đổi đến thời điểm đó, theo ngữ nghĩa pipeline đã định. | Những sự kiện đến thời điểm nào đã được phản ánh đầy đủ? |
| `fetched_at` | Lúc hệ thống lấy dữ liệu tham chiếu. | Bản copy đã được đồng bộ từ bao giờ? |
| `published_at` / `approved_at` | Lúc bản tham chiếu được công bố/phê duyệt để dùng. | Bản này có được phép phục vụ consumer hay chưa? |

Ví dụ: ngày 10/12 lúc 11:00, một snapshot được tải lúc 10:05, có `source_watermark = 10:00` và được duyệt lúc 10:15. Nếu SLA tham chiếu không quá 2 giờ so với watermark, nó đang **đủ mới** cho nhiều kiểm tra hiện tại. Tuy nhiên, một đơn phát sinh lúc **10:30** chưa chắc đã được bao phủ bởi snapshot chỉ cam kết đến 10:00.

Với một đơn phát sinh từ tháng trước, bản tham chiếu phát hành hôm qua có thể chứa lịch sử hiệu lực phù hợp; bản “mới nhất” không nhất thiết là lựa chọn duy nhất. Điều cần là **đúng khoảng thời gian hiệu lực, đủ bằng chứng và version được chốt cho mục đích đối soát**.

### 2.1. Độ trễ so với watermark

Với mốc đánh giá `evaluated_at` và mốc nguồn `source_watermark`:

\[
\mathrm{ReferenceAge}
= \mathrm{evaluated\_at}-\mathrm{source\_watermark}
\]

Một ví dụ chính sách **đào tạo** là `0 <= ReferenceAge <= 2 giờ`. Cần kiểm tra cả trường hợp mốc nguồn ở tương lai: độ tuổi âm có thể phản ánh đồng hồ sai, định nghĩa watermark khác nhau hoặc vấn đề đồng bộ, không được tự coi là “rất mới”.

**Đừng nhầm** `evaluated_at - fetched_at` với `evaluated_at - source_watermark`. Một job tải lại bảng cũ lúc 10:59 không thể biến dữ liệu thực chất dừng ở 07:00 thành dữ liệu cập nhật đến 10:59.

Watermark còn phụ thuộc hợp đồng nguồn: một số hệ thống ghi “đã nhận sự kiện đến T” chứ **không cam kết đầy đủ mọi sự kiện trước T**. Muốn đo độ bao phủ chính xác cần xác nhận semantics, khả năng đến muộn và cơ chế reconciliation/manifest của nguồn.

### 2.2. Hai chế độ sử dụng bản tham chiếu

- **Đối soát dữ liệu gần thời gian thực:** thường yêu cầu watermark gần `evaluated_at`, release đã phê duyệt và coverage của thời điểm sự kiện. Nếu bản tham chiếu quá cũ, tạm dừng kết luận accuracy thay vì gán dữ liệu nguồn là sai.
- **Tái hiện kiểm toán lịch sử:** ưu tiên đúng bản tham chiếu, quy tắc và điều kiện thời gian **đã dùng ở lần đánh giá gốc**. Việc snapshot đó không còn mới so với ngày hôm nay không làm mất giá trị tái hiện. Nếu muốn áp thông tin hiện hành để đánh giá lại lịch sử, tạo một run **re-evaluate** riêng.

## 3. Độ tin cậy của tham chiếu gồm những gì?

Một nguồn có thể cập nhật đúng giờ nhưng sai nội dung; một nguồn khác có nội dung được kiểm toán tốt nhưng cập nhật chậm. Đừng gộp hai vấn đề vào một nhãn “good reference”.

| Tiêu chí | Cách kiểm chứng | Rủi ro nếu bỏ qua |
|---|---|---|
| **Thẩm quyền (authority)** | Ai sở hữu và được quyền xác nhận giá trị? Có quy trình phê duyệt không? | Dùng bảng nháp hoặc nguồn không có trách nhiệm pháp lý/nghiệp vụ. |
| **Nguồn gốc (provenance/lineage)** | Hệ thống tạo, quá trình xử lý, mã phiên bản, thời gian chụp, checksum. | Không truy được vì sao giá trị thay đổi. |
| **Độc lập đối soát** | Tham chiếu được xác nhận từ chứng từ/quy trình độc lập với dữ liệu cần kiểm tra? | Hai bảng cùng sinh từ một lỗi nên “khớp giả”. |
| **Tính toàn vẹn (integrity)** | Kiểm tra checksum/chữ ký theo quy trình; định dạng và schema khớp. | Bản tải lỗi, bị sửa sai hoặc nhận nhầm version. |
| **Tính đầy đủ (coverage)** | Đúng manifest/partition, số dòng dự kiến, phạm vi nguồn/kỳ, watermark có ngữ nghĩa rõ. | JOIN không thấy hóa đơn rồi quy kết đơn hàng sai. |
| **Duy nhất và thời gian hiệu lực** | Không trùng khóa/không có khoảng hiệu lực chồng lấn cho cùng khóa trong một version. | JOIN nhân dòng, chọn nhầm giá trị hoặc đếm lỗi sai. |
| **Độ mới và tính sẵn sàng** | SLA watermark, thời gian công bố, trạng thái release và tiến độ tải. | Đánh giá theo tham chiếu chưa cập nhật hoặc chưa hoàn thành. |
| **Độ phù hợp ngữ nghĩa** | Cùng đơn vị tiền, thuế/phí, loại nghiệp vụ, thời điểm và cách làm tròn. | So sánh hai số có nghĩa khác nhau rồi kết luận mismatch. |

### Bốn câu hỏi bắt buộc trước khi gọi nguồn tham chiếu là “chuẩn”

1. **Ai xác nhận?** Bảng `verified_invoices` phải thực sự là chứng từ đã được bộ phận tài chính xác nhận, không đơn thuần là tên bảng. Cần owner và quy trình sửa sai.
2. **Dữ liệu được tạo độc lập đến mức nào?** Nếu `verified_amount` chỉ được copy từ `staging_orders.claimed_amount`, phép bằng nhau không có giá trị chứng minh accuracy.
3. **Đối tượng nào được bao phủ?** Tất cả đơn? Chỉ đơn phát hành hóa đơn? Chỉ mẫu kiểm toán? Không thể suy tỷ lệ accuracy của toàn bộ nguồn từ một mẫu có thiên lệch.
4. **Bằng chứng đúng thời điểm và đúng nghĩa không?** Một hóa đơn đã bị điều chỉnh có thể có nhiều phiên bản; số tiền trước thuế khác số tiền phải thu sau phí vận chuyển.

**Checksum là cần nhưng không đủ.** Nó cho biết bản dữ liệu phù hợp dấu vết chuyển giao được kỳ vọng, không chứng minh các con số trong bản đó là đúng thực tế. Tương tự, dấu “approved” không thay thế kiểm tra coverage hoặc freshness.

## 4. Mô hình dữ liệu: tách release, bản ghi tham chiếu và kết quả đối soát

Ví dụ một pipeline nhận:

**Bảng đầu vào `staging_orders`**

| Trường | Ý nghĩa |
|---|---|
| `batch_id`, `ingest_row_id` | Một dòng đã nhận, truy vết được cả dòng lặp. |
| `source_system` | Nguồn đơn: WEB, POS, PARTNER. |
| `order_id`, `invoice_id` | Khóa nghiệp vụ đơn và chứng từ được khai báo. |
| `claimed_gross_amount` | Số tiền tổng trước các khoản điều chỉnh theo contract, kiểu `numeric(18,2)`. |
| `currency_code` | Mã tiền tệ của số tiền đang so sánh. |
| `event_at` | Thời điểm nghiệp vụ, kiểu `timestamptz`. |

**Bảng phát hành tham chiếu `dq_ref_release`**

```text
dq_ref_release(
    dataset_id              text,
    reference_version       text,
    source_id               text,
    source_watermark        timestamptz,
    fetched_at              timestamptz,
    published_at            timestamptz,
    approved_at             timestamptz,
    status                  text,     -- APPROVED / DRAFT / REVOKED
    checksum_valid          boolean,
    completeness_confirmed  boolean,
    provenance_verified     boolean
)
UNIQUE(dataset_id, reference_version)
```

**Bảng bản ghi tham chiếu `ref_verified_invoices`**

```text
ref_verified_invoices(
    reference_version    text,
    invoice_id           text,
    verified_amount      numeric(18,2),
    currency_code        text,
    valid_from           timestamptz,
    valid_to             timestamptz,  -- NULL nếu chưa có ngày kết thúc
    verification_state   text          -- VERIFIED / PENDING / REVOKED
)
```

**Ý nghĩa:** mỗi `reference_version` xác định một snapshot đã đóng băng. Trong một version, một `invoice_id` chỉ được có **một bản hiệu lực tại một thời điểm**. Một hóa đơn bị điều chỉnh sẽ tạo lịch sử hiệu lực hoặc một phiên bản phát hành mới theo quy định; không sửa âm thầm dữ liệu đã phê duyệt.

**Dữ liệu kết quả `dq_accuracy_results`** cần lưu `run_id`, `ingest_row_id`, `rule_id`, `rule_version`, `reference_version`, `outcome`, `reason_code`, `checked_at` và tham chiếu đến raw. Với từng rule, chỉ có **một kết quả cuối** cho mỗi `(run_id, ingest_row_id, rule_id, rule_version)`; retries được lưu trong lịch sử thực thi riêng.

### 4.1. Thời gian hiệu lực và thời gian ghi nhận

Khoảng hiệu lực nghiệp vụ nên theo dạng nửa mở:

\[
\mathrm{valid\_from}\leq\mathrm{event\_at}
<\mathrm{valid\_to}
\]

Nếu `valid_to IS NULL`, bản ghi có hiệu lực vô thời hạn về phía tương lai, **trong giới hạn bản release cung cấp**. Sử dụng nửa mở `[from, to)` tránh chọn hai bản cùng lúc ở biên chuyển kỳ.

Đừng nhầm `event_at` với `fetched_at`; giao dịch tháng 6 có thể được đối soát bằng snapshot tải tháng 7 nhưng phải chọn **giá trị hợp lệ tại tháng 6**. Nếu cần biết “người vận hành ở thời điểm tháng 6 đã biết điều gì”, cần cả **thời gian hiệu lực** và **thời gian ghi nhận/phát hành** (tư duy *bitemporal*), không chỉ một cột `updated_at`.

## 5. Quality gate cho tham chiếu trước khi đánh giá accuracy

Không nên chạy JOIN đối soát trước rồi mới phát hiện danh mục chưa đủ. Quy trình hai tầng:

1. **Preflight reference release:** bản phát hành đúng version, được duyệt, có lineage và checksum hợp lệ, đủ phạm vi theo manifest, không trùng/chồng hiệu lực, watermark đáp ứng policy.
2. **Đối soát từng đơn:** chỉ đánh giá accuracy trên dòng có điều kiện áp dụng rõ ràng, nguồn tham chiếu sẵn sàng và tìm được đúng một chứng từ phù hợp theo `event_at`.

```mermaid
flowchart TD
    A["Chọn run, rule version và reference_version"] --> B["Kiểm tra release: authority, checksum, coverage, watermark"]
    B --> C{"Reference sẵn sàng và đúng policy?"}
    C -->|Không| D["NOT_EVALUATED / incident REF_UNAVAILABLE"]
    C -->|Có| E["Tra cứu invoice theo key và event_at"]
    E --> F{"Đúng một bản hiệu lực?"}
    F -->|Không| G["NOT_EVALUATED / thiếu hoặc xung đột tham chiếu"]
    F -->|Có| H{"Đã xác minh và cùng ngữ nghĩa tiền?"}
    H -->|Không| I["NOT_EVALUATED hoặc FAIL ở rule độc lập"]
    H -->|Có| J["So sánh tiền theo tolerance"]
    J -->|Khớp| K["PASS accuracy"]
    J -->|Sai| L["FAIL accuracy + bằng chứng"]
    D --> M["Metrics, coverage, quality gate"]
    G --> M
    I --> M
    K --> M
    L --> M
```

### Phân biệt thiếu tham chiếu và sai dữ liệu nguồn

Nếu một đơn không tìm thấy hóa đơn:

- Với policy **bắt buộc mọi đơn có hóa đơn**, có thể có một rule **completeness của chứng từ liên kết** trả `FAIL` khi release đã chứng minh bao phủ đầy đủ tập kỳ vọng.
- Với rule **so sánh số tiền**, không có hóa đơn thì **chưa thể kết luận số tiền đúng hay sai**: ghi `NOT_EVALUATED / INVOICE_NOT_FOUND` và giảm accuracy coverage.
- Nếu snapshot bị tải thiếu hoặc watermark chưa bao phủ sự kiện, kết luận “invoice không tồn tại” là **chưa có căn cứ**. Ghi lỗi tham chiếu/coverage, không dán nhãn giao dịch là sai.

Một nguồn đối soát kém chất lượng có thể làm tăng **false positive** và **false negative**. Việc tách trạng thái rất quan trọng để dashboard không tự hiển thị “accuracy 100%” sau khi loại tất cả dòng không đối soát được.

## 6. PostgreSQL: kiểm tra bản phát hành có đủ điều kiện

Giả sử `dq_ref_release` có một hàng duy nhất cho `('verified_invoices', :reference_version)`. Job cung cấp tham số bind `:reference_version` và `:evaluated_at` (kiểu `timestamptz`), và ngưỡng freshness ví dụ là **2 giờ**.

```sql
SELECT
    dataset_id,
    reference_version,
    source_watermark,
    fetched_at,
    published_at,
    approved_at,
    status,
    checksum_valid,
    completeness_confirmed,
    provenance_verified,
    EXTRACT(EPOCH FROM
        (CAST(:evaluated_at AS timestamptz) - source_watermark)
    ) AS reference_age_seconds,
    CASE
        WHEN status <> 'APPROVED'
             OR approved_at IS NULL
             OR approved_at > CAST(:evaluated_at AS timestamptz)
             OR checksum_valid IS DISTINCT FROM TRUE
             OR completeness_confirmed IS DISTINCT FROM TRUE
             OR provenance_verified IS DISTINCT FROM TRUE
            THEN 'NOT_READY'
        WHEN source_watermark IS NULL
             OR published_at IS NULL
             OR published_at > CAST(:evaluated_at AS timestamptz)
             OR fetched_at IS NULL
            THEN 'NOT_READY'
        WHEN source_watermark > CAST(:evaluated_at AS timestamptz)
             OR CAST(:evaluated_at AS timestamptz)
                - source_watermark > INTERVAL '2 hours'
            THEN 'STALE_OR_INVALID_WATERMARK'
        ELSE 'READY'
    END AS reference_gate
FROM dq_ref_release
WHERE dataset_id = 'verified_invoices'
  AND reference_version = :reference_version;
```

**Lưu ý:** truy vấn trên không trả dòng nếu version không tồn tại; orchestrator phải coi tình huống đó là `REF_RELEASE_MISSING`, không phải pass. Một `completeness_confirmed` được gắn cờ chỉ có giá trị nếu có **bằng chứng manifest hoặc đối soát khối lượng**; bản release cũng cần được kiểm tra khóa trùng, phạm vi nguồn và khoảng hiệu lực ở cấp dữ liệu.

Không đặt trạng thái `READY` chỉ dựa trên số giờ. Ở chế độ **reproduce historical audit**, cần policy freshness phù hợp với **mốc đánh giá lịch sử** hoặc bỏ yêu cầu “mới so với bây giờ” một cách có phê duyệt; vẫn phải giữ tính toàn vẹn và hiệu lực đúng kỳ.

### 6.1. Kiểm tra trùng khóa và khoảng hiệu lực

Hai bản hiệu lực cùng lúc cho một `invoice_id` làm JOIN đối soát nhân dòng hoặc chọn ngẫu nhiên giá trị. Có thể phát hiện các khoảng chồng lấn với `valid_from` khác nhau:

```sql
SELECT
    a.invoice_id,
    a.valid_from AS a_from,
    a.valid_to AS a_to,
    b.valid_from AS b_from,
    b.valid_to AS b_to
FROM ref_verified_invoices AS a
JOIN ref_verified_invoices AS b
  ON a.reference_version = b.reference_version
 AND a.invoice_id = b.invoice_id
 AND a.valid_from < b.valid_from
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz)
WHERE a.reference_version = :reference_version;
```

Cần thêm ràng buộc **duy nhất `(reference_version, invoice_id, valid_from)`** để chặn các dòng bắt đầu cùng thời điểm (truy vấn cặp trên cố ý không đếm trường hợp đó), đồng thời kiểm tra `valid_from` không null và `valid_to > valid_from` nếu có `valid_to`. Với PostgreSQL có thể dùng exclusion constraint/range type phù hợp để ngăn overlap ngay khi ghi; truy vấn preflight chỉ là một lớp bảo vệ bổ sung.

Ngoài tính duy nhất, nên đối chiếu `expected_count` và `loaded_count` từ manifest đã xác thực, kiểm tra mã nguồn và các phân vùng theo ngày. **Số dòng trùng không được tính là tăng độ bao phủ**; nhiều bản tham chiếu cùng khóa là lỗi của reference release chứ không phải bằng chứng rằng có nhiều hóa đơn hợp lệ.

## 7. PostgreSQL: đối soát theo phiên bản và thời điểm nghiệp vụ

Ví dụ sau tính **một kết quả accuracy trên mỗi bản ghi nhận**. Nó cố định `:reference_version`, lựa chọn bản tham chiếu đúng hiệu lực tại `event_at` và phân biệt lỗi so sánh với thiếu điều kiện để so sánh.

Giả định:

- `claimed_gross_amount` và `verified_amount` cùng mô tả **gross amount đã được chuẩn hóa cùng thuế/phí và loại tiền** theo hợp đồng.
- Ngưỡng sai lệch được phê duyệt là **0,01 đơn vị tiền**, dùng `numeric` thay vì float.
- `reference_version` đã được kiểm tra tính duy nhất/không overlap; query vẫn đếm số bản khớp để tránh chọn tùy tiện.
- `dq_ref_release` có tối đa một hàng cho mỗi `(dataset_id, reference_version)`.
- Kiểm tra này là policy **near-real-time**, yêu cầu snapshot mới không quá **2 giờ** so với mốc `:evaluated_at` và watermark bao phủ thời điểm của đơn.

```sql
WITH population AS (
    SELECT
        batch_id, ingest_row_id, source_system, order_id,
        invoice_id, claimed_gross_amount, currency_code, event_at
    FROM staging_orders
    WHERE batch_id = :batch_id
),
evaluated AS (
    SELECT
        o.*,
        r.reference_version AS available_ref_version,
        r.source_watermark,
        r.status AS release_status,
        r.approved_at,
        r.published_at,
        r.checksum_valid,
        r.completeness_confirmed,
        r.provenance_verified,
        m.match_count,
        m.verified_amount,
        m.ref_currency,
        m.verification_state
    FROM population AS o
    LEFT JOIN dq_ref_release AS r
      ON r.dataset_id = 'verified_invoices'
     AND r.reference_version = :reference_version
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS match_count,
            MAX(v.verified_amount) AS verified_amount,
            MAX(v.currency_code) AS ref_currency,
            MAX(v.verification_state) AS verification_state
        FROM ref_verified_invoices AS v
        WHERE v.reference_version = :reference_version
          AND v.invoice_id = o.invoice_id
          AND o.event_at >= v.valid_from
          AND (v.valid_to IS NULL OR o.event_at < v.valid_to)
    ) AS m ON TRUE
),
classified AS (
    SELECT e.*,
        CASE
            WHEN available_ref_version IS NULL
                THEN 'REF_RELEASE_MISSING'
            WHEN release_status IS DISTINCT FROM 'APPROVED'
                 OR approved_at IS NULL
                 OR approved_at > CAST(:evaluated_at AS timestamptz)
                 OR published_at IS NULL
                 OR published_at > CAST(:evaluated_at AS timestamptz)
                 OR checksum_valid IS DISTINCT FROM TRUE
                 OR completeness_confirmed IS DISTINCT FROM TRUE
                 OR provenance_verified IS DISTINCT FROM TRUE
                THEN 'REF_NOT_TRUSTED_OR_NOT_READY'
            WHEN source_watermark IS NULL
                 OR source_watermark > CAST(:evaluated_at AS timestamptz)
                 OR CAST(:evaluated_at AS timestamptz)
                    - source_watermark > INTERVAL '2 hours'
                THEN 'REF_STALE_OR_INVALID_WATERMARK'
            WHEN NULLIF(BTRIM(invoice_id), '') IS NULL
                THEN 'INPUT_INVOICE_ID_MISSING'
            WHEN event_at IS NULL
                THEN 'INPUT_EVENT_TIME_MISSING'
            WHEN source_watermark < event_at
                THEN 'REF_EVENT_NOT_COVERED'
            WHEN claimed_gross_amount IS NULL OR currency_code IS NULL
                THEN 'INPUT_AMOUNT_OR_CURRENCY_MISSING'
            WHEN match_count = 0
                THEN 'REF_INVOICE_NOT_FOUND'
            WHEN match_count > 1
                THEN 'REF_AMBIGUOUS_VERSION'
            WHEN verification_state IS DISTINCT FROM 'VERIFIED'
                 OR verified_amount IS NULL OR ref_currency IS NULL
                THEN 'REF_INVOICE_NOT_VERIFIED'
            WHEN currency_code <> ref_currency
                THEN 'CURRENCY_MISMATCH'
            WHEN ABS(claimed_gross_amount - verified_amount) > 0.01
                THEN 'AMOUNT_MISMATCH'
            ELSE 'OK'
        END AS reason_code
    FROM evaluated AS e
)
SELECT
    batch_id, ingest_row_id, source_system, order_id,
    :reference_version AS reference_version,
    CASE
        WHEN reason_code = 'OK' THEN 'PASS'
        WHEN reason_code IN ('CURRENCY_MISMATCH', 'AMOUNT_MISMATCH')
            THEN 'FAIL'
        ELSE 'NOT_EVALUATED'
    END AS accuracy_outcome,
    reason_code
FROM classified
ORDER BY ingest_row_id;
```

**Giải thích các lựa chọn quan trọng:**

1. Bắt đầu từ `population` và dùng `LEFT JOIN` để **không làm biến mất** đơn thiếu hóa đơn, bản tham chiếu hoặc thời điểm. Một `INNER JOIN` đơn thuần trên bảng hóa đơn sẽ loại các trường hợp chưa đối soát khỏi mẫu số, làm tỷ lệ khớp bị thổi phồng.
2. `LEFT JOIN LATERAL` trả **số bản tham chiếu khớp**; `MAX(...)` chỉ làm phép tổng hợp để giữ một dòng kết quả. Khi `match_count > 1`, query trả `REF_AMBIGUOUS_VERSION` và **không dùng MAX làm lựa chọn hóa đơn thực**.
3. Mã `REF_INVOICE_NOT_FOUND` ở đây là **chưa đánh giá được amount accuracy**. Nếu contract đòi bắt buộc có hóa đơn cho mọi đơn, thêm một rule riêng đánh `FAIL` cho thiếu chứng từ sau khi xác nhận scope/manifest.
4. Chỉ so `claimed_gross_amount` với `verified_amount` khi chứng từ **đã xác minh**, cùng loại tiền, cùng ý nghĩa và nằm trong release được chấp nhận. Nếu cần đổi tiền tệ, phải có một rule/reference cho tỷ giá với ngày hiệu lực, nguồn và chính sách làm tròn riêng.
5. `CURRENCY_MISMATCH` và `AMOUNT_MISMATCH` là **FAIL** của phép so sánh trên bằng chứng đủ tin cậy; `REF_STALE_OR_INVALID_WATERMARK`, `REF_AMBIGUOUS_VERSION` và `REF_NOT_TRUSTED_OR_NOT_READY` là **NOT_EVALUATED**, không phải bằng chứng đơn hàng sai.
6. Nếu nhiều đơn cùng `invoice_id` vì nhiều lần nhận hoặc nhiều dòng nghiệp vụ, vẫn phải kiểm tra uniqueness/grain của phía đơn riêng; không dùng sự lặp ở bảng giao dịch để suy ra bản tham chiếu trùng.

### Về tính toàn diện của policy trên

Query minh họa cố định SLA **2 giờ** và phiên bản tham chiếu bằng biến `:reference_version`. Một môi trường thực cần rule catalog có `rule_version`, tham số có kiểu, danh sách nguồn/loại giao dịch đủ điều kiện, ngày hiệu lực, trạng thái phát hành và người phê duyệt. Nếu thực hiện **kiểm toán lịch sử**, phần freshness phải được thay theo chính sách lịch sử nhưng **không được xóa dấu vết thay đổi đó**.

## 8. Java 17: resolver dùng snapshot bất biến

Một ứng dụng Java cũng nên nhận đúng **reference release đã được chốt cho run**, thay vì gọi “lấy hóa đơn mới nhất” cho từng đơn. Mã dưới đây minh họa kiểm tra policy gần thời gian thực với `Duration` và `BigDecimal`; nhận danh sách hóa đơn đã thuộc cùng `reference_version`.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class InvoiceAccuracyValidator {
    public enum Status {
        PASS, FAIL, NOT_EVALUATED
    }

    public record Order(
        String rowKey, String invoiceId, BigDecimal claimedAmount,
        String currency, Instant eventAt
    ) {}

    public record Release(
        String referenceVersion,
        boolean approved,
        boolean checksumValid,
        boolean complete,
        boolean provenanceVerified,
        Instant sourceWatermark
    ) {}

    public record Invoice(
        String invoiceId, Instant validFrom, Instant validTo,
        BigDecimal verifiedAmount, String currency,
        boolean verified
    ) {
        boolean appliesAt(Instant eventAt) {
            return eventAt != null && validFrom != null
                && !eventAt.isBefore(validFrom)
                && (validTo == null || eventAt.isBefore(validTo));
        }
    }

    public record Result(
        String rowKey, Status status, String reasonCode
    ) {}

    public static Result evaluate(
        Order order,
        Release release,
        Map<String, List<Invoice>> invoicesById,
        Instant evaluatedAt,
        Duration maxAge
    ) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(invoicesById);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(maxAge);
        if (maxAge.isNegative()) {
            throw new IllegalArgumentException("Negative freshness SLA");
        }

        if (release == null || !release.approved()
                || !release.checksumValid() || !release.complete()
                || !release.provenanceVerified()
                || release.sourceWatermark() == null) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_NOT_READY");
        }

        Duration referenceAge = Duration.between(
            release.sourceWatermark(), evaluatedAt);
        if (referenceAge.isNegative()
                || referenceAge.compareTo(maxAge) > 0) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_STALE_OR_INVALID_WATERMARK");
        }

        if (order.invoiceId() == null || order.invoiceId().isBlank()
                || order.eventAt() == null
                || order.claimedAmount() == null
                || order.currency() == null) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "INPUT_PRECONDITION_MISSING");
        }
        if (order.eventAt().isAfter(release.sourceWatermark())) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "EVENT_NOT_COVERED");
        }

        List<Invoice> matches = invoicesById.getOrDefault(
            order.invoiceId(), List.of()
        ).stream()
         .filter(v -> v.appliesAt(order.eventAt()))
         .toList();

        if (matches.isEmpty()) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_INVOICE_NOT_FOUND");
        }
        if (matches.size() != 1) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_AMBIGUOUS_VERSION");
        }

        Invoice ref = matches.get(0);
        if (!ref.verified() || ref.verifiedAmount() == null
                || ref.currency() == null) {
            return new Result(order.rowKey(), Status.NOT_EVALUATED,
                "REF_INVOICE_NOT_VERIFIED");
        }
        if (!Objects.equals(order.currency(), ref.currency())) {
            return new Result(order.rowKey(), Status.FAIL,
                "CURRENCY_MISMATCH");
        }

        BigDecimal delta = order.claimedAmount()
            .subtract(ref.verifiedAmount()).abs();
        if (delta.compareTo(new BigDecimal("0.01")) > 0) {
            return new Result(order.rowKey(), Status.FAIL,
                "AMOUNT_MISMATCH");
        }
        return new Result(order.rowKey(), Status.PASS, "OK");
    }
}
```

**Điều kiện triển khai:** `invoicesById` phải được xây từ **đúng một reference_version** và không thay đổi trong thời gian chạy. Một cách là dùng `Map.copyOf` với các `List.copyOf`, đồng thời bảo vệ quá trình nạp khỏi sửa đồng thời; không truyền Map chứa bản ghi của nhiều phiên bản vào cùng evaluator.

Mã giả định `Release.approved` đã được tính từ **trạng thái phát hành, `approved_at`, `published_at` và quyền phê duyệt hợp lệ**. Khi đưa vào sản xuất, phải kiểm tra các timestamp này trong bước preflight riêng; nếu bị thiếu thì `NOT_EVALUATED`. Giới hạn phần này giúp tránh trùng lặp logic chứng nhận release ở từng record, nhưng **không được bỏ preflight**.

Tương tự SQL, nếu snapshot bản tham chiếu chưa đầy đủ thì Java không được gán mọi hóa đơn không tìm thấy là `FAIL`. Và nếu số tiền được tạo từ cùng một nguồn không độc lập, `PASS` chỉ cho biết hai giá trị trùng nhau, không đủ để khẳng định accuracy.

## 9. Chỉ số độ mới, coverage và accuracy phải báo cùng nhau

Không nên chỉ có một dashboard “tỷ lệ dữ liệu khớp tham chiếu”. Để kết quả có nghĩa, lưu tối thiểu:

| Chỉ số | Tử số / cách đo | Mẫu số / phạm vi | Câu hỏi |
|---|---|---|---|
| **Reference age** | `evaluated_at - source_watermark` | Đơn vị thời gian, theo release | Bản tham chiếu phản ánh thay đổi tới đâu? |
| **Release readiness** | Bản version đạt checksum, approval, completeness, provenance và policy freshness | Tập release được yêu cầu | Có được phép dùng tham chiếu để kết luận không? |
| **Reference lookup coverage** | Số bản ghi có đúng một chứng từ tham chiếu hiệu lực | Số bản ghi đủ điều kiện cần đối soát | Có đủ chứng cứ tham chiếu không? |
| **Accuracy evaluation coverage** | Số dòng có `PASS` hoặc `FAIL` trên rule accuracy | Số dòng dự kiến phải đánh giá | Bao nhiêu dữ liệu đã có kết luận đáng tin? |
| **Accuracy pass rate among evaluated** | Số dòng `PASS` accuracy | Số dòng `PASS + FAIL` accuracy | Trong phần đã đủ chứng cứ, tỷ lệ khớp là bao nhiêu? |
| **Accuracy failure rate among evaluated** | Số dòng `FAIL` accuracy | Số dòng `PASS + FAIL` accuracy | Bao nhiêu kết quả đối soát đã đủ tin cậy nhưng sai? |
| **Reference anomaly rate** | Số khóa tham chiếu trùng/chồng, thiếu giá trị hoặc chưa xác minh | Số khóa/bản tham chiếu thuộc phạm vi | Bản tham chiếu có đủ tin để làm chuẩn không? |
| **Batch/source presence** | Batch/partition đã nhận | Batch/partition theo manifest, lịch hoặc SLA | Có mất dữ liệu đầu vào trước khi đối soát không? |

Với các tập đủ điều kiện:

\[
\mathrm{AccuracyPassRate}(\%) =
100\times\frac{\#\mathrm{PASS}}
{\#\mathrm{PASS}+\#\mathrm{FAIL}}
\]

\[
\mathrm{AccuracyCoverage}(\%) =
100\times\frac{\#\mathrm{PASS}+\#\mathrm{FAIL}}
{\#\mathrm{ExpectedEligible}}
\]

**Không chuyển `NOT_EVALUATED` thành `PASS`.** Nếu mẫu số của tỷ lệ accuracy bằng 0, phải báo `N/A` và sự cố/thiếu coverage phù hợp. Một dataset có `100%` kết quả khớp trên **2/1000** dòng không thể được quảng bá là “accuracy 100% của toàn bộ 1000 dòng”.

### SQL tổng hợp từ kết quả đã lưu

Giả sử `dq_accuracy_results` lưu mỗi kết quả cuối của rule accuracy theo `run_id`, `ingest_row_id` và `rule_version`; `dq_expected_accuracy` lưu một dòng **cho mỗi đối tượng thuộc phạm vi phải đối soát**, kể cả chưa có kết quả. Hai bảng phải có khóa duy nhất theo grain tương ứng.

```sql
WITH expected AS (
    SELECT ingest_row_id
    FROM dq_expected_accuracy
    WHERE run_id = :run_id
),
outcomes AS (
    SELECT ingest_row_id, outcome, reason_code
    FROM dq_accuracy_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.ingest_row_id,
        o.outcome,
        o.reason_code
    FROM expected AS e
    LEFT JOIN outcomes AS o
      ON o.ingest_row_id = e.ingest_row_id
)
SELECT
    COUNT(*) AS expected_eligible,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome IS NULL OR outcome = 'NOT_EVALUATED'
    ) AS missing_or_not_evaluated,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS accuracy_pass_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS accuracy_coverage_pct
FROM joined;
```

Nếu có `NOT_APPLICABLE` trong tập expected, đó là dấu hiệu **tập kỳ vọng chưa được phân giải đúng** hoặc điều kiện áp dụng đã thay đổi; cần báo riêng thay vì coi là pass. Khi batch có 0 dòng, truy vấn trả `NULL` cho tỷ lệ vì `NULLIF`; phải đối chiếu manifest để phát hiện batch vắng mặt.

Để phân tích thiên lệch, phân rã theo nguồn, khu vực, sản phẩm, giai đoạn và kiểu nghiệp vụ. Một nguồn có ít hóa đơn tham chiếu hơn có thể có **coverage thấp** dù tỷ lệ khớp trong các đơn đã đối soát rất cao. So sánh hai nguồn chỉ bằng accuracy pass rate có thể dẫn tới quyết định sai.

## 10. Dữ liệu tham chiếu lỗi làm thay đổi kết luận thế nào?

| Tình huống | Tình trạng độ mới/tin cậy | Kết quả hợp lý cho rule đối soát |
|---|---|---|
| Hóa đơn được kiểm toán, đúng version/hiệu lực, tiền và currency khớp. | Tham chiếu đủ điều kiện. | `PASS` |
| Hóa đơn được kiểm toán, đúng version/hiệu lực, tiền lệch ngoài tolerance. | Tham chiếu đủ điều kiện. | `FAIL / AMOUNT_MISMATCH` |
| Đơn có `invoice_id` nhưng release nạp thiếu các phân vùng. | Không đủ coverage. | `NOT_EVALUATED / REF_NOT_READY` |
| Danh mục có hai dòng hiệu lực chồng nhau cho cùng invoice. | Không duy nhất. | `NOT_EVALUATED / REF_AMBIGUOUS_VERSION` |
| Snapshot được tải hôm nay nhưng watermark dừng từ hôm trước. | Quá cũ so với SLA hiện tại. | `NOT_EVALUATED / REF_STALE` (theo policy realtime). |
| Chứng từ chưa duyệt, trạng thái PENDING. | Chưa đủ thẩm quyền. | `NOT_EVALUATED / REF_NOT_VERIFIED` |
| `claimed_gross_amount` khớp dữ liệu copy trực tiếp từ chính đơn. | Không có chứng cứ độc lập. | Không chứng nhận accuracy; kiểm tra provenance và thiết kế lại đối soát. |
| Đơn tháng 6 đối soát lại bằng release lịch sử đúng phiên bản. | Không còn mới theo thời điểm hiện tại, nhưng phù hợp chế độ reproduce. | Có thể đánh giá theo chính sách lịch sử; ghi rõ chế độ và reference version. |

**Phân biệt hai loại lỗi:** `FAIL` của rule accuracy nói rằng **đã có bằng chứng tin cậy cho thấy giá trị nguồn không khớp**. `NOT_EVALUATED` nói rằng **chưa đủ bằng chứng để kết luận**. Cả hai đều có thể ngăn công bố dữ liệu theo policy, nhưng **không được trộn trong thống kê sai dữ liệu nguồn**.

## 11. Điều tra bất thường, xử lý lỗi và giám sát pipeline

Một pipeline vận hành tốt nên lưu các sự kiện theo từng lớp:

```mermaid
flowchart LR
    A["Nhận raw order + metadata"] --> B["Kiểm tra completeness/validity"]
    C["Nhận reference release"] --> D["Preflight: approval, checksum, coverage, watermark"]
    B --> E["Chọn as-of theo event_at"]
    D --> E
    E --> F["Đánh giá amount accuracy"]
    F -->|PASS| G["Curated + lineage"]
    F -->|FAIL| H["Quarantine/đối soát với owner"]
    F -->|NOT_EVALUATED| I["Incident reference hoặc thiếu đầu vào"]
    H --> J["Sửa có chứng cứ + replay idempotent"]
    I --> J
    J --> E
    G --> K["Metrics + monitoring"]
    H --> K
    I --> K
```

### Dấu hiệu bất thường cần theo dõi

- **`reference_age_seconds` tăng** liên tục hoặc watermark đứng yên trong khi `fetched_at` vẫn mới: có thể pipeline chỉ tải lại bản cũ.
- **Lookup coverage giảm riêng ở một nguồn/khu vực:** có thể thiếu partition, đổi khóa invoice, hoặc đối tác chưa gửi hóa đơn; chưa được vội kết luận nguồn giao dịch sai tiền.
- **Số bản hiệu lực chồng nhau tăng:** release chứa các phiên bản lịch sử chưa được đóng khoảng hiệu lực đúng.
- **Accuracy mismatch tăng nhưng reference version vừa thay đổi:** phải xem lại công thức số tiền, bản điều chỉnh hóa đơn, tolerance và quy tắc thời gian.
- **`NOT_EVALUATED` tăng trong khi `FAIL` giảm:** chỉ số chất lượng có thể trông tốt hơn do thiếu chứng cứ, vì vậy luôn giám sát coverage.
- **Đầu vào không còn đến:** mọi tỷ lệ tính trên tập rỗng là không đủ thông tin; cần cảnh báo batch presence/freshness của bảng phục vụ.

Một incident nên có `run_id`, `batch_id`, `ingest_row_id`, `source_system`, `rule_id`, `rule_version`, `reference_version`, `source_watermark`, `event_at`, `reason_code`, owner và tham chiếu đến bản dữ liệu gốc. Với thông tin hóa đơn nhạy cảm, dùng ID hoặc đường dẫn chứng cứ được phân quyền; không đẩy toàn bộ thông tin tài chính cá nhân vào dashboard mở.

### Quy trình phản ứng

1. **Xác nhận release**: đúng version? phê duyệt bởi đúng owner? checksum/manifest/khóa hiệu lực hợp lệ? watermark phản ánh đúng phạm vi?
2. **Xác nhận semantics**: cùng `invoice_id`, cùng đơn vị tiền/currency, cùng loại amount, cùng thời điểm và chính sách làm tròn?
3. **Tách sự cố**: lỗi nguồn giao dịch, lỗi bản tham chiếu, lỗi mapping/JOIN, hay lỗi job kiểm tra?
4. **Sửa đúng nơi**: khắc phục upstream hoặc phát hành release tham chiếu mới, không chỉnh sửa âm thầm dữ liệu kiểm toán đã duyệt.
5. **Replay idempotent**: xử lý lại theo run/version rõ ràng, tránh nhân hóa đơn và bản ghi; lưu kết quả trước/sau.
6. **Giám sát tiếp**: reference freshness, lookup coverage, accuracy coverage, pass/fail rate, số dòng ảnh hưởng và thời điểm publish.

Khi quality gate cần quyết định chặn dữ liệu, mức độ nghiêm trọng phụ thuộc **giá trị và loại giao dịch**, không chỉ tỷ lệ mismatch. Một chênh lệch nhỏ trong giao dịch lớn hoặc trên dữ liệu báo cáo tài chính có thể cần đối soát bắt buộc.

## 12. Bài thực hành: chứng nhận nguồn tham chiếu trước khi kết luận accuracy

Giả sử batch có 8 đơn, đều thuộc tập **phải đối soát hóa đơn**. Chính sách đối soát yêu cầu tolerance không quá `0.01 VND`, số tiền là gross amount có cùng định nghĩa ở hai nguồn, và reference release đã được bộ phận tài chính xác nhận độc lập.

**Thông tin release `ref-v7`:**

- `evaluated_at = 2026-12-10 11:00:00+00`.
- `source_watermark = 2026-12-10 10:00:00+00`.
- `approved_at` và `published_at` đều trước `evaluated_at`; checksum, completeness và provenance đã được xác nhận.
- SLA freshness ≤ **2 giờ**; mọi sự kiện trong bảng bên dưới có `event_at ≤ source_watermark`.

| Dòng | invoice_id | claimed_gross_amount | currency | Trạng thái tham chiếu tại event_at |
|---|---|---:|---|---|
| `r1` | `A` | 100.00 | VND | Đúng một hóa đơn `VERIFIED`, 100.00 VND. |
| `r2` | `B` | 150.00 | VND | Đúng một hóa đơn `VERIFIED`, 140.00 VND. |
| `r3` | `C` | 50.00 | VND | Đúng một hóa đơn `VERIFIED`, 50.00 USD. |
| `r4` | `D` | 80.00 | VND | Không tìm thấy hóa đơn hiệu lực. |
| `r5` | `E` | 70.00 | VND | Có **hai** bản hóa đơn hiệu lực chồng nhau. |
| `r6` | `F` | 20.00 | VND | Một hóa đơn nhưng `verification_state = PENDING`. |
| `r7` | Rỗng | 30.00 | VND | Không thể xác định chứng từ cần đối soát. |
| `r8` | `G` | 0.00 | VND | Đúng một hóa đơn `VERIFIED`, 0.00 VND. |

**Yêu cầu:**

1. Tính tuổi tham chiếu `ref-v7`. Vì sao một snapshot được tải lúc 10:59 nhưng `source_watermark = 07:00` **không đạt** SLA 2 giờ tại 11:00?
2. Gán `PASS`, `FAIL` hoặc `NOT_EVALUATED` và một `reason_code` cho cả tám dòng. Không được chọn tùy ý một trong hai hóa đơn của `r5`.
3. Tính **accuracy pass rate among evaluated**, **accuracy failure rate among evaluated**, **accuracy coverage** trên tám đơn và **record error rate quan sát được** của rule accuracy.
4. Nếu hệ thống không có dòng nào trong bảng `dq_ref_release` cho `ref-v7`, quy trình quality gate phải phản ứng thế nào? Vì sao không thể kết luận `0%` bản ghi có lỗi chỉ vì chưa chạy đối soát?
5. Một nhóm thay `verified_amount` bằng giá trị copy trực tiếp từ `claimed_gross_amount`. Hai bảng sẽ khớp 100%; hãy giải thích vì sao vẫn **không đủ cơ sở chứng nhận accuracy**.
6. Viết SQL kiểm tra không chồng hiệu lực theo `(reference_version, invoice_id)`, và liệt kê những điều kiện uniqueness/validity khác phải có trước khi release.
7. So sánh `reproduce` dữ liệu tháng 6 với `re-evaluate` bằng bản hóa đơn tháng 12 đã điều chỉnh. Cần lưu metadata nào để giải thích khác biệt?
8. Giả sử hóa đơn chỉ tồn tại cho 20% đơn vì chính sách sampling được phê duyệt. Hãy định nghĩa đúng tập `expected eligible` và **audit coverage**; không suy rộng tỷ lệ khớp trên mẫu ra toàn bộ giao dịch khi chưa có thiết kế lấy mẫu phù hợp.

### Đáp án đối chiếu

**Tuổi tham chiếu:** `11:00 − 10:00 = 1 giờ`, đạt SLA tối đa 2 giờ. Nếu watermark dừng ở 07:00, tuổi tham chiếu là **4 giờ** dù `fetched_at` là 10:59; bản này không đạt policy realtime.

| Dòng | Kết quả | Reason code |
|---|---|---|
| `r1` | `PASS` | `OK` |
| `r2` | `FAIL` | `AMOUNT_MISMATCH` |
| `r3` | `FAIL` | `CURRENCY_MISMATCH` |
| `r4` | `NOT_EVALUATED` | `REF_INVOICE_NOT_FOUND` |
| `r5` | `NOT_EVALUATED` | `REF_AMBIGUOUS_VERSION` |
| `r6` | `NOT_EVALUATED` | `REF_INVOICE_NOT_VERIFIED` |
| `r7` | `NOT_EVALUATED` | `INPUT_INVOICE_ID_MISSING` |
| `r8` | `PASS` | `OK` |

Vậy có **2 PASS**, **2 FAIL**, **4 NOT_EVALUATED**. Trên các lượt đã đủ chứng cứ: `accuracy pass rate = 2/4 = 50%`, `accuracy failure rate = 2/4 = 50%`. **Accuracy coverage = 4/8 = 50%**; **record error rate quan sát được của rule accuracy = 2/8 = 25%**. Không được coi bốn dòng chưa đánh giá là đúng, và không được quảng bá 50% là tỷ lệ chính xác của **toàn bộ** tám đơn.

Nếu `ref-v7` không tồn tại hoặc chưa được phê duyệt, trả `NOT_EVALUATED` cho các lượt phụ thuộc và mở sự cố reference release; **không chứng nhận chất lượng**. Nếu tham chiếu được sao chép từ dữ liệu nguồn, cần thay bằng chứng độc lập hoặc công bố rõ giới hạn của phép so sánh. Đối với sampling, mẫu số expected eligible là các dòng thuộc chính sách cần đối soát; audit coverage phải được đo so với mục tiêu lấy mẫu, còn việc suy rộng accuracy tổng thể cần thiết kế mẫu đại diện và phương pháp thống kê riêng.

## 13. Checklist trước khi dùng tham chiếu làm bằng chứng accuracy

1. **Nguồn có thẩm quyền:** owner, quy trình duyệt, bằng chứng độc lập và lịch sử sửa sai được xác minh.
2. **Version cố định:** chốt `reference_version`, `rule_version`, `run_id` và cấu hình để tái hiện kết quả.
3. **Freshness đúng ngữ nghĩa:** không chỉ dựa vào thời gian tải; kiểm tra source watermark, độ tuổi, SLA và coverage theo `event_at`.
4. **Đúng kỳ hiệu lực:** tra cứu as-of, khoảng nửa mở, không chồng lấn hoặc trùng khóa tham chiếu.
5. **Tham chiếu đủ và toàn vẹn:** checksum, manifest, phạm vi nguồn, khóa chính, trạng thái phê duyệt và chứng từ đã xác minh.
6. **Cùng nghĩa so sánh:** đồng tiền, thuế/phí, loại amount, phiên bản hóa đơn và tolerance được thống nhất trước khi tính.
7. **Bốn trạng thái rõ ràng:** phân biệt `PASS`, `FAIL`, `NOT_APPLICABLE` và `NOT_EVALUATED`; ghi reason code theo nhóm sự cố.
8. **Công bố coverage:** accuracy pass/fail rate, lookup coverage, expected eligible, reference readiness và batch/source presence cùng tử số/mẫu số.
9. **Giám sát và xử lý:** cảnh báo stale release, thiếu/nhân bản tham chiếu, chênh lệch tăng; quarantine, phân công owner và replay idempotent.
10. **Không xóa dấu vết lịch sử:** phân biệt reproduce với re-evaluate; khi reference sửa đổi, phát hành version mới và lưu kết quả trước/sau.

**Ghi nhớ:** Dữ liệu tham chiếu chỉ là **bằng chứng đo tính chính xác** khi nó đủ **mới cho mục đích sử dụng, đúng thời điểm hiệu lực, có nguồn gốc và thẩm quyền đáng tin, đủ phạm vi, không nhập nhằng khóa và cùng ngữ nghĩa với dữ liệu cần kiểm tra**. Đo độ mới, độ tin cậy và độ bao phủ của tham chiếu cùng với tỷ lệ đối soát giúp hệ thống DATA_QUALITY tránh kết luận sai và kiểm soát pipeline SQL/Java bằng bằng chứng có thể tái hiện.
