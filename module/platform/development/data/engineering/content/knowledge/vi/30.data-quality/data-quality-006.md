# Kiểm tra phân bố, ngoại lệ và thay đổi bất thường

Một bảng có đủ cột, không trùng khóa và mọi số tiền đều không âm vẫn có thể chứa vấn đề nghiêm trọng: toàn bộ số tiền bị nhân 100, phần lớn bản ghi của một kênh bán bị mất hoặc một phép nối làm thay đổi cơ cấu dữ liệu.

Những vấn đề này thường xuất hiện dưới dạng thay đổi về **phân bố**. Kỹ sư dữ liệu cần so sánh tập hiện tại với một tập tham chiếu phù hợp, đồng thời phân biệt thay đổi nghiệp vụ thật với lỗi trong luồng thu thập hoặc biến đổi dữ liệu.

Bài học hướng dẫn cách lập hồ sơ phân bố, gắn cờ ngoại lệ, theo dõi thay đổi theo thời gian và đưa các tín hiệu đó vào vận hành kho dữ liệu, lakehouse và pipeline DataOps. Phần thực hành dùng SQL PostgreSQL 16; các câu lệnh chỉ là mã minh họa, chưa được thực thi.

Sau bài học, bạn có thể:

- Chọn thống kê mô tả phù hợp thay vì chỉ kiểm tra trung bình.
- Dùng IQR hoặc MAD để gắn cờ giá trị cần điều tra.
- So sánh phân bố bằng các nhóm giá trị cố định và đo mức chênh lệch.
- Nhận ra thay đổi do cơ cấu nhóm, mùa vụ, dữ liệu đến muộn hoặc thay đổi thật trong nghiệp vụ.
- Thiết kế cảnh báo có phạm vi, điều kiện đủ dữ liệu, bằng chứng và cách xử lý.

## 1. Phân biệt ba đối tượng cần theo dõi

| Đối tượng | Câu hỏi | Ví dụ |
|---|---|---|
| Phân bố của một tập dữ liệu | Giá trị tập trung và phân tán ra sao? | Trung vị, các phân vị, tỷ trọng từng kênh |
| Ngoại lệ ở cấp bản ghi | Bản ghi nào khác xa nhóm phù hợp với nó? | Một đơn 500 USD trong nhóm thường có đơn 10–50 USD |
| Bất thường của chỉ số theo thời gian | Cửa sổ hiện tại khác mức kỳ vọng thế nào? | Số đơn giảm mạnh so với các ngày cùng thứ |

**Thay đổi phân bố** hay drift là sự khác nhau giữa phân bố hiện tại và phân bố tham chiếu. Nó có thể xuất hiện ở vị trí trung tâm, độ phân tán, đuôi phân bố, cơ cấu nhóm hoặc quan hệ giữa các trường.

Một ngoại lệ không tự động là dữ liệu sai. Nó có thể là một giao dịch lớn có thật. Ngược lại, nếu mọi số tiền cùng bị nhân 100, dữ liệu mới có thể khá đồng đều bên trong chính nó nhưng đã thay đổi rõ so với lịch sử.

Cần giữ hai loại kết luận riêng:

- **Vi phạm hợp đồng:** điều kiện nghiệp vụ xác định là sai, chẳng hạn số lượng âm trong một bảng chỉ chứa bán hàng.
- **Tín hiệu thống kê:** dữ liệu khác mức thường thấy và cần điều tra, chẳng hạn trung vị tăng 40%.

Một cảnh báo thống kê không xác định được nguyên nhân chỉ từ điểm số. Không có cảnh báo cũng không chứng minh dữ liệu đầy đủ hoặc chính xác: một lỗi có thể giữ nguyên phân bố tổng thể nhưng gắn giá trị sang sai khách hàng.

## 2. Chọn phạm vi và tập tham chiếu trước khi tính toán

Tập tham chiếu, còn gọi là baseline, biểu diễn điều bạn dự kiến sẽ thấy trong một phạm vi cụ thể. So sánh chỉ có ý nghĩa khi hai tập tương thích.

| Thành phần | Điều cần cố định hoặc ghi nhận |
|---|---|
| Grain | Một dòng là một đơn, một dòng hàng hay một sự kiện |
| Phạm vi nghiệp vụ | Trạng thái, nguồn, thị trường, sản phẩm, loại giao dịch |
| Đơn vị | USD hay VND; đơn vị tiền nhỏ nhất hay đơn vị tiền chính |
| Thời gian | Múi giờ, khoảng [S, E), thời điểm phát sinh hoặc thời điểm nhận |
| Mức hoàn tất | Lô đã chốt hay cửa sổ đang chờ dữ liệu đến muộn |
| Tập tham chiếu | Khoảng lịch sử, các ngày loại trừ, phiên bản dữ liệu |
| Cách tính | Định nghĩa phân vị, nhóm giá trị, xử lý NULL và giá trị không hợp lệ |
| Phân nhóm | Kênh, khu vực hoặc loại khách có hành vi khác nhau |
| Chính sách quyết định | Điều kiện đủ dữ liệu, ngưỡng, mức cảnh báo và người xử lý |

Không so sánh số đơn của sáu giờ đầu hôm nay với toàn bộ ngày hôm qua rồi kết luận sụt giảm. Cũng không so sánh số tiền trước thuế với số tiền sau thuế chỉ vì tên cột giống nhau.

### 2.1. Các lựa chọn baseline thường dùng

- **Baseline cố định:** một khoảng đã được xác nhận ổn định, có phiên bản. Dễ phát hiện việc dữ liệu trôi xa trạng thái đã biết, nhưng có thể trở nên cũ.
- **Baseline trượt:** các cửa sổ gần nhất đã hoàn tất. Thích ứng với thay đổi, nhưng có thể dần hấp thụ lỗi kéo dài.
- **Baseline cùng mùa vụ:** cùng giờ, cùng thứ hoặc cùng loại ngày. Phù hợp khi hành vi có chu kỳ, nhưng cần đủ chu kỳ lịch sử.
- **Baseline theo nhóm:** mỗi kênh hoặc phân khúc có mức kỳ vọng riêng. Hữu ích khi phân bố toàn cục là hỗn hợp nhiều nhóm.

Không đưa cửa sổ hiện tại đang được đánh giá vào baseline của chính nó. Nếu cửa sổ đó có lỗi, nó có thể kéo trung tâm và độ phân tán theo lỗi, làm tín hiệu yếu đi.

Việc cập nhật baseline cần có chính sách: dữ liệu nào được nhận, khi nào thay phiên bản, có loại trừ sự cố đã xác nhận hay không và ai xác nhận thay đổi nghiệp vụ. Giữ phiên bản cũ để giải thích vì sao cùng một lô có kết quả khác sau thay đổi quy tắc.

### 2.2. Kiểm tra điều kiện đầu vào

Trước khi diễn giải phân bố, xem ít nhất số dòng nhận, số khóa phân biệt, số NULL, lỗi chuyển kiểu và các nhóm nguồn có mặt. Nếu phép biến đổi làm mất một nửa dữ liệu, chỉ tính trung vị trên phần còn lại có thể bỏ qua nguyên nhân quan trọng.

Với cột số, cần ghi cả:

~~~text
n_scope        = số dòng thuộc phạm vi
n_evaluated    = số dòng có giá trị và thỏa điều kiện đưa vào phân tích
n_excluded     = số dòng bị loại khỏi phép phân tích, kèm lý do
~~~

Nếu chỉ phân tích giá trị không NULL, hãy công bố tỷ lệ NULL riêng. Không thay NULL bằng 0 để tiện tính phân bố. Giá trị 0 có thể là giao dịch hợp lệ và có ý nghĩa khác với “chưa biết”.

Tập rỗng, baseline quá ít hoặc baseline không đọc được phải có trạng thái riêng như INSUFFICIENT_DATA, UNKNOWN hoặc ERROR; không biến chúng thành điểm drift bằng 0.

## 3. Bộ dữ liệu minh họa: cùng số dòng, ba kiểu thay đổi

Toàn bộ dữ liệu trong mục này là **ví dụ giáo dục tự tạo**. Ba tình huống ngày hiện tại độc lập, không phải ba thay đổi nối tiếp hay ba lô cần cộng lại.

### 3.1. Quy ước dữ liệu

Bảng monitor_orders lưu một dòng cho mỗi đơn trong mỗi snapshot tình huống. Mỗi đơn đã hoàn tất, chỉ dùng USD, không có hoàn tiền. amount_minor là số nguyên theo cent: 100 cent = 1 USD. Tất cả khóa và trường cần phân tích đều có mặt.

Baseline gồm 14 ngày từ 2024-01-01 đến hết 2024-01-14 UTC. Mỗi ngày có 100 đơn:

| Kênh | Mức tiền mỗi đơn, tính bằng USD | Số đơn ở mỗi mức | Tổng số đơn/ngày | Trung bình |
|---|---|---:|---:|---:|
| web | 10, 20, 30, 40, 50 | 10 | 50 | 30 USD |
| app | 40, 50, 60, 70, 80 | 10 | 50 | 60 USD |

Tổng giá trị mỗi ngày là 4.500 USD và trung bình toàn bộ đơn là 45 USD. Baseline có 1.400 đơn.

Các ngày được tạo giống hệt nhau để dễ tự tính và theo dõi ví dụ. Đây **không phải dữ liệu đủ thực tế để hiệu chỉnh ngưỡng thống kê cho vận hành**; đặc biệt, các chỉ số theo ngày không có biến thiên trong baseline giả lập này.

### 3.2. Ba snapshot hiện tại của ngày 2024-01-15 UTC

| scenario | Thay đổi so với một ngày baseline | Điều được giữ nguyên |
|---|---|---|
| mix_shift | web có 90 đơn, app có 10 đơn; trong mỗi kênh, năm mức tiền vẫn có tỷ trọng bằng nhau | Tổng số đơn là 100; phân bố tiền bên trong từng kênh |
| one_extreme | Một đơn web từ 50 USD thành 500 USD | 99 đơn còn lại và tỷ trọng kênh |
| level_shift | Mọi đơn đều tăng thêm 20 USD | Số đơn và tỷ trọng kênh |

Trong mix_shift, web có 18 đơn ở mỗi mức 10–50 USD; app có 2 đơn ở mỗi mức 40–80 USD. Trong level_shift, web có các mức 30–70 USD và app có các mức 60–100 USD, mỗi mức 10 đơn.

Giả sử hợp đồng của ví dụ cho phép số tiền từ 0 đến 1.000 USD. Đơn 500 USD vẫn hợp lệ theo khoảng nghiệp vụ, nhưng có thể là một ngoại lệ thống kê.

### 3.3. SQL tạo dữ liệu giả lập trong một phiên riêng

Bảng mẫu mức tiền giúp mô tả chính xác các nhóm lặp. Khóa của bảng chính có thêm scenario vì các snapshot là các tình huống thay thế độc lập.

~~~sql
CREATE TEMP TABLE amount_pattern (
    channel text NOT NULL,
    base_amount_minor bigint NOT NULL
);

INSERT INTO amount_pattern VALUES
    ('web', 1000), ('web', 2000), ('web', 3000),
    ('web', 4000), ('web', 5000),
    ('app', 4000), ('app', 5000), ('app', 6000),
    ('app', 7000), ('app', 8000);

CREATE TEMP TABLE monitor_orders (
    scenario text NOT NULL,
    order_day date NOT NULL,
    order_id text NOT NULL,
    channel text NOT NULL,
    amount_minor bigint NOT NULL,
    currency text NOT NULL,
    PRIMARY KEY (scenario, order_day, order_id)
);

INSERT INTO monitor_orders
    (scenario, order_day, order_id, channel,
     amount_minor, currency)
SELECT
    'reference',
    DATE '2024-01-01' + d.day_offset,
    a.channel || '_' || a.base_amount_minor::text
        || '_' || r.rep::text,
    a.channel,
    a.base_amount_minor,
    'USD'
FROM generate_series(0, 13) AS d(day_offset)
CROSS JOIN amount_pattern AS a
CROSS JOIN generate_series(1, 10) AS r(rep);

WITH plans (
    scenario, channel, repetitions, offset_minor
) AS (
    VALUES
        ('mix_shift',   'web', 18,    0),
        ('mix_shift',   'app',  2,    0),
        ('one_extreme', 'web', 10,    0),
        ('one_extreme', 'app', 10,    0),
        ('level_shift', 'web', 10, 2000),
        ('level_shift', 'app', 10, 2000)
)
INSERT INTO monitor_orders
    (scenario, order_day, order_id, channel,
     amount_minor, currency)
SELECT
    p.scenario,
    DATE '2024-01-15',
    a.channel || '_' || a.base_amount_minor::text
        || '_' || r.rep::text,
    a.channel,
    CASE
        WHEN p.scenario = 'one_extreme'
         AND a.channel = 'web'
         AND a.base_amount_minor = 5000
         AND r.rep = 1
            THEN 50000
        ELSE a.base_amount_minor + p.offset_minor
    END,
    'USD'
FROM plans AS p
JOIN amount_pattern AS a
  ON a.channel = p.channel
CROSS JOIN LATERAL
    generate_series(1, p.repetitions) AS r(rep);
~~~

Trong các truy vấn tiếp theo, reference được gộp trên 14 ngày. Do mỗi ngày có cùng cơ cấu trong bộ giả lập, phân bố gộp giống phân bố của một ngày. Với dữ liệu thực, gộp toàn bộ bản ghi sẽ làm ngày nhiều đơn có trọng số lớn hơn; đó là lựa chọn khác với việc coi mỗi ngày có trọng số bằng nhau.

## 4. Lập hồ sơ phân bố bằng nhiều góc nhìn

### 4.1. Các thống kê nên đọc cùng nhau

| Thống kê | Điều có thể phát hiện | Giới hạn |
|---|---|---|
| Số dòng, số khóa phân biệt | Sụt hoặc tăng lượng dữ liệu, dấu hiệu lặp | Chưa nói giá trị phân bố ra sao |
| Số NULL, tỷ lệ chuyển kiểu thất bại | Phần dữ liệu chưa thể đánh giá | Có thể bị che nếu chỉ tính trên giá trị có mặt |
| Min, max | Giá trị biên và lỗi đơn vị lớn | Rất nhạy với một bản ghi |
| Trung bình | Mức tổng thể có trọng số theo từng dòng | Dễ bị giá trị cực lớn kéo lệch |
| Trung vị — p50 | Vị trí trung tâm ít bị một cực trị chi phối hơn | Có thể không phản ánh thay đổi ở đuôi |
| p25, p75, IQR | Độ rộng của phần giữa phân bố | Không mô tả hết nhiều đỉnh hoặc đuôi xa |
| p90, p95, p99 | Hành vi phần đuôi | Cần đủ quan sát; phụ thuộc cách tính phân vị |
| Độ lệch chuẩn | Độ phân tán quanh trung bình | Nhạy với cực trị và phân bố lệch |
| Tỷ trọng theo nhóm | Thay đổi cơ cấu hoặc nhóm mới | Cần giữ cả nhóm hiếm, nhóm biến mất |

Đừng chọn một thống kê rồi kỳ vọng nó phát hiện mọi lỗi. Có thể có hai tập cùng trung bình nhưng phân tán khác nhau, hoặc cùng histogram từng cột nhưng quan hệ giữa hai cột đã bị đảo.

### 4.2. SQL hồ sơ toàn cục và theo kênh

~~~sql
SELECT
    scenario,
    COUNT(*) AS row_count,
    COUNT(amount_minor) AS evaluated_rows,
    AVG(amount_minor) / 100.0 AS mean_usd,
    MIN(amount_minor) / 100.0 AS min_usd,
    percentile_cont(0.25) WITHIN GROUP (
        ORDER BY amount_minor::double precision
    ) / 100.0 AS p25_usd,
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY amount_minor::double precision
    ) / 100.0 AS p50_usd,
    percentile_cont(0.75) WITHIN GROUP (
        ORDER BY amount_minor::double precision
    ) / 100.0 AS p75_usd,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY amount_minor::double precision
    ) / 100.0 AS p95_usd,
    MAX(amount_minor) / 100.0 AS max_usd
FROM monitor_orders
GROUP BY scenario
ORDER BY scenario;
~~~

PostgreSQL 16 định nghĩa percentile_cont bằng phân vị liên tục, có nội suy khi cần; các ordered-set aggregate này bỏ qua giá trị NULL. Các hệ khác hoặc hàm phân vị rời rạc có thể cho kết quả khác ở mẫu nhỏ. Cần giữ cùng định nghĩa khi so sánh. [Tài liệu aggregate PostgreSQL 16](https://www.postgresql.org/docs/16/functions-aggregate.html).

Kết quả dự kiến, đơn vị USD:

| scenario | Số dòng | Trung bình | Min | p25 | p50 | p75 | p95 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| reference | 1.400 | 45 | 10 | 30 | 45 | 60 | 80 | 80 |
| mix_shift | 100 | 33 | 10 | 20 | 30 | 50 | 60 | 80 |
| one_extreme | 100 | 49,5 | 10 | 30 | 45 | 60 | 80 | 500 |
| level_shift | 100 | 65 | 30 | 50 | 65 | 80 | 100 | 100 |

Trung bình giảm từ 45 xuống 33 USD trong mix_shift, nhưng mức tiền bên trong từng kênh không đổi. Nếu chỉ nhìn toàn cục, ta dễ kết luận nhầm rằng giá trị đơn ở mọi kênh đã giảm.

Vì vậy, tính thêm theo nhóm:

~~~sql
SELECT
    scenario,
    channel,
    COUNT(*) AS row_count,
    AVG(amount_minor) / 100.0 AS mean_usd,
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY amount_minor::double precision
    ) / 100.0 AS median_usd
FROM monitor_orders
GROUP BY scenario, channel
ORDER BY scenario, channel;
~~~

| scenario | Trung bình web | Trung bình app | Tỷ trọng web/app |
|---|---:|---:|---|
| reference | 30 | 60 | 50% / 50% |
| mix_shift | 30 | 60 | 90% / 10% |
| one_extreme | 39 | 60 | 50% / 50% |
| level_shift | 50 | 80 | 50% / 50% |

Các con số này định hướng điều tra, chưa xác nhận nguyên nhân. Với mix_shift, có thể nhu cầu chuyển sang web, hoặc pipeline app bị mất dữ liệu. Cần đối soát nguồn để phân biệt.

### 4.3. Histogram phải dùng cùng ranh giới

Histogram chia trục giá trị thành các khoảng và đếm số bản ghi từng khoảng. Khi so sánh hai tập, cố định cùng ranh giới. Nếu tự chia lại theo min/max của mỗi tập, hai cột histogram cùng vị trí có thể đại diện cho hai khoảng tiền khác nhau.

Trong ví dụ, dùng năm khoảng:

~~~text
b1: amount < 30 USD
b2: 30 USD <= amount < 50 USD
b3: 50 USD <= amount < 70 USD
b4: 70 USD <= amount < 90 USD
b5: amount >= 90 USD
~~~

Dữ liệu minh họa đã thỏa hợp đồng không âm và không thiếu. Nếu áp dụng cho vùng chưa kiểm tra, cần thêm nhóm NULL, lỗi chuyển kiểu hoặc ngoài miền, hoặc báo các phần đó riêng với mẫu số rõ ràng.

~~~sql
WITH bucketed AS (
    SELECT
        scenario,
        CASE
            WHEN amount_minor < 3000 THEN 'b1'
            WHEN amount_minor < 5000 THEN 'b2'
            WHEN amount_minor < 7000 THEN 'b3'
            WHEN amount_minor < 9000 THEN 'b4'
            ELSE 'b5'
        END AS bucket_id
    FROM monitor_orders
),
counts AS (
    SELECT scenario, bucket_id, COUNT(*) AS n
    FROM bucketed
    GROUP BY scenario, bucket_id
)
SELECT
    scenario,
    bucket_id,
    n,
    100.0 * n / SUM(n) OVER (
        PARTITION BY scenario
    ) AS share_pct
FROM counts
ORDER BY scenario, bucket_id;
~~~

Truy vấn chỉ trả các khoảng có bản ghi. Khi so sánh hoặc vẽ biểu đồ, phải bổ sung khoảng không xuất hiện bằng số đếm 0 thay vì bỏ hẳn khỏi danh sách.

Tỷ trọng dự kiến:

| Khoảng | reference | mix_shift | one_extreme | level_shift |
|---|---:|---:|---:|---:|
| b1 | 20% | 36% | 20% | 0% |
| b2 | 30% | 38% | 30% | 20% |
| b3 | 30% | 22% | 29% | 30% |
| b4 | 20% | 4% | 20% | 30% |
| b5 | 0% | 0% | 1% | 20% |

Số dòng reference lớn gấp 14 lần số dòng mỗi snapshot hiện tại, nên so sánh tỷ trọng giúp đọc hình dạng. Vẫn phải hiển thị số quan sát: 1% trong một tập 100 dòng chỉ là một dòng, khác mức chắc chắn của 1% trong một triệu dòng.

### 4.4. Các biểu đồ phù hợp với câu hỏi

- Histogram cùng khoảng: xem hình dạng, nhiều đỉnh, phần đuôi hoặc nhóm giá trị mới.
- ECDF: xem tỷ lệ giá trị không vượt một mức, tránh phụ thuộc cách chia khoảng.
- Boxplot theo kênh: xem trung vị và độ phân tán giữa nhóm.
- Đường thời gian của count, p50, p95 và tỷ lệ NULL: xem thời điểm bắt đầu thay đổi.
- Biểu đồ tỷ trọng nhóm: xem cơ cấu nguồn hoặc kênh đã đổi ra sao.

Boxplot rút gọn nhiều thông tin; hai tập có boxplot giống nhau vẫn có thể có hình dạng khác. Khi vẽ chuỗi thời gian, khoảng không có dữ liệu cần được biểu diễn là thiếu nếu chưa biết giá trị, không tự gán số 0.

## 5. Gắn cờ ngoại lệ: IQR, MAD và giới hạn của điểm số

### 5.1. Bắt đầu bằng nhóm so sánh hợp lý

Một đơn 80 USD là bình thường trong app của ví dụ, nhưng cao so với nhiều đơn web. Đánh giá trên toàn bộ dữ liệu có thể che khác biệt theo kênh. Ngược lại, chia nhóm quá nhỏ khiến tham chiếu không ổn định.

Chọn nhóm dựa trên cơ chế nghiệp vụ: loại đơn, sản phẩm, kênh, quốc gia hoặc loại khách. Nếu nhóm mới chưa đủ lịch sử, ghi nhận thiếu baseline và dùng một chính sách dự phòng đã nêu, thay vì lặng lẽ coi mọi giá trị của nhóm đó là bình thường.

### 5.2. Quy tắc IQR

IQR là khoảng tứ phân vị:

~~~text
IQR = Q3 - Q1

Ngưỡng dưới = Q1 - k × IQR
Ngưỡng trên = Q3 + k × IQR
~~~

Q1 và Q3 tương ứng p25 và p75. Lựa chọn k = 1,5 thường dùng để gắn cờ trong biến thể boxplot có hàng rào. Nó là quy tắc thăm dò, không phải giới hạn nghiệp vụ hay bảo đảm một tỷ lệ cảnh báo cố định. [Boxplot trong NIST e-Handbook](https://www.itl.nist.gov/div898/handbook/eda/section3/boxplot.htm).

Từ baseline của ví dụ:

| Kênh | Q1 | Q3 | IQR | Ngưỡng dưới | Ngưỡng trên |
|---|---:|---:|---:|---:|---:|
| web | 20 USD | 40 USD | 20 USD | -10 USD | 70 USD |
| app | 50 USD | 70 USD | 20 USD | 20 USD | 100 USD |

Ngưỡng dưới -10 USD chỉ là kết quả thống kê; hợp đồng số tiền không âm vẫn là quy tắc riêng. Điểm đúng bằng hàng rào được coi là không bị gắn cờ trong bài, vì điều kiện là nhỏ hơn hoặc lớn hơn nghiêm ngặt.

Dùng **baseline cố định**, không tính lại hàng rào từ cửa sổ đang bị kiểm tra:

~~~sql
WITH reference_quantiles AS (
    SELECT
        channel,
        percentile_cont(0.25) WITHIN GROUP (
            ORDER BY amount_minor::double precision
        ) AS q1,
        percentile_cont(0.75) WITHIN GROUP (
            ORDER BY amount_minor::double precision
        ) AS q3
    FROM monitor_orders
    WHERE scenario = 'reference'
    GROUP BY channel
),
bounds AS (
    SELECT
        channel,
        q1 - 1.5 * (q3 - q1) AS lower_bound,
        q3 + 1.5 * (q3 - q1) AS upper_bound
    FROM reference_quantiles
)
SELECT
    o.scenario,
    o.order_id,
    o.channel,
    o.amount_minor / 100.0 AS amount_usd,
    b.lower_bound / 100.0 AS lower_bound_usd,
    b.upper_bound / 100.0 AS upper_bound_usd
FROM monitor_orders AS o
JOIN bounds AS b
  ON b.channel = o.channel
WHERE o.scenario <> 'reference'
  AND (
      o.amount_minor < b.lower_bound
      OR o.amount_minor > b.upper_bound
  )
ORDER BY o.scenario, o.order_id;
~~~

Trong các snapshot này, truy vấn gắn cờ một dòng ở one_extreme: đơn web có 500 USD.

level_shift không có giá trị vượt hàng rào: web cao nhất 70 USD, app cao nhất 100 USD. Tuy nhiên toàn bộ phân bố đã dịch thêm 20 USD. Đếm ngoại lệ theo IQR riêng lẻ vì vậy không thay thế kiểm tra drift.

INNER JOIN trong truy vấn chỉ thích hợp vì ví dụ bảo đảm cả hai kênh đều có baseline. Trong pipeline thực, phải kiểm tra nhóm không có baseline trước; nếu không, phép nối sẽ làm các nhóm mới biến mất khỏi tập đánh giá.

### 5.3. MAD và modified z-score

Để đo độ lệch khỏi trung tâm một cách ít bị cực trị chi phối hơn trung bình và độ lệch chuẩn, có thể dùng:

~~~text
m = median(x)
MAD = median(|x - m|)

Modified z-score(x) = 0,6745 × (x - m) / MAD
~~~

Ở đây MAD là median absolute deviation chưa nhân hệ số hiệu chỉnh. NIST trình bày modified z-score và dẫn ngưỡng |score| > 3,5 để gắn cờ ngoại lệ tiềm năng. Đây là tín hiệu điều tra; cần xem phân bố và bối cảnh trước khi kết luận. [NIST — Detection of Outliers](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm).

Với web trong baseline:

- Trung vị m = 30 USD.
- Các độ lệch tuyệt đối 20, 10, 0, 10, 20 USD có trọng số bằng nhau.
- MAD = 10 USD.
- Đơn 500 USD có score = 0,6745 × (500 - 30) / 10 = 31,7015.

Đơn đó được gắn cờ rõ ràng nhưng vẫn chưa biết là đơn lớn có thật hay lỗi ghi số. Cần kiểm tra bản ghi nguồn, đơn vị, số lượng và các bước biến đổi.

SQL tính MAD theo kênh từ baseline:

~~~sql
WITH medians AS (
    SELECT
        channel,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY amount_minor::double precision
        ) AS median_amount
    FROM monitor_orders
    WHERE scenario = 'reference'
    GROUP BY channel
),
deviations AS (
    SELECT
        o.channel,
        ABS(o.amount_minor::double precision
            - m.median_amount) AS abs_deviation
    FROM monitor_orders AS o
    JOIN medians AS m
      ON m.channel = o.channel
    WHERE o.scenario = 'reference'
),
mads AS (
    SELECT
        channel,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY abs_deviation
        ) AS mad
    FROM deviations
    GROUP BY channel
)
SELECT
    o.scenario,
    o.order_id,
    o.channel,
    o.amount_minor / 100.0 AS amount_usd,
    CASE
        WHEN d.mad = 0 THEN NULL
        ELSE 0.6745
            * (o.amount_minor::double precision
               - m.median_amount)
            / d.mad
    END AS modified_z,
    CASE
        WHEN d.mad = 0 THEN 'ZERO_SCALE'
        ELSE 'EVALUATED'
    END AS evaluation_state
FROM monitor_orders AS o
JOIN medians AS m
  ON m.channel = o.channel
JOIN mads AS d
  ON d.channel = o.channel
WHERE o.scenario <> 'reference'
ORDER BY o.scenario, o.order_id;
~~~

Nếu MAD = 0, không được chia cho 0 hoặc gán score bằng 0 rồi coi là bình thường. Điều này dễ xảy ra khi phần lớn giá trị bằng nhau. Có thể chuyển sang một ngưỡng chênh lệch tuyệt đối được nghiệp vụ chấp nhận hoặc phương pháp khác đã hiệu chỉnh, đồng thời ghi rõ phương pháp dự phòng.

IQR cũng có thể bằng 0. Thêm một epsilon tùy ý vào mẫu số sẽ làm điểm số phụ thuộc hằng số đó, không tự giải quyết ý nghĩa thống kê.

### 5.4. Vì sao không mặc định dùng mean ± 3σ?

Z-score thông thường dùng trung bình và độ lệch chuẩn. Một giá trị cực lớn có thể kéo cả hai, làm chính nó bớt nổi bật. Phân bố tiền hoặc độ trễ thường lệch phải; khoảng đối xứng quanh trung bình có thể tạo nhiều cảnh báo không hữu ích.

Có thể xem biến đổi log nếu phù hợp với cơ chế dữ liệu dương, nhưng phải giữ rõ điều kiện cho 0 và số âm. Không thêm hằng số tùy tiện để mọi giá trị đều log được rồi diễn giải điểm số như trên thang gốc.

Không liên tục loại điểm lớn nhất và tính lại cho tới khi không còn cảnh báo: quy trình đó làm thay đổi tập tham chiếu và có thể xóa những giao dịch thật. Lưu cờ, bằng chứng và quyết định xử lý riêng khỏi dữ liệu gốc.

## 6. Đo thay đổi giữa hai phân bố

### 6.1. So sánh nhóm bằng chênh lệch tỷ trọng

Với dữ liệu phân loại như channel, hãy dùng tập hợp nhóm của **cả hai phía**. Nhóm mới ở hiện tại có tỷ trọng baseline bằng 0; nhóm biến mất có tỷ trọng hiện tại bằng 0. Chỉ INNER JOIN những nhóm còn xuất hiện ở cả hai phía sẽ che mất thay đổi.

Gọi pᵢ là tỷ trọng baseline và qᵢ là tỷ trọng hiện tại của nhóm i. Một số đo dễ giải thích là total variation distance:

~~~text
TVD = 0,5 × Σ |qᵢ - pᵢ|
~~~

Khi các nhóm rời nhau và phủ toàn bộ tập đánh giá, TVD nằm trong [0, 1]. TVD = 0 nghĩa hai phân bố nhóm giống nhau. Nó là mức chênh lệch tỷ trọng, không phải tỷ lệ bản ghi bị lỗi.

Với mix_shift:

| Kênh | pᵢ | qᵢ | qᵢ - pᵢ |
|---|---:|---:|---:|
| web | 0,50 | 0,90 | +0,40 |
| app | 0,50 | 0,10 | -0,40 |

~~~text
TVD = 0,5 × (0,40 + 0,40) = 0,40
~~~

Tỷ trọng web tăng **40 điểm phần trăm**, từ 50% lên 90%. Mức tăng tương đối là (90% - 50%) / 50% = 80%; hai cách nói khác nhau, cần ghi đúng đơn vị.

Trong one_extreme và level_shift, TVD của channel bằng 0 vì cơ cấu kênh vẫn 50/50. Điều đó không nói phân bố số tiền ổn định.

### 6.2. So sánh cột số bằng các khoảng cố định

Có thể dùng TVD trên năm khoảng tiền ở mục 4.3:

| scenario | TVD theo năm khoảng tiền | Điều đáng chú ý |
|---|---:|---|
| mix_shift | 0,24 | Cơ cấu tiền toàn cục thay đổi theo cơ cấu kênh |
| one_extreme | 0,01 | Chỉ một đơn chuyển từ b3 sang b5 |
| level_shift | 0,30 | Phân bố dịch lên dù không có điểm vượt hàng rào IQR |

Ví dụ, one_extreme có một đơn 500 USD, nhưng số đo tỷ trọng chỉ thấy 1% khối lượng chuyển nhóm. TVD theo khoảng không phản ánh điểm đó xa đến đâu trong khoảng b5; tăng tiếp từ 500 lên 900 USD vẫn nằm cùng khoảng. Vì vậy cần xem thêm max, phân vị đuôi và ngoại lệ cấp dòng.

Ranh giới khoảng là một phần của định nghĩa quy tắc. Khoảng quá rộng có thể bỏ sót thay đổi bên trong; khoảng quá nhỏ dễ nhạy với dao động lấy mẫu. Nếu dùng khoảng tạo từ phân vị baseline, đóng băng các ranh giới đó cho phiên bản baseline; không chia mỗi tập thành các nhóm phân vị riêng rồi so sánh các tỷ trọng vốn bị thiết kế gần bằng nhau.

SQL sau bổ sung đầy đủ năm khoảng cho mọi snapshot trước khi tính TVD:

~~~sql
WITH bucket_ids(bucket_id) AS (
    VALUES ('b1'), ('b2'), ('b3'), ('b4'), ('b5')
),
scenarios AS (
    SELECT DISTINCT scenario
    FROM monitor_orders
),
bucketed AS (
    SELECT
        scenario,
        CASE
            WHEN amount_minor < 3000 THEN 'b1'
            WHEN amount_minor < 5000 THEN 'b2'
            WHEN amount_minor < 7000 THEN 'b3'
            WHEN amount_minor < 9000 THEN 'b4'
            ELSE 'b5'
        END AS bucket_id
    FROM monitor_orders
),
counts AS (
    SELECT scenario, bucket_id, COUNT(*) AS n
    FROM bucketed
    GROUP BY scenario, bucket_id
),
complete_counts AS (
    SELECT
        s.scenario,
        b.bucket_id,
        COALESCE(c.n, 0) AS n
    FROM scenarios AS s
    CROSS JOIN bucket_ids AS b
    LEFT JOIN counts AS c
      ON c.scenario = s.scenario
     AND c.bucket_id = b.bucket_id
),
proportions AS (
    SELECT
        scenario,
        bucket_id,
        n,
        n::numeric / NULLIF(
            SUM(n) OVER (PARTITION BY scenario), 0
        ) AS proportion
    FROM complete_counts
),
reference AS (
    SELECT bucket_id, proportion
    FROM proportions
    WHERE scenario = 'reference'
)
SELECT
    p.scenario,
    SUM(p.n) AS current_rows,
    0.5 * SUM(ABS(
        p.proportion - r.proportion
    )) AS amount_bucket_tvd
FROM proportions AS p
JOIN reference AS r
  ON r.bucket_id = p.bucket_id
WHERE p.scenario <> 'reference'
GROUP BY p.scenario
ORDER BY p.scenario;
~~~

Ví dụ có sẵn mọi snapshot và baseline không rỗng. Trong vận hành, danh sách cửa sổ kỳ vọng phải đến từ lịch hoặc metadata độc lập; một cửa sổ không có dòng sẽ không xuất hiện trong SELECT DISTINCT scenario. Cần phát hiện việc đó trước khi chấp nhận kết quả.

### 6.3. Phân biệt thay đổi cơ cấu và thay đổi bên trong nhóm

Giá trị trung bình toàn cục có thể viết:

~~~text
Trung bình chung = Σ (
    tỷ trọng nhóm × trung bình bên trong nhóm
)
~~~

Với mix_shift:

~~~text
Baseline: 0,5 × 30 + 0,5 × 60 = 45 USD

Hiện tại: 0,9 × 30 + 0,1 × 60 = 33 USD
~~~

Mức giảm 12 USD được giải thích hoàn toàn bởi cơ cấu trong bộ ví dụ. Nó vẫn cần điều tra, vì mất dữ liệu app cũng tạo được cơ cấu này.

Một trình tự hữu ích:

1. Đo thay đổi tỷ trọng nhóm.
2. So sánh phân bố bên trong từng nhóm với baseline tương ứng.
3. Tìm nhóm mới, nhóm biến mất và nhóm chưa đủ dữ liệu.
4. Đối soát số lượng hoặc khóa với nguồn để kiểm tra mất dữ liệu.
5. Kiểm tra thay đổi nghiệp vụ có xác nhận.

Nhóm app của mix_shift chỉ có 10 đơn. Dù bộ giả lập cho phép tính đúng tỷ trọng, trong vận hành mẫu nhỏ như vậy có thể không đủ cho một kết luận ổn định về phân bố app.

Có thể chuẩn hóa trọng số để phân tích mức thay đổi bên trong nhóm theo một cơ cấu cố định. Khi làm vậy, giữ kết quả quan sát thực tế và kết quả chuẩn hóa thành hai chỉ số riêng; không dùng chỉ số đã chuẩn hóa để che mất thay đổi cơ cấu nguồn.

### 6.4. Phân bố từng cột chưa đủ để kiểm tra quan hệ

Giả sử có hai dòng:

~~~text
Baseline:  (quantity=1, amount=10), (quantity=10, amount=100)

Hiện tại:  (quantity=1, amount=100), (quantity=10, amount=10)
~~~

Tập quantity vẫn là {1, 10}; tập amount vẫn là {10, 100}. Mọi kiểm tra phân bố đơn biến của hai cột đều có thể không đổi, nhưng quan hệ giá trị đã bị đảo.

Cần kết hợp quy tắc quan hệ nghiệp vụ, phân bố có điều kiện và khi thích hợp là thống kê quan hệ nhiều biến. Không thể thay kiểm tra khóa, công thức hoặc tham chiếu bằng một bộ điểm drift đơn biến.

### 6.5. Mức khác biệt và ý nghĩa thống kê

TVD và chênh lệch phân vị ở trên mô tả mức khác biệt quan sát được. Chúng chưa đo độ chắc chắn do dao động lấy mẫu.

Nếu dùng kiểm định hai mẫu như Kolmogorov–Smirnov, cần phân biệt thống kê khoảng cách với p-value. Hai mẫu phải phù hợp với giả định của phương pháp. Tài liệu SciPy mô tả KS hai mẫu cho hai mẫu độc lập từ các phân bố liên tục. Dữ liệu tiền theo cent có nhiều giá trị lặp không nên được gán p-value theo trường hợp liên tục một cách máy móc. [SciPy — ks_2samp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html).

Một p-value nhỏ không cho biết thay đổi lớn về nghiệp vụ hoặc xác suất pipeline bị lỗi. Với lượng dữ liệu rất lớn, một thay đổi nhỏ có thể dễ được phát hiện; với mẫu ít, thiếu bằng chứng thống kê không có nghĩa hai phân bố giống nhau.

Khi theo dõi nhiều cột, nhiều nhóm và nhiều cửa sổ, số cảnh báo ngẫu nhiên cũng có thể tăng. Nếu dùng p-value cho quyết định, cần chính sách kiểm định nhiều lần phù hợp. Không lấy ngưỡng 0,05 lặp trên mọi cột rồi coi mọi cảnh báo là sự cố độc lập.

Bộ giả lập ở bài có các mẫu lặp theo thiết kế để kiểm tra phép tính, không dùng để suy luận p-value. Trong triển khai thực, chọn và hiệu chỉnh phương pháp bằng lịch sử phù hợp, xem cả kích thước thay đổi, cỡ mẫu và tác động.

## 7. Phát hiện thay đổi bất thường theo thời gian

### 7.1. Chọn mức kỳ vọng có xét chu kỳ

Số đơn có thể thấp vào cuối tuần và cao vào đầu tuần. So sánh liên tiếp từng ngày với một mức trung bình chung dễ tạo cảnh báo lặp lại theo lịch.

Có thể bắt đầu bằng các cửa sổ cùng thứ, cùng giờ và cùng mức hoàn tất. Lịch khuyến mại, ngày nghỉ và thay đổi số cửa hàng cũng cần được ghi nhận. Khi chu kỳ hoặc xu hướng phức tạp, cần mô hình thích hợp và theo dõi phần sai lệch so với mức dự báo.

NIST trình bày việc kiểm tra tính ổn định và mùa vụ trước khi nhận dạng mô hình chuỗi thời gian; các biểu đồ theo thời gian, tự tương quan và nhóm theo mùa vụ giúp nhận diện cấu trúc này. [NIST — Box-Jenkins Model Identification](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc446.htm).

Tự tương quan khiến các điểm gần nhau không cung cấp thông tin độc lập như những phép quan sát tách biệt. Vì thế không dùng ngay các ngưỡng giả định độc lập cho một chuỗi cửa sổ trượt chồng lấn rồi diễn giải chúng như các cảnh báo độc lập.

### 7.2. Một ví dụ chỉ số số lượng độc lập

Ví dụ sau **độc lập** với các snapshot tiền ở mục 3. Xét tám ngày lịch sử cùng thứ, mỗi ngày đã chốt, phạm vi nguồn và số cửa hàng giống nhau:

~~~text
Số đơn: 1000, 1020, 980, 1010, 990, 1000, 1020, 980
~~~

Trung vị là 1.000 đơn. Ngày hiện tại đã chốt chỉ có 700 đơn:

~~~text
Chênh lệch tuyệt đối = 700 - 1000 = -300 đơn

Chênh lệch tương đối
= (700 - 1000) / 1000
= -30%
~~~

Đây là dấu hiệu đáng điều tra. Chỉ số không tự xác định được nhu cầu giảm hay pipeline mất đơn. Hãy đối soát số nguồn, khóa, phân vùng và các đơn vị đóng góp.

Nếu ngày hiện tại chưa chốt, thiếu dữ liệu có thể là độ trễ tiếp nhận. Ghi kết quả tạm thời và kiểm tra lại sau thời hạn, thay vì để cùng một cảnh báo đổi nghĩa mà không có dấu vết.

Khi baseline bằng 0, chênh lệch tương đối không xác định. Có thể dùng chênh lệch tuyệt đối hoặc một quy tắc riêng cho nhóm mới; không thay mẫu số bằng 1 chỉ để có phần trăm.

### 7.3. Phân biệt spike, đổi mức và trôi dần

| Mẫu thay đổi | Cách biểu hiện | Hướng kiểm tra |
|---|---|---|
| Spike đơn lẻ | Một cửa sổ tăng hoặc giảm mạnh rồi trở lại | Phát lại lô, sự kiện lớn, lỗi đơn vị hoặc lượng dữ liệu |
| Đổi mức | Nhiều cửa sổ duy trì ở một mặt bằng mới | Thay đổi nguồn, triển khai, chính sách giá hoặc quy mô |
| Trôi dần | Chỉ số thay đổi từng bước nhỏ | Thay đổi hành vi, lỗi tích lũy, baseline trượt hấp thụ thay đổi |
| Đổi độ phân tán | Trung tâm gần như giữ nguyên nhưng đuôi rộng hơn | Chất lượng một số nhóm, cơ cấu hoặc độ trễ bất ổn |
| Mất chu kỳ quen thuộc | Không còn đỉnh/đáy đúng lịch | Nguồn ngừng gửi, lịch thay đổi hoặc bộ lọc sai |

Một ngưỡng chỉ bắt điểm vượt lớn có thể bỏ sót trôi dần. Có thể theo dõi trung bình có trọng số mũ, chẳng hạn:

~~~text
sₜ = α × xₜ + (1 - α) × sₜ₋₁, với 0 < α <= 1
~~~

Chọn α nhỏ làm đường mượt hơn nhưng phản ứng chậm hơn. Công thức làm mượt không tự cung cấp ngưỡng cảnh báo; cần khởi tạo, hiệu chỉnh và đánh giá trên lịch sử tương ứng. Với chuỗi có mùa vụ, xem xét sai lệch sau khi mô tả mùa vụ thay vì chỉ làm mượt số thô.

### 7.4. Thiếu dữ liệu khác với một giá trị thật bằng 0

Nếu một giờ không xuất hiện trong bảng chỉ số, có thể là không phát sinh, không nhận được dữ liệu hoặc tác vụ tính chỉ số chưa chạy. Cần đối chiếu lịch cửa sổ kỳ vọng và trạng thái hoàn tất.

Tương tự, baseline giả lập ở mục 3 có mỗi ngày đúng 100 đơn nên độ lệch chuẩn theo ngày bằng 0. Không thể chia cho độ lệch chuẩn đó để tạo z-score có nghĩa. Các ngày lặp này dùng kiểm chứng phép tính phân bố, không dùng làm bằng chứng một hệ thống thật có biến thiên bằng 0.

## 8. Thiết kế cảnh báo có thể vận hành

### 8.1. Quy tắc gồm nhiều phần hơn một ngưỡng

Một đặc tả kiểm tra nên chứa:

| Thành phần | Ví dụ |
|---|---|
| Đối tượng | Giá trị đơn hoàn tất theo ngày UTC |
| Chỉ số | TVD của năm khoảng tiền cố định |
| Baseline | Phiên bản ref_20240101_20240114_v1 |
| Điều kiện đầu vào | Hai phía đúng phạm vi, dữ liệu đã chốt, có đủ mẫu |
| Mẫu số | Tất cả đơn đủ điều kiện; NULL báo riêng |
| Ngưỡng | Một mức được chọn từ đánh giá lịch sử và tác động |
| Trạng thái | OK, WARN, INSUFFICIENT_DATA, UNKNOWN, ERROR |
| Bằng chứng | Tỷ trọng từng khoảng, lượng mẫu và nhóm đóng góp |
| Xử lý | Người nhận, thời hạn, bước điều tra và điều kiện đóng cảnh báo |

Không áp dụng cùng một ngưỡng cho mọi cột hoặc mọi dữ liệu chỉ vì số đo có cùng tên. Một mức chênh lệch 0,1 có thể quan trọng với bảng thanh toán nhưng bình thường với số lần mở trang ở nhóm nhỏ.

### 8.2. Chính sách minh họa cho ba snapshot

Để thấy cách kết hợp tín hiệu, giả sử chọn các điều kiện **chỉ cho bài tập**:

1. Chỉ đánh giá drift toàn cục khi baseline có ít nhất 1.000 dòng, snapshot hiện tại có ít nhất 80 dòng, cả hai đã hoàn tất.
2. Cảnh báo thay đổi cơ cấu nếu TVD của channel >= 0,20.
3. Cảnh báo thay đổi phân bố tiền nếu TVD theo năm khoảng >= 0,20.
4. Gắn cờ từng đơn nếu nằm ngoài hàng rào IQR baseline của kênh; baseline mỗi kênh phải có ít nhất 300 dòng.
5. Không tự loại đơn hoặc cập nhật baseline khi có cảnh báo.

Các con số 80, 300, 1.000 và 0,20 được nêu để làm rõ logic của chính sách, **không phải ngưỡng đã được hiệu chỉnh hoặc khuyến nghị áp dụng chung**. Baseline giả lập không thể chứng minh chất lượng cảnh báo của chính sách này trên dữ liệu thật.

Tất cả snapshot đều đáp ứng điều kiện số lượng toàn cục; mỗi kênh baseline có 700 đơn.

| snapshot | TVD kênh | TVD tiền | Số đơn ngoài hàng rào IQR | Kết quả theo chính sách minh họa |
|---|---:|---:|---:|---|
| mix_shift | 0,40 | 0,24 | 0 | Cảnh báo cơ cấu và phân bố |
| one_extreme | 0 | 0,01 | 1 | Có ngoại lệ cấp đơn để điều tra |
| level_shift | 0 | 0,30 | 0 | Cảnh báo phân bố |

Nếu chỉ dùng TVD tiền >= 0,20, one_extreme sẽ không cảnh báo dù max tăng từ 80 lên 500 USD. Nếu chỉ đếm điểm ngoài IQR, level_shift sẽ không cảnh báo. Đây là lý do cần phối hợp tín hiệu có mục đích.

Điều kiện đủ mẫu để so sánh phân bố của một nhóm không nhất thiết giống điều kiện để chấm một bản ghi mới bằng baseline sẵn có. Chẳng hạn app hiện tại có 10 dòng trong mix_shift: có thể gắn cờ từng dòng dựa trên baseline app đủ lớn, nhưng chưa chắc đủ để kết luận ổn định về hình dạng phân bố app trong cửa sổ đó.

### 8.3. Hiệu chỉnh bằng dữ liệu lịch sử có nhãn sự cố

Trước khi đưa cảnh báo vào vận hành:

1. Chọn lịch sử bao gồm hoạt động bình thường, chu kỳ và các thay đổi đã biết.
2. Xác nhận các phiên bản dữ liệu, sự cố và khoảng loại trừ.
3. Áp dụng quy tắc theo thời gian, chỉ dùng thông tin có trước mỗi cửa sổ.
4. Kiểm tra cảnh báo nào hữu ích, cảnh báo nào do lịch hoặc thiếu mẫu.
5. Đánh giá trường hợp bỏ sót và độ trễ phát hiện.
6. Chốt phiên bản quy tắc, baseline và người xử lý.

Đừng đánh giá chất lượng cảnh báo chỉ bằng “ít cảnh báo”. Một ngưỡng quá cao có thể yên lặng vì bỏ sót mọi sự cố. Cũng không đánh giá chỉ bằng số sự cố bắt được nếu số cảnh báo giả khiến người vận hành không thể xử lý.

Khi thay đổi ngưỡng, giữ lý do và tác động dự kiến. Có thể chạy quan sát trước khi bật chặn công bố, để người dùng hiểu tín hiệu và có đủ bằng chứng về hành vi.

### 8.4. Tránh cảnh báo trùng và dao động trạng thái

Một lỗi mất dữ liệu app có thể đồng thời làm giảm số dòng, đổi tỷ trọng kênh, đổi trung bình và đổi histogram. Đây có thể là nhiều triệu chứng của cùng một sự cố.

Gộp cảnh báo theo đối tượng, phạm vi, thời điểm bắt đầu và dấu vết nguồn khi có căn cứ. Giữ các chỉ số thành bằng chứng trong một sự cố thay vì tạo hàng chục yêu cầu điều tra độc lập.

Có thể yêu cầu tín hiệu kéo dài qua một số cửa sổ đã hoàn tất hoặc dùng ngưỡng bật/tắt khác nhau để giảm dao động gần biên. Các lựa chọn này làm thay đổi độ trễ phát hiện; quy tắc nghiêm trọng như vi phạm giới hạn nghiệp vụ có thể cần xử lý ngay thay vì chờ xác nhận thống kê.

Phân biệt “tắt thông báo lặp” với “không còn sự cố”. Cửa sổ sau vẫn lỗi phải giữ trạng thái và số liệu, dù hệ thống không gửi lại cùng một thông báo.

### 8.5. Lưu kết quả và bằng chứng

Ví dụ một kết quả cho mix_shift:

~~~text
dataset: monitor_orders
dataset_version: current_20240115_mix_shift_v1
scope: completed_orders, UTC_day=2024-01-15, currency=USD
metric_id: amount_fixed_bucket_tvd
metric_version: 1
reference_version: ref_20240101_20240114_v1
bucket_version: usd_30_50_70_90_v1
n_reference: 1400
n_current: 100
n_excluded_current: 0
metric_value: 0.24
threshold: 0.20
threshold_operator: >=
evaluation_state: EVALUATED
result: WARN
~~~

Bằng chứng kèm theo là bảng tỷ trọng năm khoảng ở hai phía. Với ngoại lệ cấp dòng, giữ khóa đơn, giá trị, hàng rào, nhóm baseline và mã lần chạy. Với thay đổi lượng dữ liệu, giữ cửa sổ kỳ vọng, số quan sát, trạng thái chốt và thông tin đối soát nguồn.

Các trạng thái có thể được thiết kế như sau:

| Trạng thái | Diễn giải |
|---|---|
| OK | Đã đánh giá và chưa vượt tiêu chí cảnh báo trong phạm vi này |
| WARN | Đã đánh giá và vượt tiêu chí; cần phân tích nguyên nhân |
| INSUFFICIENT_DATA | Có dữ liệu nhưng chưa đủ theo chính sách để đánh giá |
| UNKNOWN | Chưa xác nhận được đầu vào như thời điểm hoàn tất hoặc baseline |
| ERROR | Không thực hiện được phép kiểm tra |
| NOT_APPLICABLE | Quy tắc không áp dụng theo điều kiện nghiệp vụ đã định |

OK không có nghĩa dữ liệu đạt mọi chiều chất lượng. WARN cũng chưa có nghĩa bản ghi nguồn sai. Giữ ý nghĩa đó trong dashboard và trong quyết định downstream.

## 9. Điều tra từ tín hiệu đến nguyên nhân

### 9.1. Trình tự điều tra

~~~mermaid
flowchart TD
    A["Phát hiện tín hiệu"] --> B["Xác nhận phạm vi, đơn vị và mức hoàn tất"]
    B --> C["Đọc số lượng, NULL, khóa và nguồn đóng góp"]
    C --> D["Tách theo nhóm và xem bản ghi đóng góp"]
    D --> E["Đối chiếu raw, nguồn và thay đổi triển khai"]
    E --> F{"Đã xác định nguyên nhân?"}
    F -->|Lỗi pipeline hoặc dữ liệu| G["Sửa có bằng chứng, tạo phiên bản và kiểm tra lại"]
    F -->|Thay đổi nghiệp vụ được xác nhận| H["Ghi nhận thay đổi và xem xét baseline"]
    F -->|Chưa rõ| I["Giữ cảnh báo cùng giới hạn sử dụng phù hợp"]
~~~

Bắt đầu từ khả năng so sánh. Một thay đổi đơn vị từ cent sang USD có thể gây tín hiệu ở mọi nhóm; một snapshot đọc thiếu tệp có thể làm mất phần đuôi. Không cần mô hình phức tạp trước khi kiểm tra các nguyên nhân này.

Tiếp theo, tìm đóng góp theo nguồn, ngày giờ, kênh, sản phẩm và phiên bản triển khai. Dùng lineage để đi từ model báo cáo về bước biến đổi, bảng raw hoặc tệp nguồn liên quan. So sánh hồ sơ trước và sau một phép nối có thể phát hiện dòng bị mất hoặc bị nhân.

### 9.2. Điều tra ba tình huống trong bài

| Tình huống | Câu hỏi ưu tiên | Điều chưa được kết luận |
|---|---|---|
| mix_shift | Nguồn app cũng chỉ có 10 đơn hay có đơn bị mất? Có thay đổi hành vi hoặc định tuyến kênh không? | Chưa biết cơ cấu mới có đúng hay sai |
| one_extreme | Đơn 500 USD có khớp nguồn, số lượng và đơn vị không? Có bước nhân tiền sai riêng dòng này không? | Chưa thể xóa đơn chỉ vì score cao |
| level_shift | Có đổi giá, đổi thành phần số tiền hoặc phép biến đổi cộng thêm 20 USD không? | Không có ngoại lệ IQR vẫn chưa chứng minh bình thường |

Việc không có lỗi khóa hoặc giá trị ngoài miền chỉ loại trừ một số nguyên nhân, không khẳng định toàn bộ pipeline đúng.

### 9.3. Hành động sau khi có kết luận

Nếu là lỗi pipeline, sửa nguyên nhân, tái xử lý phạm vi bị ảnh hưởng và kiểm tra phiên bản mới. Xác nhận việc chạy lại không tạo trùng khóa hoặc trộn bản cũ với bản sửa.

Nếu là thay đổi nghiệp vụ thật, ghi nhận thời điểm hiệu lực và tác động tới người dùng. Có thể cần baseline mới hoặc quy tắc theo giai đoạn; không sửa dữ liệu thật chỉ để khớp phân bố lịch sử.

Nếu chưa rõ, lưu kết quả và bằng chứng, nêu giới hạn sử dụng theo mức ảnh hưởng. Đơn cực lớn có thể được giữ nguyên cùng cờ điều tra, hoặc tạm cách ly theo chính sách được chấp nhận. Không tự xóa hoặc winsorize dữ liệu raw để dashboard trở lại bình thường. Nếu cần biến đổi phục vụ một phép phân tích riêng, lưu cột/tập dẫn xuất và phương pháp rõ ràng.

Sau sửa hoặc cập nhật baseline, không chỉ hỏi “điểm đã xuống chưa”. Cần đối soát với dữ liệu nguồn và kiểm tra các quy tắc liên quan để xác nhận kết quả đúng vì nguyên nhân đã được xử lý.

## 10. Tích hợp vào kho dữ liệu, lakehouse và DataOps

### 10.1. Đo trên đúng phiên bản đã kiểm tra

Một cách bố trí:

- Khi tiếp nhận: đo số lượng, giá trị thiếu, lỗi phân tích kiểu và nguồn đóng góp.
- Sau chuẩn hóa: đo phân bố trường, tỷ trọng nhóm, quy tắc miền và ngoại lệ.
- Sau biến đổi quan trọng: đo lại grain, số dòng, tập khóa và các chỉ số dễ bị phép nối hoặc bộ lọc làm đổi.
- Trước công bố: tổng hợp kết quả trên snapshot ứng viên cố định và quyết định theo chính sách.
- Sau công bố: theo dõi thay đổi theo thời gian và phản hồi của người sử dụng.

Nếu các truy vấn chạy trên những trạng thái bảng khác nhau, count và histogram có thể không cùng mẫu số. Ghi mã snapshot hoặc phiên bản; công bố đúng phiên bản đã được đánh giá.

### 10.2. Tách bảng chỉ số và bảng bằng chứng

Bảng chỉ số theo cửa sổ có thể lưu dataset, version, window, group, metric, value, sample_count, rule_version và reference_version. Bảng bằng chứng lưu các nhóm lệch mạnh hoặc khóa bản ghi được gắn cờ, có liên kết đến kết quả tương ứng.

Cách này cho phép đọc xu hướng mà không quét toàn bộ dữ liệu gốc, đồng thời vẫn truy về được bản ghi cần điều tra. Không đưa dữ liệu nhạy cảm đầy đủ vào log cảnh báo khi chỉ cần khóa định vị hoặc giá trị đã che.

Không lấy trung bình các median hoặc p95 của phân vùng rồi gọi đó là median/p95 toàn cục. Để tổng hợp, cần dữ liệu gốc hoặc cấu trúc tóm tắt có khả năng hợp nhất và sai số đã biết. Các count theo cùng khoảng có thể cộng, sau đó tính lại tỷ trọng từ tổng count.

### 10.3. Công cụ và mức chính xác

Trong dbt, có thể tạo model hồ sơ và quy tắc riêng dựa trên các thống kê đã định nghĩa. Bộ điều phối chạy chúng sau khi dữ liệu và baseline sẵn sàng; công cụ DataOps lưu kết quả, nối với lineage và quản lý cảnh báo. Tên công cụ không thay thế đặc tả về phạm vi, mẫu số và trạng thái.

Ở quy mô lớn với Spark hoặc hệ xử lý phân tán, phân vị gần đúng giúp giảm chi phí nhưng cần ghi hàm, tham số sai số, phiên bản và phạm vi. Khi giá trị ở sát ngưỡng, có thể cần tính chính xác hơn hoặc quy tắc quyết định có xét sai số.

Lấy mẫu cũng có thể bỏ sót ngoại lệ hiếm hoặc nhóm nhỏ. Nếu dùng mẫu để quan sát hình dạng, ghi phương pháp, kích thước và khả năng đại diện. Không dùng việc mẫu không có điểm lỗi để chứng minh toàn bộ tập không có lỗi.

Với luồng thời gian thực, chọn cửa sổ theo thời gian sự kiện hoặc thời gian tiếp nhận, giới hạn chờ dữ liệu muộn và trạng thái tạm thời/cuối cùng. Một bản ghi đến muộn có thể làm thay đổi count và phân vị; lưu cách cập nhật kết quả để tránh coi hai bản sửa của cùng cửa sổ là hai sự cố độc lập.

## 11. Bài tập tự kiểm tra

Các câu dùng bộ dữ liệu ở mục 3, trừ khi nêu rõ dữ liệu riêng. Không cộng dồn thay đổi giữa các câu hoặc giữa các phương án độc lập.

### Câu 1 — Trung bình thay đổi do đâu?

Với mix_shift:

1. Tính trung bình toàn cục từ số đơn và mức tiền của hai kênh.
2. Tính phần trăm thay đổi so với trung bình baseline.
3. Trung bình bên trong web và app có thay đổi không?
4. Tính TVD của channel.
5. Có thể kết luận pipeline app làm mất đơn chỉ từ các con số này không?

### Câu 2 — Ngoại lệ và drift có bắt cùng tình huống?

Dùng hàng rào IQR của baseline theo kênh, với k = 1,5 và điều kiện vượt nghiêm ngặt:

1. Tính Q1, Q3, IQR và ngưỡng trên của web.
2. one_extreme có bao nhiêu đơn vượt hàng rào theo kênh?
3. level_shift có đơn nào vượt hàng rào theo kênh không?
4. Vì sao level_shift vẫn được cảnh báo theo chính sách ở mục 8.2?

### Câu 3 — Một ngoại lệ rất lớn nhưng tỷ trọng nhỏ

Với one_extreme:

1. Tính tổng giá trị và trung bình hiện tại.
2. Tính TVD theo năm khoảng tiền cố định.
3. Max và p95 thay đổi thế nào so với baseline?
4. Một phương án độc lập thay đơn 500 USD thành 900 USD, giữ mọi thứ khác. Trung bình, max và TVD theo năm khoảng thay đổi thế nào?
5. Có nên xóa bản ghi chỉ vì max tăng mạnh không?

### Câu 4 — Nhóm biến mất và nhóm mới

Câu này dùng dữ liệu phân loại riêng:

| Kênh | Số đơn baseline | Số đơn hiện tại |
|---|---:|---:|
| web | 500 | 60 |
| app | 500 | 0 |
| partner | 0 | 40 |

1. Tính tỷ trọng mỗi phía và TVD.
2. Nếu chỉ INNER JOIN các kênh có ở cả hai tập, điều gì bị bỏ qua?
3. Có thể tính “phần trăm tăng tương đối” của partner bằng công thức chia cho tỷ trọng baseline không?
4. Cần kiểm tra gì trước khi chấp nhận partner là một thay đổi nghiệp vụ đúng?

### Câu 5 — Baseline không có độ phân tán

Câu này dùng các giá trị baseline riêng:

~~~text
4, 4, 4, 4, 8
~~~

1. Tính median và MAD chưa hiệu chỉnh.
2. Có thể tính modified z-score bằng cách chia trực tiếp cho MAD không?
3. Vì sao thay mẫu số bằng một epsilon bất kỳ không đủ để tạo ra ngưỡng có ý nghĩa?
4. Hãy nêu một chính sách xử lý thay thế và thông tin phải ghi nhận.

### Câu 6 — Viết đặc tả một cảnh báo

Bạn cần giám sát p95 độ trễ xử lý theo giờ. Dữ liệu đến muộn tối đa theo thỏa thuận, có khác biệt giữa giờ cao điểm và giờ thấp điểm, và một số nguồn rất ít bản ghi.

Hãy viết một đặc tả ngắn, nêu:

- Grain của dữ liệu đầu vào và đơn vị độ trễ.
- Cách xác định cửa sổ đã hoàn tất.
- Cách chọn baseline.
- Mẫu số, điều kiện đủ dữ liệu và trạng thái khi thiếu baseline.
- Chỉ số và ngưỡng sẽ được hiệu chỉnh như thế nào.
- Bằng chứng, chủ sở hữu và bước điều tra sau cảnh báo.

## 12. Gợi ý tự đối chiếu

### Câu 1

Có 90 đơn web với trung bình 30 USD và 10 đơn app với trung bình 60 USD:

~~~text
Trung bình = (90 × 30 + 10 × 60) / 100
           = 33 USD

Thay đổi tương đối = (33 - 45) / 45
                   ≈ -26,67%

TVD kênh = 0,5 × (|0,90 - 0,50| + |0,10 - 0,50|)
         = 0,40
~~~

Trung bình từng kênh giữ nguyên. Đây là thay đổi cơ cấu, chưa đủ thông tin để xác định nhu cầu thay đổi hay mất dữ liệu app. Cần đối soát số nguồn và tập khóa, cùng thông tin thay đổi nghiệp vụ.

### Câu 2

Web có Q1 = 20 USD, Q3 = 40 USD, IQR = 20 USD; ngưỡng trên = 40 + 1,5 × 20 = 70 USD. Ngưỡng dưới bằng -10 USD; quy tắc nghiệp vụ không âm vẫn độc lập.

one_extreme có một đơn web 500 USD ngoài hàng rào. Các đơn còn lại trong phạm vi hàng rào của kênh.

level_shift có web trong khoảng 30–70 USD, app trong khoảng 60–100 USD. Không điểm nào vượt nghiêm ngặt các hàng rào baseline. Tuy nhiên TVD theo khoảng tiền là 0,30, vượt ngưỡng 0,20 của chính sách minh họa. Chỉ kiểm tra ngoại lệ sẽ bỏ sót việc cả phân bố dịch lên.

### Câu 3

Một ngày baseline có tổng 4.500 USD. Thay một đơn 50 USD bằng 500 USD:

~~~text
Tổng mới = 4500 - 50 + 500 = 4950 USD

Trung bình = 4950 / 100 = 49,5 USD
~~~

Tỷ trọng ở b3 giảm 1 điểm phần trăm, b5 tăng 1 điểm phần trăm:

~~~text
TVD = 0,5 × (0,01 + 0,01) = 0,01
~~~

Max tăng từ 80 lên 500 USD, còn p95 theo percentile_cont vẫn 80 USD. Một chỉ số đuôi cố định cũng có thể không nhìn thấy mọi cực trị hiếm.

Trong phương án thay bằng 900 USD, tổng là 5.350 USD, trung bình là 53,5 USD, max là 900 USD. Bản ghi vẫn nằm b5 nên TVD theo năm khoảng vẫn 0,01.

Không xóa chỉ dựa trên max hoặc điểm ngoại lệ. Cần đối chiếu bản ghi nguồn, đơn vị và hợp đồng để biết đó là giao dịch lớn hợp lệ hay lỗi.

### Câu 4

Tỷ trọng baseline là web 0,50; app 0,50; partner 0. Tỷ trọng hiện tại là web 0,60; app 0; partner 0,40.

~~~text
TVD = 0,5 × (
    |0,60 - 0,50| + |0 - 0,50| + |0,40 - 0|
)
    = 0,5 × (0,10 + 0,50 + 0,40)
    = 0,50
~~~

INNER JOIN chỉ giữ web, bỏ qua app biến mất và partner mới xuất hiện. Nếu giữ mẫu số gốc nhưng chỉ cộng phần web, sẽ tính sai TVD thành 0,05; nếu còn chuẩn hóa lại sau phép nối thì lại thay đổi đối tượng đang so sánh.

Không tính được tăng tương đối của partner bằng cách chia cho tỷ trọng baseline bằng 0. Hãy ghi đây là nhóm mới có tỷ trọng hiện tại 40%.

Cần xác nhận mã partner thuộc hợp đồng hoặc thay đổi đã được chấp thuận, kiểm tra ánh xạ kênh và nguồn đóng góp. Nếu partner chỉ là mã mới do lỗi gán nhãn, cập nhật baseline để chấp nhận nó sẽ che lỗi.

### Câu 5

Median là 4. Các độ lệch tuyệt đối là 0, 0, 0, 0, 4 nên MAD = 0. Modified z-score theo công thức không xác định.

Một epsilon tùy ý làm điểm số phụ thuộc vào giá trị epsilon và đơn vị đo. Nó không chứng minh độ lệch quan sát có bất thường theo nghiệp vụ.

Có thể ghi ZERO_SCALE và chuyển sang ngưỡng chênh lệch tuyệt đối được định nghĩa cho đơn vị dữ liệu, hoặc dùng phương pháp dự phòng đã được đánh giá trên lịch sử. Cần lưu trạng thái, lý do chuyển phương pháp, baseline và phiên bản quy tắc. Nếu chưa có chính sách phù hợp, giữ trạng thái chưa đánh giá thay vì báo điểm bằng 0.

### Câu 6

Một câu trả lời hợp lý cần thể hiện các lựa chọn, không chỉ nêu “p95 tăng hơn 20% thì cảnh báo”. Ví dụ:

- Một dòng biểu diễn một bản ghi đã xử lý; độ trễ bằng mili giây theo định nghĩa thời điểm bắt đầu và kết thúc đã chốt.
- Cửa sổ [S, E) theo múi giờ xác định; kết quả cuối cùng sau thời hạn chờ dữ liệu muộn trong thỏa thuận.
- Baseline lấy các giờ tương ứng của những chu kỳ trước đã được xác nhận, có phiên bản và tránh cửa sổ hiện tại.
- Tính p95 trên bản ghi có độ trễ hợp lệ; báo riêng số thiếu, âm hoặc không đọc được. Đặt điều kiện đủ mẫu từ đánh giá thực tế, không suy ra một con số chung cho mọi nguồn.
- Nếu nhóm thiếu lịch sử hoặc không đủ mẫu, ghi trạng thái tương ứng và áp dụng phương án dự phòng chỉ khi đã định nghĩa.
- Hiệu chỉnh mức tăng tuyệt đối và tương đối trên lịch sử có sự cố, xem tác động và độ trễ phát hiện; lưu cách tính phân vị và sai số nếu gần đúng.
- Bằng chứng gồm n, p50, p95, max, phân bố theo nguồn và phiên bản triển khai. Chủ sở hữu kiểm tra tình trạng tiếp nhận, tài nguyên xử lý và thay đổi pipeline.

Cũng cần tách chậm xử lý thật với việc dữ liệu đến muộn khiến cửa sổ chưa đủ. Nếu cùng sự cố gây cảnh báo nhiều nguồn, giữ các chỉ số làm bằng chứng và quản lý việc thông báo trùng.

## 13. Tài liệu tham khảo

- [NIST — Detection of Outliers](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm): ngoại lệ tiềm năng, modified z-score và giới hạn của một số phương pháp.
- [NIST — Box Plot](https://www.itl.nist.gov/div898/handbook/eda/section3/boxplot.htm): tứ phân vị, IQR và hàng rào boxplot.
- [NIST — Box-Jenkins Model Identification](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc446.htm): tính ổn định và mùa vụ trong chuỗi thời gian.
- [PostgreSQL 16 — Aggregate Functions](https://www.postgresql.org/docs/16/functions-aggregate.html): các hàm tổng hợp và định nghĩa phân vị.
- [SciPy — ks_2samp](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html): giả định và ý nghĩa của kiểm định KS hai mẫu.
