# Đơn vị đánh giá: trường, bản ghi, thực thể và tập dữ liệu

> **Chương:** Nền tảng  
> **Phạm vi:** Data Quality (DATA_QUALITY) — đánh giá dữ liệu theo độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời; sử dụng data profiling, quy tắc, chỉ số và kiểm soát chất lượng trong pipeline SQL/Java.

## 1. Vì sao phải xác định đơn vị đánh giá?

Một hệ thống có thể có **99% giá trị email đúng định dạng** nhưng vẫn không liên hệ được với khách hàng vì thiếu mã định danh; cũng có thể có **100% bản ghi hợp lệ** nhưng bị nhân đôi khách hàng khi hợp nhất từ CRM và ứng dụng. Lý do là mỗi phép đo đang trả lời một câu hỏi khác nhau và dùng một **đơn vị đếm** khác nhau.

Trong kiểm soát chất lượng dữ liệu, cần nói rõ đồng thời:

1. **Đang đánh giá cái gì?** Một giá trị của trường, một hàng dữ liệu, một thực thể nghiệp vụ hay cả tập dữ liệu.
2. **Quy tắc nào được áp dụng?** Ví dụ: không rỗng, đúng định dạng, quan hệ logic giữa các trường, khớp khóa định danh, đạt ngưỡng phân phối.
3. **Mẫu số là gì?** Toàn bộ ô dữ liệu, bản ghi đủ điều kiện, số thực thể phân biệt hay số phân vùng/lần chạy.
4. **Kết quả dẫn đến hành động nào?** Cảnh báo, cách ly bản ghi, sửa tại nguồn, chọn bản ghi đại diện hay dừng phát hành dữ liệu.

Chưa xác định đơn vị đánh giá thì chỉ số “tỷ lệ đạt 98%” gần như không có nghĩa, vì không biết 98% *của cái gì*.

| Đơn vị | Đối tượng đo | Câu hỏi điển hình | Ví dụ quy tắc | Cách tính mẫu số phổ biến |
|---|---|---|---|---|
| **Trường (field/cell)** | Giá trị của một thuộc tính tại một hàng | Email có điền và hợp lệ không? | `email` không rỗng, khớp mẫu, nằm trong miền giá trị | Số ô bắt buộc hoặc số ô có giá trị cần kiểm |
| **Bản ghi (record/row)** | Một hàng với các trường có liên hệ logic | Khách hàng đang hoạt động có ít nhất một kênh liên hệ không? | Điều kiện liên trường, khóa bắt buộc, thứ tự thời gian | Số hàng thuộc phạm vi kiểm |
| **Thực thể (entity)** | Một đối tượng nghiệp vụ được biểu diễn bởi một hay nhiều hàng | Có bao nhiêu khách hàng thực sự? Thông tin của họ có mâu thuẫn? | Gom theo định danh, đối soát nguồn, phát hiện hồ sơ trùng | Số thực thể phân biệt đã xác định được |
| **Tập dữ liệu (dataset)** | Bảng, phân vùng, lô nạp hoặc sản phẩm dữ liệu | Lô hôm nay có đủ nguồn, đúng khối lượng, kịp SLA không? | Phân phối, độ bao phủ, tính mới, toàn vẹn tham chiếu | Số hàng, phân vùng, lô hoặc cửa sổ thời gian tùy chỉ số |

**Quan hệ giữa bốn cấp:** nhiều giá trị trường thuộc một bản ghi; nhiều bản ghi có thể mô tả một thực thể; nhiều thực thể và bản ghi hợp thành tập dữ liệu. Chúng liên quan nhưng **không thể lấy một tỷ lệ ở cấp này thay cho cấp khác**.

## 2. Bộ dữ liệu minh họa xuyên suốt

Giả sử hệ thống nhận hồ sơ khách hàng từ `crm` và `app`. Mỗi hàng là một **lần quan sát** hồ sơ từ một nguồn; `customer_id` được kỳ vọng nhận diện khách hàng trong hệ thống hợp nhất.

| Nguồn / hàng | `customer_id` | `email` | `phone` | `status` | Nhận xét ban đầu |
|---|---|---|---|---|---|
| crm / S1 | C001 | an@example.com | 0901111111 | active | Quan sát cũ của C001 |
| app / S2 | C001 | an.new@example.com | 0901111111 | active | Quan sát mới hơn của C001 |
| crm / S3 | C002 | *(NULL)* | 0912222222 | active | Có số điện thoại, thiếu email |
| crm / S4 | C003 | bad-email | 0923333333 | active | Email sai định dạng |
| crm / S5 | C004 | binh@example.com | *(NULL)* | inactive | Hồ sơ ngừng hoạt động |
| app / S6 | *(NULL)* | chinh@example.com | 0934444444 | active | Không có mã khách hàng |

Để tái hiện ví dụ bằng **PostgreSQL**, tạo bảng tạm không có ràng buộc cưỡng chế. Cố ý để dữ liệu sai đi vào vùng staging nhằm đo và cách ly lỗi trước khi phát hành:

~~~sql
CREATE TEMP TABLE dq_customer_stage (
    source_system TEXT,
    source_row_id TEXT,
    customer_id TEXT,
    email TEXT,
    phone TEXT,
    status TEXT,
    country_code TEXT,
    updated_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
);

INSERT INTO dq_customer_stage VALUES
('crm', 'S1', 'C001', 'an@example.com',     '0901111111',
 'active',   'VN', '2026-12-01 08:00:00+07', '2026-12-01 09:00:00+07'),
('app', 'S2', 'C001', 'an.new@example.com', '0901111111',
 'active',   'VN', '2026-12-02 07:00:00+07', '2026-12-02 07:05:00+07'),
('crm', 'S3', 'C002', NULL,                 '0912222222',
 'active',   'VN', '2026-12-01 10:00:00+07', '2026-12-01 10:05:00+07'),
('crm', 'S4', 'C003', 'bad-email',          '0923333333',
 'active',   'VN', '2026-12-01 11:00:00+07', '2026-12-01 11:15:00+07'),
('crm', 'S5', 'C004', 'binh@example.com',  NULL,
 'inactive', 'VN', '2026-12-01 12:00:00+07', '2026-12-01 12:05:00+07'),
('app', 'S6', NULL,   'chinh@example.com', '0934444444',
 'active',   'VN', '2026-12-02 08:00:00+07', '2026-12-02 08:10:00+07');
~~~

Các địa chỉ và mã trong bài là dữ liệu giả lập. Ngày giờ cố định chỉ phục vụ phép tính; không dùng thời điểm hiện tại để đánh giá SLA của bộ mẫu lịch sử này.

## 3. Cấp trường: một giá trị có dùng được không?

Ở cấp trường, ta đánh giá **giá trị của một thuộc tính trên một hàng**. Quy tắc thường gặp gồm:

- **Đầy đủ (completeness):** giá trị cần có đã được cung cấp chưa? Chú ý cả `NULL`, chuỗi rỗng và chuỗi chỉ gồm khoảng trắng.
- **Hợp lệ (validity):** giá trị có đúng kiểu, định dạng, miền cho phép và ràng buộc không? Ví dụ `country_code` nằm trong tập mã được hỗ trợ.
- **Chính xác (accuracy):** giá trị có phản ánh thực tế không? Email có thể đúng mẫu nhưng sai địa chỉ thật; cần đối soát với nguồn đáng tin cậy, xác minh hoặc dữ liệu tham chiếu.
- **Kịp thời (timeliness) của giá trị:** thông tin có còn hiệu lực tại thời điểm sử dụng không? Ví dụ trạng thái khách hàng đã quá hạn cập nhật.

### Phải định nghĩa mẫu số

Với trường `email` trong sáu hàng mẫu:

- **Tỷ lệ điền email trên toàn bộ hàng:** 5/6 = **83,33%**.
- **Tỷ lệ đúng mẫu trong các email đã điền:** 4/5 = **80%**.
- **Tỷ lệ vừa điền vừa đúng mẫu trên toàn bộ hàng:** 4/6 = **66,67%**.

Ba tỷ lệ trên đều đúng, nhưng trả lời ba câu hỏi khác nhau. Đặc biệt, không được công bố 80% là “tỷ lệ email đạt” nếu người đọc hiểu rằng mẫu số gồm cả email thiếu.

~~~sql
WITH stats AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NOT NULL
        ) AS filled_email,
        COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NOT NULL
              AND email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        ) AS valid_filled_email
    FROM dq_customer_stage
)
SELECT
    total_rows,
    filled_email,
    valid_filled_email,
    ROUND(100.0 * filled_email / NULLIF(total_rows, 0), 2)
        AS completeness_pct,
    ROUND(100.0 * valid_filled_email / NULLIF(filled_email, 0), 2)
        AS validity_among_filled_pct,
    ROUND(100.0 * valid_filled_email / NULLIF(total_rows, 0), 2)
        AS usable_email_pct
FROM stats;
~~~

Biểu thức chính quy trên chỉ minh họa cách lọc định dạng thông dụng, **không** xác thực email có tồn tại hoặc nhận được thư. Trong hệ thống thật, dùng bộ kiểm tra email phù hợp sản phẩm, tránh coi regex là bằng chứng về độ chính xác.

Một trường cũng có thể **bắt buộc có điều kiện**: chẳng hạn `email` không bắt buộc nếu khách hàng đang hoạt động có số điện thoại hợp lệ. Khi đó chỉ số “thiếu email” cần trình bày bên cạnh quy tắc “không có bất kỳ kênh liên hệ nào”; không tự động kết luận mọi `email = NULL` là một bản ghi lỗi.

## 4. Cấp bản ghi: các trường có nhất quán với nhau không?

Đơn vị đánh giá lúc này là **một hàng**. Một bản ghi đạt khi thỏa toàn bộ điều kiện thiết yếu của hàng, kể cả quan hệ giữa các trường. Ví dụ:

1. `customer_id` phải có để liên kết về khách hàng.
2. `country_code` thuộc `VN`, `TH` hoặc `SG`, `status` thuộc `active` hoặc `inactive`.
3. Nếu `email` có giá trị thì phải đúng mẫu; email rỗng có thể được chấp nhận riêng.
4. Khách hàng `active` phải có email hoặc điện thoại để liên hệ.
5. `updated_at` và `ingested_at` đều có và `updated_at <= ingested_at` theo chính sách ví dụ (hệ thống thực tế có thể cho phép sai số đồng hồ).

### Thực thi quy tắc bản ghi

~~~sql
WITH checks AS (
    SELECT
        source_system,
        source_row_id,
        (NULLIF(BTRIM(customer_id), '') IS NOT NULL) AS id_ok,
        COALESCE(country_code IN ('VN', 'TH', 'SG'), FALSE)
            AS country_ok,
        COALESCE(status IN ('active', 'inactive'), FALSE)
            AS status_ok,
        (
            NULLIF(BTRIM(email), '') IS NULL
            OR email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        ) AS email_ok,
        COALESCE(
            status <> 'active'
            OR NULLIF(BTRIM(email), '') IS NOT NULL
            OR NULLIF(BTRIM(phone), '') IS NOT NULL,
            FALSE
        ) AS contact_ok,
        COALESCE(
            updated_at IS NOT NULL
            AND ingested_at IS NOT NULL
            AND updated_at <= ingested_at,
            FALSE
        ) AS time_ok
    FROM dq_customer_stage
),
assessed AS (
    SELECT
        *,
        (id_ok AND country_ok AND status_ok
         AND email_ok AND contact_ok AND time_ok) AS record_ok
    FROM checks
)
SELECT
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE record_ok) AS passed_records,
    COUNT(*) FILTER (WHERE NOT record_ok) AS failed_records,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE record_ok)
        / NULLIF(COUNT(*), 0),
        2
    ) AS record_pass_pct
FROM assessed;
~~~

Kết quả: **4/6 bản ghi đạt (66,67%)**. `S4` không đạt do email có giá trị sai định dạng; `S6` không đạt do thiếu mã định danh. `S3` vẫn đạt vì có điện thoại, dù không có email. `S5` vẫn đạt dù không có điện thoại vì email đã có và `inactive` không bắt buộc kênh liên hệ theo quy tắc minh họa.

**Lưu ý về mẫu số:** nếu pipeline chỉ kiểm tra bản ghi đang hoạt động, mẫu số phải ghi rõ là số hàng có `status = 'active'`, không ghi nhãn chung “tỷ lệ bản ghi đạt”. Khi một hàng vi phạm nhiều quy tắc, nó chỉ được đếm **một lần** trong `failed_records`, nhưng có thể tạo nhiều sự kiện lỗi riêng để xử lý.

Trong vận hành, nên lưu `source_system`, `source_row_id`, `rule_id`, `detected_at`, trạng thái xử lý và mã lỗi. Không ghi email/số điện thoại thô vào log nếu không cần thiết.

## 5. Cấp thực thể: nhiều hàng có đang mô tả cùng một đối tượng?

**Thực thể** là một đối tượng nghiệp vụ tồn tại độc lập với số hàng vật lý biểu diễn nó: một khách hàng, một đơn hàng, một sản phẩm hoặc một tài khoản. Một khách hàng có thể có nhiều dòng do đồng bộ nhiều nguồn, lịch sử thay đổi (SCD), hay các lần cập nhật liên tiếp.

Trong bộ mẫu:

- Có **6 hàng** vật lý.
- Có **5 hàng** mang `customer_id` không rỗng.
- Chỉ có **4 mã khách hàng phân biệt**: C001, C002, C003, C004.
- C001 xuất hiện **hai lần**, nhưng đó có thể là hai phiên bản hợp lệ theo thời gian. **Hai hàng cùng mã không tự động là hai thực thể trùng**.
- S6 thiếu mã; phải tách vào nhóm **không xác định được thực thể**, không tự ghép tất cả hàng thiếu mã thành một “khách hàng NULL”.

### Đo chất lượng theo thực thể

Ví dụ một thực thể có “email dùng được” nếu **ít nhất một** quan sát của thực thể có email đúng mẫu:

~~~sql
WITH per_entity AS (
    SELECT
        customer_id,
        COUNT(*) AS observation_count,
        COUNT(*) FILTER (
            WHERE email ~* '^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$'
        ) AS valid_email_observations,
        COUNT(DISTINCT LOWER(BTRIM(email))) FILTER (
            WHERE NULLIF(BTRIM(email), '') IS NOT NULL
        ) AS distinct_nonempty_emails
    FROM dq_customer_stage
    WHERE NULLIF(BTRIM(customer_id), '') IS NOT NULL
    GROUP BY customer_id
)
SELECT
    customer_id,
    observation_count,
    valid_email_observations > 0 AS entity_has_valid_email,
    distinct_nonempty_emails,
    distinct_nonempty_emails > 1 AS needs_conflict_review
FROM per_entity
ORDER BY customer_id;
~~~

Theo định nghĩa **“có ít nhất một email đúng mẫu trong lịch sử quan sát”**, C001 và C004 đạt; C002 thiếu email; C003 chỉ có email sai mẫu. Vậy **2/4 thực thể = 50%** có ít nhất một email dùng được. Kết quả khác 4/6 ô email đúng mẫu bởi đơn vị đếm đã chuyển từ hàng sang khách hàng.

Chỉ số này chỉ cho biết thực thể **từng** có email hợp lệ. Nếu mục tiêu là liên hệ **hiện tại**, phải chấm trên bản ghi hiện hành hoặc theo thời điểm hiệu lực, chứ không dùng bất kỳ giá trị nào trong lịch sử. `needs_conflict_review` chỉ đánh dấu C001 có nhiều email khác nhau; email đổi giữa ngày 01 và 02/12 có thể là cập nhật bình thường, không đủ chứng cứ kết luận sai nhất quán.

### Chọn bản ghi hiện hành cần chính sách nghiệp vụ

Ví dụ chính sách “ưu tiên `updated_at` mới nhất, sau đó ưu tiên CRM khi cùng thời điểm”:

~~~sql
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                updated_at DESC NULLS LAST,
                CASE source_system
                    WHEN 'crm' THEN 1
                    WHEN 'app' THEN 2
                    ELSE 3
                END,
                ingested_at DESC NULLS LAST,
                source_row_id
        ) AS rn
    FROM dq_customer_stage
    WHERE NULLIF(BTRIM(customer_id), '') IS NOT NULL
)
SELECT customer_id, email, source_system, updated_at
FROM ranked
WHERE rn = 1;
~~~

Chính sách ưu tiên nguồn ở đây **chỉ để minh họa**, cần được chủ dữ liệu phê duyệt. Nó không giải quyết trường hợp `customer_id` giữa các hệ thống không cùng hệ quy chiếu, khóa bị tái sử dụng, hay nhiều khách hàng có thông tin liên lạc giống nhau. Khi định danh chưa đáng tin, cần quy tắc mapping/crosswalk, đối soát với hệ thống gốc và quản lý độ tin cậy của phép ghép.

Ở cấp thực thể còn có các kiểm tra:

- **Tính duy nhất (uniqueness):** một thực thể nghiệp vụ không có nhiều hồ sơ “hiện hành” trái quy tắc; khóa nghiệp vụ thực sự duy nhất trong phạm vi đã định.
- **Tính nhất quán (consistency):** thuộc tính được xác định là bất biến (ví dụ ngày sinh đã xác minh) có mâu thuẫn giữa nguồn không; so sánh dữ liệu tại cùng thời điểm hiệu lực.
- **Độ đầy đủ hồ sơ:** các thuộc tính tối thiểu để định danh và phục vụ nghiệp vụ có đủ sau khi hợp nhất.
- **Độ chính xác:** thông tin hợp nhất có khớp nguồn xác thực hay sự kiện thực tế không.

Không nên áp dụng `COUNT(DISTINCT customer_id) / COUNT(*)` làm “tỷ lệ không trùng” nếu bảng lưu lịch sử. Chỉ số này có ý nghĩa sau khi định nghĩa rõ rằng mỗi thực thể chỉ được xuất hiện một lần **trong cùng snapshot hiện hành**.

## 6. Cấp tập dữ liệu: cả lô có đủ và sẵn sàng sử dụng không?

Ở cấp này, ta xem **một bảng, tập dữ liệu, phân vùng, đợt nạp hoặc cửa sổ thời gian** như đối tượng kiểm soát. Một tập dữ liệu có thể có ít lỗi ở cấp ô/hàng nhưng vẫn không sử dụng được nếu thiếu cả nguồn, thiếu một ngày dữ liệu, sai lược đồ hoặc nhận dữ liệu quá muộn.

Các phép đo tiêu biểu:

| Khía cạnh | Ví dụ kiểm soát cấp tập dữ liệu | Điều kiện cần để diễn giải đúng |
|---|---|---|
| Khối lượng và độ bao phủ | Số hàng theo ngày/nguồn so với dự kiến; có đủ vùng/kênh không | Có lịch nạp, ngày nghỉ và baseline phù hợp |
| Tính kịp thời | Độ trễ `ingested_at - updated_at`; thời gian từ lần nạp thành công cuối | Phân biệt độ trễ sự kiện với độ mới của cả dataset |
| Tính nhất quán | Schema/kiểu dữ liệu, phân bố trạng thái, tổng kiểm soát giữa nguồn và đích | So cùng phiên bản và cùng phạm vi dữ liệu |
| Toàn vẹn tham chiếu | `customer_id` trong đơn hàng có tồn tại trong bảng khách hàng không | Chọn cùng snapshot hoặc định nghĩa hiệu lực |
| Tính duy nhất | Khóa sự kiện `(source_system, source_row_id)` không lặp trong một lô | Phân biệt retry/idempotency với lịch sử hợp lệ |
| Bất thường thống kê | Tỷ lệ `NULL`, phân bố quốc gia, độ dài trường biến động mạnh | Có ngưỡng và đường cơ sở theo thời gian |

Ví dụ profiling theo **ngày nạp và nguồn**, quy đổi sang múi giờ Việt Nam để tránh lệch ngày do cấu hình phiên SQL:

~~~sql
SELECT
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS load_day,
    source_system,
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS unidentified_rows,
    COUNT(*) FILTER (
        WHERE updated_at IS NULL
           OR ingested_at IS NULL
           OR ingested_at < updated_at
           OR ingested_at - updated_at > INTERVAL '2 hours'
    ) AS outside_lag_policy_rows
FROM dq_customer_stage
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

Trong dữ liệu mẫu, ngày 01/12 có bốn hàng từ CRM, ngày 02/12 có hai hàng từ app. **Chưa thể kết luận thiếu nguồn** nếu không biết lịch và phạm vi nạp mong đợi. Một nguồn có thể chạy theo ngày khác, không hoạt động ngày nghỉ hoặc chưa được kết nối. Bộ kiểm tra thực tế cần so sánh với **manifest/danh sách nguồn bắt buộc và lịch phân vùng kỳ vọng**, không chỉ nhìn các nguồn đã xuất hiện trong bảng.

Đối với **freshness**, có thể kiểm tra `NOW() - MAX(ingested_at)` trên bảng vận hành đang được cập nhật. Đối với **latency**, đo `ingested_at - updated_at` trên từng sự kiện. Hai phép đo khác nhau: một dataset vừa nạp có thể chứa sự kiện rất cũ; một sự kiện đến nhanh không chứng minh dataset đã nhận đủ tất cả nguồn.

### Chất lượng cấp tập dữ liệu không chỉ là trung bình các hàng

Giả sử 1 triệu hàng đều đúng định dạng, nhưng toàn bộ dữ liệu của một chi nhánh bị thiếu: tỷ lệ hợp lệ ở cấp trường vẫn có thể gần 100%, trong khi **coverage** theo chi nhánh không đạt. Ngược lại, một lô có một bản ghi lỗi không nhất thiết phải dừng toàn bộ pipeline nếu dữ liệu tốt có thể phát hành an toàn kèm cơ chế cách ly và truy vết lỗi. Quyết định phụ thuộc **quy tắc nghiêm trọng và mục đích tiêu thụ**, không chỉ một điểm số tổng hợp.

## 7. Gắn sáu chiều chất lượng với đúng cấp đánh giá

Sáu chiều thường dùng trong DATA_QUALITY không tương ứng cứng với sáu câu lệnh SQL; cùng một chiều có thể xuất hiện ở nhiều cấp.

| Chiều chất lượng | Trường | Bản ghi | Thực thể | Tập dữ liệu |
|---|---|---|---|---|
| **Đầy đủ** | Email không rỗng khi bắt buộc | Hàng có đủ trường thiết yếu | Hồ sơ hợp nhất có đủ thuộc tính | Đủ ngày/nguồn/phân vùng kỳ vọng |
| **Hợp lệ** | Mã quốc gia trong miền cho phép | Thỏa luật liên trường | Trạng thái hợp nhất hợp lệ | Đúng schema và hợp đồng dữ liệu |
| **Chính xác** | Giá trị khớp nguồn xác thực | Các số liệu khớp chứng từ gốc | Thông tin đúng khách hàng thật | Tổng đối soát với hệ thống nguồn |
| **Nhất quán** | Đơn vị đo và chuẩn biểu diễn thống nhất | `start_at <= end_at` | Các nguồn không mâu thuẫn tại cùng thời điểm | Phân vùng có quy tắc/schema đồng bộ |
| **Duy nhất** | Giá trị duy nhất khi là khóa | Không lặp khóa sự kiện | Một thực thể hiện hành theo chính sách | Không lặp lô hoặc bản ghi do retry |
| **Kịp thời** | Thuộc tính còn hiệu lực | Sự kiện có độ trễ chấp nhận được | Hồ sơ hiện hành phản ánh cập nhật mới | Dataset đến đúng lịch và SLA |

Nhớ phân biệt **validity** và **accuracy**: `bad-email` là một trường hợp dễ chứng minh không hợp lệ; `an@example.com` đúng mẫu nhưng không có nghĩa địa chỉ đó thuộc đúng khách hàng. Độ chính xác thường cần đối chiếu ngoài bản thân dataset.

## 8. Đặc tả quy tắc và chỉ số để triển khai nhất quán

Mỗi quy tắc nên là một đối tượng có thể quản trị, thay vì một câu `WHERE` rời rạc. Bộ tối thiểu cần có: mã quy tắc, đơn vị, phạm vi, điều kiện, mẫu số, ngưỡng, mức độ, chủ sở hữu, cách xử lý và phiên bản.

| Rule ID | Đơn vị | Điều kiện / chỉ số | Mẫu số | Hướng xử lý ví dụ |
|---|---|---|---|---|
| `F_EMAIL_FILLED` | Trường | Email có giá trị sau chuẩn hóa khoảng trắng | Tất cả hàng thuộc diện bắt buộc email | Cảnh báo tỷ lệ thiếu |
| `F_EMAIL_FORMAT` | Trường | Email đã điền khớp quy tắc định dạng | Số hàng có email đã điền | Gắn cờ trường lỗi |
| `R_CUSTOMER_CONTACT` | Bản ghi | Khách hàng `active` có email hoặc điện thoại | Số hàng `active` | Cách ly nếu không thể liên hệ |
| `R_REQUIRED_ID` | Bản ghi | Có `customer_id` | Tất cả hàng cần hợp nhất | Không đưa vào bảng phục vụ theo khách hàng |
| `E_CURRENT_PROFILE` | Thực thể | Có tối đa một hồ sơ hiện hành theo chính sách | Các thực thể có định danh | Xem xét quy tắc chọn bản ghi |
| `D_SOURCE_COVERAGE` | Tập dữ liệu | Đủ nguồn/phân vùng phải đến đúng lịch | Các nguồn/phân vùng kỳ vọng | Cảnh báo hoặc chặn phát hành |
| `D_INGESTION_SLA` | Tập dữ liệu | Nạp đúng hạn | Các lô hoặc kỳ nạp dự kiến | Báo lỗi pipeline và truy vết nguồn |

Ví dụ, định nghĩa chỉ số của `F_EMAIL_FORMAT` có thể viết rõ:

~~~text
metric_id       = F_EMAIL_FORMAT
unit            = field
scope           = customer profiles ingested in the selected window
eligible        = TRIM(email) is not empty and email is not NULL
passed          = eligible and email matches the approved format
numerator       = count(passed field instances)
denominator     = count(eligible field instances)
null_denominator= NOT_EVALUABLE (không tự gán 100%)
aggregation     = by load_day, source_system
owner           = CRM data steward
action          = flag invalid value; retain source lineage
~~~

Ngưỡng nên gắn với rủi ro và thỏa thuận chất lượng (SLA/SLO). Ví dụ dữ liệu tham khảo cho một dashboard có thể cảnh báo khi completeness giảm dưới ngưỡng, nhưng dữ liệu thanh toán hoặc khóa đối soát có thể yêu cầu **không có bản ghi vi phạm**. Không đưa ra một ngưỡng 95% hoặc 99% như chuẩn đúng cho mọi doanh nghiệp.

Khi phát hiện lỗi, lưu đủ thông tin để sửa và đo lại: `run_id`, cửa sổ thời gian, `rule_id` và phiên bản, nguồn, định danh hàng (hoặc token an toàn), đơn vị đánh giá, số kiểm tra/đạt/không đạt, thời gian phát hiện và trạng thái khắc phục. Đơn vị và mẫu số phải được gắn với metric để dashboard không cộng nhầm các tỷ lệ.

## 9. Kết nối SQL profiling với kiểm tra bản ghi bằng Java

SQL phù hợp để đếm, nhóm, đối soát và phát hiện phân phối bất thường; Java hữu ích khi kiểm tra từng bản ghi tại điểm tiếp nhận. Ví dụ Java 17 dưới đây trả về **danh sách mã lỗi**, giúp một hàng mang nhiều lỗi mà vẫn được tính là **một hàng không đạt**:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

public final class CustomerQuality {
    private static final Pattern EMAIL = Pattern.compile(
        "^[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}$",
        Pattern.CASE_INSENSITIVE
    );
    private static final Set<String> COUNTRIES = Set.of("VN", "TH", "SG");
    private static final Set<String> STATUSES = Set.of("active", "inactive");

    public record CustomerRow(
        String customerId,
        String email,
        String phone,
        String status,
        String countryCode,
        Instant updatedAt,
        Instant ingestedAt
    ) {}

    private static boolean blank(String text) {
        return text == null || text.isBlank();
    }

    public static List<String> validateRecord(CustomerRow row) {
        List<String> issues = new ArrayList<>();
        if (blank(row.customerId())) issues.add("MISSING_CUSTOMER_ID");
        if (row.countryCode() == null
                || !COUNTRIES.contains(row.countryCode())) {
            issues.add("INVALID_COUNTRY");
        }
        if (row.status() == null || !STATUSES.contains(row.status())) {
            issues.add("INVALID_STATUS");
        }
        if (!blank(row.email())
                && !EMAIL.matcher(row.email().trim()).matches()) {
            issues.add("INVALID_EMAIL_FORMAT");
        }
        if ("active".equals(row.status())
                && blank(row.email()) && blank(row.phone())) {
            issues.add("NO_CONTACT_FOR_ACTIVE_CUSTOMER");
        }
        if (row.updatedAt() == null || row.ingestedAt() == null
                || row.ingestedAt().isBefore(row.updatedAt())) {
            issues.add("INVALID_EVENT_TIME");
        }
        return issues;
    }

    public static boolean recordPasses(CustomerRow row) {
        return validateRecord(row).isEmpty();
    }
}
~~~

Để đồng nhất số liệu giữa SQL và Java, cả hai phải dùng cùng phiên bản quy tắc, cùng cách chuẩn hóa đầu vào và cùng tập trạng thái/miền giá trị. Ví dụ trên **chưa** kiểm tra tính hợp lệ thật của số điện thoại, tính chính xác của email hay quan hệ thực thể; các kiểm tra đó cần quy tắc và nguồn tham chiếu riêng. Nếu dữ liệu đầu vào chứa chuỗi ngày không parse được, ghi lỗi đọc/parse ngay tại bước ingest thay vì âm thầm loại hàng khỏi mẫu số.

## 10. Quy trình kiểm soát chất lượng từ nhập liệu đến giám sát

Một quy trình có thể dùng chung các đơn vị đánh giá nhưng ra quyết định ở nhiều điểm:

~~~mermaid
flowchart TD
    A[Nguồn CRM / ứng dụng] --> B[Staging và lưu nguồn gốc]
    B --> C[Profiling trường và bản ghi]
    C --> D{Quy tắc trọng yếu đạt?}
    D -->|Không| E[Ghi sự kiện lỗi / cách ly]
    D -->|Có| F[Ghép và đối soát thực thể]
    F --> G[Kiểm tra dataset / phân vùng / SLA]
    G --> H{Đủ điều kiện phát hành?}
    H -->|Có| I[Data mart / API / báo cáo]
    H -->|Không| J[Giữ lô và cảnh báo]
    E --> K[Xác minh, sửa ở nguồn, nạp lại]
    J --> K
    K --> B
~~~

Vận hành theo các bước:

1. **Xác định mục đích sử dụng dữ liệu:** phân tích, liên hệ khách hàng, lập hóa đơn hay báo cáo pháp lý sẽ cần mức kiểm soát khác nhau.
2. **Profiling trước khi đặt ngưỡng:** đo `NULL`, giá trị phân biệt, phân phối, khóa khả nghi, độ trễ và độ bao phủ ở bốn cấp.
3. **Đăng ký rule và chủ sở hữu:** ghi rõ điều kiện, đơn vị, mẫu số, phạm vi ngày/nguồn, mức nghiêm trọng và phiên bản.
4. **Áp dụng rule trong pipeline:** giữ dữ liệu gốc có truy vết, tách bản ghi không đạt, đối soát thực thể và kiểm tra lô trước khi phát hành.
5. **Theo dõi xu hướng:** hiển thị số lượng vi phạm **và** tỷ lệ theo từng cửa sổ thời gian, nguồn và phiên bản rule; cảnh báo khi vượt ngưỡng.
6. **Sửa tận nguồn và đo lại:** phân biệt lỗi dữ liệu, lỗi quy tắc, lỗi mapping và lỗi đến muộn; nạp lại phải có cơ chế idempotent để không tự sinh trùng.

Không nên âm thầm thay email sai thành `NULL`, gộp các bản ghi chưa rõ định danh, hoặc xóa lịch sử để chỉ số đẹp hơn. Làm như vậy dễ che nguyên nhân và khiến các phép đo cấp thực thể/dataset sai lệch.

## 11. Bài thực hành và tự kiểm tra

**Bài 1 — Chọn đúng mẫu số.** Chạy truy vấn cấp trường ở mục 3. Giải thích sự khác nhau giữa “email đầy đủ”, “email hợp lệ trong những email đã điền” và “email dùng được trên toàn bộ hàng”. Thử đổi điều kiện bắt buộc email chỉ áp dụng cho `status = 'active'` và ghi lại mẫu số mới.

**Bài 2 — Kiểm tra bản ghi.** Chạy truy vấn mục 4 và tìm các `source_row_id` vi phạm từng điều kiện trong CTE `checks`. Nếu S4 vừa sai email vừa thiếu mã khách hàng, `failed_records` có tăng thêm một hay hai? Giải thích cách lưu nhiều mã lỗi mà không đếm hai lần một hàng.

**Bài 3 — Kiểm tra thực thể.** Chạy truy vấn mục 5; giải thích vì sao C001 có hai quan sát nhưng không chắc là hồ sơ trùng lỗi. Chọn một quy tắc xác định email **hiện hành** và so sánh với quy tắc “từng có email hợp lệ”.

**Bài 4 — Giám sát pipeline.** Viết thêm truy vấn đếm số hàng theo `load_day` và nguồn. Giả sử ngày 02/12 cả CRM và app **đều** được thỏa thuận phải gửi dữ liệu: nguồn nào bị thiếu ở bộ mẫu? Vì sao không thể dùng riêng `GROUP BY source_system` để thấy rõ các tổ hợp ngày/nguồn **không xuất hiện**? Gợi ý: cần bảng lịch/phân vùng kỳ vọng và `LEFT JOIN` với các lô quan sát được.

**Kết quả đối chiếu cho dữ liệu mẫu:**

| Phép đo | Kết quả | Lý giải |
|---|---|---|
| Email được điền / hàng | **5/6 = 83,33%** | S3 không có email |
| Email đúng mẫu / email được điền | **4/5 = 80%** | S4 sai định dạng |
| Bản ghi đạt / toàn bộ bản ghi | **4/6 = 66,67%** | S4 và S6 không đạt |
| Thực thể có ít nhất một email đúng mẫu | **2/4 = 50%** | C001, C004 |
| Hàng có định danh / toàn bộ hàng | **5/6 = 83,33%** | S6 chưa ghép được thực thể |
| Số thực thể xác định được | **4** | C001 xuất hiện hai lần |

### Câu hỏi để tự đánh giá

- Một bảng có 100% số điện thoại đúng kiểu dữ liệu có chắc 100% số điện thoại **chính xác** không? **Không**: cần đối soát hoặc xác minh.
- Hai hàng trùng `customer_id` có luôn là lỗi **uniqueness** không? **Không**: phải biết bảng sự kiện, bảng lịch sử hay snapshot hiện hành.
- Một ngày nạp có 0 bản ghi sai định dạng thì dataset đã đạt chất lượng chưa? **Chưa đủ kết luận**: có thể thiếu toàn bộ dữ liệu từ một nguồn hoặc trễ kỳ nạp.
- Khi mẫu số bằng 0 thì có nên báo “100% đạt” không? **Không**: nên trả trạng thái `NOT_EVALUABLE` hoặc theo quy ước riêng và cảnh báo khi thiếu dữ liệu kỳ vọng.

## 12. Những nguyên tắc cần nhớ

**Trường** đo giá trị; **bản ghi** đo sự phù hợp của một hàng và quan hệ liên trường; **thực thể** đo một đối tượng nghiệp vụ có thể trải trên nhiều hàng; **tập dữ liệu** đo mức sẵn sàng và tính toàn vẹn của cả phạm vi dữ liệu. Mỗi cấp cần quy tắc, mẫu số, cửa sổ thời gian và hành động xử lý riêng.

Đối với hệ thống DATA_QUALITY, đừng chỉ kiểm tra cú pháp. Hãy dùng SQL/Java để thu thập bằng chứng, giải thích được tỷ lệ lỗi, nhận diện bất thường, giữ khả năng truy vết, xử lý bản ghi lỗi và giám sát chất lượng ở đúng cấp mà người dùng dữ liệu thực sự quan tâm.
