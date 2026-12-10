# Kiểm tra độ đại diện và sai lệch do thu thập dữ liệu

## Mục tiêu bài học

Trong module **DATA_QUALITY**, dữ liệu có thể **đúng định dạng, không trùng và đầy đủ trong những dòng đã nhận** nhưng vẫn đưa đến kết luận sai vì những đối tượng không được thu thập **khác đáng kể** với những đối tượng có mặt. Ví dụ, khảo sát hài lòng chỉ gửi cho người dùng ứng dụng sẽ bỏ qua khách hàng giao dịch trực tiếp; một pipeline chỉ nhận đủ đơn từ kênh cửa hàng nhưng thiếu đơn trực tuyến sẽ khiến tỷ lệ lỗi tổng trông thấp hơn thực tế cần đánh giá.

Bài thuộc chương **Phân bố và biến động**, chủ đề **“Kiểm tra độ đại diện và sai lệch do thu thập dữ liệu”**. Người học cần phân biệt **tập đối tượng mục tiêu**, **khung thu thập**, **mẫu thực sự quan sát**, **độ phủ theo nhóm**, và các dạng **selection bias, nonresponse bias, coverage bias, measurement bias và temporal bias**. Các phương pháp dưới đây giúp **phát hiện, định lượng và báo cáo rủi ro**, không biến một mẫu bị lệch thành “mẫu đại diện” chỉ nhờ một công thức.

Nội dung kết hợp data profiling, chỉ số, cảnh báo, xử lý bản ghi lỗi, kiểm soát pipeline và thực hành **PostgreSQL/Java 17+**. Bài gắn với sáu chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, đặc biệt khi một kết quả *đúng trên dữ liệu quan sát* nhưng **không đại diện** cho phạm vi mà báo cáo tuyên bố mô tả.

Sau bài học, người học có thể:

1. Phân biệt **target population**, **sampling frame**, **eligible units**, **observed sample**, **respondents**, **raw rows** và **canonical units**.
2. Chỉ ra sự khác nhau giữa **thiếu sự kiện so manifest bắt buộc** và **không phản hồi trong một quy trình khảo sát tự nguyện**.
3. Đo tỷ trọng nhóm, tỷ lệ quan sát, chênh lệch **điểm phần trăm**, tỷ số đại diện và **total variation distance (TVD)**.
4. Tính **post-stratification estimate** theo khung mục tiêu, hiểu rõ giả định và rủi ro **missing not at random**.
5. Đối chiếu hai snapshot thu thập có retry và phản hồi đến muộn mà không dùng dữ liệu tương lai.
6. Thiết kế quality gate bảo vệ quyết định nghiệp vụ, kèm audit, monitoring, review và replay có kiểm soát.

## 1. Vì sao “nhiều dữ liệu” không đồng nghĩa “đại diện”?

Giả sử doanh nghiệp muốn đo **tỷ lệ hồ sơ thiếu mã liên hệ** của **10.000 khách đủ điều kiện được mời**. Chỉ có 5.500 người gửi phản hồi ở lần đo đầu; trong số đó 221 phản hồi thiếu mã. Tỷ lệ quan sát là:

\[
221/5.500\approx4,02\%.
\]

Số 4,02% phản ánh **những người đã phản hồi**, chưa chắc phản ánh **toàn bộ 10.000 người được mời**. Nếu nhóm có tỷ lệ thiếu mã cao lại ít phản hồi, kết quả tổng quan sát có thể bị **đánh giá thấp**.

Ba câu hỏi khác nhau:

- **Kết quả trên tập đã nhận:** bao nhiêu phản hồi có trường thiếu?
- **Độ đại diện:** tỷ trọng từng nhóm trong phản hồi có giống khung đối tượng mục tiêu không?
- **Suy luận về tập mục tiêu:** liệu hành vi/giá trị của người chưa phản hồi có thể được ước lượng đáng tin từ người phản hồi không?

Một câu trả lời tốt cho câu hỏi thứ nhất **không tự giải quyết** câu hỏi thứ ba.

### 1.1. Sáu tập và khái niệm cần gọi đúng tên

| Khái niệm | Ký hiệu minh họa | Ý nghĩa |
| --- | --- | --- |
| **Target population** | \(U\) | Tất cả đối tượng mà kết luận dự kiến áp dụng. |
| **Sampling frame** | \(F\) | Danh sách có thể tiếp cận/đối chiếu để chọn hoặc mời đối tượng. |
| **Eligible units** | \(N_g\) | Số đối tượng thực sự đủ điều kiện trong từng nhóm \(g\), theo frame đã chốt. |
| **Invited/selected units** | \(I\) | Những người/thực thể được chọn để tiếp cận hoặc lấy mẫu. |
| **Observed/responding units** | \(n_g\) | Những đối tượng có phản hồi hợp lệ được nhận và dedupe. |
| **Raw intake rows** | \(R\) | Dòng vật lý nhận; có thể chứa retry, bản sửa và dữ liệu lỗi. |

Không mặc định \(F=U\). Nếu khung CRM chỉ có khách có số điện thoại, người không có số **đã bị loại ngay từ khung**; phương pháp thống kê trên khung CRM không tự suy kết quả cho tất cả khách hàng.

**Ngữ cảnh của ví dụ trong bài:** \(F\) là **10.000 khách đủ điều kiện được mời khảo sát** theo một khung độc lập. **Không có hợp đồng rằng cả 10.000 người bắt buộc phải phản hồi.** Do đó `5.500/10.000 = 55%` là **tỷ lệ phản hồi/quan sát trên khung**, không phải bằng chứng ETL đã mất 4.500 event bắt buộc.

Ngược lại, nếu producer đã ký **manifest rằng phải gửi 10.000 event**, chỉ nhận 5.500 event duy nhất lại là vấn đề **data completeness**. Phải phân biệt **hợp đồng thu thập** trước khi gắn nhãn “thiếu”.

### 1.2. Grain của mỗi số đếm

Một khách có thể nộp nhiều câu trả lời hoặc sửa bản khảo sát trước khi chốt. Vì thế cần định nghĩa:

- **Một người được mời** không đồng nghĩa một raw row.
- **Một phản hồi duy nhất** được xác định bởi `response_id` hoặc khóa phản hồi có version; không dùng tên hoặc số điện thoại để tự dedupe người.
- **Một bản sửa phản hồi** có thể là sự kiện hợp lệ, không phải retry.
- **Một retry cùng event ID và payload** có thể khử sau khi xác minh.
- **Một phản hồi đã nhận nhưng thiếu `contact_reference`** vẫn phải được tính trong mẫu quan sát, không được loại để làm missing-rate đẹp hơn.

Nếu báo cáo chỉ đếm các phản hồi đã qua quality gate, những người có dữ liệu thiếu sẽ **biến mất** và tạo **selection bias ngay tại bước xử lý**.

## 2. Phân loại sai lệch do thu thập dữ liệu

| Loại sai lệch | Tình huống minh họa | Cách phát hiện / giới hạn |
| --- | --- | --- |
| **Coverage bias** | Khung chỉ chứa khách online; khách offline không có cơ hội xuất hiện. | So khung với target từ nguồn độc lập; đo nhóm bị bỏ khỏi khung. |
| **Selection bias** | Thu thập nhiều từ khu vực dễ tiếp cận hơn. | So tỷ trọng các nhóm và quy trình chọn mẫu với frame. |
| **Nonresponse bias** | Khách chưa có mã liên hệ ít hoàn thành khảo sát hơn. | So respondent/nonrespondent trên biến có trong frame; follow-up mẫu người không phản hồi. |
| **Self-selection bias** | Chỉ người rất hài lòng hoặc rất bức xúc chủ động trả lời. | Ghi cách mời, propensity, nguồn tiếp cận; không mặc định phản hồi ngẫu nhiên. |
| **Measurement bias** | Điện thoại chỉ hiện trường rút gọn, nhân viên quầy hỏi khác biểu mẫu web. | Kiểm tra schema, wording, đơn vị, phương pháp thu thập và validation theo kênh. |
| **Temporal bias** | Phản hồi kênh Nam/WEB đến sau checkpoint, số mẫu lúc đầu không đầy đủ. | So snapshot `as_of`, deadline, event/ingest time, finalization. |
| **Survivorship bias** | Chỉ phân tích tài khoản còn hoạt động hoặc giao dịch đã hoàn tất. | Kiểm tra đối tượng bị hủy, đóng, từ chối, rời bỏ có còn trong target không. |
| **Processing/quality-filter bias** | Bỏ tất cả dòng thiếu ID trước khi thống kê mức thiếu. | Đối soát raw → canonical → accepted/quarantine, đo đủ mẫu số. |
| **Duplicate amplification** | Retry của kênh tốt được đếm nhiều lần. | Xác minh event ID/version, tính raw và canonical độc lập. |

Những tên gọi có thể chồng lấn; quan trọng nhất là nêu rõ **cơ chế làm một nhóm được quan sát khác xác suất so với nhóm khác** và cơ chế đó có liên quan đến giá trị cần đo hay không.

### 2.1. Một tỷ lệ phản hồi thấp chưa tự chứng minh bias

Nếu người phản hồi là một mẫu ngẫu nhiên thích hợp của tất cả đối tượng trong khung, tỷ lệ quan sát thấp có thể làm **giảm độ chính xác** nhưng không nhất thiết gây sai lệch có hệ thống. Trái lại, tỷ lệ quan sát khá cao vẫn có thể lệch nếu những người không trả lời thuộc nhóm có hành vi đặc biệt.

Bởi vậy, cần xem **cơ chế lựa chọn, sự liên quan với biến đầu ra và bằng chứng độc lập**, không chỉ đánh giá qua một ngưỡng “response rate phải trên X%”.

### 2.2. Data drift và sampling bias liên quan nhưng không giống nhau

- **Distribution drift:** tỷ trọng một đặc trưng của tập đang quan sát thay đổi so với kỳ trước.
- **Representation gap:** tỷ trọng nhóm trong mẫu khác **tỷ trọng target/frame** tại cùng kỳ.
- **Collection bias:** cơ chế chọn/nhận/đo dữ liệu khiến ước lượng trên mẫu lệch so với mục tiêu.

Một đợt ra mắt sản phẩm có thể khiến tỷ trọng khách online trong **tập mục tiêu** tăng thật; mẫu cũng tăng tương ứng thì không nhất thiết thiếu đại diện. Ngược lại, một pipeline giữ tỷ trọng online ổn định qua nhiều tháng nhưng target đã chuyển sang offline có thể **không drift trong mẫu** mà vẫn **kém đại diện**.

Vì vậy, cần đo **current sample vs current target** bên cạnh **current sample vs historical sample**.

## 3. Hợp đồng đo lường và nguồn khung đối tượng

Trước khi viết SQL, chủ dữ liệu cần xác định:

| Field trong contract | Ví dụ / câu hỏi |
| --- | --- |
| `decision_population` | Khách đã được mời khảo sát, mọi khách đã mua, hay tất cả người truy cập? |
| `population_owner` | CRM/master/registrar nào chịu trách nhiệm số eligible? |
| `eligibility_rule_version` | Quy tắc “đủ điều kiện” tại ngày nghiệp vụ? |
| `frame_snapshot_id` | Ảnh chụp khung nguồn độc lập, có bản chốt chưa? |
| `business_date / effective_at` | Kỳ nào được đo, theo timezone nào? |
| `stratification_keys` | Khu vực, kênh, loại khách, phân khúc được phép sử dụng. |
| `unit/grain` | Một người được mời, một phản hồi, hay một sự kiện? |
| `selection_mechanism` | Tất cả được mời hay chỉ một mẫu, chọn ngẫu nhiên hay tự nguyện? |
| `observation_window` | Đến khi nào còn nhận phản hồi? |
| `as_of / collection_closed_at` | Checkpoint và trạng thái provisional/final của việc thu thập. |
| `quality_field` | Trường nào thiếu, required trong trường hợp nào? |
| `source_version / schema_version` | Có thay quy tắc ghi giá trị giữa các nhóm không? |
| `normalization_policy` | NULL, blank, placeholder, masking được nhận diện ra sao? |
| `governance` | Mục đích, phân quyền, phê duyệt và giới hạn sử dụng dữ liệu. |

**Không dùng chính tập đã thu thập làm nguồn xác định khung target.** Nếu hệ thống chỉ biết “có 5.500 phản hồi” rồi đặt frame size = 5.500, mọi tỷ lệ quan sát sẽ thành 100% giả.

### 3.1. Đối chiếu khung với population mục tiêu thật

Ngay cả một frame đã chốt và có 10.000 dòng vẫn cần kiểm tra:

1. **Scope:** khung có gồm tất cả tenant/region/channel muốn suy luận không?
2. **Uniqueness:** một thực thể đủ điều kiện có bị đếm hai lần trong frame không?
3. **Validity:** mã nhóm, đơn vị và ngày hiệu lực có hợp lệ không?
4. **Completeness:** có thiếu người không dùng ứng dụng, không có email hoặc chưa kích hoạt tài khoản không?
5. **Timeliness:** frame có đại diện đúng thời điểm quan sát không?
6. **Provenance:** số eligible được tính từ master độc lập, manifest hay chính bảng phản hồi?

Nếu không có bằng chứng bao phủ target thật, kết luận chỉ được giới hạn: **“trong khung có thể quan sát và đã được phê duyệt”**, không mở rộng thành “toàn bộ khách hàng”.

## 4. Chỉ số độ đại diện: đếm, tỷ trọng và khoảng cách phân bố

Giả sử các nhóm \(g\) là tổ hợp `(region, channel)` không chồng lấn, phủ toàn bộ khung.

\[
N=\sum_g N_g,\qquad n=\sum_g n_g.
\]

Đặt:

\[
p_g=\frac{N_g}{N},\qquad
q_g=\frac{n_g}{n}.
\]

\(p_g\) là **tỷ trọng nhóm trong frame**, \(q_g\) là **tỷ trọng nhóm trong mẫu quan sát**.

### 4.1. Các metric nên phân biệt

| Chỉ số | Công thức | Ý nghĩa và giới hạn |
| --- | --- | --- |
| `observed_unique` | \(n_g\) | Số phản hồi duy nhất đúng grain tại checkpoint. |
| `raw_rows` | \(R_g\) | Dòng vật lý, bao gồm retry. |
| `observation_rate` | \(n_g/N_g\) | Tỷ lệ eligible được quan sát; không tự là completeness SLA. |
| `frame_share` | \(p_g=N_g/N\) | Tỷ trọng nhóm trong frame độc lập. |
| `sample_share` | \(q_g=n_g/n\) | Tỷ trọng nhóm trong respondent sample. |
| `share_gap_pp` | \(100(q_g-p_g)\) | Dưới/over-representation theo điểm phần trăm. |
| `representation_ratio` | \(q_g/p_g\), nếu \(p_g>0\) | Nhỏ hơn 1 là thiếu đại diện về tỷ trọng. |
| `within_group_missing_rate` | \(m_g/n_g\) | Tỷ lệ thiếu trường trong **nhóm đã quan sát**. |
| `TVD` | \(\frac12\sum_g|p_g-q_g|\) | Khoảng cách tổng giữa hai phân bố rời rạc. |

**TVD không phải xác suất bản ghi sai, không phải p-value và không đo tự động mọi chiều thiên lệch.** Nó bằng 0 khi **tỷ trọng theo các nhóm đang xét** trùng nhau. Mẫu vẫn có thể lệch mạnh theo tuổi, lịch sử mua hàng hoặc mức độ hài lòng **ngay trong từng nhóm**.

Ví dụ mục tiêu có 20% khách nhóm S/WEB nhưng mẫu chỉ 3,64% thì:

- `share_gap_pp ≈ −16,36 pp`.
- `representation_ratio ≈ 0,182`.
- Chênh lệch này đáng điều tra dù tổng số phản hồi là nhiều nghìn.

### 4.2. Dùng ngưỡng có căn cứ, không tự biến số đo thành luật chung

Một chính sách minh họa cho bài tập:

- So **đúng frame version** của cùng kỳ và đúng nguồn/tenant.
- Khi **TVD > 10 điểm phần trăm**, đưa mẫu vào **REVIEW_REPRESENTATIVENESS**.
- Khi một nhóm trọng yếu có tỷ lệ quan sát dưới **30%** và còn cần suy luận toàn khung, yêu cầu xem xét bổ sung mẫu.
- Nếu khung chưa chốt hoặc thiếu một nhóm mục tiêu, **HOLD/không suy rộng**.
- Nếu có event ID trùng **khác payload**, **BLOCK** cho đến khi xác minh dữ liệu đầu vào.
- Khi cửa sổ thu thập chưa đóng, gắn **PROVISIONAL** dù số liệu có thể được xem như tín hiệu sớm.

Các ngưỡng 10 pp và 30% chỉ là **policy giả định**. Phạm vi có rủi ro lớn cần ngưỡng khác, đánh giá cỡ mẫu, sai số phép đo, chi phí bỏ sót nhóm và yêu cầu pháp lý/đạo đức phù hợp.

### 4.3. Không gộp tỷ lệ giữa các phân nhóm bằng trung bình thô

Tỷ lệ thiếu toàn mẫu:

\[
p_{\mathrm{obs}}=\frac{\sum_gm_g}{\sum_gn_g}.
\]

Nếu chỉ lấy trung bình \(\frac14\sum_g(m_g/n_g)\), mọi nhóm được tính bằng nhau, ngay cả khi một nhóm có 200 phản hồi và nhóm kia có 2.400. Trung bình đó không phải tỷ lệ thực tế trong mẫu và cũng không phải tỷ lệ trên frame, trừ khi được thiết kế **một bộ trọng số** phù hợp.

## 5. Bộ dữ liệu PostgreSQL có thể tái lập

Bài thực hành dùng **PostgreSQL trong một session** và toàn bộ dữ liệu **giả định**. Ta đo tỷ lệ **phản hồi thiếu `contact_reference`** trong một khảo sát. Mọi phản hồi hợp lệ của bài đều cần trường này; nếu thiếu thì đánh dấu để profiling nhưng **vẫn giữ phản hồi trong mẫu**.

Khung có **10.000 khách được mời**, phân thành bốn tổ hợp **N/Bắc, S/Nam × WEB/STORE** giả định. Đây không phải số khách của bất kỳ tổ chức hay vùng địa lý thật nào.

Hai checkpoint theo múi giờ Việt Nam:

- **10:00 ngày 10/12/2026:** giai đoạn chưa đóng nhận phản hồi.
- **12:00 ngày 10/12/2026:** đã qua mốc đóng nhận của fixture (**11:45**).

Một nguồn phản hồi S/WEB đến muộn lúc **11:30**. Hai nhóm khác có retry kỹ thuật, nên raw rows lớn hơn số phản hồi canonical.

### 5.1. Tạo khung target độc lập

~~~sql
CREATE TEMP TABLE population_frame (
    frame_date date NOT NULL,
    region_code text NOT NULL,
    channel text NOT NULL,
    eligible_population bigint NOT NULL
        CHECK (eligible_population > 0),
    frame_version text NOT NULL,
    frame_finalized_at timestamptz NOT NULL,
    PRIMARY KEY (frame_date, region_code, channel)
);

INSERT INTO population_frame VALUES
    ('2026-12-09','N','WEB',   4000,'frame-v1',
     '2026-12-10 09:00+07'),
    ('2026-12-09','N','STORE', 1000,'frame-v1',
     '2026-12-10 09:00+07'),
    ('2026-12-09','S','WEB',   2000,'frame-v1',
     '2026-12-10 09:00+07'),
    ('2026-12-09','S','STORE',3000,'frame-v1',
     '2026-12-10 09:00+07');

SELECT
    SUM(eligible_population) AS frame_population,
    COUNT(*) AS strata
FROM population_frame;
~~~

Kết quả là **10.000 eligible units trong bốn nhóm**. `eligible_population` là số khách **được mời và đủ điều kiện**, không phải cam kết tất cả sẽ gửi phản hồi.

### 5.2. Cấu hình fixture để sinh phản hồi

~~~sql
CREATE TEMP TABLE collection_specs (
    frame_date date NOT NULL,
    region_code text NOT NULL,
    channel text NOT NULL,
    early_responses integer NOT NULL CHECK (early_responses >= 0),
    late_responses integer NOT NULL CHECK (late_responses >= 0),
    missing_early integer NOT NULL CHECK (missing_early >= 0),
    missing_late integer NOT NULL CHECK (missing_late >= 0),
    retry_copies integer NOT NULL CHECK (retry_copies >= 0),
    PRIMARY KEY (frame_date, region_code, channel),
    FOREIGN KEY (frame_date, region_code, channel)
        REFERENCES population_frame(frame_date, region_code, channel),
    CHECK (missing_early <= early_responses),
    CHECK (missing_late <= late_responses),
    CHECK (retry_copies <= early_responses)
);

INSERT INTO collection_specs VALUES
    ('2026-12-09','N','WEB',   2000,  0,100, 0,7),
    ('2026-12-09','N','STORE',  900,  0,  9, 0,0),
    ('2026-12-09','S','WEB',    200,300, 40,60,0),
    ('2026-12-09','S','STORE', 2400,  0, 72, 0,3);
~~~

`collection_specs` là **bảng sinh test data**, không phải nguồn khung hay manifest đã được xác minh. Không dùng chính các số `early_responses/late_responses` từ bảng này làm “target kỳ vọng” trong bộ kiểm tra sản xuất: làm vậy sẽ biết trước câu trả lời và che sai lệch.

### 5.3. Sinh dữ liệu raw và sự kiện đến muộn

~~~sql
CREATE TEMP TABLE raw_responses (
    intake_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    frame_date date NOT NULL,
    region_code text NOT NULL,
    channel text NOT NULL,
    respondent_ref text NOT NULL,
    source_seq integer NOT NULL,
    contact_reference text,
    received_at timestamptz NOT NULL
);

INSERT INTO raw_responses (
    frame_date, region_code, channel, respondent_ref,
    source_seq, contact_reference, received_at
)
SELECT
    s.frame_date,
    s.region_code,
    s.channel,
    'R:' || s.region_code || ':' || s.channel || ':'
         || LPAD(n.seq::text, 5, '0') AS respondent_ref,
    n.seq,
    CASE
        WHEN n.seq <= s.missing_early
          OR (
              n.seq > s.early_responses
              AND n.seq <= s.early_responses + s.missing_late
          )
            THEN NULL
        ELSE 'CONTACT-' || LPAD(n.seq::text, 6, '0')
    END AS contact_reference,
    CASE
        WHEN n.seq > s.early_responses
            THEN TIMESTAMPTZ '2026-12-10 11:30+07'
        ELSE TIMESTAMPTZ '2026-12-10 09:40+07'
    END AS received_at
FROM collection_specs s
CROSS JOIN LATERAL GENERATE_SERIES(
    1, s.early_responses + s.late_responses
) AS n(seq);

-- 10 retry raw, đúng cùng respondent_ref và payload.
INSERT INTO raw_responses (
    frame_date, region_code, channel, respondent_ref,
    source_seq, contact_reference, received_at
)
SELECT
    frame_date, region_code, channel, respondent_ref,
    source_seq, contact_reference,
    TIMESTAMPTZ '2026-12-10 09:50+07'
FROM raw_responses
WHERE (
    region_code = 'N' AND channel = 'WEB'
    AND source_seq BETWEEN 1 AND 7
) OR (
    region_code = 'S' AND channel = 'STORE'
    AND source_seq BETWEEN 1 AND 3
);
~~~

Bộ dữ liệu cuối cùng có **5.800 respondent IDs duy nhất** và **10 bản sao raw** (7 ở N/WEB, 3 ở S/STORE), tức **5.810 dòng vật lý**. **300 phản hồi muộn** chỉ xuất hiện trong snapshot 12:00, không được tính tại 10:00.

Các bản ghi không có `contact_reference` vẫn có `respondent_ref` để dedupe; **không** dùng chính trường cần đo tỷ lệ thiếu làm khóa dedupe. Nếu respondent ID cũng thiếu hoặc bị tái sử dụng với payload khác nhau, phải quarantine theo rule riêng, không gom tất cả NULL vào một ID.

### 5.4. Kiểm tra retry không mang nội dung mâu thuẫn

~~~sql
SELECT
    respondent_ref,
    COUNT(*) AS raw_copies,
    COUNT(DISTINCT ROW(
        frame_date, region_code, channel,
        source_seq, contact_reference
    )) AS distinct_payloads
FROM raw_responses
GROUP BY respondent_ref
HAVING COUNT(*) > 1
ORDER BY respondent_ref;
~~~

Truy vấn trả **10 nhóm có hai raw copies**, mỗi nhóm **1 payload nghiệp vụ**. Trong sản xuất, nếu `distinct_payloads > 1`, không được tùy tiện chọn dòng đến đầu/cuối: có thể là **bản cập nhật hợp lệ** cần version hoặc ID bị dùng lại. Khi đó phải phân loại `CONFLICTING_RESPONSE_ID` và giữ lineage.

### 5.5. Tạo hồ sơ theo đúng hai checkpoint

Truy vấn phải xuất phát từ **khung bốn nhóm độc lập**, không từ raw table. Nếu một nhóm không phản hồi, nhóm đó vẫn phải xuất hiện với số quan sát bằng 0.

~~~sql
CREATE TEMP VIEW response_snapshots AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 10:00+07'),
        (TIMESTAMPTZ '2026-12-10 12:00+07')
),
scope AS (
    SELECT
        p.as_of,
        f.frame_date,
        f.region_code,
        f.channel,
        f.eligible_population,
        f.frame_version,
        f.frame_finalized_at
    FROM checkpoints p
    CROSS JOIN population_frame f
),
ranked AS (
    SELECT
        p.as_of,
        r.frame_date,
        r.region_code,
        r.channel,
        r.respondent_ref,
        r.contact_reference,
        ROW_NUMBER() OVER (
            PARTITION BY p.as_of, r.respondent_ref
            ORDER BY r.received_at, r.intake_row_id
        ) AS rn
    FROM checkpoints p
    JOIN raw_responses r
      ON r.received_at <= p.as_of
),
summarized AS (
    SELECT
        as_of, frame_date, region_code, channel,
        COUNT(*) AS raw_count,
        COUNT(*) FILTER (WHERE rn = 1) AS unique_respondents,
        COUNT(*) FILTER (WHERE rn > 1) AS retry_rows,
        COUNT(*) FILTER (
            WHERE rn = 1
              AND NULLIF(BTRIM(contact_reference), '') IS NULL
        ) AS missing_contact
    FROM ranked
    GROUP BY as_of, frame_date, region_code, channel
)
SELECT
    s.*,
    COALESCE(a.raw_count, 0) AS raw_count,
    COALESCE(a.unique_respondents, 0) AS unique_respondents,
    COALESCE(a.retry_rows, 0) AS retry_rows,
    COALESCE(a.missing_contact, 0) AS missing_contact,
    CASE
        WHEN s.frame_finalized_at > s.as_of
            THEN 'UNVERIFIED_FRAME_AT_ASOF'
        WHEN s.as_of < TIMESTAMPTZ '2026-12-10 11:45+07'
            THEN 'PROVISIONAL_COLLECTION'
        ELSE 'COLLECTION_WINDOW_CLOSED'
    END AS collection_state
FROM scope s
LEFT JOIN summarized a
  ON a.as_of = s.as_of
 AND a.frame_date = s.frame_date
 AND a.region_code = s.region_code
 AND a.channel = s.channel;
~~~

**Vì sao cần `as_of` trong `ROW_NUMBER`?** Để đánh giá từng thời điểm theo **những phản hồi đã có lúc đó**, không dùng 300 phản hồi muộn để sửa lại tỷ lệ của 10:00.

**Vì sao vẫn ghi `collection_state=COLLECTION_WINDOW_CLOSED` khi chỉ 5.800/10.000 khách trả lời?** Đóng cửa sổ nghĩa là **kết thúc nhận phản hồi theo kế hoạch**, **không** chứng minh mọi người bắt buộc đã phản hồi. Phải giữ trạng thái **nonresponse/representation gap** riêng.

### 5.6. Kết quả số lượng theo nhóm

~~~sql
SELECT
    as_of,
    region_code,
    channel,
    eligible_population,
    raw_count,
    unique_respondents,
    retry_rows,
    missing_contact,
    collection_state
FROM response_snapshots
ORDER BY as_of, region_code, channel;
~~~

| Nhóm | Frame eligible | Unique 10:00 | Missing 10:00 | Unique 12:00 | Missing 12:00 |
| --- | ---: | ---: | ---: | ---: | ---: |
| N / WEB | 4.000 | 2.000 | 100 | 2.000 | 100 |
| N / STORE | 1.000 | 900 | 9 | 900 | 9 |
| S / WEB | 2.000 | **200** | **40** | **500** | **100** |
| S / STORE | 3.000 | 2.400 | 72 | 2.400 | 72 |
| **Tổng** | **10.000** | **5.500** | **221** | **5.800** | **281** |

Raw count là **5.510** tại 10:00 và **5.810** tại 12:00 do có 10 retry. Không dùng raw rows để tính tỷ trọng nhóm hay tỷ lệ thiếu nếu retry đã xác nhận.

## 6. Tính tỷ trọng, khoảng cách đại diện và tỷ lệ thiếu

### 6.1. View tính tỷ trọng từ khung và mẫu

~~~sql
CREATE TEMP VIEW representation_profile AS
WITH totals AS (
    SELECT
        s.*,
        SUM(eligible_population) OVER (
            PARTITION BY as_of
        ) AS total_frame,
        SUM(unique_respondents) OVER (
            PARTITION BY as_of
        ) AS total_observed
    FROM response_snapshots s
),
rates AS (
    SELECT
        t.*,
        eligible_population::numeric
            / NULLIF(total_frame, 0) AS frame_share,
        unique_respondents::numeric
            / NULLIF(total_observed, 0) AS sample_share,
        missing_contact::numeric
            / NULLIF(unique_respondents, 0) AS within_missing_rate
    FROM totals t
)
SELECT
    r.*,
    ROUND(
        100.0 * unique_respondents
              / NULLIF(eligible_population, 0), 2
    ) AS observation_rate_pct,
    ROUND(100.0 * frame_share, 2) AS frame_share_pct,
    ROUND(100.0 * sample_share, 2) AS sample_share_pct,
    ROUND(100.0 * (sample_share - frame_share), 2)
        AS share_gap_pp,
    ROUND(
        sample_share / NULLIF(frame_share, 0), 4
    ) AS representation_ratio,
    ROUND(
        100.0 * within_missing_rate, 2
    ) AS missing_contact_pct,
    frame_share / NULLIF(sample_share, 0)
        AS calibration_weight
FROM rates r;
~~~

Nếu một nhóm có `unique_respondents=0`, `within_missing_rate` và `calibration_weight` là NULL. Đây là **không có bằng chứng trong nhóm**, không được ép thành tỷ lệ thiếu 0%. Các phép ước lượng cho **toàn frame** phải **HOLD** khi còn nhóm mục tiêu không có dữ liệu, trừ khi có thiết kế suy luận khác được phê duyệt.

### 6.2. Tỷ trọng mục tiêu và tỷ trọng quan sát

~~~sql
SELECT
    as_of, region_code, channel,
    eligible_population, unique_respondents,
    frame_share_pct, sample_share_pct,
    observation_rate_pct, share_gap_pp,
    representation_ratio, missing_contact_pct
FROM representation_profile
ORDER BY as_of, region_code, channel;
~~~

| Nhóm | Target share | Share 10:00 | Share 12:00 | Observation rate 10:00 → 12:00 |
| --- | ---: | ---: | ---: | --- |
| N / WEB | **40%** | 36,36% | 34,48% | 50% → 50% |
| N / STORE | **10%** | 16,36% | 15,52% | 90% → 90% |
| S / WEB | **20%** | **3,64%** | **8,62%** | **10% → 25%** |
| S / STORE | **30%** | 43,64% | 41,38% | 80% → 80% |

S/WEB là nhóm **thiếu đại diện rõ**: chiếm 20% khung mục tiêu nhưng chỉ chiếm 3,64% mẫu ban đầu và 8,62% mẫu cuối cửa sổ. Phản hồi đến muộn **cải thiện** độ đại diện, nhưng không làm chênh lệch biến mất.

**Không kết luận 75% đối tượng S/WEB “bị mất trong ETL”** từ tỷ lệ 500/2.000. Bài này đang đo **mức phản hồi tự nguyện trong khung được mời**. Muốn tìm lỗi ETL phải có số sự kiện **producer thực sự gửi/committed** và manifest khác.

### 6.3. Tính toàn bộ chỉ số ở hai thời điểm

~~~sql
SELECT
    as_of,
    SUM(eligible_population) AS target_frame,
    SUM(raw_count) AS raw_count,
    SUM(unique_respondents) AS unique_responses,
    SUM(retry_rows) AS duplicate_raw_rows,
    SUM(missing_contact) AS missing_contact,
    ROUND(
        100.0 * SUM(unique_respondents)
              / NULLIF(SUM(eligible_population), 0), 2
    ) AS overall_observation_rate_pct,
    ROUND(
        100.0 * SUM(missing_contact)
              / NULLIF(SUM(unique_respondents), 0), 2
    ) AS observed_missing_pct,
    ROUND(
        50.0 * SUM(ABS(frame_share - sample_share)), 2
    ) AS total_variation_distance_pp,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE unique_respondents = 0
               OR frame_finalized_at > as_of
        ) > 0 THEN NULL
        ELSE ROUND(
            100.0 * SUM(
                eligible_population * within_missing_rate
            ) / NULLIF(SUM(eligible_population), 0), 2
        )
    END AS post_strat_missing_estimate_pct
FROM representation_profile
GROUP BY as_of
ORDER BY as_of;
~~~

| Metric | 10:00 | 12:00 |
| --- | ---: | ---: |
| Eligible frame | 10.000 | 10.000 |
| Raw intake rows | **5.510** | **5.810** |
| Unique respondents | **5.500** | **5.800** |
| Retry extra rows | 10 | 10 |
| Thiếu `contact_reference` | **221** | **281** |
| Observation rate | **55,00%** | **58,00%** |
| **Observed missing-rate** | **4,02%** | **4,84%** |
| **TVD** | **20,00 pp** | **16,90 pp** |
| **Post-strat estimate** | **7,00%** | **7,00%** |

TVD giảm từ 20 pp xuống khoảng 16,90 pp, tức mẫu **gần tỷ trọng frame hơn** sau khi các phản hồi S/WEB đến muộn. Tuy nhiên ngưỡng review giả định **10 pp** vẫn bị vượt.

### 6.4. Đừng nhầm “TVD 16,90 pp” với tỷ lệ lỗi 16,90%

TVD đo **khoảng cách phân bố của các nhóm**, không đo tỷ lệ hồ sơ sai hoặc số người bị thiếu. Có thể có TVD = 0 dù tỷ lệ dữ liệu thiếu trong mẫu cao; cũng có thể TVD lớn dù mọi phản hồi quan sát đều đúng định dạng. Vì thế cần dashboard gồm:

- `frame_share` và `sample_share`.
- `observation_rate` theo nhóm.
- `observed_missing_pct` theo nhóm và toàn mẫu.
- `TVD` cùng các group gaps.
- Metric **completeness từ producer** nếu có manifest riêng.
- `as_of`, frame version, quy tắc đo và tình trạng cửa sổ thu thập.

## 7. Khi nào có thể dùng trọng số để điều chỉnh độ lệch?

### 7.1. Post-stratification theo các nhóm đã biết

Nếu frame có tỷ trọng \(p_g\), mỗi nhóm có mẫu \(n_g>0\) và tỷ lệ thiếu quan sát \(r_g=m_g/n_g\), một **ước lượng chuẩn hóa theo frame** là:

\[
\hat r_{\text{post-strat}}=\sum_g p_g r_g.
\]

Ví dụ:

| Nhóm | Frame share | Missing-rate trong nhóm |
| --- | ---: | ---: |
| N / WEB | 40% | 100/2.000 = **5%** |
| N / STORE | 10% | 9/900 = **1%** |
| S / WEB | 20% | 40/200 = 100/500 = **20%** |
| S / STORE | 30% | 72/2.400 = **3%** |

Tại cả hai checkpoint:

\[
0,40(5\%)+0,10(1\%)+0,20(20\%)+0,30(3\%)
=\boxed{7,00\%}.
\]

Đây là **ước lượng mô hình/thiết kế có điều kiện**, **không phải tỷ lệ thiếu thực tế đã được xác minh của toàn bộ 10.000 người**. Những người **không trả lời** chưa có `contact_reference` được quan sát, nên chưa biết tỷ lệ thực trong nhóm đó.

### 7.2. Điều kiện để ước lượng có thể tin cậy

Post-stratification chủ yếu sửa được **lệch tỷ trọng giữa các nhóm đã quan sát** nếu:

1. Frame phản ánh đúng population cần suy luận.
2. Nhóm là **không chồng lấn**, đủ bao phủ population và được định nghĩa nhất quán.
3. Mọi nhóm có đủ dữ liệu quan sát để ước lượng \(r_g\).
4. Trong mỗi nhóm, cơ chế không phản hồi **không làm tỷ lệ thiếu ở người quan sát khác hệ thống** so với người không phản hồi, sau khi đã điều kiện hóa trên các biến được dùng (giả định **missing at random trong nhóm** hoặc một mô hình propensity được chứng thực).
5. Thời điểm, cách hỏi và logic xác định missing giống nhau qua các nhóm.
6. Không có nguồn gốc dữ liệu hoặc hành vi fraud khiến một nhóm trông khác trong chính phép đo.

Nếu người **thiếu `contact_reference`** có xu hướng **ít nộp khảo sát ngay trong S/WEB**, thì 20% quan sát được có thể vẫn **thấp hơn tỷ lệ thiếu ở toàn bộ S/WEB**. Trọng số theo bốn nhóm **không sửa được bias còn lại bên trong nhóm** (*missing not at random*).

Vì vậy cần lấy mẫu kiểm chứng **người không phản hồi**, đối chiếu biến có trong frame, hoặc một thiết kế mẫu ngẫu nhiên độc lập. Không tự nói “trọng số đã khử hết sai lệch”.

### 7.3. Trọng số theo tỷ trọng

Đặt:

\[
w_g=\frac{p_g}{q_g},
\qquad q_g>0.
\]

| Nhóm | Trọng số 10:00 | Trọng số 12:00 |
| --- | ---: | ---: |
| N / WEB | **1,1000** | **1,1600** |
| N / STORE | **0,6111** | **0,6444** |
| S / WEB | **5,5000** | **2,3200** |
| S / STORE | **0,6875** | **0,7250** |

Tại 10:00, mỗi phản hồi S/WEB cần trọng số khoảng **5,5** để khôi phục tỷ trọng nhóm từ 3,64% về 20%. Trọng số lớn có thể làm ước lượng **nhạy với một vài phản hồi bất thường**.

Không tùy tiện chặn trọng số (*weight trimming*) rồi tiếp tục tuyên bố kết quả đúng target ban đầu. Mọi thao tác cap/raking/calibration phải có phiên bản, impact report và đánh giá bias–variance.

### 7.4. Chỉ số cỡ mẫu hiệu dụng do độ phân tán trọng số

Một chỉ số chẩn đoán phổ biến:

\[
n_{\mathrm{eff}}
=\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Dùng các trọng số trong fixture (lặp lại theo từng respondent), ước tính gần đúng:

- **10:00:** `n=5.500`, `n_eff ≈ 3.043`.
- **12:00:** `n=5.800`, `n_eff ≈ 4.794`.

Điều đó cho thấy trọng số không đồng đều có thể làm **hiệu quả thông tin thấp hơn số phản hồi thô**. Tuy nhiên, vì dữ liệu ở đây là **phản hồi tự nguyện** chứ không phải mẫu xác suất hoàn chỉnh, `n_eff` theo công thức trên chỉ là **chẩn đoán độ phân tán trọng số**, **không đủ để suy sai số chuẩn, khoảng tin cậy hay tính không chệch**.

### 7.5. SQL đo trọng số và chỉ số hiệu dụng

~~~sql
SELECT
    as_of,
    region_code,
    channel,
    unique_respondents,
    ROUND(calibration_weight, 4) AS calibration_weight
FROM representation_profile
ORDER BY as_of, region_code, channel;

SELECT
    as_of,
    CASE
        WHEN COUNT(*) FILTER (
            WHERE unique_respondents = 0
               OR calibration_weight IS NULL
        ) > 0 THEN NULL
        ELSE ROUND(
            POWER(
                SUM(unique_respondents * calibration_weight), 2
            ) / NULLIF(
                SUM(
                    unique_respondents
                    * calibration_weight * calibration_weight
                ), 0
            ), 0
        )
    END AS diagnostic_effective_sample_size
FROM representation_profile
GROUP BY as_of
ORDER BY as_of;
~~~

Nếu một nhóm có 0 respondent, phép chia tính trọng số **không xác định**, không thể “sửa” bằng cách gán trọng số rất lớn tùy ý. Cần thu thập bổ sung hoặc xác định giới hạn suy luận.

## 8. Phân biệt sai lệch do nhóm và sai lệch trong cùng nhóm

Ở fixture, `missing_contact` trong mỗi nhóm giữ tỷ lệ ổn định qua hai checkpoint:

- N/WEB: **5%**.
- N/STORE: **1%**.
- S/WEB: **20%**.
- S/STORE: **3%**.

Nhưng tỷ lệ thiếu **toàn mẫu** tăng từ **4,02% lên 4,84%**. Nguyên nhân trong fixture là **phản hồi S/WEB (nhóm missing-rate cao) tăng tỷ trọng**, không phải producer đột ngột làm xấu giá trị trong từng nhóm.

Đây là **composition effect**. Một dashboard chỉ quan sát missing-rate toàn mẫu sẽ dễ kết luận “đến 12:00 chất lượng dữ liệu kém hơn”, trong khi thực tế **phép thu thập đã tiếp cận được nhiều hơn nhóm đang bị thiếu đại diện**.

Ngược lại, việc tỷ lệ tổng giảm cũng có thể do một nhóm nhiều lỗi bị **bỏ qua**, không phải do chất lượng tốt hơn.

### 8.1. Khi các nhóm được định nghĩa quá thô

Nếu chỉ phân theo WEB/STORE mà bỏ region, nhóm S/WEB 10% phản hồi ban đầu bị trộn với N/WEB 50%. Tỷ lệ WEB tổng sẽ che khoảng cách lớn giữa vùng.

Khi định nghĩa nhóm, phải cân bằng:

- **Đủ chi tiết** để nhìn thấy cơ chế thu thập khác nhau.
- **Đủ cỡ mẫu** để tránh ước lượng bất ổn.
- **Chỉ dùng biến được phép thu thập** và có giá trị nghiệp vụ.
- Tránh chia nhóm theo **kết quả chưa quan sát** hoặc biến bị chính quá trình chọn mẫu tác động mà không kiểm định.
- Có chính sách khi một nhóm hiếm, không có dữ liệu hoặc bị hạn chế truy cập.

### 8.2. Những kiểm tra bổ sung cho target thật

Một bài phân tích ứng dụng thường cần **không chỉ tỷ trọng nhóm**:

- Độ phủ tài khoản không dùng ứng dụng so với CRM/master.
- Sự khác nhau về tần suất mua, trạng thái hoạt động hoặc khả năng hoàn thành mẫu giữa respondent và nonrespondent.
- Có nhóm nào không được mời ngay từ đầu không?
- Độ dài khảo sát hoặc thiết bị có gây bỏ cuộc có hệ thống không?
- Nhân viên nhập liệu có thể dùng cùng một câu trả lời mặc định cho nhiều người không?
- Có respondent được phỏng vấn nhiều lần hay dùng nhiều tài khoản không?
- Các response missing field là thiếu từ nguồn hay bị masking/không cho truy cập?

**TVD nhỏ trên bốn nhóm không bảo đảm mẫu đại diện theo mọi đặc trưng**, và trọng số theo bốn nhóm cũng không giải quyết sai lệch không đo được.

## 9. Thu thập muộn, retry và lịch sử snapshot

### 9.1. Phân biệt ba loại chênh lệch

1. **Phản hồi muộn trong cửa sổ:** 300 S/WEB response đến lúc 11:30, trước đóng cửa sổ 11:45. Không được đưa chúng vào checkpoint 10:00.
2. **Retry kỹ thuật:** 10 dòng raw lặp, nhưng số canonical responders không đổi.
3. **Không phản hồi:** 4.200 đối tượng trong frame không có phản hồi đến 12:00. Họ không tự là 4.200 sự kiện bị mất do ETL.

Nếu producer hứa một danh sách `response_event_id` sẽ giao đủ và pipeline mất một số event trong danh sách đó, phải có **kiểm tra manifest completeness riêng** trên luồng phản hồi được gửi. Không gộp mức nonresponse của khảo sát với lỗi delivery của ingestion.

### 9.2. Một checkpoint không phải ảnh chụp “cuối cùng”

| Mốc | Được phép kết luận |
| --- | --- |
| Frame chốt 09:00 | Biết bốn nhóm eligible theo `frame-v1`. |
| Phản hồi sớm đến 09:40 | Có 5.500 respondent IDs canonical theo fixture. |
| Retry 09:50 | Raw tăng 10, canonical không đổi. |
| Đánh giá 10:00 | **PROVISIONAL**, S/WEB thiếu đại diện mạnh. |
| Phản hồi thêm 11:30 | S/WEB tăng từ 200 lên 500 unique respondents. |
| Đóng cửa sổ 11:45 | Ngừng nhận theo kế hoạch thu thập của fixture. |
| Đánh giá 12:00 | Tập phản hồi đã chốt theo cửa sổ; **vẫn có selection/nonresponse bias**. |

Không overwrite chỉ số 10:00 bằng số 12:00 mà không có version và `as_of`; nếu làm vậy sẽ không giải thích được vì sao một dashboard lúc 10:00 hiển thị 4,02% rồi đến 12:00 hiển thị 4,84%.

### 9.3. Phát hiện lọc bỏ có chủ đích hoặc ngoài ý muốn

Một hệ thống chỉ chạy:

~~~sql
-- Phép lọc sau có thể tạo bias trong phân tích missingness:
SELECT COUNT(*)
FROM raw_responses
WHERE contact_reference IS NOT NULL;
~~~

trên tập đã lọc sẽ **loại mất chính những record thiếu `contact_reference`**. Không dùng tỷ lệ thiếu tính từ tập `contact_reference IS NOT NULL` để kết luận trường này đạt 100%.

Tương tự, loại phản hồi ở channel STORE vì schema không khớp có thể làm **target share** của nhóm STORE biến mất, khiến kết luận trên WEB bị trình bày sai thành “toàn thị trường”.

### 9.4. Đổi quy tắc thu thập giữa các nhóm

Nếu form WEB yêu cầu điền `contact_reference` còn nhân viên STORE được bỏ qua, hai tỷ lệ thiếu đang đo **khác quy tắc**. Cần lưu:

- `form_version`, `app_version`, `schema_version`.
- Cờ trường `required/not_applicable/masked`.
- Cách chuẩn hóa NULL, blank và placeholder.
- Quy tắc xác minh hoặc autofill.
- Thời điểm triển khai theo region/channel.

Một tỷ lệ cao ở S/WEB cũng có thể do **schema khác**, không chỉ thiếu phản hồi. Độ đại diện và measurement consistency phải được kiểm tra đồng thời.

## 10. Java 17+: chấm điểm đại diện trước khi công bố

Ví dụ Java sau dùng thư viện chuẩn, tính **observed missing-rate**, **TVD**, **ước lượng post-strat** và trả gate minh họa. Input là bốn nhóm đã được SQL profiling từ **frame đáng tin và canonical response IDs**. Nó **không** tự suy rằng khách chưa phản hồi có cùng đặc điểm với người trả lời.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RepresentationQualityGate {
    enum Gate {
        PROVISIONAL,
        PASS_PROFILE_CHECK,
        REVIEW_REPRESENTATIVENESS,
        HOLD_NO_FRAME_OR_GROUP,
        BLOCK_INVALID_EVIDENCE
    }

    record Stratum(
        String region,
        String channel,
        long eligiblePopulation,
        long uniqueRespondents,
        long rawRows,
        long missingContact,
        boolean frameVerified
    ) {}

    record Result(
        Gate gate,
        long framePopulation,
        long respondents,
        BigDecimal observedMissingPct,
        BigDecimal postStratEstimatePct,
        BigDecimal tvdPp,
        String finding
    ) {}

    static BigDecimal ratio(long numerator, long denominator) {
        return BigDecimal.valueOf(numerator).divide(
            BigDecimal.valueOf(denominator),
            12, RoundingMode.HALF_UP
        );
    }

    static BigDecimal pct(BigDecimal fraction) {
        return fraction.multiply(new BigDecimal("100"))
            .setScale(2, RoundingMode.HALF_UP);
    }

    static Result invalid(String why) {
        return new Result(
            Gate.BLOCK_INVALID_EVIDENCE, 0, 0,
            null, null, null, why
        );
    }

    static Result evaluate(
        List<Stratum> rows,
        boolean collectionWindowClosed,
        BigDecimal tvdReviewThresholdPp
    ) {
        if (rows == null || rows.isEmpty()
                || tvdReviewThresholdPp == null
                || tvdReviewThresholdPp.signum() < 0) {
            return invalid("MISSING_PROFILE_OR_POLICY");
        }

        long totalFrame = 0;
        long totalRespondents = 0;
        long totalMissing = 0;
        boolean unverifiedFrame = false;
        boolean emptyStratum = false;
        Set<String> seen = new HashSet<>();

        for (Stratum s : rows) {
            if (s == null || s.region() == null
                    || s.channel() == null
                    || s.region().isBlank()
                    || s.channel().isBlank()
                    || !seen.add(s.region() + "|" + s.channel())
                    || s.eligiblePopulation() <= 0
                    || s.uniqueRespondents() < 0
                    || s.uniqueRespondents() > s.eligiblePopulation()
                    || s.rawRows() < s.uniqueRespondents()
                    || s.missingContact() < 0
                    || s.missingContact() > s.uniqueRespondents()) {
                return invalid("INVALID_COUNTS_OR_DUPLICATE_STRATUM");
            }

            totalFrame = Math.addExact(totalFrame, s.eligiblePopulation());
            totalRespondents = Math.addExact(
                totalRespondents, s.uniqueRespondents()
            );
            totalMissing = Math.addExact(
                totalMissing, s.missingContact()
            );
            if (!s.frameVerified()) unverifiedFrame = true;
            if (s.uniqueRespondents() == 0) emptyStratum = true;
        }

        if (totalRespondents == 0 || unverifiedFrame || emptyStratum) {
            return new Result(
                Gate.HOLD_NO_FRAME_OR_GROUP,
                totalFrame, totalRespondents,
                totalRespondents == 0
                    ? null : pct(ratio(totalMissing, totalRespondents)),
                null, null,
                "FRAME_OR_SOME_STRATA_NOT_OBSERVABLE"
            );
        }

        BigDecimal tvdFraction = BigDecimal.ZERO;
        BigDecimal adjustedRate = BigDecimal.ZERO;
        for (Stratum s : rows) {
            BigDecimal targetShare = ratio(
                s.eligiblePopulation(), totalFrame
            );
            BigDecimal sampleShare = ratio(
                s.uniqueRespondents(), totalRespondents
            );
            BigDecimal withinMissing = ratio(
                s.missingContact(), s.uniqueRespondents()
            );
            tvdFraction = tvdFraction.add(
                targetShare.subtract(sampleShare).abs()
            );
            adjustedRate = adjustedRate.add(
                targetShare.multiply(withinMissing)
            );
        }

        BigDecimal observedPct = pct(
            ratio(totalMissing, totalRespondents)
        );
        BigDecimal tvdPp = tvdFraction
            .multiply(new BigDecimal("50"))
            .setScale(2, RoundingMode.HALF_UP);
        BigDecimal adjustedPct = pct(adjustedRate);

        // Provisional checkpoint chưa cho phép kết luận mẫu cuối.
        if (!collectionWindowClosed) {
            return new Result(
                Gate.PROVISIONAL, totalFrame, totalRespondents,
                observedPct, adjustedPct, tvdPp,
                "COLLECTION_WINDOW_NOT_CLOSED"
            );
        }
        if (tvdPp.compareTo(tvdReviewThresholdPp) > 0) {
            return new Result(
                Gate.REVIEW_REPRESENTATIVENESS,
                totalFrame, totalRespondents,
                observedPct, adjustedPct, tvdPp,
                "SAMPLE_MIX_DIFFERS_FROM_TARGET"
            );
        }
        return new Result(
            Gate.PASS_PROFILE_CHECK,
            totalFrame, totalRespondents,
            observedPct, adjustedPct, tvdPp,
            "MEASURED_STRATA_WITHIN_MONITORING_BAND_ONLY"
        );
    }

    public static void main(String[] args) {
        List<Stratum> atTen = List.of(
            new Stratum("N","WEB",4000,2000,2007,100,true),
            new Stratum("N","STORE",1000,900,900,9,true),
            new Stratum("S","WEB",2000,200,200,40,true),
            new Stratum("S","STORE",3000,2400,2403,72,true)
        );
        List<Stratum> atTwelve = List.of(
            new Stratum("N","WEB",4000,2000,2007,100,true),
            new Stratum("N","STORE",1000,900,900,9,true),
            new Stratum("S","WEB",2000,500,500,100,true),
            new Stratum("S","STORE",3000,2400,2403,72,true)
        );

        BigDecimal reviewAt = new BigDecimal("10.00");
        System.out.println(evaluate(atTen, false, reviewAt));
        // PROVISIONAL: n=5500, observed=4.02%, adjusted=7.00%, TVD=20.00pp

        System.out.println(evaluate(atTwelve, true, reviewAt));
        // REVIEW_REPRESENTATIVENESS:
        // n=5800, observed=4.84%, adjusted=7.00%, TVD=16.90pp
    }
}
~~~

**Giới hạn của Java mẫu:**

- `frameVerified=true` giả định đã có bằng chứng frame độc lập, đầy đủ theo population mong muốn và đúng thời điểm.
- `uniqueRespondents` phải có quy trình kiểm tra ID/version/retry khác payload riêng.
- **PASS_PROFILE_CHECK** chỉ nói **các nhóm đang đo** không vượt ngưỡng giám sát; **không** chứng minh mẫu không lệch theo biến chưa đo hoặc phù hợp để suy rộng.
- Kết quả post-strat dựa trên giả định **within-stratum response comparability**, **không phải tỷ lệ được xác minh**.
- Demo chưa phân loại nguồn không phản hồi, hồ sơ bị loại do consent, frame revision, sampling probability, bootstrap hoặc ước lượng bất định.
- `Math.addExact` có thể ném lỗi nếu tổng vượt phạm vi `long`; production cần quản trị loại số và exception handling.

Bất kỳ hệ thống dùng điểm/weight để đưa ra quyết định tài chính, quyền truy cập hoặc định danh cá nhân đều cần đánh giá và phê duyệt chuyên trách. Bài này cung cấp **một bộ gate về chất lượng phép đo**, không phải mô hình ra quyết định về con người.

## 11. Quality gate và quy tắc phát hành báo cáo

### 11.1. Ba cấp trạng thái cần tách

| Cấp | Đầu vào | Kết luận |
| --- | --- | --- |
| **Data ingestion gate** | Event ID, retry, checksum, manifest các response producer đã gửi | Phản hồi được nhận và lưu đúng, không mất/nhân sai. |
| **Collection process gate** | Cửa sổ thu thập, invitations, contact attempts, nonresponse | Mức phản hồi và thời điểm đã được xác minh. |
| **Representativeness gate** | Frame target, strata, distribution gaps, nonresponse mechanism | Mẫu có thể dùng để mô tả target ở phạm vi nào, với caveat nào. |

Một ingestion gate PASS không thay representativeness gate. Ví dụ có thể thu thập **đủ 5.800 response events mà producer đã phát**, nhưng vẫn không đại diện cho **10.000 eligible invitees**.

### 11.2. Chính sách cho hai checkpoint của fixture

| Checkpoint | Evidence | Quyết định minh họa |
| --- | --- | --- |
| **10:00** | Frame chốt, 5.500 respondents, TVD 20 pp, cửa sổ còn mở | **PROVISIONAL**; chỉ báo cáo tạm kèm as-of và giới hạn. |
| **12:00** | Cửa sổ đóng, 5.800 respondents, TVD 16,90 pp, S/WEB mới 25% observation | **REVIEW_REPRESENTATIVENESS**; không công bố tỷ lệ quan sát như tỷ lệ toàn population mà không giải thích. |
| Không có frame độc lập | Không biết target share | **HOLD**; không thể đo độ đại diện. |
| Một stratum target không có response | Không tính được within-stratum rate | **HOLD / bổ sung mẫu**, không đoán 0%. |
| Có duplicate ID với payload mâu thuẫn | Không biết số canonical đúng | **BLOCK** bản đo cho đến khi giải quyết. |
| Đo đúng tỷ trọng frame trên vài biến nhưng chưa kiểm tra nonresponse bias | Có thể còn sai lệch ẩn | **PASS kiểm tra tỷ trọng** (nếu policy cho phép), không phải PASS suy luận toàn dân số. |

Với báo cáo chỉ mô tả **5.800 người phản hồi**, có thể cho phép công bố **observed missing-rate 4,84%** với nhãn rõ ràng sau các data-quality checks. Với báo cáo tuyên bố **“tỷ lệ thiếu trên tất cả 10.000 người được mời”**, không được dùng 4,84% như sự thật; **7,00% cũng chỉ là ước lượng có giả định**. Consumer phải chấp thuận thiết kế suy luận, mức bất định và hạn chế áp dụng.

### 11.3. Luồng xử lý có kiểm soát

~~~mermaid
flowchart TD
    A["Target population + eligibility contract"] --> B["Frame độc lập + strata + version"]
    C["Raw intake + timestamps + event IDs"] --> D["Validate / dedupe / quarantine"]
    B --> E["Phân tích frame vs observed as-of"]
    D --> E
    E --> F["Coverage, share gaps, TVD, missingness"]
    F --> G{"Quality / representativeness gate"}
    G -->|PASS profile| H["Report có phạm vi và giới hạn rõ"]
    G -->|PROVISIONAL| I["Theo dõi tới lúc đóng cửa sổ"]
    G -->|REVIEW| J["Follow-up nhóm thiếu / independent audit"]
    G -->|HOLD/BLOCK| K["Sửa frame / contract / intake"]
    J --> L["Recompute với snapshot version mới"]
    I --> L
    K --> L
    L --> E
    E --> M["Metrics + evidence + lineage + audit"]
~~~

## 12. Giám sát liên tục và cảnh báo có thể hành động

### 12.1. Metric theo group và toàn kỳ

| Metric | Mẫu số / định nghĩa | Cảnh báo giải thích |
| --- | --- | --- |
| `frame_eligible_count` | Theo target strata × frame version | Khung biến động bất thường, cần kiểm tra source. |
| `observed_unique_responses` | Response ID unique sau dedupe | Quy mô mẫu tại từng `as_of`. |
| `raw_rows / duplicate_rows` | Dòng intake và bản retry xác minh | Phát hiện duplicate amplification. |
| `response_observation_rate_pct` | Observed unique / eligible frame | Độ quan sát; **không tự là ETL completeness**. |
| `target_share_pct` | Eligible group / tổng eligible | Mục tiêu tỷ trọng từ khung độc lập. |
| `sample_share_pct` | Unique group / tổng unique | Cơ cấu mẫu thu thập. |
| `share_gap_pp` | Sample share − frame share | Nhóm thiếu/thừa đại diện. |
| `representation_ratio` | Sample share / frame share | So mức độ đại diện tương đối. |
| `TVD_pp` | Nửa tổng chênh tuyệt đối của shares | Khoảng cách tổng theo strata. |
| `observed_missing_pct` | Missing / unique respondents eligible | Chất lượng trong mẫu, không phải toàn frame. |
| `post_strat_estimate_pct` | Tổng frame share × within missing rate | Ước lượng có giả định, cần nhãn. |
| `weight_max / weight_ess` | Phân tán trọng số calibration | Phát hiện ước lượng nhạy với nhóm ít quan sát. |
| `frame_coverage_gap` | Đối tượng target không có trong frame, nếu có nguồn độc lập | Đo undercoverage bên ngoài khung. |
| `late_response_count` | Responses sau checkpoint nhưng trong/ngoài cửa sổ | Tách temporal bias khỏi lỗi thu thập. |
| `quarantined_response_count` | ID thiếu/xung đột hoặc vi phạm schema | Đừng bỏ khỏi denominator mà không báo. |
| `nonresponse_followup_rate` | Respondents bổ sung / nhóm được follow-up hợp lệ | Đánh giá tác động khắc phục. |

Metric cần gắn `business_date`, `as_of`, `frame_version`, `response_schema_version` và `rule_version`. Không so TVD của hai ngày sử dụng **khác định nghĩa frame/strata** rồi gọi đó là drift thật nếu chưa chuẩn hóa.

### 12.2. Cảnh báo ví dụ sau đóng cửa sổ

~~~text
DATA_QUALITY / REPRESENTATIVENESS
frame_date=2026-12-09
as_of=2026-12-10T12:00:00+07:00
frame_version=frame-v1
collection_state=COLLECTION_WINDOW_CLOSED
frame_population=10000
observed_unique=5800
raw_rows=5810
retry_extra_rows=10
observation_rate_pct=58.00
observed_contact_missing_pct=4.84
post_strat_contact_missing_estimate_pct=7.00
estimate_assumption=WITHIN_STRATUM_RESPONSE_COMPARABILITY
tvd_pp=16.90
largest_underrepresented_group=S/WEB
s_web_target_share_pct=20.00
s_web_sample_share_pct=8.62
s_web_observation_rate_pct=25.00
gate=REVIEW_REPRESENTATIVENESS
next_action=follow_up_nonrespondents_and_validate_frame_coverage
~~~

Đây là **fixture học tập**, không phải báo cáo số liệu của người dùng hay một doanh nghiệp thật. Ở production cần định nghĩa quyền truy cập, bảo mật và không đưa thông tin cá nhân từng người vào nhãn metric.

## 13. Điều tra và khắc phục sai lệch do thu thập

Một quy trình có trách nhiệm:

1. **Xác nhận mục tiêu suy luận:** tập được mời, mọi khách hay một phân khúc? Báo cáo có đang tuyên bố quá rộng không?
2. **Kiểm tra khung:** cùng business date, tenant, nhóm và version, số eligible độc lập, group uniqueness, nhóm không có cơ hội được mời.
3. **Kiểm tra cơ chế thu thập:** WEB/STORE có cùng mức tiếp cận, thiết bị, lịch hoạt động, nhân viên và khuyến khích trả lời?
4. **Kiểm tra xử lý intake:** raw, ID unique, retry, conflicting payload, các bản bị quarantine và trường bị mask.
5. **So snapshot đúng thời gian:** trước/sau close, response arrives late, event time và ingestion time.
6. **Profile theo strata:** target share, sample share, observation rate, within-stratum missingness, weight dispersion.
7. **Tìm bằng chứng về nonrespondents:** dùng biến trong frame hoặc follow-up một mẫu độc lập theo phê duyệt.
8. **Khắc phục thu thập:** điều chỉnh kênh tiếp cận, hỗ trợ nhóm ít phản hồi, sửa form, logic lọc và mapping; không ép phản hồi giả.
9. **Đánh giá lại:** lập snapshot mới, tính lại metrics, xem TVD và kết quả ước lượng, ghi tác động của giải pháp.
10. **Công bố minh bạch:** nêu rõ sample, frame, giả định điều chỉnh và những người không được đại diện.
11. **Duy trì giám sát:** cohort, seasonality, thay đổi cơ cấu và hậu quả đối với quyết định consumer.

Nếu khung bỏ hoàn toàn một nhóm mà target cần, **cân trọng số trên các nhóm còn lại không thể bổ sung thông tin của nhóm chưa từng quan sát**. Cần mở rộng frame/thiết kế thu thập hoặc giới hạn phạm vi kết luận.

### 13.1. Không “sửa số” để vượt quality gate

Những thao tác có rủi ro:

- Đặt `eligible_population=observed_unique` để có tỷ lệ quan sát 100%.
- Bỏ các nhóm không có response khỏi frame.
- Loại respondent thiếu field trước khi tính tỷ lệ missing.
- Gộp nhiều người theo cùng số điện thoại/email để giảm denominator.
- Dedupe bản cập nhật hợp lệ như retry không có version.
- Chọn trọng số thật lớn cho nhóm nhỏ mà không đánh giá biến động/ESS.
- Coi tỷ lệ chuẩn hóa 7,00% là ground truth, bỏ mọi caveat.
- Sử dụng dữ liệu đến lúc 12:00 để thay thế bằng chứng ở checkpoint 10:00.
- So sánh hai kỳ có target khác nhau nhưng không chốt lại frame.

Mục tiêu của DATA_QUALITY là **tăng độ đáng tin của kết luận**, không phải tạo dashboard có các con số trông đạt chuẩn.

## 14. Liên hệ sáu chiều chất lượng dữ liệu

| Chiều | Kiểm soát liên quan khi đánh giá độ đại diện |
| --- | --- |
| **Completeness** | Có đủ frame, đúng danh sách đối tượng eligible, và đủ dữ liệu đã được producer cam kết gửi? |
| **Validity** | Region/channel, ID, ngày hiệu lực, pattern của contact reference và trạng thái phản hồi có hợp lệ? |
| **Accuracy** | Frame có phản ánh target thật, phép đo trường có đúng nguồn có thẩm quyền, kết luận suy rộng có căn cứ? |
| **Consistency** | WEB và STORE có cùng định nghĩa trường, cùng cách đếm, phiên bản và time window? |
| **Uniqueness** | Một người/response có bị đếm nhiều lần do retry hay identity resolution sai? |
| **Timeliness** | Frame đã chốt, phản hồi đến muộn, snapshot công bố có đúng hạn và giữ lịch sử as-of? |

Một dataset có **0 NULL, 0 duplicate, 100% schema validity** vẫn có thể không đại diện cho target nếu chỉ thu từ nhóm dễ tiếp cận. Ngược lại, phát hiện representation gap không có nghĩa các bản ghi quan sát đều sai.

**Representativeness** là một thuộc tính của **mẫu so với mục tiêu phân tích**, không phải một phép kiểm tra định dạng trên từng dòng.

## 15. Bài tập thực hành

Dùng các bảng `population_frame`, `collection_specs`, `raw_responses` và view `response_snapshots`, `representation_profile`:

1. **Khái niệm:** phân biệt target population, sampling frame và observed sample. Vì sao frame hoàn chỉnh trong CRM chưa chắc bao phủ mọi khách hàng cần nghiên cứu?
2. **Data completeness:** vì sao 5.500 phản hồi trên 10.000 khách được mời không chứng minh ETL làm mất 4.500 event?
3. **Grain:** với 10 retry, vì sao raw_rows 5.510 không phải 5.510 respondent IDs duy nhất? Nếu một phản hồi sửa câu trả lời hợp lệ, có được khử theo cùng respondent ID không?
4. **Khung target:** tính tỷ trọng bốn nhóm trên 10.000 eligible units.
5. **Mẫu 10:00:** tính 5.500 unique respondents, 221 missing contact, observed missing-rate và tỷ trọng S/WEB.
6. **Mẫu 12:00:** tính 5.800 unique respondents, 281 missing contact. Vì sao observed missing-rate tăng dù số người phản hồi tăng?
7. **Coverage vs representation:** tính observation rate của N/STORE (900/1.000) và S/WEB (200/2.000 rồi 500/2.000). Hai tỷ lệ có cùng ý nghĩa như `manifest_coverage` không?
8. **Share gap:** tính chênh lệch điểm phần trăm giữa S/WEB và frame tại 10:00 và 12:00.
9. **TVD:** dùng công thức `0.5 × sum(abs(sample_share − frame_share))`, xác nhận 20,00 pp và khoảng 16,90 pp.
10. **Tỷ lệ trong nhóm:** tính 100/2.000, 9/900, 40/200 và 72/2.400; nhóm nào có missing-rate cao nhất?
11. **Post-stratification:** tính \(0,4 \times 5\% + 0,1 \times 1\% + 0,2 \times 20\% + 0,3 \times 3\%\). Vì sao **7,00% không phải sự thật đã được xác minh**?
12. **Weight:** tính `calibration_weight` S/WEB ở hai checkpoint và giải thích vì sao trọng số lớn làm ước lượng nhạy hơn.
13. **Nhóm không phản hồi:** giả định S/WEB không có một respondent nào. Có thể tiếp tục tính `within_missing_rate` và post-strat estimate bằng cách gán 0% không?
14. **Nonresponse bias:** nếu những người thiếu contact ID càng ít muốn trả lời trong mỗi nhóm, post-strat theo bốn strata có sửa hoàn toàn bias không?
15. **Lệch thời gian:** vì sao 300 S/WEB late responses không được tính trong snapshot 10:00? Kết quả sau đóng cửa sổ có chứng minh representative không?
16. **Mix shift:** cùng missing-rate trong từng nhóm, tại sao observed missing-rate toàn mẫu có thể tăng từ 4,02% lên 4,84%?
17. **Measurement bias:** nếu STORE tự điền một giá trị placeholder, còn WEB lưu NULL, làm sao so missing-rate công bằng?
18. **Java:** chạy `RepresentationQualityGate` với hai checkpoint và trường hợp frame chưa xác minh; so PROVISIONAL, REVIEW và HOLD.
19. **Thiết kế giám sát:** đề xuất alert khi TVD vượt ngưỡng, nhóm trọng yếu dưới observation rate, frame bị thiếu hoặc dữ liệu bị trùng.
20. **Kiểm chứng độc lập:** thiết kế một follow-up survey nhỏ ngẫu nhiên trong nonrespondents để kiểm tra giả định within-stratum comparability.
21. **Ethics/privacy:** làm thế nào báo độ đại diện theo region/channel mà không làm lộ dữ liệu cá nhân hoặc tạo ngưỡng phân biệt đối xử không được phê duyệt?
22. **Consumer contract:** soạn hai câu mô tả đúng phạm vi của `observed_missing_pct` và `post_strat_missing_estimate_pct` để đưa vào báo cáo.

### Đáp án kiểm tra nhanh

- Khung có **10.000 đối tượng eligible**, tỷ trọng **N/WEB 40%**, **N/STORE 10%**, **S/WEB 20%**, **S/STORE 30%**.
- **10:00:** **5.510 raw**, **5.500 unique**, **10 retry**, **221 contact thiếu** → **221/5.500 ≈ 4,02%**; TVD **20,00 pp**.
- **12:00:** **5.810 raw**, **5.800 unique**, **10 retry**, **281 contact thiếu** → **281/5.800 ≈ 4,84%**; TVD **16,90 pp**.
- S/WEB có **200/2.000 = 10%** observation tại 10:00, **500/2.000 = 25%** tại 12:00; target share 20%, sample share lần lượt **3,64%** và **8,62%**.
- Missing-rate theo nhóm: N/WEB **5%**, N/STORE **1%**, S/WEB **20%**, S/STORE **3%**, không đổi giữa hai checkpoint.
- **Post-strat estimate = 7,00%** ở cả hai mốc, **chỉ có ý nghĩa khi** khung đúng và giả định về người phản hồi/không phản hồi trong mỗi nhóm đủ tin cậy.
- Trọng số S/WEB **5,50** tại 10:00 và **2,32** tại 12:00; `n_eff` chẩn đoán gần **3.043** và **4.794**.
- **PROVISIONAL** ở 10:00 vì chưa đóng cửa sổ; **REVIEW_REPRESENTATIVENESS** ở 12:00 vì TVD còn lớn hơn ngưỡng minh họa 10 pp.
- **Không phản hồi khảo sát** khác với **event bị mất do ingestion**; phải có hợp đồng/manifest mới có thể kết luận completeness của nguồn.
- Số **4,84%** chỉ mô tả người đã phản hồi; số **7,00%** là ước lượng chuẩn hóa theo tỷ trọng khung, **không** là tỷ lệ toàn population đã được xác minh.

## Ghi nhớ

**Đánh giá độ đại diện phải bắt đầu từ câu hỏi “dữ liệu này đại diện cho ai?”** Phân biệt **target population, frame độc lập, observed unique sample và những người không được quan sát**; không biến nonresponse thành lỗi ingest hoặc dùng raw retry làm quy mô mẫu. So **tỷ trọng theo strata**, **observation rate**, **TVD**, **missing-rate trong nhóm**, và đánh dấu rõ **as_of/collection status**. Post-stratification có thể giảm lệch cơ cấu khi giả định phù hợp, nhưng **không chứng minh giá trị thật của nhóm không phản hồi và không tự khử mọi bias**. Kết hợp PostgreSQL, Java 17, profiling, giám sát, quality gate, follow-up độc lập và audit để công bố kết luận đúng phạm vi, không phóng đại mức độ tin cậy của dữ liệu.
