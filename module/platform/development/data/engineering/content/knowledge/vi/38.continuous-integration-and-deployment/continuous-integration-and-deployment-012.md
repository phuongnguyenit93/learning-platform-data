# Thử triển khai và quay lui một phiên bản pipeline khi schema đầu ra đã có người dùng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **schema đầu ra của pipeline là một giao diện có người sử dụng**, và vì sao quay lui mã nguồn không tự động khôi phục dữ liệu hoặc giao diện đã phát hành.
2. Nhận diện thay đổi **tương thích** và **phá vỡ hợp đồng** ở cả cấu trúc lẫn ngữ nghĩa, kể cả khi câu lệnh SQL hoặc job Spark vẫn chạy thành công.
3. Thiết kế quy trình **build → kiểm tra contract → thử triển khai → canary → chuyển luồng đọc → giám sát → rollback** cho một data product đang có dashboard hoặc downstream job phụ thuộc.
4. Dựng bản thử nghiệm cô lập, so sánh phiên bản cũ/mới trên cùng input snapshot, giữ một lớp giao diện ổn định và chứng minh việc quay lui bằng truy vấn.
5. Phân biệt **rollback code**, **rollback điểm phục vụ**, **khôi phục dữ liệu**, **forward fix** và **backfill**, lựa chọn theo mức độ ảnh hưởng thực tế.
6. Ghi bằng chứng phát hành: Git commit, artifact, phiên bản data contract, run ID, input/output version, chủ sở hữu và kết quả kiểm thử.

Trong **DATA_ENGINEERING**, pipeline có thể nạp và biến đổi theo lô hoặc thời gian thực, chạy trên kho dữ liệu/lakehouse, được điều phối và kiểm tra chất lượng qua **dbt, Spark và DataOps**. CI/CD chỉ mang lại lợi ích khi việc triển khai **không làm đứt các hợp đồng dữ liệu mà người dùng đang dựa vào**. Với ứng dụng thông thường, quay lui binary có thể phục hồi hành vi cũ. Với pipeline dữ liệu, code mới có thể đã ghi bảng mới, thay schema, tạo snapshot, backfill lịch sử hoặc khiến consumer nhận dữ liệu sai. Vì vậy cần lên kế hoạch quay lui **trước khi** phát hành.

## 1. Schema đầu ra là hợp đồng với người dùng

Giả sử pipeline hằng ngày tạo bảng **gold.booking_daily**, được dùng bởi dashboard đặt thuê và một job gửi báo cáo:

~~~sql
-- Truy vấn do consumer hiện tại sử dụng.
SELECT
    booking_date,
    eligible_requests,
    confirmed_requests
FROM gold.booking_daily
WHERE booking_date >= DATE '2026-11-01';
~~~

Hợp đồng v1 của bảng là:

| Cột | Kiểu | Ý nghĩa | Cam kết |
| --- | --- | --- | --- |
| booking_date | DATE | Ngày tạo yêu cầu theo Asia/Ho_Chi_Minh | Không NULL, một dòng mỗi ngày |
| eligible_requests | BIGINT | Số yêu cầu hợp lệ trong cohort | Không âm |
| confirmed_requests | BIGINT | Số yêu cầu hợp lệ được xác nhận trong 7 × 24 giờ | Trong khoảng 0 đến eligible_requests |

Một đội muốn phát hành v2 với tên **confirmed_count** thay cho **confirmed_requests** và thêm **confirmation_rate_pct**. Job v2 có thể chạy thành công, nhưng truy vấn ở trên sẽ lỗi vì thiếu confirmed_requests. Ngay cả khi tạo view hoặc alias cho consumer cũ, người dùng vẫn có thể bị ảnh hưởng nếu **kiểu cột, thứ tự cột, grain, múi giờ hoặc ngữ nghĩa giá trị** thay đổi.

### 1.1. Những thay đổi cần phân loại

| Thay đổi | Rủi ro với consumer | Cách xử lý |
| --- | --- | --- |
| Thêm cột tùy chọn | Thường tương thích với truy vấn chọn cột rõ ràng; có thể phá consumer dùng SELECT * hoặc schema cố định | Kiểm tra toàn bộ consumer và schema contract |
| Đổi tên/xóa cột | Phá truy vấn, model dbt, hợp đồng xuất dữ liệu | Phát hành v2 song song, giữ facade v1 hoặc migration có thời hạn |
| Đổi kiểu INT → BIGINT | Có thể ảnh hưởng client/connector, serializer hoặc schema registry | Thử với các consumer thực, không mặc nhiên coi tương thích |
| Đổi DATE sang TIMESTAMP | Ảnh hưởng join, nhóm ngày và timezone | Hợp đồng mới, quy tắc chuyển đổi và kiểm thử |
| Thay nullable hoặc precision | Có thể làm parser hoặc phép tính downstream lỗi | Kiểm thử null/rounding và data contract |
| Thay grain ngày thành ngày × kênh | Nhân số dòng, làm sai tổng đếm | Version mới; không đổi ngầm tên bảng đang dùng |
| Giữ nguyên schema nhưng đổi nghĩa “confirmed” | Job và truy vấn vẫn chạy nhưng kết quả sai | Metric contract, regression test và consumer sign-off |
| Đổi partitioning/định dạng/file path | Có thể phá người đọc trực tiếp storage | Kiểm tra consumer vật lý và hướng di chuyển |
| Thay đổi thời điểm refresh | Dashboard có thể trễ so với SLA | SLO/freshness test, thông báo và rollback gate |

**Tương thích kỹ thuật không đồng nghĩa tương thích nghiệp vụ.** Một cột BIGINT vẫn có thể sai nếu trước đây đếm booking_request_id duy nhất, còn phiên bản mới đếm số sự kiện xác nhận. CI phải kiểm tra cả **schema contract** và **semantic/data contract**.

### 1.2. Bản đồ người dùng và phụ thuộc

Không có danh sách consumer, không thể tuyên bố thay đổi là an toàn. Trước khi phát hành, lấy thông tin từ catalog, lineage, dbt exposures, query logs và chủ sở hữu dữ liệu:

~~~mermaid
flowchart LR
    A["Source / Silver snapshot"] --> B["Pipeline booking_daily"]
    B --> C[("gold.booking_daily<br/>contract v1")]
    C --> D["Dashboard Booking"]
    C --> E["Report Export"]
    C --> F["Downstream dbt model"]
    G["Git commit + artifact"] -. "triển khai" .-> B
    H["Contract/lineage registry"] -. "định nghĩa và phụ thuộc" .-> C
~~~

Với từng consumer, xác định:

- Asset ID và owner, đường liên hệ khi lỗi.
- Truy vấn/model/API sử dụng bảng; có dùng SELECT * hoặc schema cố định không.
- Những cột, kiểu, thứ tự, phân vùng, ngữ nghĩa và SLO nào phải giữ.
- Cách consumer kiểm chứng bản mới; có hỗ trợ chọn version hoặc thử ở staging không.
- Tác động nếu mất dữ liệu, sai số hoặc không truy vấn được; thời gian tối đa có thể quay lui.

Việc downstream không hiển thị trong catalog **không chứng minh** không có người dùng. Nếu còn truy cập trực tiếp object storage, script thủ công hoặc export ngoài hệ thống, phải ghi là **consumer chưa xác minh** và xử lý theo mức rủi ro tương ứng.

## 2. Phiên bản pipeline khác phiên bản dữ liệu

Một bản triển khai cần lưu nhiều loại phiên bản:

| Định danh | Ví dụ | Vì sao cần |
| --- | --- | --- |
| **Release ID** | booking-daily-20261216-01 | Gắn các quyết định/kiểm thử của một lần phát hành |
| **Git commit** | 8a41d2c… | Chỉ ra logic đã được review |
| **Artifact digest** | sha256:… | Xác định đúng image/package đã triển khai, khác với tên tag có thể bị ghi đè |
| **Contract version** | booking_daily/v1 và /v2 | Xác định giao diện consumer được bảo vệ |
| **Orchestrator run ID / attempt** | scheduled-20261216/task-attempt-1 | Liên kết job thực thi với lịch, retry và log |
| **Input dataset version** | silver.booking_requests@delta:120 | Biết dữ liệu đầu vào thực sự được đọc |
| **Output dataset version** | candidate@delta:7 | Biết phiên bản dữ liệu được tạo và đã commit |
| **Serving target** | gold.booking_daily → v1 hoặc v2 facade | Biết consumer tại một thời điểm đang truy vấn phiên bản nào |
| **Config/feature-flag revision** | config hash hoặc flag version | Giải thích khác biệt ngay cả khi code không đổi |

**Rollback code** thay artifact chạy ở lần sau. **Rollback serving** chuyển consumer về tập dữ liệu/view đáng tin. **Khôi phục dữ liệu** làm thay đổi snapshot hoặc nội dung bị ghi sai. Ba hành động này liên quan nhau nhưng không thay thế nhau.

Ví dụ: job v2 đã tạo Delta version 42 và một view mới trỏ đến version đó. Revert commit Git không tự đổi lại view hoặc xóa file/version 42. Ngược lại, chuyển view về backing v1 có thể trả dashboard về trạng thái trước đó, nhưng nếu backing v1 không còn được cập nhật thì dữ liệu sẽ dần cũ. Kế hoạch khôi phục phải kiểm tra cả **chất lượng** lẫn **độ tươi**.

## 3. Chiến lược phát hành an toàn: expand → migrate → contract

Thay vì ghi đè ngay bảng đang có người dùng, có thể tách **dữ liệu vật lý** và **giao diện phục vụ**:

~~~mermaid
flowchart TD
    I["Input snapshot đã pin"] --> J1["Pipeline v1"]
    I --> J2["Pipeline v2 / shadow"]
    J1 --> P1[("Backing table v1")]
    J2 --> P2[("Backing table v2")]
    P1 --> V["Stable view: gold.booking_daily<br/>schema v1"]
    P2 --> X["Contract tests + data diff"]
    X --> G{"Đạt release gate?"}
    G -- "Chưa" --> H["Không chuyển serving target"]
    G -- "Đạt" --> SW["Duyệt và chuyển view v1<br/>sang mapping từ backing v2"]
    SW --> V
    P2 --> W["View/API v2 cho consumer mới"]
    V --> C["Consumer hiện có"]
~~~

**Expand:** tạo backing dataset v2 và giao diện v2 riêng; giữ nguyên hợp đồng v1. Có thể cho cả hai job chạy song song trên cùng input snapshot và cùng kỳ dữ liệu.

**Migrate:** dùng thử ở staging, shadow run, canary hoặc shadow queries; kiểm thử hợp đồng v1 và metric. Khi đạt, chuyển nguồn cấp dữ liệu phía sau **view v1 tương thích**. Consumer v2 được chuyển dần theo kế hoạch và owner xác nhận.

**Contract:** chỉ ngừng hỗ trợ cột/contract v1 khi đã xác nhận không còn consumer sử dụng và đã qua chính sách thông báo, thời gian tương thích, rollback window và retention cần thiết.

### 3.1. Nguyên tắc khi dùng view làm lớp tương thích

Lớp view có thể đổi backing table nhưng phải giữ **chính xác hợp đồng v1**:

- Tên cột, kiểu và thứ tự được cố định bằng SELECT liệt kê cột; tránh SELECT *.
- Grain và định nghĩa của mọi cột v1 không thay đổi ngoài chủ đích đã duyệt.
- Logic cast/alias có thể giữ tên cũ, nhưng **không thể sửa ý nghĩa bằng cách đổi tên**.
- Kiểm thử cả quyền truy cập: quyền trên view, underlying table, masking và row policy có thể khác nhau theo engine/catalog.
- Khi chuyển view, kiểm tra tính nhất quán của truy vấn đồng thời, cache và materialized downstream. Không mặc nhiên coi CREATE OR REPLACE VIEW là phép chuyển atomic trên mọi môi trường.
- Lưu DDL, grants, target cũ và bằng chứng phục hồi; nếu engine hỗ trợ rename/swap transaction hoặc stable indirection thì chọn cơ chế được tài liệu nền tảng đảm bảo.

## 4. Quy trình CI/CD với cổng kiểm tra consumer

### 4.1. Các giai đoạn bắt buộc

| Giai đoạn | Hoạt động | Điều kiện qua cổng |
| --- | --- | --- |
| **Preflight** | Liệt kê consumer/owner, kiểm kê schema, snapshot, policy, nơi lưu backup | Có baseline có thể đọc và kế hoạch phục hồi |
| **Build** | Khóa dependency, build dbt/Spark artifact, chụp commit và config | Artifact có danh tính bất biến |
| **Static/contract CI** | Schema diff, compiled SQL, consumer query tests, quyền, migration checks | Không có breaking change chưa xử lý |
| **Data quality CI** | Uniqueness, not-null, relationships, grain, giới hạn, đối chiếu logic | Đạt các bất biến nghiệp vụ |
| **Integration/staging** | Chạy candidate với input version xác định, downstream tests | Schema và kết quả đáp ứng acceptance |
| **Shadow/canary** | Hai pipeline cùng chạy; ghi version/lineage, so khác biệt | Chênh lệch trong phạm vi được duyệt |
| **Promote** | Chuyển lớp phục vụ theo phương pháp có kiểm soát, lưu target cũ | Mọi consumer quan trọng đọc được; audit đầy đủ |
| **Post-deploy** | Theo dõi freshness, lỗi truy vấn, dữ liệu, cache và metric diff | Không vi phạm rollback threshold |
| **Cleanup có kiểm soát** | Gỡ tương thích/backup tạm sau thời gian hỗ trợ | Đã hết thời gian rollback và có sign-off |

### 4.2. Test cần chạy ở lớp nào?

**Producer/build tests:** mã Spark biên dịch, SQL dbt compile, schema hợp lệ, dependency có phiên bản, không có secret hard-coded. Nếu thay đổi CDC/schema nguồn thì producer contract phải được kiểm tra trước.

**Consumer-driven contract tests:** chạy truy vấn thật của dashboard hoặc downstream model với candidate facade; kiểm tra field name, type, order, nullability, grain, quy tắc quyền. Contract schema có thể được so tự động qua metadata API/INFORMATION_SCHEMA/contract registry theo engine.

**Semantic regression tests:** dùng fixture có đáp án mong đợi; so tử số, mẫu số và metric qua hai bản trên **cùng dữ liệu đầu vào, cùng thời điểm chốt**. Với thay đổi nghiệp vụ có chủ ý, ghi rõ tập khác biệt được cho phép.

**Operational tests:** retry, idempotency, failure-before-commit, kiểm soát backfill, concurrency, quyền chuyển view, độ tươi và cách rollback. Nếu kiểm thử fail ở bất kỳ cổng bắt buộc nào, **không chuyển** consumer sang bản mới.

### 4.3. Phác thảo pipeline CI/CD

~~~text
pull_request:
  identify_consumers_and_contract_version
  build_and_pin_artifact
  validate_schema_diff
  run_unit_tests_for_sql_and_transforms
  run_consumer_contract_tests
  run_data_quality_and_metric_fixture_tests
  report_release_risk_and_reviewers

main_release_candidate:
  create_isolated_candidate_dataset
  pin_input_versions_and_run_shadow
  verify_schema_grain_metric_and_permissions
  save_release_manifest_and_previous_serving_target
  require_owner_approval_for_breaking_or_semantic_change

production_release:
  promote_compatible_facade_or_versioned_endpoint
  verify_consumer_queries_and_freshness
  monitor_and_apply_rollback_gate
  record_lineage_and_release_decision
~~~

Đây là **pseudocode quy trình**, không phải cấu hình GitHub Actions/GitLab CI có thể chạy trực tiếp. Các bước có thể dùng dbt build/test, Spark integration job, SQL warehouse, orchestrator và hệ thống catalog; tên lệnh/đường đi cần chỉnh theo công nghệ thực tế.

## 5. Phòng lab: triển khai thử pipeline v2 mà vẫn giữ consumer v1

Toàn bộ mã dưới đây dùng **namespace giả định \`lab_ci\`**, để luyện trong **môi trường cô lập**. Cần Spark SQL với hỗ trợ bảng Delta và quyền tạo bảng/view trong namespace; một số lệnh DDL phụ thuộc phiên bản engine/catalog. Không chạy mã ví dụ trên bảng production. Bài lab mô phỏng dữ liệu đã đủ thời gian quan sát; không xây lại toàn bộ logic xác nhận trong 7 ngày từ event gốc.

### 5.1. Tình huống và dữ liệu đầu vào

Đội Analytics đang phục vụ hai consumer qua **lab_ci.booking_daily**, schema v1 gồm:

~~~text
booking_date DATE
eligible_requests BIGINT
confirmed_requests BIGINT
~~~

Pipeline v2 muốn đổi tên \`confirmed_requests\` thành \`confirmed_count\` và thêm \`confirmation_rate_pct DECIMAL(5,2)\`. Grain giữ nguyên **một dòng trên mỗi ngày tạo yêu cầu**; mỗi request có một dòng nguồn và cờ đủ điều kiện. Một request không hợp lệ **không được** vào tử số dù có sự kiện xác nhận.

Dữ liệu fixture:

| booking_request_id | booking_date | is_eligible | confirmed_within_7d |
| --- | --- | --- | --- |
| R01 | 2026-11-28 | true | true |
| R02 | 2026-11-28 | true | true |
| R03 | 2026-11-28 | true | false |
| R04 | 2026-11-29 | true | true |
| R05 | 2026-11-29 | true | false |
| R06 | 2026-11-29 | false | true |

Kết quả **đúng kỳ vọng**:

| booking_date | eligible_requests | confirmed_requests | confirmation_rate_pct |
| --- | ---: | ---: | ---: |
| 2026-11-28 | 3 | 2 | 66,67 |
| 2026-11-29 | 2 | 1 | 50,00 |

Tử số chỉ đếm các bản ghi thỏa **is_eligible AND confirmed_within_7d**. Trường hợp R06 không hợp lệ phải bị loại khỏi cả tử số và mẫu số.

### 5.2. Chuẩn bị input và backing table v1

~~~sql
-- Chỉ dùng trong môi trường lab, không trỏ vào kho dữ liệu production.
CREATE DATABASE IF NOT EXISTS lab_ci;

CREATE OR REPLACE TEMP VIEW booking_requests_fixture AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    booking_request_id,
    is_eligible,
    confirmed_within_7d
FROM VALUES
    ('2026-11-28', 'R01', true, true),
    ('2026-11-28', 'R02', true, true),
    ('2026-11-28', 'R03', true, false),
    ('2026-11-29', 'R04', true, true),
    ('2026-11-29', 'R05', true, false),
    ('2026-11-29', 'R06', false, true)
AS t(booking_date, booking_request_id, is_eligible, confirmed_within_7d);

CREATE OR REPLACE TABLE lab_ci.booking_daily_v1_data
USING DELTA AS
SELECT
    booking_date,
    CAST(SUM(CASE WHEN is_eligible THEN 1 ELSE 0 END) AS BIGINT)
        AS eligible_requests,
    CAST(SUM(CASE
        WHEN is_eligible AND confirmed_within_7d THEN 1 ELSE 0
    END) AS BIGINT) AS confirmed_requests
FROM booking_requests_fixture
GROUP BY booking_date;

-- Stable facade hiện tại dành cho consumer v1.
CREATE OR REPLACE VIEW lab_ci.booking_daily AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    CAST(eligible_requests AS BIGINT) AS eligible_requests,
    CAST(confirmed_requests AS BIGINT) AS confirmed_requests
FROM lab_ci.booking_daily_v1_data;
~~~

**Preflight kiểm tra:**

~~~sql
DESCRIBE TABLE lab_ci.booking_daily;

SELECT booking_date, eligible_requests, confirmed_requests
FROM lab_ci.booking_daily
ORDER BY booking_date;
~~~

Kỳ vọng truy vấn trả về hai hàng **(2026-11-28, 3, 2)** và **(2026-11-29, 2, 1)**. Lưu kết quả baseline, schema v1 và phiên bản/snapshot của backing v1 để làm **điểm quay lui**. Trong production, bản v1 phải là target có thể phục hồi và có dữ liệu đủ mới; đừng chỉ ghi tên bảng mà không kiểm tra version và retention.

### 5.3. Build bản v2 ở backing table riêng

~~~sql
CREATE OR REPLACE TABLE lab_ci.booking_daily_v2_data
USING DELTA AS
WITH totals AS (
    SELECT
        booking_date,
        CAST(SUM(CASE WHEN is_eligible THEN 1 ELSE 0 END) AS BIGINT)
            AS eligible_requests,
        CAST(SUM(CASE
            WHEN is_eligible AND confirmed_within_7d THEN 1 ELSE 0
        END) AS BIGINT) AS confirmed_count
    FROM booking_requests_fixture
    GROUP BY booking_date
)
SELECT
    booking_date,
    eligible_requests,
    confirmed_count,
    CASE
        WHEN eligible_requests = 0 THEN CAST(NULL AS DECIMAL(5,2))
        ELSE CAST(
            100.0 * confirmed_count / eligible_requests AS DECIMAL(5,2)
        )
    END AS confirmation_rate_pct
FROM totals;

-- Giao diện dành cho consumer đã đồng ý sử dụng contract v2.
CREATE OR REPLACE VIEW lab_ci.booking_daily_v2 AS
SELECT
    booking_date,
    eligible_requests,
    confirmed_count,
    confirmation_rate_pct
FROM lab_ci.booking_daily_v2_data;
~~~

Đọc bảng mới:

~~~sql
DESCRIBE TABLE lab_ci.booking_daily_v2;

SELECT *
FROM lab_ci.booking_daily_v2
ORDER BY booking_date;
~~~

Bản v2 đúng sẽ có **bốn cột** như dự kiến. Nhưng truy vấn cũ này sẽ thất bại vì v2 đã đổi tên field:

~~~sql
-- Negative contract test: phải FAIL tại bước phân giải cột.
SELECT confirmed_requests
FROM lab_ci.booking_daily_v2
LIMIT 0;
~~~

**Ý nghĩa của lỗi:** hệ thống đã phát hiện một breaking change **trước** khi consumer v1 bị chuyển sang schema mới. CI phải ghi kết quả test là FAIL đối với phương án thay thế v1 trực tiếp; không được bỏ qua lỗi vì truy vấn thử chỉ trả 0 hàng.

### 5.4. Xây lớp tương thích để giữ contract v1

~~~sql
CREATE OR REPLACE VIEW lab_ci.booking_daily_v1_compat_candidate AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    CAST(eligible_requests AS BIGINT) AS eligible_requests,
    CAST(confirmed_count AS BIGINT) AS confirmed_requests
FROM lab_ci.booking_daily_v2_data;

-- Consumer v1 chạy trên facade ứng viên, không truy cập schema v2 trực tiếp.
SELECT
    booking_date,
    eligible_requests,
    confirmed_requests
FROM lab_ci.booking_daily_v1_compat_candidate
ORDER BY booking_date;
~~~

Kỳ vọng giống baseline v1. View v1-compatible **không** có confirmation_rate_pct; cột này được phục vụ qua view v2. Việc giữ đúng **ba cột và đúng thứ tự** còn giúp tránh lỗi ở các consumer phụ thuộc vào schema cố định.

**Không mặc nhiên coi alias là đủ:** nếu v2 thay nghĩa confirmed_count (ví dụ đếm số event thay vì số request) thì alias về confirmed_requests vẫn sai. Cần bước đối chiếu kết quả và kiểm thử nghiệp vụ.

### 5.5. Thử nghiệm dữ liệu và schema trước khi promote

Kiểm tra uniqueness và các bất biến:

~~~sql
-- Phải trả 0 dòng: mỗi ngày chỉ có một dòng.
SELECT booking_date, COUNT(*) AS n
FROM lab_ci.booking_daily_v2_data
GROUP BY booking_date
HAVING COUNT(*) > 1;

-- Phải trả 0 dòng: tử số/mẫu số hợp lệ.
SELECT *
FROM lab_ci.booking_daily_v2_data
WHERE eligible_requests < 0
   OR confirmed_count < 0
   OR confirmed_count > eligible_requests
   OR (eligible_requests = 0 AND confirmation_rate_pct IS NOT NULL)
   OR (eligible_requests > 0 AND confirmation_rate_pct IS NULL);
~~~

Đối chiếu hai phiên bản trên **cùng fixture hoặc pinned input versions**:

~~~sql
-- Phải trả 0 nếu candidate v2 giữ nguyên ý nghĩa hợp đồng v1.
SELECT
    COALESCE(o.booking_date, n.booking_date) AS mismatched_date,
    o.eligible_requests AS old_eligible,
    n.eligible_requests AS new_eligible,
    o.confirmed_requests AS old_confirmed,
    n.confirmed_requests AS new_confirmed
FROM lab_ci.booking_daily_v1_data AS o
FULL OUTER JOIN lab_ci.booking_daily_v1_compat_candidate AS n
    ON o.booking_date = n.booking_date
WHERE o.booking_date IS NULL
   OR n.booking_date IS NULL
   OR NOT (o.eligible_requests <=> n.eligible_requests)
   OR NOT (o.confirmed_requests <=> n.confirmed_requests);
~~~

Toán tử \`<=>\` là phép so sánh **null-safe** trong Spark SQL. Ngoài kết quả dữ liệu, CI cần kiểm tra tự động schema từ metadata: tên cột, kiểu, vị trí, khả năng NULL theo contract, grants/row policies và việc compiled downstream queries vẫn chạy được. \`DESCRIBE TABLE\` hỗ trợ xem tay nhưng không thay thế một phép so sánh schema có máy kiểm chứng.

**Điều kiện kiểm chứng phù hợp cho lab:** không có dòng trùng, không vi phạm bất biến, không có chênh lệch dữ liệu v1, consumer query compile thành công trên facade tương thích, consumer v2 đọc được cột mới và kiểm thử quyền truy cập đạt.

### 5.6. Thử chuyển luồng đọc

Sau khi các cổng kiểm tra đạt, giả sử đội vận hành cho phép promote facade v1 sang backing v2. Bản thay thế vẫn giữ contract v1:

~~~sql
-- Chỉ thực hiện trong namespace lab_ci sau khi lưu DDL/target cũ.
CREATE OR REPLACE VIEW lab_ci.booking_daily AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    CAST(eligible_requests AS BIGINT) AS eligible_requests,
    CAST(confirmed_count AS BIGINT) AS confirmed_requests
FROM lab_ci.booking_daily_v2_data;

-- Post-deploy smoke test với truy vấn consumer v1.
SELECT booking_date, eligible_requests, confirmed_requests
FROM lab_ci.booking_daily
ORDER BY booking_date;
~~~

Kết quả vẫn là **(3,2)** và **(2,1)**. Consumer cũ không cần đổi truy vấn; consumer mới đọc \`lab_ci.booking_daily_v2\` để lấy tỷ lệ phần trăm.

**Trong production:** việc tạo/thay view cần áp dụng cơ chế cutover được engine/catalog đảm bảo; xem xét query đang chạy, cache, quyền, các phiên materialized và dịch vụ có thể không cập nhật đồng thời. Không coi thao tác lab là tuyên bố rằng mọi nền tảng hỗ trợ atomic swap không gián đoạn.

## 6. Mô phỏng lỗi sau deploy và quay lui

Thử nghiệm deploy chỉ hoàn chỉnh khi có **bằng chứng khôi phục**. Giả sử bản v2 gây lỗi phân loại ở ngày 29/11, làm số confirmed từ 1 thành 2 dù dữ liệu nguồn không đổi. Trong phòng lab, ta mô phỏng một bản output lỗi mà **không sửa v1 và không chạm production**.

### 6.1. Tạo candidate lỗi có chủ ý

~~~sql
-- Chỉ để diễn tập rollback trong lab, không phải logic nghiệp vụ đúng.
CREATE OR REPLACE VIEW lab_ci.booking_daily_v2_faulty AS
SELECT
    booking_date,
    eligible_requests,
    CASE
        WHEN booking_date = DATE '2026-11-29' THEN confirmed_count + 1
        ELSE confirmed_count
    END AS confirmed_count
FROM lab_ci.booking_daily_v2_data;
~~~

Để mô phỏng một sự cố đã lọt qua release gate, hướng view phục vụ của **lab** sang backing lỗi:

~~~sql
-- Mô phỏng cutover lỗi CHỈ TRONG LAB.
CREATE OR REPLACE VIEW lab_ci.booking_daily AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    CAST(eligible_requests AS BIGINT) AS eligible_requests,
    CAST(confirmed_count AS BIGINT) AS confirmed_requests
FROM lab_ci.booking_daily_v2_faulty;

SELECT booking_date, eligible_requests, confirmed_requests
FROM lab_ci.booking_daily
ORDER BY booking_date;
~~~

Kết quả ngày 29/11 bây giờ là **(2,2)** thay vì **(2,1)**. Schema vẫn có ba cột đúng kiểu; truy vấn consumer vẫn chạy. Đây là **lỗi ngữ nghĩa có thể lọt qua chỉ kiểm thử schema**, cần data diff hoặc semantic regression test phát hiện. Tỷ lệ thực tế đúng là **1/2 = 50%**, nhưng nếu tính từ output lỗi thì thành **2/2 = 100%**.

### 6.2. Quy trình xử lý khi hậu kiểm phát hiện lỗi

1. **Phát hiện và chốt phạm vi:** ghi release ID, thời điểm cutover, output version và các consumer đã đọc. Đối chiếu metric với baseline trên cùng input snapshot; phân biệt lỗi logic với dữ liệu nguồn đến muộn.
2. **Chặn ảnh hưởng tiếp:** dừng chuyển thêm consumer, tạm ngừng publish candidate lỗi hoặc đánh dấu dashboard không đáng tin; tránh để job mới tiếp tục ghi kết quả sai.
3. **Chọn target khôi phục:** xác minh bản v1 có thể đọc, còn đủ mới và schema/permission hợp lệ; nếu không, lập phương án forward fix hoặc phục hồi dữ liệu phù hợp.
4. **Chuyển lại serving facade:** dùng **DDL/target đã lưu**, theo quy trình cutover của nền tảng.
5. **Kiểm thử sau quay lui:** chạy consumer query, schema contract, kiểm tra metric, freshness, quyền truy cập, cache và các downstream quan trọng.
6. **Xử lý hệ quả:** xem xét output lỗi đã được export, cache hoặc downstream materialize; invalidate, sửa hoặc backfill theo phạm vi ảnh hưởng và thông báo owner.
7. **Ghi nhận:** lưu reason, actor, run ID, phiên bản trước/sau, sự cố, thời gian và bằng chứng khôi phục; bổ sung test để tránh lặp lại.

### 6.3. Thực hiện rollback trong lab

~~~sql
-- Phục hồi facade v1 theo định nghĩa cũ đã được lưu.
CREATE OR REPLACE VIEW lab_ci.booking_daily AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    CAST(eligible_requests AS BIGINT) AS eligible_requests,
    CAST(confirmed_requests AS BIGINT) AS confirmed_requests
FROM lab_ci.booking_daily_v1_data;

-- Xác nhận consumer không còn nhận dữ liệu lỗi.
SELECT booking_date, eligible_requests, confirmed_requests
FROM lab_ci.booking_daily
ORDER BY booking_date;
~~~

Kết quả trở lại **(2026-11-28, 3, 2)** và **(2026-11-29, 2, 1)**. Kèm theo \`DESCRIBE TABLE lab_ci.booking_daily\`, so schema, permission và test downstream. **Không** xóa candidate lỗi trước khi đã thu đủ bằng chứng phục vụ điều tra và phù hợp chính sách lưu giữ.

Trong production, nếu v2 đã **ghi đè chính bảng duy nhất** hoặc backfill lịch sử, thay view là chưa đủ. Cần quyết định an toàn giữa rollback snapshot, sửa dữ liệu và forward fix, đồng thời kiểm tra dữ liệu được viết từ khi triển khai đến khi phát hiện lỗi.

## 7. Chọn rollback hay forward fix theo loại sự cố

| Tình huống | Hành động thường phù hợp | Lưu ý |
| --- | --- | --- |
| View/public endpoint đổi nhầm schema, backing v1 còn tốt | Chuyển lại serving target cũ, kiểm chứng quyền và truy vấn | Code mới có thể vẫn đang chạy; cần chặn publish sai |
| Candidate v2 tính sai nhưng backing v1 vẫn được cập nhật | Rollback facade về v1, sửa v2 và thử lại | Xử lý cache/export đã tiêu thụ kết quả sai |
| Cột bị drop/rename ngay trên bảng vật lý có consumer | Khôi phục contract qua view hoặc version cũ nếu khả thi | Chỉ revert Git có thể không phục hồi cột/dữ liệu |
| V2 đã overwrite partition hoặc thay lịch sử | Khôi phục snapshot/repair data hoặc forward-fix + backfill | Cần xác định các ghi hợp lệ phát sinh sau snapshot cũ |
| Schema mới đã có consumer v2 đang sử dụng | Giữ endpoint v2 tương thích hoặc phát thông báo migration; rollback có phối hợp | Trả về schema cũ đột ngột có thể lại phá consumer mới |
| Stream/CDC đã tiến offset hoặc migration state | Thực hiện rollback có kiểm soát checkpoint/state, hoặc forward fix | Không reset offset tùy tiện gây mất/lặp sự kiện |
| Thay đổi quyền/catalog policy | Khôi phục chính sách và kiểm tra quyền thực tế | Đổi view có thể ảnh hưởng grant/row-level security |
| Source schema đổi không tương thích với code cũ | Có thể cần adapter tương thích hoặc forward fix | Job v1 có thể không đọc được event mới |

### 7.1. Không khôi phục snapshot cũ một cách mù quáng

Giả sử bảng Gold có version 80 là kết quả tốt, version 81 lỗi, nhưng version 82 chứa **một phần giao dịch đúng phát sinh sau version 80**. Nếu dùng RESTORE về version 80 mà không đánh giá, dữ liệu mới hợp lệ có thể biến mất khỏi trạng thái hiện tại. Trước khi restore cần xác định:

1. Những output version và transaction nào đã xảy ra sau mốc tốt.
2. Lần ghi nào sai, lần ghi nào đúng, và consumer đã đọc version nào.
3. Có thể sửa các partition/record bị lỗi thay vì quay toàn bộ bảng không.
4. Dữ liệu nguồn và code revision nào cần để backfill lại đúng.
5. Snapshot cũ còn được giữ không, có reader/time travel hoặc policy retention liên quan không.

Đối với Delta Lake, Iceberg hay Hudi, lệnh khôi phục, snapshot retention và khả năng rollback **khác nhau theo định dạng, catalog và phiên bản**. Không áp dụng chung một lệnh RESTORE/VACUUM cho mọi hệ thống. Với streaming, còn cần xử lý checkpoint, state schema, offset, dedup và exactly-once *theo phạm vi sink*; rollback ứng dụng không có nghĩa event đã publish sẽ được thu hồi.

### 7.2. Quản lý cửa sổ rollback

Một chiến lược thực tế cần ghi:

- **Rollback window:** khoảng thời gian giữ backing v1, view definition cũ và artifact v1 có thể triển khai lại.
- **RTO/RPO dành cho data product:** mức thời gian ngừng phục vụ và mất/khôi phục dữ liệu được chấp nhận theo chính sách. Có thể cần phân biệt RPO dữ liệu với thời điểm freshness.
- **Write compatibility:** có pipeline nào ghi vào backing v1 sau cutover để rollback không bị stale?
- **Retention:** snapshot, transaction log, artifact, deployment manifest và audit còn được lưu đủ lâu?
- **Dependent writes:** consumer có lấy output v2 để tạo bảng tiếp theo hay gửi tệp không thể thu hồi không?
- **Rollback owner:** ai có quyền duyệt, ai thực thi, ai xác nhận nghiệp vụ sau khi khôi phục?

Nếu không thể rollback sạch, **forward fix có kiểm soát** có thể an toàn hơn. Việc lựa chọn phải dựa trên lineage, snapshot và phạm vi ảnh hưởng, không chỉ mong muốn “quay lại commit cũ”.

## 8. Bằng chứng phát hành và kiểm toán

Mỗi bản release quan trọng nên có manifest liên kết **mã đã chạy → input đã đọc → output đã tạo → giao diện được phục vụ**.

~~~yaml
# Ví dụ metadata minh họa; không phải schema mặc định của CI hay catalog.
release_id: booking-daily-20261216-01
job_id: prod.booking/booking_daily
owner_roles:
  producer: Booking Engineering
  platform: Data Platform
  consumer: Booking Analytics
code:
  git_commit: "<full-git-sha-from-build>"
  artifact_digest: "<immutable-digest-from-build>"
  config_revision: "<effective-config-hash>"
contracts:
  current_serving: booking_daily/v1
  candidate: booking_daily/v2
run:
  execution_run_id: "<real-run-id>"
  input_versions:
    - "silver.booking_requests@<observed-version>"
  candidate_output: "gold.booking_daily_v2_data@<committed-version>"
  quality_status: PASSED
pre_switch:
  facade: gold.booking_daily
  target: gold.booking_daily_v1_data
  saved_ddl_ref: "<restricted-release-artifact-reference>"
  tested_rollback: true
post_switch:
  target: gold.booking_daily_v2_data
  consumer_contract_v1_status: PASSED
  metric_regression_status: PASSED
  owner_approval_ref: "<review-or-ticket-reference>"
~~~

Giá trị trong dấu ngoặc nhọn là **placeholder**; tuyệt đối không giả mạo commit/digest hoặc điền version “mới nhất” nếu không biết version thực tế job đã đọc/ghi. Nếu có nhiều input, phải ghi từng version. Đối với API nguồn động, cần chỉ rõ nguồn nào không thể tái dựng và cách lưu extract/version phục vụ điều tra.

### 8.1. Ai chịu trách nhiệm?

| Vai trò | Quyết định/việc thực hiện |
| --- | --- |
| **Producer/domain owner** | Xác nhận ý nghĩa dữ liệu và thay đổi schema nguồn; cung cấp ví dụ biên |
| **Data platform** | Hạ tầng CI/CD, quyền tạo bảng/view, artifact, scheduler, snapshot, rollback/restore và quan sát |
| **Analytics/model owner** | Mô hình dbt/Gold, metric contract, tests và chấp nhận khác biệt có chủ đích |
| **Consumer/data product owner** | Xác nhận những truy vấn/báo cáo quan trọng vẫn có kết quả đúng sau cutover |
| **On-call/incident commander** | Quyết định containment theo runbook, điều phối rollback và thông báo khi có sự cố |

Khi rollback liên quan giao dịch được lưu giữ, quyền riêng tư hoặc dữ liệu dùng cho báo cáo chính thức, cần người có thẩm quyền phê duyệt đúng theo quy trình áp dụng. Không cấp quyền admin rộng cho pipeline chỉ để làm thao tác promote/rollback; có thể sử dụng một deployment identity với phạm vi và nhật ký riêng.

## 9. Bài thực hành tự kiểm tra

### 9.1. Tình huống

Hệ thống giả định đang phục vụ hai bảng:

- **gold.booking_daily** theo hợp đồng v1: booking_date DATE, eligible_requests BIGINT, confirmed_requests BIGINT. Dashboard v1 chạy \`SELECT confirmed_requests FROM gold.booking_daily\`.
- **gold.booking_daily_v2_data** theo hợp đồng v2: booking_date DATE, eligible_requests BIGINT, confirmed_count BIGINT, confirmation_rate_pct DECIMAL(5,2). Đây là backing candidate, có thể được bọc bởi view tương thích.

Hai pipeline v1/v2 được thử trên **cùng input snapshot và cùng khoảng dữ liệu**, không có bản ghi đến muộn trong bài tập. Kết quả đúng được chủ sở hữu metric phê duyệt:

| Ngày | Eligible | Confirmed đúng | Rate đúng |
| --- | ---: | ---: | ---: |
| 2026-11-28 | 3 | 2 | 66,67% |
| 2026-11-29 | 2 | 1 | 50,00% |

Quy trình kiểm thử ghi nhận:

1. Candidate v2 có đủ bốn cột và dữ liệu đúng trong staging.
2. Một consumer v1 kiểm tra trực tiếp schema v2 và bị lỗi “không có confirmed_requests”.
3. Đội phát triển tạo facade v1-compatible, các contract test và data diff đều đạt, rồi promote lớp phục vụ trong môi trường thử.
4. Sau khi promotion, một bản code lỗi được mô phỏng tạo **confirmed_requests = 2** cho ngày 29/11, trong khi baseline hợp lệ là **1**. Bảng vẫn giữ schema v1.
5. Backing v1, định nghĩa view cũ và input snapshot còn tồn tại; giả sử bản v1 vẫn đáp ứng freshness trong thời gian diễn tập.

**Yêu cầu:**

1. Phân loại đổi tên \`confirmed_requests → confirmed_count\`; tại sao candidate v2 chạy thành công nhưng chưa được phép thay thế trực tiếp v1?
2. Viết định nghĩa view v1-compatible từ backing v2 bằng SQL; nêu hai loại test bắt buộc trước promote.
3. Xác định số confirmed và confirmation rate của ngày 29/11 trước và sau khi xuất hiện lỗi. Những kiểm thử nào phát hiện được sai lệch nếu schema không đổi?
4. Nêu thứ tự sáu bước tối thiểu để rollback và kiểm chứng dashboard, cùng ba bằng chứng cần lưu.
5. Giả sử sau deploy v2 có thêm một partition mới mà backing v1 chưa cập nhật. Vì sao chỉ chuyển view về v1 có thể chưa đủ? Đề xuất hai hướng xử lý.
6. Consumer mới đã dùng v2 và lưu cột confirmation_rate_pct vào một bảng downstream. Có thể xóa ngay v2 sau khi quay lui v1 không? Cần làm gì?

### 9.2. Đáp án tự đối chiếu

**1.** Đây là **breaking schema change**: consumer v1 tham chiếu confirmed_requests sẽ không phân giải được cột khi đọc trực tiếp v2. Trạng thái pipeline thành công chỉ nói job đã hoàn tất, chưa chứng minh backward compatibility. Cần facade tương thích và consumer contract test.

**2.** View tham khảo:

~~~sql
CREATE OR REPLACE VIEW gold.booking_daily AS
SELECT
    CAST(booking_date AS DATE) AS booking_date,
    CAST(eligible_requests AS BIGINT) AS eligible_requests,
    CAST(confirmed_count AS BIGINT) AS confirmed_requests
FROM gold.booking_daily_v2_data;
~~~

Đoạn trên dùng **tên production để mô tả ý tưởng**, không phải lệnh được phép chạy trong bài lab. Trước promote cần tối thiểu: **schema/consumer contract tests** (tên, kiểu, thứ tự, quyền, truy vấn downstream) và **semantic/data regression tests** (grain, uniqueness, chỉ số và data diff trên cùng snapshot).

**3.** Trước lỗi: **1 confirmed / 2 eligible = 50%**; sau lỗi: **2 confirmed / 2 eligible = 100%**. Chênh lệch **50 điểm phần trăm**. Schema test sẽ không phát hiện; đối chiếu Gold với baseline, kiểm thử fixture và metric reconciliation mới chỉ ra.

**4.** (i) Khoanh vùng và ghi version/run liên quan; (ii) ngăn publish lỗi hoặc đánh dấu dashboard unreliable; (iii) kiểm tra khả năng đọc và freshness của backing v1; (iv) dùng DDL/target đã lưu chuyển facade về v1; (v) xác nhận schema, dữ liệu, quyền và freshness với query consumer; (vi) xử lý cache/export/downstream đã nhận số sai và ghi incident. Bằng chứng gồm: release/run ID và commit; input/output dataset versions; kết quả test trước/sau rollback cùng người phê duyệt.

**5.** View trở lại v1 có thể khiến ngày mới **không có dữ liệu hoặc stale**. Có thể (a) khôi phục/chạy tiếp pipeline v1 để xử lý partition mới trên input phù hợp, sau khi kiểm chứng; hoặc (b) forward fix/repair trên v2 và giữ facade tương thích, rồi canary lại. Không áp dụng rollback mù nếu v1 không còn đáp ứng SLO.

**6.** Không được xóa ngay v2 nếu consumer v2/downstream còn phụ thuộc hoặc cần dữ liệu để điều tra. Phải xác định consumer, version và scope, liên hệ owner, giữ endpoint v2 phù hợp hoặc lập migration/repair, đối chiếu kết quả rồi mới ngừng hỗ trợ theo chính sách.

## 10. Checklist phát hành có thể quay lui

- [ ] Đã xác định **các consumer**, bảng/column/grain/semantics đang được sử dụng và owner?
- [ ] Có **contract v1 và v2**, quy tắc tương thích và danh sách breaking changes?
- [ ] Artifact, mã, cấu hình, input snapshot và output version được ghi đầy đủ?
- [ ] Candidate được tạo trong **đường dẫn/bảng cô lập**, không ghi đè trực tiếp phục vụ production?
- [ ] Consumer contract tests, quality tests, metric fixture và diff trên cùng input đã đạt?
- [ ] Lớp tương thích giữ đúng schema v1 hoặc có migration plan đã được duyệt?
- [ ] Có shadow/canary, điều kiện promote, rollback gate và người chịu trách nhiệm?
- [ ] Có **điểm quay lui thật**: backing v1 đủ mới, DDL/grants được lưu, artifact và dữ liệu còn tồn tại?
- [ ] Đã diễn tập rollback và kiểm tra cả truy vấn, semantic metric, quyền, cache, freshness?
- [ ] Các output đã ghi, bản export và consumer v2 được lập kế hoạch sửa hoặc giữ tương thích khi rollback?
- [ ] Có run-level lineage, audit và thông báo cho người dùng chịu ảnh hưởng?
- [ ] Có chính sách thời gian giữ dữ liệu/cấu hình cũ và tiêu chí kết thúc hỗ trợ v1?

Một bản triển khai pipeline chỉ an toàn khi **consumer nhận đúng giao diện và ý nghĩa dữ liệu đã cam kết**, và nhóm vận hành biết cách trở về **trạng thái phục vụ tốt đã được kiểm chứng** khi phát hiện lỗi. Việc thực hành trên phiên bản dữ liệu có cô lập, contract tests, cutover và rollback giúp CI/CD của nền tảng dữ liệu trở thành một quy trình có thể lặp lại, giải thích được và đáng tin cậy.
