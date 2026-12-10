# Thiết kế chỉ số từ mục tiêu và chiều chất lượng

Một hệ thống có thể báo cáo “99% dữ liệu tốt” nhưng vẫn không trả lời được câu hỏi quan trọng: **dữ liệu nào, tốt theo tiêu chí nào, phục vụ mục tiêu nghiệp vụ nào và 1% còn lại gây hậu quả gì?** Trong **DATA_QUALITY**, mô hình đo lường phải bắt đầu từ quyết định hoặc rủi ro của người sử dụng dữ liệu, sau đó xác định các **chiều chất lượng**, quy tắc, tập bản ghi đủ điều kiện và công thức đo có thể kiểm chứng.

Bài học thuộc chương **Mô hình đo lường** hướng dẫn chuyển mục tiêu thành bộ chỉ số cho **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Người học sẽ thiết kế định nghĩa chỉ số, thực hành SQL/Java, xử lý trường hợp không thể đánh giá, đọc kết quả và đặt cơ chế giám sát pipeline.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Đi từ **mục tiêu sử dụng dữ liệu** đến các rủi ro, chiều chất lượng và phép đo cụ thể.
2. Phân biệt **mục tiêu nghiệp vụ**, **quy tắc kiểm tra**, **chỉ số chất lượng**, **ngưỡng cảnh báo** và **hành động khắc phục**.
3. Viết một **hợp đồng chỉ số (metric contract)** có đối tượng, tử số, mẫu số, đơn vị, cửa sổ thời gian, nguồn chứng cứ và cách xử lý trường hợp thiếu dữ liệu.
4. Tính tỷ lệ cho sáu chiều chất lượng mà không gộp nhầm các mẫu số hoặc đánh đồng “chưa xác minh” với “sai”.
5. Xây ví dụ tổng hợp bằng PostgreSQL/Java, trình bày kết quả theo nhóm và nhận diện rủi ro trong cách đo.

## 2. Thiết kế từ mục tiêu, không bắt đầu bằng công thức

Giả sử một nền tảng thương mại điện tử muốn **đối soát các đơn hàng đã thanh toán trong vòng một giờ sau khi phát sinh**. Đội vận hành cần biết đơn nào đủ thông tin để đối soát, đơn nào cần xác minh và liệu dữ liệu có đến đủ sớm để xử lý trong ca.

Quy trình suy luận:

~~~mermaid
flowchart TD
    A["Mục tiêu nghiệp vụ: đối soát đơn PAID đúng hạn"] --> B["Rủi ro: thiếu đơn, lệch tiền, sai trạng thái, trùng đơn, đến muộn"]
    B --> C["Chiều chất lượng và câu hỏi đo"]
    C --> D["Quy tắc kiểm tra + nguồn chứng cứ"]
    D --> E["Tập áp dụng, tử số, mẫu số, thời gian"]
    E --> F["Chỉ số + độ phủ + cỡ mẫu"]
    F --> G["Ngưỡng, phân nhóm, cảnh báo"]
    G --> H["Điều tra, sửa dữ liệu, đo lại"]
~~~

Ví dụ chuyển đổi:

| Mục tiêu / rủi ro | Chiều chất lượng | Câu hỏi đo | Kiểm tra khả thi |
|---|---|---|---|
| Không thể liên hệ người mua để xử lý sự cố | **Đầy đủ** (*completeness*) | Đơn cần đối soát có mã khách hàng không? | \`customer_id\` không NULL/không rỗng |
| Hệ thống nhận số tiền vô lý | **Hợp lệ** (*validity*) | Giá trị tiền có nằm trong miền cho phép không? | \`amount_vnd >= 0\`, đúng đơn vị |
| Chuyển nhầm tiền vì ghi sai số tiền thực trả | **Chính xác** (*accuracy*) | Số tiền ghi nhận có khớp chứng từ tin cậy không? | So sánh với số tiền đã xác minh theo giao dịch |
| Báo cáo đơn PAID nhưng dịch vụ thanh toán báo FAILED | **Nhất quán** (*consistency*) | Hai nguồn có đồng thuận về trạng thái tại cùng mốc không? | So sánh trạng thái của hai nguồn đã căn chỉnh thời gian |
| Một giao dịch bị xử lý hai lần | **Duy nhất** (*uniqueness*) | Có nhiều dòng cùng khóa đơn trong phạm vi quy định không? | Đếm tần suất \`order_id\` |
| Đơn không kịp vào kỳ đối soát | **Kịp thời** (*timeliness*) | Độ trễ nạp dữ liệu có đạt yêu cầu không? | \`ingested_at - event_at <= 15 phút\` |

**Một mục tiêu có thể cần nhiều chiều; một chiều có thể cần nhiều chỉ số.** Ví dụ completeness của \`customer_id\` không chứng minh toàn bộ đơn hàng được nạp đủ. Muốn đo số **đơn bị thất lạc**, cần thêm nguồn độc lập cho biết phải có bao nhiêu đơn, chẳng hạn nhật ký giao dịch có độ tin cậy được xác nhận.

## 3. Phân biệt năm thành phần của một mô hình đo

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Mục tiêu** | Điều gì phải hoạt động tốt, vì sao? | Đối soát đơn đã thanh toán kịp thời |
| **Quy tắc** (*rule*) | Một bản ghi/giá trị phải thỏa điều kiện nào? | \`amount_vnd >= 0\` |
| **Kết quả kiểm tra** (*check result*) | Bản ghi cụ thể đạt, không đạt hay chưa thể kết luận? | R3: \`FAIL\` vì tiền âm |
| **Chỉ số** (*metric*) | Tình trạng chung của một tập bản ghi ra sao? | 6/7 số tiền hiện diện đạt quy tắc, bằng 85,71% |
| **Ngưỡng và hành động** | Khi nào cần cảnh báo, ai xử lý? | Nếu dưới mục tiêu theo từng cửa sổ đủ mẫu thì thông báo cho chủ dữ liệu |

Không nhầm **business KPI** (ví dụ tỷ lệ đơn đối soát thành công) với **data-quality KPI** (ví dụ tỷ lệ đơn có số tiền hợp lệ). Chất lượng dữ liệu tốt hỗ trợ kết quả kinh doanh nhưng **không bảo đảm** toàn bộ kết quả kinh doanh sẽ tốt; nghiệp vụ còn phụ thuộc quy trình, đối tác và hệ thống khác.

Cũng không nên coi mỗi quy tắc như một chỉ số tổng quan độc lập duy nhất: một khách hàng có thể có ba trường bắt buộc; cần quyết định đo **tỷ lệ ô đầy đủ**, **tỷ lệ bản ghi đủ tất cả trường** hay **tỷ lệ khách hàng có thể liên hệ**. Ba đại lượng này có mẫu số và ý nghĩa khác nhau.

## 4. Hợp đồng chỉ số: định nghĩa đủ để hai đội tính cùng một kết quả

Trước khi triển khai SQL hoặc Java, hãy lập một **metric contract**. Với chỉ số “Tỷ lệ đơn PAID có mã khách hàng”:

| Thành phần hợp đồng | Định nghĩa minh họa |
|---|---|
| **metric_id / name** | \`dq.paid_order.customer_id_completeness.v1\` |
| **Business goal** | Có đủ thông tin xác định khách hàng khi đối soát |
| **Dimension** | Completeness |
| **Owner / consumer** | Đội dữ liệu vận hành / nhóm đối soát |
| **Entity / grain** | Một **dòng sự kiện đơn hàng** trong tập nhận của pipeline |
| **Population / eligibility** | Dòng có \`order_status = 'PAID'\`, \`event_at\` thuộc cửa sổ và đã hiển thị trước \`evaluated_at\` |
| **Rule / pass condition** | \`customer_id IS NOT NULL\` và \`BTRIM(customer_id) <> ''\` |
| **Numerator** | Số dòng đủ điều kiện **đạt** quy tắc |
| **Denominator** | Tổng số dòng đủ điều kiện phải có \`customer_id\` |
| **Unit** | Phần trăm, kèm số **passed / eligible** |
| **Time context** | \`event_at\`; ngày nghiệp vụ \`Asia/Ho_Chi_Minh\`; cửa sổ **[start, end)**; snapshot lúc \`evaluated_at\` |
| **Missing / unknown / N/A** | Thiếu \`customer_id\` là **FAIL**. Dòng không thuộc tập áp dụng là **NOT_APPLICABLE**, không tính vào tỷ lệ |
| **Evidence & version** | Phiên bản nguồn, phiên bản quy tắc, \`run_id\`, mốc chốt |
| **Target / response** | Mục tiêu do chủ dữ liệu thống nhất; điều tra nhóm lỗi và pipeline khi vượt ngưỡng |

Những câu hỏi bắt buộc khi viết hợp đồng:

- **Đơn vị quan sát:** một ô, một dòng vật lý, một đối tượng nghiệp vụ hay một cặp bản ghi giữa hai hệ thống?
- **Tập áp dụng:** tất cả dữ liệu hay chỉ đơn thanh toán? Bản ghi có trạng thái khác hoặc chưa đến thời điểm chốt sẽ được xử lý thế nào?
- **Quy tắc và chứng cứ:** cần kiểm tra định dạng, miền giá trị, hoặc phải có nguồn xác minh độc lập?
- **Trạng thái kết quả:** khi không có tham chiếu, nên là UNKNOWN hay FAIL? Khi điều kiện không áp dụng, nên là NOT_APPLICABLE?
- **Cửa sổ và phiên bản:** cùng một truy vấn có cho cùng kết quả sau khi backfill hoặc cập nhật quy tắc không?
- **Ngưỡng:** cảnh báo dựa trên tỷ lệ, số lỗi tuyệt đối, mức độ nghiêm trọng hay kết hợp? Có yêu cầu cỡ mẫu tối thiểu?

Hợp đồng cần gắn **phiên bản**. Khi thay đổi mẫu số hoặc ngữ nghĩa kiểm tra, cần phát hành phiên bản mới và ghi chú khả năng so sánh lịch sử.

## 5. Công thức: kiểm tra từng bản ghi trước khi tổng hợp

Với một chỉ số tỷ lệ đạt, đặt:

- \(N_\text{pass}\): số đơn vị đo đạt điều kiện.
- \(N_\text{fail}\): số đơn vị đo không đạt điều kiện.
- \(N_\text{unknown}\): số đơn vị chưa đủ chứng cứ để kết luận.
- \(N_\text{na}\): số đơn vị không áp dụng phép kiểm tra.

Một quy ước hữu ích là:

\[
\text{Pass rate} =
\frac{N_\text{pass}}
{N_\text{pass}+N_\text{fail}}\times100\%
\]

\[
\text{Evaluation coverage} =
\frac{N_\text{pass}+N_\text{fail}}
{N_\text{pass}+N_\text{fail}+N_\text{unknown}}\times100\%
\]

**NOT_APPLICABLE** bị loại khỏi cả hai mẫu số trên. Nếu chưa có đơn vị áp dụng (mẫu số = 0), ghi **N/A / chưa đủ dữ liệu**, không mặc định 100% hay 0%.

Quy ước này không có nghĩa mọi chiều đều tính cùng mẫu số. Ví dụ:

- Với **đầy đủ** của một trường bắt buộc, trường thiếu là **FAIL**, nên mẫu số thường là tất cả bản ghi phải có trường đó.
- Với **hợp lệ** của một trường, bản ghi thiếu trường có thể là **UNKNOWN đối với phép kiểm tra giá trị**; lỗi thiếu đã được đo riêng bởi completeness. Một số tổ chức định nghĩa thêm tỷ lệ “vừa đủ vừa hợp lệ” trên tổng số bản ghi, phải đặt tên rõ.
- Với **chính xác**, nếu thiếu chứng từ chuẩn thì không thể kết luận đúng/sai: gắn **UNKNOWN** và báo độ phủ xác minh.
- Với **nhất quán**, nếu một trong hai nguồn chưa sẵn sàng hoặc lệch thời điểm, cần xác định rõ liệu thuộc **FAIL** theo quy tắc đồng bộ hay **UNKNOWN** đối với phép so sánh trạng thái.
- Với **duy nhất**, không được dùng “số khóa phân biệt / số dòng” và “tỷ lệ dòng thuộc nhóm khóa chỉ xuất hiện một lần” như thể hai phép đo giống nhau.
- Với **kịp thời**, thiếu timestamp hoặc đồng hồ chạy ngược cần trạng thái lỗi riêng; không tự động coi độ trễ âm là đạt SLA.

**Coverage thấp có thể che giấu tỷ lệ đạt cao.** Chẳng hạn, 98 trong 100 bản ghi đã xác minh đều chính xác nhưng còn 900 bản ghi không có nguồn đối chiếu: accuracy trên dữ liệu được xác minh là **98%**, còn độ phủ xác minh chỉ **10%**. Không được công bố “98% của toàn bộ dữ liệu là chính xác”.

## 6. Thiết kế bộ sáu chỉ số cho cùng một mục tiêu

Để thực hành, quy ước đánh giá các **dòng đơn đã thanh toán** trong ngày 09/12/2026 theo giờ Việt Nam, đã tiếp nhận trước mốc đánh giá 10/12/2026 02:00 +07. Đây là **một bộ chỉ số minh họa**, không phải định nghĩa phổ quát cho mọi mô hình đặt hàng.

| Chiều | Đơn vị đo | Điều kiện PASS | Điều kiện được chấm PASS/FAIL | Những trường hợp không thể chấm |
|---|---|---|---|---|
| Đầy đủ | Dòng PAID | \`customer_id\` có giá trị thực | Mọi dòng PAID trong phạm vi | Không áp dụng với dòng ngoài phạm vi |
| Hợp lệ | Dòng PAID có số tiền | \`amount_vnd >= 0\` | \`amount_vnd\` không NULL | NULL → UNKNOWN cho validity và FAIL cho completeness của số tiền, nếu có quy tắc bắt buộc |
| Chính xác | Dòng PAID có tiền được xác minh | Số tiền khớp \`verified_amount_vnd\` | Hai số tiền có mặt, nguồn xác minh đáng tin cậy, cùng thời điểm hiệu lực | Thiếu nguồn hoặc thiếu giá trị → UNKNOWN |
| Nhất quán | Dòng PAID có nguồn thanh toán cùng snapshot | Trạng thái đơn khớp \`payment_status\` theo quy tắc đối chiếu | Hai nguồn đã căn chỉnh và trạng thái tham chiếu hiện diện | Chưa nhận trạng thái từ nguồn thanh toán → UNKNOWN |
| Duy nhất | Dòng PAID có khóa | \`order_id\` xuất hiện đúng một lần trong tập áp dụng | Khóa hiện diện và phạm vi uniqueness đã xác định | Thiếu khóa → UNKNOWN cho phép đếm trùng, FAIL ở kiểm tra bắt buộc khóa riêng |
| Kịp thời | Dòng PAID có hai timestamp hợp lệ | \`0 <= ingested_at - event_at <= 15 phút\` | Có hai timestamp, thời gian nạp không trước thời gian sự kiện | Thiếu mốc hoặc đồng hồ không nhất quán → UNKNOWN, kèm lỗi timestamp riêng |

**Phạm vi duy nhất:** ở bài tập này, kiểm tra \`order_id\` **trong tập dòng PAID của cửa sổ đã chọn**. Nếu yêu cầu thực tế là \`order_id\` phải duy nhất **trên toàn hệ thống**, truy vấn phải mở rộng phạm vi so khớp ra toàn bộ lịch sử hoặc dùng sổ khóa toàn cục. Không được suy từ kết quả trong ngày rằng khóa là duy nhất toàn cục.

**Thời điểm tham chiếu:** bảng \`verified_amount_vnd\` và \`payment_status\` được giả định đã căn chỉnh với mốc nghiệp vụ của sự kiện. Trong sản xuất phải chỉ rõ giao dịch phiên bản nào, ngày hiệu lực, độ trễ đồng bộ và nguồn tin cậy; không tự động đối chiếu mọi sự kiện cũ với “giá trị mới nhất” hôm nay.

### 6.1. Tập dữ liệu mẫu và kết quả mong đợi

Mỗi dòng có mã riêng R1–R8, đại diện cho một dòng **vật lý** trong pipeline. Tất cả thời điểm sự kiện thuộc **09/12/2026**; cột “Trễ” là số phút từ \`event_at\` đến \`ingested_at\`. Các dòng đã có mặt trước mốc đánh giá.

| Dòng | order_id | customer_id | amount_vnd | verified_amount_vnd | order_status | payment_status | Trễ (phút) |
|---|---|---|---:|---:|---|---|---:|
| R1 | O1 | C1 | 100.000 | 100.000 | PAID | PAID | 2 |
| R2 | O2 | NULL | 200.000 | 200.000 | PAID | PAID | 3 |
| R3 | O3 | C3 | −50 | 50.000 | PAID | PAID | 2 |
| R4 | O4 | C4 | 40.000 | 40.000 | PAID | FAILED | 20 |
| R5 | O5 | C5 | 50.000 | NULL | PAID | NULL | 5 |
| R6 | O6 | C6 | 60.000 | 60.000 | PAID | PAID | 9 |
| R7 | O6 | C6 | 60.000 | 60.000 | PAID | PAID | 11 |
| R8 | O7 | C7 | 70.000 | 70.000 | CANCELLED | CANCELLED | 1 |

**R8 nằm ngoài tập áp dụng** vì chỉ số dành cho đơn PAID. Tập chính có 7 dòng vật lý: R1–R7.

| Chỉ số | Tử số | Mẫu số | Kết quả | Lý do không đạt / chưa chấm |
|---|---:|---:|---:|---|
| Completeness \`customer_id\` | 6 | 7 | **85,71%** | R2 thiếu |
| Validity \`amount_vnd\` | 6 | 7 | **85,71%** | R3 âm |
| Accuracy \`amount_vnd\` | 5 | 6 | **83,33%** | R3 sai số tiền; R5 chưa có chứng từ |
| Consistency trạng thái | 5 | 6 | **83,33%** | R4 khác nguồn; R5 chưa có tham chiếu |
| Uniqueness của dòng theo \`order_id\` | 5 | 7 | **71,43%** | Hai dòng R6/R7 cùng khóa O6 |
| Timeliness nạp trong 15 phút | 6 | 7 | **85,71%** | R4 trễ 20 phút |

Với uniqueness trong ví dụ, **cả R6 và R7 đều không đạt** vì cùng thuộc nhóm khóa có tần suất 2. Nếu KPI thay vào đó đo “số dòng dư phải loại khi khử trùng”, kết quả chỉ có **1 dòng dư** (7 dòng − 6 khóa khác nhau). **5/7** và **1 dòng dư** là hai cách đo khác nhau; chọn theo hành động muốn hỗ trợ.

**Không thể lấy trung bình đơn giản sáu tỷ lệ để kết luận “chất lượng dữ liệu chung”**: các phép đo có mẫu số và tác động nghiệp vụ khác nhau. Bộ chỉ số nên hiển thị từng chiều, độ phủ xác minh và số lỗi nghiêm trọng.

## 7. Thực hành PostgreSQL: chấm từng dòng rồi tính tỷ lệ

Ví dụ sau chạy trên PostgreSQL, dựng dữ liệu minh họa và trả về 6 chỉ số có **cặp số passed/eligible**. Dữ liệu thời gian sử dụng \`timestamptz\` với offset +07 và truy vấn dùng cửa sổ **[start, end)**.

~~~sql
WITH sample (
    row_id, order_id, customer_id, amount_vnd,
    verified_amount_vnd, order_status, payment_status,
    event_at, ingested_at
) AS (
    VALUES
        ('R1', 'O1', 'C1', 100000::numeric, 100000::numeric, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:00+07', TIMESTAMPTZ '2026-12-09 09:02+07'),
        ('R2', 'O2', NULL::text, 200000, 200000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:05+07', TIMESTAMPTZ '2026-12-09 09:08+07'),
        ('R3', 'O3', 'C3', -50, 50000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:10+07', TIMESTAMPTZ '2026-12-09 09:12+07'),
        ('R4', 'O4', 'C4', 40000, 40000, 'PAID', 'FAILED',
         TIMESTAMPTZ '2026-12-09 09:15+07', TIMESTAMPTZ '2026-12-09 09:35+07'),
        ('R5', 'O5', 'C5', 50000, NULL::numeric, 'PAID', NULL::text,
         TIMESTAMPTZ '2026-12-09 09:20+07', TIMESTAMPTZ '2026-12-09 09:25+07'),
        ('R6', 'O6', 'C6', 60000, 60000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:30+07', TIMESTAMPTZ '2026-12-09 09:39+07'),
        ('R7', 'O6', 'C6', 60000, 60000, 'PAID', 'PAID',
         TIMESTAMPTZ '2026-12-09 09:30+07', TIMESTAMPTZ '2026-12-09 09:41+07'),
        ('R8', 'O7', 'C7', 70000, 70000, 'CANCELLED', 'CANCELLED',
         TIMESTAMPTZ '2026-12-09 09:45+07', TIMESTAMPTZ '2026-12-09 09:46+07')
),
eligible AS (
    SELECT *
    FROM sample
    WHERE order_status = 'PAID'
      AND event_at >= TIMESTAMPTZ '2026-12-09 00:00+07'
      AND event_at <  TIMESTAMPTZ '2026-12-10 00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-12-10 02:00+07'
),
with_key_frequency AS (
    SELECT *,
        COUNT(*) OVER (PARTITION BY order_id) AS order_id_frequency
    FROM eligible
),
checks AS (
    SELECT
        NULLIF(BTRIM(customer_id), '') IS NOT NULL
            AS customer_present,

        CASE
            WHEN amount_vnd IS NULL THEN NULL
            ELSE amount_vnd >= 0
        END AS amount_valid,

        CASE
            WHEN amount_vnd IS NULL OR verified_amount_vnd IS NULL
                THEN NULL
            ELSE amount_vnd = verified_amount_vnd
        END AS amount_accurate,

        CASE
            WHEN payment_status IS NULL THEN NULL
            ELSE order_status = payment_status
        END AS status_consistent,

        CASE
            WHEN NULLIF(BTRIM(order_id), '') IS NULL THEN NULL
            ELSE order_id_frequency = 1
        END AS order_unique,

        CASE
            WHEN event_at IS NULL OR ingested_at IS NULL
                OR ingested_at < event_at THEN NULL
            ELSE ingested_at - event_at <= INTERVAL '15 minutes'
        END AS ingestion_timely
    FROM with_key_frequency
),
metrics AS (
    SELECT 'completeness.customer_id'::text AS metric,
        COUNT(*) FILTER (WHERE customer_present) AS passed,
        COUNT(*) AS eligible_count
    FROM checks

    UNION ALL
    SELECT 'validity.amount_vnd',
        COUNT(*) FILTER (WHERE amount_valid IS TRUE),
        COUNT(*) FILTER (WHERE amount_valid IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'accuracy.amount_vnd',
        COUNT(*) FILTER (WHERE amount_accurate IS TRUE),
        COUNT(*) FILTER (WHERE amount_accurate IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'consistency.status',
        COUNT(*) FILTER (WHERE status_consistent IS TRUE),
        COUNT(*) FILTER (WHERE status_consistent IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'uniqueness.order_id',
        COUNT(*) FILTER (WHERE order_unique IS TRUE),
        COUNT(*) FILTER (WHERE order_unique IS NOT NULL)
    FROM checks

    UNION ALL
    SELECT 'timeliness.ingestion_15m',
        COUNT(*) FILTER (WHERE ingestion_timely IS TRUE),
        COUNT(*) FILTER (WHERE ingestion_timely IS NOT NULL)
    FROM checks
)
SELECT
    metric,
    passed,
    eligible_count,
    ROUND(
        100.0 * passed / NULLIF(eligible_count, 0),
        2
    ) AS pass_rate_pct
FROM metrics
ORDER BY metric;
~~~

Kết quả mong đợi (sắp theo tên chỉ số):

| metric | passed | eligible_count | pass_rate_pct |
|---|---:|---:|---:|
| \`accuracy.amount_vnd\` | 5 | 6 | 83.33 |
| \`completeness.customer_id\` | 6 | 7 | 85.71 |
| \`consistency.status\` | 5 | 6 | 83.33 |
| \`timeliness.ingestion_15m\` | 6 | 7 | 85.71 |
| \`uniqueness.order_id\` | 5 | 7 | 71.43 |
| \`validity.amount_vnd\` | 6 | 7 | 85.71 |

Điểm thiết kế cần chú ý:

1. **Lọc tập áp dụng trước khi chấm** giúp các chiều nói về cùng mục tiêu nghiệp vụ. Những dòng ngoài phạm vi không tự động trở thành lỗi.
2. **\`CASE ... THEN NULL\`** giữ riêng nhóm chưa đủ chứng cứ với FAIL. PostgreSQL \`COUNT(*) FILTER (WHERE check IS NOT NULL)\` đếm cả TRUE lẫn FALSE, chỉ loại UNKNOWN.
3. **\`COUNT(*) OVER (PARTITION BY order_id)\`** xác định tần suất khóa **trong tập hiện tại**. Dữ liệu đủ điều kiện trùng mã khiến nhiều dòng không đạt uniqueness.
4. **\`NULLIF(eligible_count, 0)\`** ngăn phép chia cho 0: khi không có dòng đủ điều kiện, tỷ lệ thành NULL (N/A).
5. **Tổng mẫu số khác nhau là chủ đích**: không có nguồn xác minh thì accuracy không thể được chấm, trong khi completeness vẫn chấm được.
6. Dòng bị lỗi và số lượng UNKNOWN nên được xuất thêm vào bảng chi tiết kết quả trong pipeline, không chỉ giữ lại tỷ lệ tổng hợp.

**Giới hạn của ví dụ:** \`eligible\` đang dùng \`ingested_at\` để xác định các dòng đã nhìn thấy tại thời điểm chụp dữ liệu. Nếu bảng nguồn có UPDATE/DELETE, chỉ lọc \`ingested_at\` không đủ tái lập snapshot quá khứ; phải dùng nhật ký thay đổi, bảng phiên bản hoặc snapshot. Quy tắc consistency cũng phải đối chiếu hai nguồn ở **mốc thời gian phù hợp** trước khi khẳng định FAIL.

## 8. Thực hành Java 17: kiểu kết quả và bộ đếm chung cho từng chỉ số

Khi thực thi quy tắc trong Java, nên dùng một trạng thái rõ ràng cho mỗi đơn vị quan sát. **Không dùng \`false\` để đại diện đồng thời cho FAIL, UNKNOWN và NOT_APPLICABLE.**

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.Locale;
import java.util.OptionalDouble;

public final class QualityMetricExample {
    enum Outcome { PASS, FAIL, UNKNOWN, NOT_APPLICABLE }

    static final class Counter {
        long passed;
        long failed;
        long unknown;
        long notApplicable;

        void add(Outcome result) {
            switch (result) {
                case PASS -> passed++;
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
            }
        }

        long eligible() {
            return passed + failed;
        }

        OptionalDouble ratePct() {
            long count = eligible();
            return count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(100.0 * passed / count);
        }

        OptionalDouble coveragePct() {
            long count = eligible() + unknown;
            return count == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(100.0 * eligible() / count);
        }
    }

    static Outcome completeness(String requiredValue) {
        boolean present = requiredValue != null
            && !requiredValue.isBlank();
        return present ? Outcome.PASS : Outcome.FAIL;
    }

    static Outcome amountValidity(BigDecimal amount) {
        if (amount == null) return Outcome.UNKNOWN;
        return amount.signum() >= 0 ? Outcome.PASS : Outcome.FAIL;
    }

    static Outcome amountAccuracy(
            BigDecimal value, BigDecimal verified) {
        if (value == null || verified == null) {
            return Outcome.UNKNOWN;
        }
        // compareTo so sánh giá trị số, không phụ thuộc scale 2.0/2.00.
        return value.compareTo(verified) == 0
            ? Outcome.PASS : Outcome.FAIL;
    }

    static Outcome timeliness(
            Instant eventAt, Instant ingestedAt, Duration sla) {
        if (eventAt == null || ingestedAt == null
                || ingestedAt.isBefore(eventAt)) {
            return Outcome.UNKNOWN;
        }
        return Duration.between(eventAt, ingestedAt).compareTo(sla) <= 0
            ? Outcome.PASS : Outcome.FAIL;
    }

    static void printMetric(String name, Counter c) {
        String rate = c.ratePct().isPresent()
            ? String.format(Locale.ROOT, "%.2f%%",
                c.ratePct().getAsDouble())
            : "N/A";
        System.out.printf(Locale.ROOT,
            "%s: pass=%d eligible=%d unknown=%d na=%d rate=%s%n",
            name, c.passed, c.eligible(), c.unknown,
            c.notApplicable, rate);
    }

    public static void main(String[] args) {
        Counter completeCustomer = new Counter();
        Counter accurateAmount = new Counter();

        // Minh họa 7 dòng PAID từ bảng ví dụ ở trên.
        String[] customerIds = {
            "C1", null, "C3", "C4", "C5", "C6", "C6"
        };
        String[] amounts = {
            "100000", "200000", "-50", "40000",
            "50000", "60000", "60000"
        };
        String[] verified = {
            "100000", "200000", "50000", "40000",
            null, "60000", "60000"
        };

        for (int i = 0; i < customerIds.length; i++) {
            completeCustomer.add(completeness(customerIds[i]));
            BigDecimal actual = new BigDecimal(amounts[i]);
            BigDecimal reference = verified[i] == null ? null
                : new BigDecimal(verified[i]);
            accurateAmount.add(amountAccuracy(actual, reference));
        }

        printMetric("completeness.customer_id", completeCustomer);
        printMetric("accuracy.amount_vnd", accurateAmount);
    }
}
~~~

Kết quả mong đợi:

~~~text
completeness.customer_id: pass=6 eligible=7 unknown=0 na=0 rate=85.71%
accuracy.amount_vnd: pass=5 eligible=6 unknown=1 na=0 rate=83.33%
~~~

Trong ứng dụng thực tế, đầu vào nên được đọc từ sự kiện có **định danh bản ghi, thời gian, nguồn và phiên bản quy tắc**. Một bộ chấm điểm có thể lưu kết quả \`Outcome\` cho từng cặp \`record_id + rule_id\`, rồi tổng hợp trong từng cửa sổ hoặc theo nhóm. Logic uniqueness phải được tính sau khi nhóm theo khóa; consistency cần thêm nguồn tham chiếu đã căn chỉnh. Các phương thức mẫu trong Java cho thấy **cách biểu diễn trạng thái và tính tỷ lệ**, không thay thế toàn bộ quy trình đối chiếu liên hệ thống.

## 9. Đặt ngưỡng, phân loại mức độ và chính sách hành động

Một tỷ lệ cao không nhất thiết an toàn nếu **một lỗi hiếm nhưng nghiêm trọng** có thể gây thất thoát tài chính. Ngược lại, biến động 1 điểm phần trăm ở nhóm có 5 bản ghi không có cùng mức độ tin cậy với biến động tương tự ở nhóm 5 triệu bản ghi.

Cần thiết kế ít nhất ba tầng:

| Tầng | Mục đích | Ví dụ |
|---|---|---|
| **Rule failure** | Gắn lỗi cụ thể với bản ghi | \`amount_vnd < 0\` → giữ bản ghi để điều tra |
| **Metric threshold** | Giám sát tỷ lệ hoặc số lỗi trong cửa sổ | \`amount_valid_rate < 99,9%\` → cảnh báo khi đủ cỡ mẫu |
| **Critical invariant / guardrail** | Bảo vệ điều kiện đặc biệt quan trọng | Bất kỳ giao dịch thanh toán trùng khóa đã thực thi → đánh dấu rủi ro nghiêm trọng |

Các ngưỡng **99,9%**, **95%** hoặc cỡ mẫu tối thiểu là **ví dụ phương pháp**; không phải chuẩn áp dụng mặc định. Việc quyết định ngưỡng nên dựa trên chi phí lỗi, mức chịu đựng của nghiệp vụ, phân bố lịch sử, mức biến động và năng lực xử lý.

Để tránh cảnh báo nhiễu:

1. Đặt chỉ số theo **từng nhóm quan trọng**: đối tác thanh toán, quốc gia, hệ thống nguồn, kênh bán hàng, giờ cao điểm.
2. Báo cùng lúc **số mẫu**, **số lỗi**, **tỷ lệ** và **độ phủ nguồn đối chiếu**.
3. Chỉ so sánh các cửa sổ có **cùng phương pháp, trạng thái chốt và phiên bản quy tắc**, hoặc ghi rõ khi có thay đổi.
4. Với nhóm mẫu nhỏ, có thể gắn nhãn “ít dữ liệu”, dùng số lỗi tuyệt đối hoặc khoảng tin cậy trước khi coi biến động là đáng kể.
5. Phân biệt **PROVISIONAL** (tạm tính) với **FINAL** (đã chốt); nếu dữ liệu đến muộn làm thay đổi lịch sử, phát hành bản **RESTATED** có phiên bản.

**Ví dụ về ưu tiên:** một bản ghi duplicate đã dẫn tới thanh toán lần hai cần được xử lý ngay, kể cả khi tỷ lệ uniqueness chung vẫn đạt ngưỡng. Trong khi đó một vài bản ghi thiếu email tùy chọn không được đánh đồng mức nghiêm trọng với lỗi số tiền.

## 10. Khi nào cần đo nhiều chỉ số cho cùng một chiều?

Mỗi chiều có thể cần các chỉ số bổ trợ để đo đúng bản chất:

| Chiều | Chỉ số chính | Chỉ số bổ trợ cần cân nhắc |
|---|---|---|
| **Đầy đủ** | Tỷ lệ dòng có trường bắt buộc | Tỷ lệ bản ghi đầy đủ **tất cả** trường bắt buộc; tỷ lệ sự kiện dự kiến đã nạp được (cần nguồn expected) |
| **Hợp lệ** | Tỷ lệ giá trị qua quy tắc miền | Số lỗi theo từng \`rule_id\`, tỷ lệ bản ghi đạt toàn bộ quy tắc, số vi phạm liên trường |
| **Chính xác** | Tỷ lệ khớp nguồn đã xác minh | **Coverage** xác minh; sai lệch tuyệt đối/trung bình của số đo nếu bài toán cho phép |
| **Nhất quán** | Tỷ lệ khớp hai hệ thống | Độ trễ đồng bộ; số bản ghi chỉ xuất hiện ở một bên; tỷ lệ khớp sau khi hết thời gian chờ |
| **Duy nhất** | Tỷ lệ dòng có khóa xuất hiện đúng một lần | Số nhóm khóa trùng; số dòng dư; tỷ lệ khóa thiếu; số trường hợp trùng toàn cục |
| **Kịp thời** | Tỷ lệ đạt SLA độ trễ nạp | P50/P95/P99 độ trễ, thời gian từ lần cập nhật cuối, tỷ lệ bản ghi đến sau thời điểm chốt |

Nếu người dùng dữ liệu cần cả **tốc độ** và **tính đúng**, nên đo cả chất lượng dữ liệu lẫn hiệu năng pipeline. Chẳng hạn, P95 độ trễ tăng có thể là sự cố về timeliness ngay cả khi mọi số tiền đều chính xác.

Đặc biệt với uniqueness, phải xác định **khóa nghiệp vụ, phạm vi thời gian và mức trùng**. Sự kiện được phát lại trong hệ thống event streaming có thể có cùng khóa nhưng không nhất thiết là hai đơn hàng: cần quy tắc idempotency và xác định loại sự kiện trước khi kết luận.

## 11. Lưu cấu trúc kết quả để truy vết và cải thiện

Một cách lưu trữ có thể tách hai cấp độ:

**Cấp bản ghi / kiểm tra** (\`dq_check_result\`):

| Trường | Ý nghĩa |
|---|---|
| \`run_id, record_id, rule_id, rule_version\` | Chạy lúc nào, bản ghi nào, quy tắc gì |
| \`dimension, outcome, reason_code\` | Chiều, PASS/FAIL/UNKNOWN/N/A, lý do |
| \`event_at, evaluated_at, reference_version\` | Ngữ cảnh thời gian và chứng cứ |
| \`source_system, evidence_ref\` | Nơi phát sinh và tham chiếu (không cần đưa toàn bộ dữ liệu nhạy cảm vào log) |

**Cấp chỉ số / cửa sổ** (\`dq_metric_result\`):

| Trường | Ý nghĩa |
|---|---|
| \`metric_id, metric_version, owner\` | Định nghĩa và người chịu trách nhiệm |
| \`window_start, window_end, timezone, evaluated_at\` | Khoảng và thời điểm đo |
| \`passed, failed, unknown, not_applicable\` | Các số lượng để tính lại tỷ lệ |
| \`pass_rate, coverage, total_rows\` | Kết quả và mẫu số |
| \`group_key, status, result_version\` | Nhóm, tạm/chốt/phát hành lại |
| \`data_snapshot_id, rule_version\` | Phiên bản dữ liệu và quy tắc |

Ghi \`passed\`, \`failed\`, \`unknown\` giúp dashboard tránh chỉ có một tỷ lệ không thể kiểm tra. Trường hợp nguồn chứng cứ không có nên hiển thị “không đủ dữ liệu”, không tự lấp bằng dấu 0 rồi tính vào tỷ lệ đạt.

Khi pipeline phát hiện bất thường, lưu **mã lỗi và định danh** để điều tra; hạn chế đưa dữ liệu cá nhân, thông tin tài chính hoặc chứng từ thô vào log. Sau khi sửa, chạy lại trên phiên bản dữ liệu xác định, so sánh với phiên bản cũ và báo thay đổi.

## 12. Những lỗi thiết kế dễ mắc

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| “Dữ liệu tốt = qua regex” | Bỏ sót accuracy, uniqueness và timeliness | Bắt đầu từ rủi ro, ánh xạ đủ các chiều liên quan |
| Không ghi rõ tập mẫu | Hai đội tính ra tỷ lệ khác nhau | Viết rõ grain, population, eligibility và cửa sổ |
| Tính NULL là FAIL cho mọi phép kiểm tra | Accuracy/consistency sai lệch khi thiếu bằng chứng | Phân loại PASS/FAIL/UNKNOWN/NOT_APPLICABLE |
| Cho unknown thành PASS | Tăng giả tỷ lệ đạt | Tách pass rate khỏi evaluation coverage |
| Chỉ đo tỷ lệ, không đo số lỗi | Che giấu tác động của lỗi hiếm hoặc cỡ mẫu nhỏ | Luôn báo numerator, denominator và số lỗi nghiêm trọng |
| Chỉ kiểm tra uniqueness trong một ngày | Có thể lọt trùng giữa các ngày | Dùng phạm vi khóa toàn cục khi nghiệp vụ yêu cầu |
| So sánh trạng thái hai nguồn không cùng thời điểm | Cảnh báo sai vì độ trễ đồng bộ | Dùng reference effective time hoặc snapshot được căn chỉnh |
| Lấy trung bình tỷ lệ của nhiều nhóm | Lệch tỷ lệ toàn cục khi mẫu số khác nhau | Tính từ tổng số passed/eligible có cùng định nghĩa |
| Gộp sáu chiều bằng trung bình đơn giản | Một lỗi nghiêm trọng bị che bởi chỉ số cao khác | Duy trì scorecard theo chiều và rào chắn lỗi quan trọng |
| Sửa dữ liệu mà không cập nhật phiên bản | Không tái lập được báo cáo | Ghi kết quả và nguồn theo phiên bản |

**Ví dụ lỗi trung bình tỷ lệ:** nhóm A có 9/10 bản ghi đạt (90%), nhóm B có 990/1.000 bản ghi đạt (99%). Trung bình đơn giản hai tỷ lệ là **94,5%**, nhưng tỷ lệ gộp thực tế là **999/1.010 ≈ 98,91%**. Cần tổng hợp **tử số và mẫu số** trước khi chia, miễn là cùng quy tắc và phạm vi áp dụng.

## 13. Bài tập thiết kế chỉ số

Một công ty vận chuyển muốn dùng dữ liệu để tự động phân bổ bưu kiện và cảnh báo giao chậm. Bảng \`shipments\` có \`shipment_id\`, \`warehouse_id\`, \`weight_kg\`, \`carrier_weight_kg\`, \`planned_dispatch_at\`, \`actual_dispatch_at\`, \`ingested_at\` và \`status\`. Quy định: bưu kiện chuẩn bị xuất kho phải có mã kho và cân nặng dương; \`shipment_id\` duy nhất trên toàn hệ thống; dữ liệu phát sinh cần lên kho trong vòng 10 phút.

Hãy thực hiện:

1. Viết **mục tiêu nghiệp vụ** và chọn ít nhất **bốn chiều chất lượng** liên quan.
2. Với **completeness** của \`warehouse_id\`, nêu tập áp dụng, điều kiện PASS, tử số và mẫu số.
3. Với **validity** của \`weight_kg\`, phân biệt NULL và giá trị âm/0; đề xuất chỉ số rõ ràng.
4. Với **accuracy** của \`weight_kg\` khi \`carrier_weight_kg\` được đối soát, xác định trường hợp UNKNOWN. Có nên dùng so sánh tuyệt đối hay sai số cho phép?
5. Với **uniqueness**, mô tả phạm vi cần đọc để tránh bỏ lọt trùng giữa các ngày.
6. Với **timeliness**, chọn timestamp làm mốc phát sinh; nếu nguồn không lưu thời điểm tạo sự kiện mà chỉ có \`actual_dispatch_at\`, cần giới hạn cách diễn giải SLA thế nào?
7. Nêu tối thiểu **năm trường metadata** để kết quả đo theo ngày có thể tái lập.

### Gợi ý lời giải

- **Mục tiêu:** phân bổ đúng bưu kiện, không phát hai lệnh giao cho cùng mã, dữ liệu đủ sớm để tự động điều phối.
- **Completeness:** trên các bản ghi đủ điều kiện chuẩn bị xuất kho, \`warehouse_id\` có giá trị khác NULL/rỗng; mẫu số là tổng bản ghi thuộc tập bắt buộc, kể cả bản ghi thiếu mã.
- **Validity:** \`weight_kg > 0\` trên những bản ghi có số cân; NULL được ghi nhận là lỗi completeness (nếu bắt buộc), **UNKNOWN** đối với phép kiểm tra miền.
- **Accuracy:** chỉ chấm khi có \`carrier_weight_kg\` đáng tin cậy và cùng thời điểm/cách cân. Có thể dùng **\`ABS(weight_kg - carrier_weight_kg) <= tolerance\`** nếu nghiệp vụ thống nhất dung sai và đơn vị đo; thiếu cân tham chiếu là UNKNOWN.
- **Uniqueness:** tra cứu khóa \`shipment_id\` trên phạm vi toàn hệ thống hoặc bảng chỉ mục khóa duy nhất; kiểm tra chỉ một cửa sổ ngày là không đủ.
- **Timeliness:** phải xác định sự kiện nào cần nhận chậm nhất 10 phút. Nếu chỉ có giờ xuất kho thực tế, không thể coi đó là giờ tạo bản ghi trong mọi trường hợp; cần làm rõ SLA hoặc bổ sung timestamp sự kiện đúng.
- **Metadata:** \`metric_id\`, \`metric_version\`, \`window_start\`, \`window_end\`, \`timezone\`, \`evaluated_at\`, \`rule_version\`, \`source_snapshot_id\`, \`passed\`, \`failed\`, \`unknown\`, \`result_version\` và \`owner\`.

## 14. Ghi nhớ

**Mô hình đo lường tốt phải nối được mục tiêu → rủi ro → chiều chất lượng → quy tắc → dữ liệu đủ điều kiện → phép đo → quyết định xử lý.** Một tỷ lệ chỉ có giá trị khi người đọc biết **đang đo điều gì, trên tập nào, lúc nào, theo bằng chứng gì và cách xử lý những bản ghi không thể kết luận**.

Trong DATA_QUALITY, nên giữ riêng sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, kèm cặp **tử số/mẫu số**, trạng thái UNKNOWN, cỡ mẫu và ngữ cảnh thời gian. Từ đó, data profiling giúp khám phá vấn đề, SQL/Java giúp thực thi kiểm tra có thể tái lập, còn giám sát pipeline và quy trình xử lý lỗi giúp chuyển con số thành cải thiện chất lượng dữ liệu thực tế.
