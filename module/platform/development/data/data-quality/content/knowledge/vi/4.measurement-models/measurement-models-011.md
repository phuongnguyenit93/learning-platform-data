# Lưu lịch sử chỉ số để so sánh các lần đánh giá

## Mục tiêu học tập

Trong chương **Mô hình đo lường** của module **DATA_QUALITY**, một chỉ số chỉ phản ánh tình trạng chất lượng dữ liệu tại **một phạm vi, thời điểm, phiên bản quy tắc và lần đánh giá cụ thể**. Nếu hệ thống chỉ giữ kết quả mới nhất, nhóm vận hành không thể trả lời:

- Độ đầy đủ dữ liệu đã cải thiện sau khi sửa pipeline hay chưa?
- Tỷ lệ lỗi hôm nay tăng do dữ liệu xấu hơn, do nhiều bản ghi thuộc diện kiểm tra hơn hay do đổi định nghĩa chỉ số?
- Khi backfill thay đổi kết quả của ngày trước, báo cáo đã công bố khi đó là gì và bản tính lại hiện tại là gì?
- Sự cố bắt đầu từ lần chạy nào, ảnh hưởng đến nguồn/nhóm nào và mất bao lâu để phục hồi?

Bài học này hướng dẫn **lưu lịch sử kết quả đo lường (metric history)**, bảo toàn bằng chứng để so sánh các lần đánh giá, phát hiện bất thường và truy vết quyết định xử lý dữ liệu. Đây là một phần của mục tiêu module DATA_QUALITY: đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp profiling, SQL/Java, kiểm soát bản ghi lỗi và giám sát pipeline.

Sau bài học, người học có thể:

1. Thiết kế **định danh chỉ số**, **phiên bản quy tắc**, **lần đánh giá**, **cửa sổ thời gian** và **nhóm dữ liệu** để kết quả có thể so sánh.
2. Lưu **tử số, mẫu số, PASS/FAIL/UNKNOWN**, lượng dữ liệu ngoài phạm vi và thông tin nguồn thay vì chỉ lưu phần trăm.
3. Phân biệt **lịch sử các kỳ đo**, **nhiều lần tính lại một kỳ**, **bản tạm tính** và **bản chính thức**.
4. Dùng **PostgreSQL** để lưu bản ghi lịch sử theo kiểu append-only, chọn kết quả hiện hành, truy vấn xu hướng và tái hiện báo cáo ở thời điểm quá khứ.
5. Tích hợp ghi kết quả từ **Java 17**, kiểm tra bất biến đếm và thiết kế xử lý retry, backfill, thay đổi schema/định nghĩa.
6. Nhận diện những so sánh sai lệch và thiết kế cảnh báo chất lượng có ngữ cảnh.

> **Nguyên tắc:** “Tỷ lệ đạt 98% ngày hôm nay so với 96% hôm qua” chỉ có giá trị khi **hai lần đo cùng khái niệm**, có cùng grain, điều kiện áp dụng, cách phân loại, đơn vị và cửa sổ tương đương. Hãy lưu cả **định nghĩa của phép đo và bằng chứng đã tính**.

## 1. Tại sao cần lịch sử thay vì ghi đè giá trị mới nhất?

Giả sử dashboard cho biết tỷ lệ đơn hàng PAID có mã tham chiếu thanh toán đạt:

| Kỳ nghiệp vụ | Lần chạy | Tử số đạt | Mẫu số đủ điều kiện | Tỷ lệ đạt | Ghi chú |
|---|---|---:|---:|---:|---|
| 05/11 | Đánh giá đầu | 92 | 100 | 92,00% | Chốt số lần đầu |
| 05/11 | Tính lại sau backfill | 96 | 102 | 94,12% | Nhận thêm và sửa một số bản ghi |
| 06/11 | Đánh giá kỳ tiếp theo | 104 | 110 | 94,55% | Một kỳ nghiệp vụ khác |

Có **hai kiểu so sánh** cần tách biệt:

- **So sánh theo kỳ (period-over-period):** đối chiếu kết quả hiệu lực của ngày 05/11 (**96/102**) với ngày 06/11 (**104/110**). Chênh lệch khoảng **+0,43 điểm phần trăm**.
- **So sánh các lần đánh giá cùng kỳ (revision comparison):** đối chiếu kết quả ban đầu ngày 05/11 (**92/100**) với bản tính lại cùng ngày (**96/102**). Chênh lệch khoảng **+2,12 điểm phần trăm**. Đây là **thay đổi nhận thức/số liệu của cùng kỳ**, không phải cải thiện chất lượng từ ngày này sang ngày khác.

Nếu luôn ghi đè dòng của 05/11, không còn bằng chứng tại sao báo cáo ban đầu ghi 92%. Nếu giữ cả hai mà cộng chúng vào báo cáo ngày, hệ thống sẽ **đếm trùng một kỳ**. Vì vậy phải vừa **giữ được lịch sử**, vừa có quy tắc chọn bản kết quả có hiệu lực khi phân tích xu hướng.

## 2. Xác định danh tính của một phép đo có thể so sánh

### 2.1. Tách định nghĩa metric, lần chạy và kết quả

Ba khái niệm khác nhau:

| Thực thể | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Metric definition** | Đang đo **điều gì**, bằng công thức và quy tắc nào? | \`PAID_REFERENCE_COMPLETENESS\`, phiên bản 1 |
| **Evaluation run** | Đo vào **kỳ nào**, từ snapshot nào, khi nào tính, độ hoàn tất ra sao? | Run \`RUN-20261105-A\` cho ngày 05/11 |
| **Metric result** | Trong run đó, theo phân khúc nào, **đếm được bao nhiêu**? | Kênh ALL, PASS 92, FAIL 6, UNKNOWN 2, E 100 |

Một **run** có thể xuất ra nhiều metric hoặc nhiều phân khúc. Một **metric** có thể được đánh giá lặp lại qua nhiều run. Không nên đặt duy nhất khóa \`metric_id\` cho bảng lịch sử, vì lần chạy sau sẽ ghi đè lần trước.

### 2.2. Danh tính so sánh (comparison contract)

Khi so sánh hai kết quả, cần xác minh các thuộc tính sau có tương thích:

| Thành phần | Điều cần giữ nhất quán | Rủi ro khi thay đổi |
|---|---|---|
| **Metric ID + version** | Ý nghĩa, công thức, phân loại PASS/FAIL/UNKNOWN | Tỷ lệ đổi do luật mới |
| **Data product + source** | Loại bảng/API, phạm vi nguồn, nguồn chuẩn | So sánh dữ liệu khác hệ |
| **Grain/khóa đếm** | Một đơn, một sự kiện hay một khách hàng | Đếm theo dòng thay vì đối tượng |
| **Scope** | Bộ lọc kênh, thị trường, loại giao dịch | Nhóm đơn thử đột ngột tham gia |
| **Eligibility** | Ai phải chịu quy tắc và những trường hợp loại trừ | Tử số/mẫu số đổi dù dữ liệu không đổi |
| **Phân khúc** | ALL, kênh, vùng, loại đối tác; schema phân khúc | Hợp nhất nhóm không tương đương |
| **Thời gian** | Event time/ingestion time, múi giờ, độ dài cửa sổ | So sánh ngày 23 giờ với ngày 24 giờ hoặc kỳ chưa chốt |
| **Tính hoàn tất** | FINAL hay PROVISIONAL; watermark/backfill | Kỳ tạm tính chưa đủ dữ liệu |
| **Đơn vị/kiểu giá trị** | Bản ghi, khóa, byte, phần trăm, phút, tiền tệ | Cộng/đối chiếu sai đơn vị |

**Metric version** phải thay đổi khi định nghĩa kết quả thay đổi về mặt ngữ nghĩa, chẳng hạn thay mẫu số từ “đơn đã nhận” sang “đơn kỳ vọng”, đổi ngưỡng độ trễ từ 5 phút lên 10 phút, đổi cách xử lý UNKNOWN, hoặc chuyển grain từ sự kiện sang đơn. Sửa lỗi tính toán của cùng một định nghĩa có thể tạo **run mới tính lại** cùng metric version, gắn liên kết tới run cũ, và ghi rõ lý do sửa.

Thay đổi code mà **không đổi ngữ nghĩa** cũng nên ghi lại \`pipeline_version\`, commit/build hoặc cấu hình, để truy vết khi có chênh lệch.

### 2.3. Hai trục thời gian cần giữ

Một kết quả DQ thường có **ít nhất hai mốc thời gian**:

- **Thời gian dữ liệu được đánh giá:** \`window_start\` đến \`window_end\`, theo quy ước **[start, end)**. Khoảng này xác định các đối tượng thuộc kỳ đo.
- **Thời gian biết kết quả:** \`evaluated_at\` (lúc tính), \`recorded_at\` (lúc ghi vào kho lịch sử). Một kỳ quá khứ có thể được tính lại ở ngày hiện tại.

Đôi khi cần thêm **\`source_watermark_at\`**: mốc thời gian sự kiện mà nguồn/pipeline khẳng định đã xử lý đầy đủ theo chính sách. \`source_snapshot_id\` giúp phân biệt các phiên bản dữ liệu đầu vào của cùng một kỳ.

~~~mermaid
flowchart LR
    A["Kỳ 05/11<br/>event time"] --> B["Run A: bản đầu<br/>06/11"]
    A --> C["Run C: backfill<br/>08/11"]
    D["Kỳ 06/11<br/>event time"] --> E["Run B: bản đầu<br/>07/11"]
    B -. "được thay thế bởi" .-> C
    C --> F["Xu hướng hiện hành"]
    E --> F
    B --> G["Tái hiện báo cáo cũ"]
~~~

Cần phân biệt mục đích **“Xem người dùng đã thấy gì vào ngày 07/11?”** với **“Tính toán chính xác nhất hiện nay cho kỳ 05/11 là bao nhiêu?”**. Hai truy vấn có thể trả kết quả khác nhau, và cả hai đều hữu ích.

## 3. Những trường phải lưu cùng mỗi chỉ số

Một bản ghi lịch sử tối thiểu nên lưu:

| Nhóm | Trường gợi ý | Ý nghĩa |
|---|---|---|
| **Nhận dạng** | \`run_id\`, \`metric_id\`, \`metric_version\`, \`segment_key\` | Khóa định danh một kết quả |
| **Nguồn** | \`data_product\`, \`source_snapshot_id\`, \`pipeline_version\` | Truy vết dữ liệu và code đã dùng |
| **Kỳ đo** | \`window_start\`, \`window_end\`, timezone/quy ước kỳ | Cửa sổ nghiệp vụ, [start, end) |
| **Thời điểm ghi nhận** | \`source_watermark_at\`, \`evaluated_at\`, \`recorded_at\` | Theo dõi độ hoàn tất và tái hiện trạng thái |
| **Trạng thái** | \`PROVISIONAL\` / \`FINAL\`, \`supersedes_run_id\` | Phân biệt bản tạm tính, bản chốt và lần sửa |
| **Mẫu số và kết quả** | \`eligible_count\`, \`pass_count\`, \`fail_count\`, \`unknown_count\` | Tính lại tỷ lệ, phân tích mức độ tin cậy |
| **Phân hoạch đầu vào** | \`input_count\`, \`scope_count\`, \`not_applicable_count\`, \`unknown_eligibility_count\`, \`out_of_scope_count\` | Bắt sai mẫu số và mẫu bị mất khỏi phép đo |
| **Vận hành** | owner, mã sự cố, trạng thái xử lý, nguyên nhân sửa | Liên kết xu hướng với hành động khắc phục |

Với từng metric có tập đủ điều kiện **E**, định nghĩa ba nhóm loại trừ nhau:

~~~text
eligible_count = pass_count + fail_count + unknown_count

scope_count = eligible_count
            + not_applicable_count
            + unknown_eligibility_count

input_count = scope_count + out_of_scope_count
~~~

Ba bất biến chỉ đúng nếu các số đếm đều dựa trên **cùng tập đơn vị và cùng grain**. Chúng không tự chứng minh toàn bộ dữ liệu kỳ vọng đã đến: để phát hiện **mất bản ghi trước ingestion** còn cần \`source_expected_count\` hoặc phép đối chiếu nguồn đáng tin cậy.

Các tỷ lệ nên **tính từ số đếm gốc**, không coi phần trăm được làm tròn là dữ liệu đầu vào:

~~~text
strict_pass_pct = 100 × pass_count / eligible_count

fail_pct        = 100 × fail_count / eligible_count

unknown_pct     = 100 × unknown_count / eligible_count
~~~

Khi \`eligible_count = 0\`, tỷ lệ phải là **NULL/N/A**. Không được biến thành 100% vì điều đó khiến pipeline trống trông như có chất lượng hoàn hảo.

## 4. Mô hình lưu trữ trong PostgreSQL

Ví dụ dưới đây là **schema minh họa**, có thể chạy trên PostgreSQL. Nó tách **định nghĩa**, **lần chạy** và **kết quả**, lưu mỗi lần chạy thành bản ghi mới. Trong production cần bổ sung phân quyền, chính sách lưu dữ liệu, kiểm tra người chịu trách nhiệm và chỉ mục theo quy mô.

### 4.1. Bảng định nghĩa metric có version

~~~sql
CREATE TABLE dq_metric_definition (
    metric_id          text NOT NULL,
    metric_version     integer NOT NULL CHECK (metric_version >= 1),
    dimension          text NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS', 'VALIDITY', 'ACCURACY',
            'CONSISTENCY', 'UNIQUENESS', 'TIMELINESS'
        )
    ),
    grain_description  text NOT NULL,
    scope_description  text NOT NULL,
    eligibility_rule   text NOT NULL,
    pass_rule          text NOT NULL,
    unit_of_measure    text NOT NULL,
    owner_team         text NOT NULL,
    PRIMARY KEY (metric_id, metric_version)
);
~~~

Trường \`eligibility_rule\` và \`pass_rule\` là **mô tả được phê duyệt**, không được tự thực thi bằng cách nối chuỗi thành SQL động. Triển khai production nên liên kết quy tắc tới code/config version đã kiểm soát và lưu hash hoặc commit tương ứng nếu cần kiểm toán.

### 4.2. Bảng lịch sử từng lần chạy

~~~sql
CREATE TABLE dq_evaluation_run (
    run_id               text PRIMARY KEY,
    data_product         text NOT NULL,
    window_start         timestamptz NOT NULL,
    window_end           timestamptz NOT NULL,
    source_snapshot_id   text NOT NULL,
    pipeline_version     text NOT NULL,
    source_watermark_at  timestamptz,
    evaluated_at         timestamptz NOT NULL,
    recorded_at          timestamptz NOT NULL
                         DEFAULT CURRENT_TIMESTAMP,
    state                text NOT NULL CHECK (
        state IN ('PROVISIONAL', 'FINAL')
    ),
    supersedes_run_id    text UNIQUE
                         REFERENCES dq_evaluation_run (run_id),
    CHECK (window_start < window_end)
);
~~~

- \`run_id\` là định danh **một lần đánh giá có kết quả cố định**. Một retry của cùng run phải trả về đúng cùng dữ liệu đã ghi; nếu số đếm thay đổi, cần **run mới**.
- \`supersedes_run_id\` thể hiện bản sửa chính thức thay thế bản trước; cột có **UNIQUE** để ngăn hai bản sửa trực tiếp cùng một run tạo ra nhánh cạnh tranh.
- Một run có thể có nhiều kết quả metric/segment. **Quy ước của ví dụ:** mỗi run đại diện cho một bộ kết quả đầy đủ; bản sửa thay thế toàn bộ run của cùng data product và cửa sổ. Nếu chỉ sửa một metric riêng lẻ, cần phiên bản kết quả ở mức **metric + segment**, hoặc tạo lại đầy đủ bộ metric trước khi thay thế.
- Nếu muốn đảm bảo run sửa **chỉ thay thế run FINAL, cùng data product/cửa sổ** và không tạo chu trình, phải kiểm tra thêm ở ứng dụng hoặc bằng trigger/constraint thích hợp; khóa ngoại đơn giản chưa áp được toàn bộ quy tắc nghiệp vụ này.

Trong thực tế, bản **PROVISIONAL** có thể được lưu như run riêng cho dữ liệu chưa hoàn tất; chỉ bản **FINAL** mới được chọn để tổng hợp xu hướng chính thức theo chính sách minh họa.

### 4.3. Bảng kết quả metric và các bất biến

~~~sql
CREATE TABLE dq_metric_result (
    run_id                    text NOT NULL
                              REFERENCES dq_evaluation_run (run_id),
    metric_id                 text NOT NULL,
    metric_version            integer NOT NULL,
    segment_key               text NOT NULL DEFAULT 'ALL',
    input_count               bigint NOT NULL,
    scope_count               bigint NOT NULL,
    eligible_count            bigint NOT NULL,
    pass_count                bigint NOT NULL,
    fail_count                bigint NOT NULL,
    unknown_count             bigint NOT NULL,
    not_applicable_count      bigint NOT NULL,
    unknown_eligibility_count bigint NOT NULL,
    out_of_scope_count        bigint NOT NULL,
    PRIMARY KEY (
        run_id, metric_id, metric_version, segment_key
    ),
    FOREIGN KEY (metric_id, metric_version)
        REFERENCES dq_metric_definition (metric_id, metric_version),
    CHECK (
        input_count >= 0 AND scope_count >= 0
        AND eligible_count >= 0 AND pass_count >= 0
        AND fail_count >= 0 AND unknown_count >= 0
        AND not_applicable_count >= 0
        AND unknown_eligibility_count >= 0
        AND out_of_scope_count >= 0
    ),
    CHECK (
        eligible_count = pass_count + fail_count + unknown_count
    ),
    CHECK (
        scope_count = eligible_count
                    + not_applicable_count
                    + unknown_eligibility_count
    ),
    CHECK (
        input_count = scope_count + out_of_scope_count
    )
);
~~~

**Không lưu cùng một nhóm hai lần khi tổng hợp.** \`segment_key = 'ALL'\` là kết quả tổng hợp sẵn, không phải một phân khúc độc lập để cộng với \`channel=WEB\` và \`channel=APP\`. Để lưu nhiều chiều phân khúc thực tế, có thể dùng bảng dimension/segment riêng với khóa chuẩn và version thay vì chuỗi tự do.

**Lưu dữ liệu không biến đổi:** nguyên tắc append-only ở đây là **quy ước ứng dụng/vận hành**, chưa phải cơ chế bảo vệ toàn diện. Cần giới hạn quyền \`UPDATE/DELETE\`, cấu hình audit và chính sách điều chỉnh để ứng dụng không thể âm thầm thay số đếm đã công bố. Khóa chính, khóa ngoại và CHECK giúp chặn một phần lỗi, nhưng không thay thế kiểm soát truy cập.

## 5. Ví dụ: ba lần đánh giá, hai kỳ nghiệp vụ

Giả định ta đo **tỷ lệ đơn PAID có tham chiếu thanh toán** trong bảng \`order_snapshot\`. Mỗi đơn là một đơn vị đo; mẫu số là số đơn PAID trong phạm vi báo cáo; một mã tham chiếu không rỗng là PASS. Giả định người quản lý nghiệp vụ đã duyệt quy tắc.

### 5.1. Khai báo định nghĩa metric

~~~sql
INSERT INTO dq_metric_definition (
    metric_id, metric_version, dimension,
    grain_description, scope_description,
    eligibility_rule, pass_rule,
    unit_of_measure, owner_team
) VALUES (
    'PAID_REFERENCE_COMPLETENESS', 1, 'COMPLETENESS',
    'Một order_id trong snapshot của từng ngày',
    'Đơn sản xuất đang hoạt động, WEB hoặc APP',
    'payment_state = PAID',
    'payment_reference không NULL và không rỗng sau trim',
    'ORDER', 'Data Operations'
);
~~~

Tại đây chỉ kiểm tra **có tham chiếu**; chưa chứng minh giao dịch có thật trong hệ thống thanh toán. Accuracy cần một metric đối soát riêng.

### 5.2. Ghi ba lần chạy

~~~sql
INSERT INTO dq_evaluation_run (
    run_id, data_product,
    window_start, window_end,
    source_snapshot_id, pipeline_version,
    source_watermark_at, evaluated_at, recorded_at,
    state, supersedes_run_id
) VALUES
(
    'RUN-20261105-A', 'order_snapshot',
    TIMESTAMPTZ '2026-11-05 00:00:00+07',
    TIMESTAMPTZ '2026-11-06 00:00:00+07',
    'snapshot-20261105-first', 'pipeline-1.0',
    TIMESTAMPTZ '2026-11-06 07:00:00+07',
    TIMESTAMPTZ '2026-11-06 08:00:00+07',
    TIMESTAMPTZ '2026-11-06 08:01:00+07',
    'FINAL', NULL
),
(
    'RUN-20261106-A', 'order_snapshot',
    TIMESTAMPTZ '2026-11-06 00:00:00+07',
    TIMESTAMPTZ '2026-11-07 00:00:00+07',
    'snapshot-20261106-first', 'pipeline-1.0',
    TIMESTAMPTZ '2026-11-07 07:00:00+07',
    TIMESTAMPTZ '2026-11-07 08:00:00+07',
    TIMESTAMPTZ '2026-11-07 08:01:00+07',
    'FINAL', NULL
),
(
    'RUN-20261105-B', 'order_snapshot',
    TIMESTAMPTZ '2026-11-05 00:00:00+07',
    TIMESTAMPTZ '2026-11-06 00:00:00+07',
    'snapshot-20261105-backfill', 'pipeline-1.0',
    TIMESTAMPTZ '2026-11-08 07:00:00+07',
    TIMESTAMPTZ '2026-11-08 08:00:00+07',
    TIMESTAMPTZ '2026-11-08 08:01:00+07',
    'FINAL', 'RUN-20261105-A'
);
~~~

**Điểm quan trọng:** run B là phép đánh giá lại **kỳ 05/11**, dù được tính và ghi vào kho ngày **08/11**. Không được chuyển nó sang kỳ 08/11 chỉ vì \`evaluated_at\` thuộc ngày đó.

### 5.3. Ghi kết quả có số đếm gốc

~~~sql
INSERT INTO dq_metric_result (
    run_id, metric_id, metric_version, segment_key,
    input_count, scope_count, eligible_count,
    pass_count, fail_count, unknown_count,
    not_applicable_count, unknown_eligibility_count,
    out_of_scope_count
) VALUES
(
    'RUN-20261105-A', 'PAID_REFERENCE_COMPLETENESS', 1, 'ALL',
    120, 110, 100,
    92, 6, 2,
    8, 2, 10
),
(
    'RUN-20261106-A', 'PAID_REFERENCE_COMPLETENESS', 1, 'ALL',
    132, 122, 110,
    104, 4, 2,
    10, 2, 10
),
(
    'RUN-20261105-B', 'PAID_REFERENCE_COMPLETENESS', 1, 'ALL',
    123, 113, 102,
    96, 5, 1,
    9, 2, 10
);
~~~

Kiểm tra một bản ghi:

~~~text
RUN-20261105-B:
input = 123 = scope 113 + out_of_scope 10
scope = 113 = eligible 102 + not_applicable 9 + unknown_eligibility 2
eligible = 102 = pass 96 + fail 5 + unknown 1

strict_pass_pct = 96 / 102 × 100 ≈ 94,12%
~~~

UNKNOWN không được tự động tính là PASS; nếu thiếu bằng chứng cần thiết để đánh giá, chỉ số nên báo riêng mức độ chưa xác minh.

### 5.4. Xem toàn bộ lịch sử và tỷ lệ gốc

~~~sql
SELECT
    r.run_id,
    (r.window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    r.evaluated_at,
    r.state,
    r.supersedes_run_id,
    m.metric_id,
    m.metric_version,
    m.segment_key,
    m.pass_count,
    m.fail_count,
    m.unknown_count,
    m.eligible_count,
    round(
        100.0 * m.pass_count / nullif(m.eligible_count, 0), 2
    ) AS strict_pass_pct
FROM dq_evaluation_run AS r
JOIN dq_metric_result AS m USING (run_id)
WHERE m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
  AND m.metric_version = 1
  AND m.segment_key = 'ALL'
ORDER BY r.window_start, r.evaluated_at;
~~~

Kết quả bao gồm **cả run A và B của kỳ 05/11**. Truy vấn này phục vụ **kiểm toán và xem các lần tính**, chưa phải truy vấn xu hướng theo kỳ: nếu vẽ cả hai điểm 05/11, biểu đồ sẽ bị trùng ngày.

## 6. Chọn kết quả có hiệu lực để so sánh các kỳ

Trong mô hình ví dụ, một run sửa **FINAL** liên kết qua \`supersedes_run_id\` và thay thế hoàn toàn run FINAL trước. Do đó, để lấy bộ kết quả **hiện hành**, bỏ các run FINAL đã có bản FINAL thay thế trực tiếp.

~~~sql
WITH effective_runs AS (
    SELECT r.*
    FROM dq_evaluation_run AS r
    WHERE r.state = 'FINAL'
      AND r.data_product = 'order_snapshot'
      AND NOT EXISTS (
          SELECT 1
          FROM dq_evaluation_run AS newer
          WHERE newer.supersedes_run_id = r.run_id
            AND newer.state = 'FINAL'
      )
),
history AS (
    SELECT
        r.window_start,
        r.window_end,
        m.metric_id,
        m.metric_version,
        m.segment_key,
        m.pass_count,
        m.eligible_count,
        100.0 * m.pass_count
              / nullif(m.eligible_count, 0) AS pass_pct
    FROM effective_runs AS r
    JOIN dq_metric_result AS m USING (run_id)
    WHERE m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
      AND m.metric_version = 1
      AND m.segment_key = 'ALL'
),
compared AS (
    SELECT
        h.*,
        lag(h.pass_pct) OVER (
            PARTITION BY h.metric_id,
                         h.metric_version,
                         h.segment_key
            ORDER BY h.window_start
        ) AS previous_pass_pct
    FROM history AS h
)
SELECT
    (window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    pass_count, eligible_count,
    round(pass_pct, 2) AS strict_pass_pct,
    round(pass_pct - previous_pass_pct, 2)
        AS change_percentage_points
FROM compared
ORDER BY window_start;
~~~

**Kết quả kỳ vọng:**

| Ngày nghiệp vụ | Tử số | Mẫu số | Tỷ lệ | Thay đổi so với kỳ trước |
|---|---:|---:|---:|---:|
| 05/11/2026 (run B) | 96 | 102 | 94,12% | N/A |
| 06/11/2026 (run A) | 104 | 110 | 94,55% | **+0,43 điểm phần trăm** |

Nếu một kỳ ở giữa chưa có dữ liệu, hàm \`lag\` lấy **kỳ có kết quả trước đó**, có thể cách nhau nhiều ngày. Khi yêu cầu so sánh đúng “hôm qua” hoặc “tuần trước”, cần **join theo khóa kỳ lịch cố định** hoặc bảng lịch nghiệp vụ thay vì mặc nhiên coi hàng liền kề là kỳ liên tiếp.

**Hai tỷ lệ có mẫu số khác nhau nên vẫn cần hiển thị tử số/mẫu số.** Chênh lệch theo điểm phần trăm nói về tỷ trọng; nó không thay thế thông tin quy mô, mức ảnh hưởng hay độ tin cậy khi cỡ mẫu nhỏ.

### 6.1. So sánh các lần đánh giá cùng một kỳ

Muốn biết backfill làm thay đổi kết quả ra sao, có thể tìm cặp run sửa và run bị thay thế:

~~~sql
SELECT
    old_run.run_id AS previous_run_id,
    new_run.run_id AS revised_run_id,
    (new_run.window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    old_metric.pass_count AS old_pass,
    old_metric.eligible_count AS old_eligible,
    new_metric.pass_count AS new_pass,
    new_metric.eligible_count AS new_eligible,
    round(
        100.0 * old_metric.pass_count
              / nullif(old_metric.eligible_count, 0), 2
    ) AS old_pct,
    round(
        100.0 * new_metric.pass_count
              / nullif(new_metric.eligible_count, 0), 2
    ) AS new_pct,
    round(
        100.0 * new_metric.pass_count
              / nullif(new_metric.eligible_count, 0)
      - 100.0 * old_metric.pass_count
              / nullif(old_metric.eligible_count, 0), 2
    ) AS revision_change_pp
FROM dq_evaluation_run AS new_run
JOIN dq_evaluation_run AS old_run
  ON new_run.supersedes_run_id = old_run.run_id
JOIN dq_metric_result AS old_metric
  ON old_metric.run_id = old_run.run_id
JOIN dq_metric_result AS new_metric
  ON new_metric.run_id = new_run.run_id
 AND new_metric.metric_id = old_metric.metric_id
 AND new_metric.metric_version = old_metric.metric_version
 AND new_metric.segment_key = old_metric.segment_key
WHERE new_run.run_id = 'RUN-20261105-B'
  AND old_metric.metric_id = 'PAID_REFERENCE_COMPLETENESS';
~~~

Kết quả: kỳ **05/11** có tử số tăng **92 → 96**, mẫu số tăng **100 → 102**, tỷ lệ từ **92,00% → 94,12%**, chênh **+2,12 điểm phần trăm**. Báo cáo sự cố cần nêu rõ thay đổi do **backfill/điều chỉnh dữ liệu**, không diễn giải như chất lượng đã cải thiện theo thời gian.

### 6.2. Tái hiện kết quả mà người dùng đã biết ở một thời điểm quá khứ

Nếu cần trả lời “Tại trưa 07/11/2026, bản FINAL nào đã được ghi cho ngày 05/11?”, lọc theo **\`recorded_at\`** và chọn run mới nhất **đã tồn tại tại thời điểm đó**:

~~~sql
WITH candidates AS (
    SELECT
        r.run_id,
        r.window_start,
        r.window_end,
        r.recorded_at,
        m.metric_id,
        m.metric_version,
        m.segment_key,
        m.pass_count,
        m.eligible_count,
        row_number() OVER (
            PARTITION BY r.data_product,
                         r.window_start, r.window_end,
                         m.metric_id, m.metric_version, m.segment_key
            ORDER BY r.recorded_at DESC, r.run_id DESC
        ) AS rn
    FROM dq_evaluation_run AS r
    JOIN dq_metric_result AS m USING (run_id)
    WHERE r.state = 'FINAL'
      AND r.data_product = 'order_snapshot'
      AND r.recorded_at <=
          TIMESTAMPTZ '2026-11-07 12:00:00+07'
      AND r.window_start =
          TIMESTAMPTZ '2026-11-05 00:00:00+07'
      AND r.window_end =
          TIMESTAMPTZ '2026-11-06 00:00:00+07'
      AND m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
      AND m.metric_version = 1
      AND m.segment_key = 'ALL'
)
SELECT run_id, pass_count, eligible_count,
       round(100.0 * pass_count
             / nullif(eligible_count, 0), 2) AS pass_pct
FROM candidates
WHERE rn = 1;
~~~

Kết quả là **RUN-20261105-A = 92%**, vì run B được ghi ngày 08/11. Nếu đổi mốc tái hiện sang ngày 09/11, kết quả là **RUN-20261105-B ≈ 94,12%**.

Cách dùng \`row_number\` phù hợp với **quy ước của ví dụ**: mỗi bản FINAL mới của cùng cửa sổ/metric thay thế toàn bộ bản trước, \`recorded_at\` phản ánh thời điểm bản được công bố và không có các nhánh sửa cạnh tranh. Hệ thống có nhiều trạng thái duyệt, các bản ghi đến lệch thứ tự hoặc correction từng metric phải dùng **quan hệ hiệu lực/phiên bản công bố rõ ràng** hơn; không được chỉ chọn timestamp lớn nhất rồi coi là đúng.

## 7. Từ kết quả SQL đến lưu lịch sử bằng Java

Java có thể tính chỉ số trong pipeline, kiểm tra các bất biến và ghi kết quả qua JDBC. Ví dụ dưới đây cho thấy **một bản ghi kết quả**, giả định run header đã được tạo trong **cùng giao dịch** và metric definition đã tồn tại. Tạo mới run và ghi hết các metric trong **một transaction** để tránh trường hợp header ghi thành công nhưng các nhóm kết quả mới ghi được một phần.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Optional;

public final class MetricHistoryWriter {
    public record Counts(
            long input,
            long scope,
            long eligible,
            long pass,
            long fail,
            long unknown,
            long notApplicable,
            long unknownEligibility,
            long outOfScope) {

        public void validate() {
            if (input < 0 || scope < 0 || eligible < 0
                    || pass < 0 || fail < 0 || unknown < 0
                    || notApplicable < 0 || unknownEligibility < 0
                    || outOfScope < 0) {
                throw new IllegalArgumentException("Số đếm không được âm");
            }
            if (eligible != pass + fail + unknown
                    || scope != eligible
                              + notApplicable + unknownEligibility
                    || input != scope + outOfScope) {
                throw new IllegalArgumentException(
                        "Sai phân hoạch tử số/mẫu số");
            }
        }

        public Optional<BigDecimal> strictPassPct() {
            if (eligible == 0) {
                return Optional.empty();
            }
            return Optional.of(BigDecimal.valueOf(pass)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(eligible),
                            2, RoundingMode.HALF_UP));
        }
    }

    // Gọi khi transaction của run đang mở.
    public static void insertResult(
            Connection cn, String runId, String metricId,
            int metricVersion, String segmentKey, Counts c)
            throws SQLException {

        c.validate();

        String sql = """
            INSERT INTO dq_metric_result (
                run_id, metric_id, metric_version, segment_key,
                input_count, scope_count, eligible_count,
                pass_count, fail_count, unknown_count,
                not_applicable_count, unknown_eligibility_count,
                out_of_scope_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """;

        try (PreparedStatement ps = cn.prepareStatement(sql)) {
            ps.setString(1, runId);
            ps.setString(2, metricId);
            ps.setInt(3, metricVersion);
            ps.setString(4, segmentKey);
            ps.setLong(5, c.input());
            ps.setLong(6, c.scope());
            ps.setLong(7, c.eligible());
            ps.setLong(8, c.pass());
            ps.setLong(9, c.fail());
            ps.setLong(10, c.unknown());
            ps.setLong(11, c.notApplicable());
            ps.setLong(12, c.unknownEligibility());
            ps.setLong(13, c.outOfScope());
            ps.executeUpdate();
        }
    }
}
~~~

Lớp Java cố tình **không dùng phép UPDATE** để thay số đếm của một run đã ghi. Nếu retry gặp xung đột khóa chính, hệ thống điều phối cần:

1. Đọc lại bản ghi cùng \`run_id + metric_id + version + segment\`.
2. Nếu tất cả trường bất biến **trùng hoàn toàn**, coi retry đã được xử lý thành công, không ghi bản sao.
3. Nếu số đếm hoặc metadata **khác**, báo xung đột và yêu cầu chạy bằng **run ID mới có quan hệ sửa đổi**, không tự đè dữ liệu cũ.

Trong một transaction, cần ghi **run header trước kết quả**, xác nhận đủ số lượng metric/segment như kỳ vọng rồi **COMMIT**. Nếu một bước lỗi phải **ROLLBACK**, để không công bố một run chỉ có một phần kết quả. Code minh họa phía trên là **hàm ghi con**, nên quyền quản lý transaction và trạng thái công bố thuộc service gọi hàm.

Cũng cần biết giới hạn kỹ thuật: phép cộng số đếm trong \`long\` có thể tràn với giá trị cực lớn; PostgreSQL \`bigint\` có giới hạn. Trong thực tế, kiểm tra giới hạn hoặc dùng phép cộng kiểm tra tràn (\`Math.addExact\`) nếu dữ liệu có khả năng rất lớn.

## 8. Các trường hợp dễ tạo xu hướng giả

### 8.1. Thay mẫu số hay định nghĩa

Lần đầu đo completeness trên **mọi đơn đã nhận**, lần sau chỉ đo **đơn PAID**, tỷ lệ có thể tăng mạnh dù không bản ghi nào được sửa. Đây là **break in series** do định nghĩa mới.

Cách xử lý:

- Tăng **\`metric_version\`** và ghi rõ thời điểm có hiệu lực.
- Trên dashboard, đánh dấu điểm đứt chuỗi hoặc tách đường biểu đồ theo version.
- Nếu cần so sánh trước/sau theo một định nghĩa duy nhất, **backfill cùng version mới cho các kỳ cũ** (khi dữ liệu gốc còn đủ).
- Không nối hai series version khác nhau rồi kết luận cải thiện khi chưa chứng minh tính tương đương.

### 8.2. Thay phân khúc hoặc cơ cấu dữ liệu

Ví dụ kênh WEB đạt 98%, APP đạt 80%. Hôm qua 90% đơn thuộc WEB, hôm nay 50% thuộc WEB. Tỷ lệ tổng giảm dù **mỗi kênh vẫn giữ nguyên chất lượng**. Đây là thay đổi **cơ cấu mẫu**; muốn tìm nguyên nhân phải so sánh các phân khúc tương đương và quan sát mẫu số của từng nhóm.

Khi cần chỉ số tổng, tính:

~~~text
overall_pass_rate = SUM(pass_count)
                  / SUM(eligible_count)
~~~

Chỉ áp dụng \`SUM\` cho **các phân khúc rời nhau, bao phủ đúng tập cần tổng hợp**. Không cộng thêm hàng \`ALL\`; cũng không lấy trung bình không trọng số của các phần trăm có mẫu số khác nhau.

### 8.3. Đếm lại dữ liệu khi replay hoặc sửa pipeline

Một job replay sự kiện có thể làm tăng \`input_count\` và \`eligible_count\` nếu pipeline không có khóa idempotency. Lịch sử metric cần liên kết với **snapshot ID, run ID, grain, khóa nghiệp vụ và cơ chế dedup**. Nếu dữ liệu được xử lý ở chế độ **at-least-once**, đừng dùng số lần nhận thông điệp làm mẫu số duy nhất trừ khi đó chính là đối tượng cần đo.

Một correction hợp lệ giữ nguyên **lịch sử kết quả cũ**, thêm bản mới, gắn **nguyên nhân, người phê duyệt và tham chiếu sự cố**.

### 8.4. Kỳ chưa chốt và sự kiện đến muộn

Khi tính tỷ lệ kịp thời, cần phân biệt:

- **Event time:** lúc sự kiện phát sinh.
- **Ingestion time:** lúc hệ thống tiếp nhận.
- **Evaluation time:** lúc chạy kiểm tra DQ.
- **Publication/record time:** lúc kết quả xuất hiện trong kho lịch sử.

Nếu ngày 05/11 còn sự kiện đến muộn vào 06/11, bản chạy sáng 06/11 có thể là **PROVISIONAL** cho tới khi đủ watermark/grace period. Khi chốt, có thể tạo bản **FINAL** riêng; nếu sau đó backfill, tạo bản sửa mới.

**Không biến PROVISIONAL thành FINAL bằng cách tự đổi trạng thái bản lịch sử đã ghi** nếu hệ thống tuyên bố dùng append-only. Tốt nhất ghi run FINAL mới hoặc dùng cơ chế công bố/hiệu lực riêng có audit. Thông tin \`source_watermark_at\` phải phản ánh chính sách nguồn, không tự coi giờ hiện tại là bằng chứng mọi sự kiện đã đến.

### 8.5. Mẫu số bằng 0 hoặc quá nhỏ

Nếu \`eligible_count = 0\`, strict pass rate không xác định. Với mẫu số rất nhỏ, chênh 1 bản ghi có thể tạo bước nhảy lớn. Ví dụ:

- 9/10 đạt = **90%**.
- 10/10 đạt = **100%**.
- Chênh **10 điểm phần trăm**, nhưng thực tế chỉ hơn **1 bản ghi đạt** trên cùng mẫu số 10.

Dashboard nên hiển thị **P, D, tỷ lệ, phạm vi và lượng UNKNOWN**. Nếu cần cảnh báo thống kê, xét cỡ mẫu, phân khúc, mùa vụ và phương pháp ước lượng phù hợp; kiểm soát nghiệp vụ ở mức từng giao dịch quan trọng vẫn có thể yêu cầu hành động ngay.

### 8.6. Các chiều chất lượng không dùng chung định nghĩa mặc định

| Chiều DQ | Ví dụ chỉ số lưu lịch sử | Điểm cần bảo toàn khi so sánh |
|---|---|---|
| **Đầy đủ** | Đơn PAID có reference / tổng đơn PAID | Eligibility, NULL/blank/sentinel, các bản ghi chưa tới |
| **Hợp lệ** | Đơn có trạng thái thuộc domain / đơn phải có trạng thái | Domain/version và parser; regex khác parser thực |
| **Chính xác** | Giao dịch khớp nguồn đối soát / giao dịch cần xác minh | Tỷ lệ được đối soát, version nguồn chuẩn, UNKNOWN |
| **Nhất quán** | Đơn có số tiền khớp dòng hàng / đơn đủ điều kiện đối chiếu | Cách làm tròn, đơn vị tiền, snapshot của hai hệ |
| **Duy nhất** | Khóa xuất hiện đúng một lần / tổng khóa | Đếm theo khóa hay dòng dư; grain và dedup |
| **Kịp thời** | Sự kiện nhận trong SLA / sự kiện phải đáp ứng SLA | Ngưỡng, event time, watermark và nguồn đếm sự kiện kỳ vọng |

Một chuỗi “accuracy” chỉ kiểm tra format không trở thành accuracy chỉ vì dùng cùng tên metric qua nhiều lần đánh giá. Với accuracy, cần có **nguồn sự thật độc lập**, quy tắc đối soát và bằng chứng; không đủ chứng cứ là **UNKNOWN**, không được ngầm coi là PASS.

## 9. Theo dõi và phát hiện bất thường từ lịch sử

Lịch sử metric cho phép phát hiện:

- **Giảm chất lượng:** strict pass rate giảm, số FAIL tăng, lỗi tập trung ở một nguồn/nhóm.
- **Mất độ bao phủ:** input/scope/eligible count giảm mạnh dù pass rate vẫn cao.
- **Giảm khả năng kết luận:** unknown rate hoặc unknown eligibility tăng.
- **Bất thường về độ trễ:** timeliness/freshness giảm, watermark đứng yên, kỳ FINAL trễ lịch.
- **Ảnh hưởng sửa lỗi:** trước/sau remediation, tỷ lệ lỗi, số bản ghi quarantine, thời gian phục hồi và lượng dữ liệu được backfill.
- **Thay đổi định nghĩa:** metric version hoặc bộ lọc thay đổi gần thời điểm tỷ lệ biến động.

Ví dụ tính thay đổi kỳ liền trước của **số FAIL** và strict pass rate trên cùng series có hiệu lực (dựa trên CTE \`effective_runs\` ở mục 6):

~~~sql
WITH effective_runs AS (
    SELECT r.*
    FROM dq_evaluation_run AS r
    WHERE r.state = 'FINAL'
      AND r.data_product = 'order_snapshot'
      AND NOT EXISTS (
          SELECT 1
          FROM dq_evaluation_run AS newer
          WHERE newer.supersedes_run_id = r.run_id
            AND newer.state = 'FINAL'
      )
),
series AS (
    SELECT
        r.window_start,
        m.fail_count,
        m.unknown_count,
        m.eligible_count,
        100.0 * m.pass_count
              / nullif(m.eligible_count, 0) AS pct
    FROM effective_runs AS r
    JOIN dq_metric_result AS m USING (run_id)
    WHERE m.metric_id = 'PAID_REFERENCE_COMPLETENESS'
      AND m.metric_version = 1
      AND m.segment_key = 'ALL'
)
SELECT
    (window_start AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    fail_count,
    fail_count - lag(fail_count) OVER (
        ORDER BY window_start
    ) AS fail_count_delta,
    unknown_count,
    eligible_count,
    round(pct, 2) AS pass_pct
FROM series
ORDER BY window_start;
~~~

Câu SQL trên là một **phép khảo sát xu hướng**, chưa phải thuật toán phát hiện bất thường hoàn chỉnh. Khi vận hành, cần so với **baseline theo giờ, ngày trong tuần, phân khúc và mùa vụ**, có ngưỡng nghiệp vụ và độ lớn mẫu phù hợp. Một sự kiện sai nghiêm trọng có thể cần chặn riêng dù tỉ lệ lỗi toàn hệ thống thấp.

### 9.1. Đừng chỉ lưu một điểm phần trăm

Một bản ghi lịch sử nên đủ để hiển thị song song:

| Cần xem | Câu hỏi mà người vận hành trả lời được |
|---|---|
| **Pass rate, fail rate, unknown rate** | Chất lượng và độ chắc chắn đang thay đổi thế nào? |
| **Số tử số và mẫu số** | Chất lượng thay đổi hay cơ cấu/quy mô mẫu thay đổi? |
| **Input, scope, eligible, excluded** | Có dòng bị mất, điều kiện đo bị co lại hoặc drift? |
| **Từng nguồn/phân khúc** | Lỗi phát sinh ở hệ nào, vùng nào hoặc nhóm nào? |
| **Run/metric version, watermark** | Kết quả nào so sánh được, có đang chưa hoàn tất? |
| **Revision history** | Ai đã sửa, vì sao số liệu quá khứ thay đổi? |

Nếu có nhiều mục tiêu sử dụng, cũng nên lưu liên kết với **quyết định được bảo vệ**. Ví dụ, đối với hệ thống giao hàng, một đơn PAID thiếu xác minh giao dịch có thể cần **giữ đơn đó**, bất kể tỷ lệ chung vẫn trên ngưỡng báo cáo.

## 10. Chính sách vận hành và lưu trữ lịch sử

### 10.1. Luồng ghi an toàn

~~~mermaid
flowchart TD
    A["Chọn nguồn + kỳ + metric version"] --> B["Chốt snapshot và scope"]
    B --> C["Tính P/F/Q/D + các bucket khác"]
    C --> D{"Kiểm tra bất biến?"}
    D -->|Không| E["Dừng công bố + cảnh báo"]
    D -->|Có| F["Ghi run + results trong transaction"]
    F --> G["Kiểm tra đủ metric/segment"]
    G --> H["Công bố PROVISIONAL hoặc FINAL"]
    H --> I["Tổng hợp lịch sử + cảnh báo"]
    I --> J["Cần backfill/sửa số liệu?"]
    J -->|Có| K["Tạo run mới, gắn supersedes"]
    K --> C
~~~

Các yêu cầu vận hành thiết yếu:

1. **Không công bố kết quả tính dở:** ghi header/result cùng transaction, xác nhận đầy đủ bộ metric và version.
2. **Idempotency:** cùng một run ID và dữ liệu phải cho cùng một bản ghi. Retry không được đếm đôi; khác dữ liệu phải là correction có định danh riêng.
3. **Không sửa lịch sử âm thầm:** dùng revision/supersedes, người phê duyệt, nguyên nhân và audit log; có quyền đọc lịch sử cũ.
4. **Quản lý version:** metric definition nên bất biến sau khi công bố; nếu thay đổi luật, tạo version mới.
5. **Thông tin nguồn:** lưu snapshot ID, phiên bản pipeline, thời điểm/khoảng kỳ, watermark và cách loại trừ.
6. **Giám sát kho lịch sử:** số run thất bại, kỳ chưa có FINAL, kết quả trùng khóa, số metric/segment thiếu, độ trễ từ đánh giá đến công bố.
7. **Bảo mật và lưu trữ:** lưu số đếm tổng hợp, tránh đưa PII vào bảng metric; trường hợp phải lưu khóa lỗi/chi tiết, tách kho kiểm soát truy cập. Xác định retention, archive và khả năng truy xuất bản đã công bố.

### 10.2. Khi nào dùng snapshot, log sự kiện hay kho metric chuyên dụng?

| Cách lưu | Phù hợp | Lưu ý |
|---|---|---|
| **Bảng quan hệ append-only** | Khối lượng metric vừa phải, cần SQL/audit rõ | Khóa, index theo metric/kỳ, phân vùng theo thời gian |
| **Time-series database / metrics platform** | Quan sát thường xuyên, cảnh báo độ trễ thấp | Có thể chỉ lưu rolling retention; cần nơi lưu đủ metadata để kiểm toán |
| **Dữ liệu lịch sử trên lake/warehouse** | Nhiều chiều phân tích, batch lớn, đối soát dài hạn | Tổ chức partition, snapshot lineage và phiên bản schema |
| **Event log + materialized view** | Cần tái dựng trạng thái công bố theo sự kiện | Kiểm soát thứ tự sự kiện, duplicate, correction và projection |

Một lựa chọn thực tế là dùng **hệ giám sát** cho cảnh báo vận hành và **kho lịch sử có version** cho phân tích, kiểm toán và so sánh dài hạn. Đừng giả định time-series chỉ lưu \`metric_id, timestamp, value\` đã đủ: có thể mất định nghĩa, mẫu số và thông tin correction.

## 11. Bài tập thực hành

### Bài 1. Phân biệt hai loại thay đổi

Có ba kết quả:

- Ngày 05/11, run A: 92/100 = 92%.
- Ngày 05/11, run B sau backfill: 96/102 ≈ 94,12%.
- Ngày 06/11, run C: 104/110 ≈ 94,55%.

Hãy tính **chênh lệch do tính lại** và **chênh lệch giữa hai kỳ theo kết quả hiện hành**. Giải thích vì sao không được diễn giải cả hai là sự cải thiện chất lượng theo thời gian.

### Bài 2. Chọn khóa lịch sử

Một hệ thống lưu các trường \`metric_id, measured_at, pass_pct\` và chạy 5 phút/lần. Hệ thống không phân biệt nguồn, version, phân khúc hay kỳ nghiệp vụ. Hãy đề xuất tối thiểu các khóa và metadata cần bổ sung để tránh ghi đè, trùng lặp và so sánh sai.

### Bài 3. Tỷ lệ đẹp khi mất dữ liệu

Ngày trước nhận 10.000 bản ghi, 9.700 hợp lệ. Ngày nay pipeline chỉ nhận 1.000 bản ghi, 990 hợp lệ. Tỷ lệ hợp lệ tăng từ **97% → 99%**. Có thể kết luận dữ liệu tốt hơn chưa? Nêu những số đếm và bằng chứng cần kiểm tra.

### Bài 4. Đổi quy tắc mà không đổi tên

Quy tắc timeliness trước đây là **event-to-ingestion ≤ 10 phút**, sau đó đổi thành **≤ 5 phút**. Chủ dự án muốn nối hai series vì vẫn mang tên \`ORDER_TIMELINESS\`. Bạn sẽ làm gì để biểu đồ không gây hiểu nhầm?

### Bài 5. So sánh có cỡ mẫu khác nhau

Kênh WEB có 80/100 bản ghi đạt, APP có 9/10 đạt. Tính tỷ lệ tổng hợp đúng và nêu vì sao trung bình hai tỷ lệ kênh là phép tổng hợp sai nếu không xác định trọng số.

### Đáp án và gợi ý

1. **Revision 05/11:** 94,1176% − 92% ≈ **+2,12 điểm phần trăm**. **Period-over-period:** 94,5455% − 94,1176% ≈ **+0,43 điểm phần trăm**. Chênh revision phản ánh nguồn/số liệu được điều chỉnh **cho cùng một kỳ**.
2. Tối thiểu cần \`run_id\`, \`metric_id + metric_version + segment_key\`, data product/source, cửa sổ \`[start,end)\`, grain, snapshot/watermark, \`evaluated_at/recorded_at\`, trạng thái, tử số/mẫu số và liên kết correction.
3. **Chưa thể kết luận.** Cần số nguồn kỳ vọng, đầu vào nhận được, số bị parser loại, số quarantine, eligibility, nguồn/phiên bản, trạng thái pipeline và phân khúc. Tỷ lệ có thể tăng do 9.000 bản ghi chưa tới.
4. Tạo **metric version mới** hoặc series mới; ghi rõ thay đổi ngưỡng. Muốn so sánh xuyên kỳ thì tính lại các kỳ cũ theo cùng ngưỡng 5 phút trên dữ liệu gốc, nếu có đủ.
5. Tổng đúng = **(80 + 9) / (100 + 10) = 89/110 ≈ 80,91%**. Trung bình đơn giản của 80% và 90% là 85%, sai nếu mục tiêu là tỷ lệ trên **toàn bộ 110 bản ghi**.

## 12. Checklist trước khi công bố chuỗi lịch sử DQ

- [ ] Mỗi metric có **ID, version, chiều DQ, công thức, grain, scope, eligibility, owner**.
- [ ] Mỗi run có **run ID**, data product, snapshot ID, pipeline version, kỳ \`[start,end)\`, thời điểm tính và ghi.
- [ ] Kết quả lưu **PASS, FAIL, UNKNOWN, mẫu số đủ điều kiện**, số ngoài scope/không áp dụng/chưa biết đủ điều kiện.
- [ ] Có kiểm tra **bất biến phân hoạch**, NULL/N/A khi mẫu số bằng 0 và không đếm hai lần bản ghi replay.
- [ ] Có phân biệt **PROVISIONAL / FINAL**, watermark, late arrivals và lịch công bố.
- [ ] Có cơ chế **revision/supersedes**; bản cũ không bị xóa/ghi đè âm thầm.
- [ ] Biết truy vấn **bản hiệu lực hiện hành** và **bản đã công bố tại một thời điểm quá khứ**.
- [ ] So sánh các lần chạy chỉ khi **metric version, grain, scope, phân khúc, thời gian và quy tắc** tương đương.
- [ ] Biểu đồ luôn có **tử số, mẫu số, cỡ mẫu và thông tin phiên bản**; không nối các kỳ thiếu mà không chú thích.
- [ ] Có giám sát **volume, freshness, fail/unknown rate, revision frequency, missing run** và tác động tới consumer.
- [ ] Có chính sách **quyền truy cập, audit, retention, người phụ trách và liên kết sự cố**.

**Kết luận:** Lưu lịch sử chỉ số chất lượng dữ liệu là lưu lại **cách đo, đối tượng đo, số đếm, thời điểm, nguồn và phiên bản**, đồng thời giữ được các lần điều chỉnh. Khi có những bằng chứng này, nhóm DATA_QUALITY mới so sánh được các kỳ một cách công bằng, phát hiện thay đổi thực, xác định nguyên nhân, đánh giá hiệu quả sửa lỗi và cung cấp kết quả đáng tin cậy cho quyết định nghiệp vụ.
