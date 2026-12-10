# Kiểm tra đơn vị đo, tiền tệ và tỷ lệ biểu diễn

## Mục tiêu bài học

Trong module **DATA_QUALITY**, một giá trị là số hợp lệ về kiểu dữ liệu chưa chắc đã **hợp lệ về ý nghĩa**. Giá trị `500` có thể là 500 g hoặc 500 kg; `0.15` có thể có nghĩa 15%, 0,15% hoặc 15 điểm cơ bản tùy cách biểu diễn. Tương tự, `100000` chỉ có thể được diễn giải đúng khi biết đơn vị tiền tệ, chính sách số chữ số thập phân và ngữ cảnh nghiệp vụ.

Bài học thuộc chương **Tính hợp lệ (Validity)** tập trung vào quy tắc kiểm tra **đơn vị đo, tiền tệ và tỷ lệ biểu diễn**. Đây là một phần quan trọng của chất lượng dữ liệu theo sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; mục tiêu là phát hiện lỗi do **đơn vị, thang đo và biểu diễn sai ngữ nghĩa** trước khi chúng lan sang báo cáo và pipeline.

Sau bài học, người học có thể:

1. Định nghĩa **đơn vị chuẩn** và kiểm tra một phép đo có đúng **đại lượng vật lý (dimension)** hay không.
2. Kiểm tra mã tiền tệ, độ chính xác thập phân và quy tắc quy đổi ngoại tệ có nguồn tỷ giá rõ ràng.
3. Phân biệt `FRACTION`, `PERCENT` và `BPS`, chuẩn hóa tỷ lệ mà không tự suy đoán thang đo.
4. Dùng **data profiling**, PostgreSQL và Java để tìm bản ghi vi phạm và đo tỷ lệ hợp lệ.
5. Phân biệt **validity** với **accuracy** và **consistency** khi đối soát giá trị sau chuẩn hóa.
6. Đưa ra quyết định chặn/cảnh báo, cách ly, sửa và replay dữ liệu có lỗi một cách có thể kiểm toán.

## 1. Lỗi biểu diễn là lỗi dữ liệu như thế nào?

Giả sử một hệ thống đơn hàng gửi ba trường: `weight`, `amount` và `discount_rate`. Mỗi giá trị chỉ có ý nghĩa khi đi kèm metadata.

| Trường | Giá trị nguồn | Metadata | Ý nghĩa đúng | Nguy cơ khi thiếu metadata |
| --- | ---: | --- | --- | --- |
| Khối lượng | `500` | `unit = G` | 0,5 kg | Có thể bị hiểu là 500 kg. |
| Khối lượng | `2` | `unit = LB` | 0,90718474 kg | Có thể bị hiểu là 2 kg. |
| Số tiền | `125.50` | `currency = USD` | 125,50 USD | Có thể bị cộng thẳng vào VND. |
| Tỷ lệ chiết khấu | `0.15` | `scale = FRACTION` | 15% | Có thể bị hiểu là 0,15%. |
| Tỷ lệ chiết khấu | `15` | `scale = PERCENT` | 15% | Nếu nhân tiếp 100 sẽ thành 1500%. |
| Tỷ lệ chiết khấu | `1500` | `scale = BPS` | 15% | Nếu coi 1500 là % sẽ vượt quy tắc. |

Trong một hệ thống tốt, **giá trị** và **đơn vị/thang biểu diễn** phải được khai báo cùng nhau qua data contract. Một chuỗi có thể parse thành số chưa chứng minh dữ liệu có ý nghĩa phù hợp.

Ví dụ một tỷ lệ tăng trưởng `150%` có thể hợp lệ, nhưng **chiết khấu 150%** thường không hợp lệ với quy tắc chiết khấu nằm trong khoảng 0–100%. Vì vậy, điều kiện miền giá trị phải dựa vào **loại chỉ số và nghiệp vụ**, không dựa vào tên trường chứa chữ `rate`.

### 1.1. Ba câu hỏi trước khi kiểm tra

- **Giá trị thuộc đại lượng nào?** Khối lượng, thể tích, khoảng cách, thời gian, tiền tệ hay tỷ lệ không thứ nguyên?
- **Dữ liệu đang biểu diễn bằng đơn vị/thang nào?** `KG`, `G`, `LB`, `VND`, `USD`, `FRACTION`, `PERCENT` hay `BPS`?
- **Khi nào và theo quy tắc nào có thể chuyển đổi?** Hệ số khối lượng có thể cố định; tỷ giá ngoại tệ phụ thuộc thời điểm, nguồn tỷ giá và loại giao dịch; cách làm tròn phụ thuộc chính sách kế toán.

Nếu thiếu câu trả lời, việc “đoán” từ giá trị có thể làm sai dữ liệu và che dấu nguyên nhân gốc.

## 2. Kiểm tra đơn vị đo và đại lượng vật lý

### 2.1. Đơn vị chuẩn và dimension

Một **dimension** là loại đại lượng cần đo, ví dụ:

| Dimension | Đơn vị chấp nhận trong ví dụ | Đơn vị chuẩn |
| --- | --- | --- |
| `MASS` – khối lượng | `KG`, `G`, `LB` | `KG` |
| `VOLUME` – thể tích | `L`, `ML` | `L` |
| `LENGTH` – chiều dài | `M`, `CM` | `M` |
| `TIME` – khoảng thời gian | `S`, `MIN` | `S` |

Khi trường nghiệp vụ `shipment_weight` có dimension `MASS`, giá trị `1000 ML` phải bị từ chối dù `1000` là số dương và `ML` có trong từ điển đơn vị. Để chuyển thể tích sang khối lượng cần thêm **khối lượng riêng**, điều kiện vật lý và nguồn xác thực; không thể đơn giản đổi `ML` thành `G`.

Hệ số minh họa quy đổi khối lượng về kg:

\[
\text{kg} =
\begin{cases}
v & \text{nếu unit = KG},\\
v / 1000 & \text{nếu unit = G},\\
v \times 0.45359237 & \text{nếu unit = LB}.
\end{cases}
\]

Với `2 LB` ta được `0.90718474 KG`. Hệ số cố định này chỉ có nghĩa cho đơn vị khối lượng đã được khai báo; không dùng chung cho mọi trường chứa chữ `quantity`.

### 2.2. Kiểm tra đúng thứ tự

1. **Đầy đủ:** số lượng và đơn vị có mặt khi trường bắt buộc.
2. **Loại dữ liệu:** số lượng có parse được thành số chính xác không? Cột thời gian phải là thời gian, không phải số đo khối lượng.
3. **Danh mục đơn vị:** mã đơn vị có trong catalog được phê duyệt không?
4. **Dimension:** đơn vị đó thuộc đúng loại đại lượng của trường hay không?
5. **Miền giá trị:** khối lượng vận chuyển phải lớn hơn 0 hay được phép bằng 0 đối với sự kiện hủy/không có hàng?
6. **Chuyển đổi:** chỉ đổi sang đơn vị chuẩn khi các điều kiện trên đạt.
7. **Đối soát:** sau quy đổi, so với số đo thực hoặc nguồn có thẩm quyền nếu cần đánh giá accuracy.

**Không tự đổi đơn vị lạ thành đơn vị quen thuộc.** Ví dụ `"lbs"` có thể là alias hợp lệ của pound nhưng chỉ khi catalog/contract định nghĩa rõ cách chuẩn hóa. Giá trị `"LB"` khác `"ML"` cả về nghĩa và công thức chuyển đổi.

### 2.3. Chỉ số chất lượng về đơn vị đo

- `missing_unit_rows`: số dòng thiếu đơn vị bắt buộc.
- `unsupported_unit_rows`: số dòng có đơn vị không nằm trong catalog.
- `wrong_dimension_rows`: số dòng có đơn vị hợp lệ nói chung nhưng sai dimension mong đợi.
- `invalid_quantity_rows`: số dòng có giá trị lượng không phù hợp miền nghiệp vụ.
- `normalized_quantity_kg`: giá trị quy đổi trên **bản ghi đã vượt qua** các luật liên quan.

Tách riêng các loại lỗi giúp biết nên sửa **nguồn**, **mapping đơn vị** hay **quy tắc nghiệp vụ**; gộp mọi lỗi thành “invalid format” sẽ làm mất thông tin.

## 3. Kiểm tra tiền tệ và độ chính xác thập phân

### 3.1. Mã tiền tệ phải có ngữ nghĩa thống nhất

Một giao dịch phải mang mã tiền tệ được phép theo data contract, thường chuẩn hóa theo danh mục mã ISO 4217 hoặc danh mục nội bộ có kiểm soát. Trong ví dụ, hệ thống hỗ trợ `VND` và `USD`. Chuỗi `VNĐ` có thể dễ hiểu với người dùng Việt Nam nhưng **không tự được coi là `VND`** nếu chưa có chính sách alias được phê duyệt.

Các quy tắc thường gồm:

- **Đầy đủ mã:** bản ghi có số tiền nhưng thiếu currency phải bị đánh dấu.
- **Miền hỗ trợ:** currency phải tồn tại trong danh mục có hiệu lực.
- **Loại tiền được phép theo sản phẩm/thị trường:** giao dịch chỉ hỗ trợ VND không được nhận USD chỉ vì USD là mã hợp lệ.
- **Độ chính xác số tiền:** số chữ số sau dấu thập phân phải phù hợp chính sách của loại tiền và luồng giao dịch.
- **Thời gian hiệu lực:** danh mục tiền tệ và cách làm tròn cần có version nếu quy tắc thay đổi.

Trong ví dụ học tập, bảng giao dịch sử dụng chính sách:

| Currency | Số chữ số thập phân cho amount | Giá trị hợp lệ | Giá trị sai chính sách |
| --- | ---: | --- | --- |
| `VND` | 0 | `150000` | `9900.50` |
| `USD` | 2 | `125.50` | `125.507` |

Chính sách số chữ số cần xuất phát từ **định nghĩa dữ liệu và kế toán của hệ thống**. Không thể suy ra mọi API đều lưu đơn vị tiền theo cùng cách: một API có thể gửi số **đơn vị tiền chính**, API khác gửi **đơn vị nhỏ nhất** (minor units). `amount = 12345` nếu là cent tương đương 123,45 USD; nếu coi là dollar sẽ lệch 100 lần.

### 3.2. Không dùng float cho phép đo tiền tệ

Với các phép tính tài chính, ưu tiên kiểu thập phân chính xác như PostgreSQL `numeric` hoặc Java `BigDecimal`. Các kiểu nhị phân như `float`/`double` không biểu diễn chính xác tất cả phân số thập phân, nên có thể sinh sai lệch khi cộng và so sánh.

**Đừng tự làm tròn một giá trị sai độ chính xác để nó “đạt luật”.** Ví dụ `9900.50 VND` có thể là nguồn gửi sai đơn vị hoặc một hệ thống dùng quy ước thập phân khác. Cần xác minh trước khi sửa. Phép làm tròn phải có **quy tắc, thời điểm, mục đích** và được dùng nhất quán giữa các bên đối soát.

### 3.3. Đổi ngoại tệ không phải chuyển đổi đơn vị cố định

Khác với `g → kg`, quy đổi `USD → VND` cần **tỷ giá từ một nguồn được phê duyệt**, với thời điểm hiệu lực và loại tỷ giá phù hợp. Ví dụ giả định phục vụ học tập:

\[
125.50\ \text{USD}
\times 25000\ \frac{\text{VND}}{\text{USD}}
= 3{,}137{,}500\ \text{VND}.
\]

**25.000 VND/USD chỉ là tỷ giá giả định trong dữ liệu bài học, không phải tỷ giá thị trường.**

Một phép quy đổi đáng tin phải lưu: `fx_rate_id`, `base_currency`, `quote_currency`, `rate`, `effective_from`, `effective_to`, `provider`, `rate_type`, `conversion_policy_version` và `rounding_mode`. Giá trị sau quy đổi chỉ được đối soát chính xác khi đúng kỳ kế toán, snapshot và chính sách tỷ giá tương ứng.

Thiếu tỷ giá hoặc tỷ giá hết hạn là **lỗi điều kiện xử lý/đối soát**, không phải lý do để thay bừa một tỷ giá mặc định.

## 4. Kiểm tra tỷ lệ biểu diễn: fraction, percent và basis point

Một tỷ lệ có thể biểu diễn bằng nhiều thang:

| Dạng | Biểu diễn 15% | Công thức về fraction | Công thức về percent |
| --- | ---: | --- | --- |
| `FRACTION` | `0.15` | `v` | `100 × v` |
| `PERCENT` | `15` | `v / 100` | `v` |
| `BPS` – basis points | `1500` | `v / 10000` | `v / 100` |

`1 BPS = 0.01% = 0.0001` theo fraction. Vì vậy:

- `500 BPS = 5% = 0.05`.
- `25 BPS = 0.25% = 0.0025`.
- `0.2 PERCENT = 0.2% = 0.002`, **không phải 20%**.
- `0.2 FRACTION = 20%`.

Tỷ lệ chiết khấu trong ví dụ có miền hợp lệ \([0,1]\) ở dạng fraction; tương đương \([0,100]\) với `PERCENT` và \([0,10000]\) với `BPS`. Nhưng **tỷ lệ tăng trưởng** có thể lớn hơn 100%, **tỷ lệ lãi/lỗ** có thể âm và **điểm phần trăm** thể hiện mức chênh lệch giữa hai tỷ lệ, không đồng nghĩa với phần trăm thay đổi tương đối. Domain phải được xác định theo metric.

### 4.1. Lỗi thường gặp

**Sai 100 lần:** nguồn gửi `0.15 FRACTION` nhưng bảng đích xem là `0.15 PERCENT`, khiến giảm giá 15% bị hiểu là 0,15%.

**Sai 10.000 lần:** giá trị `1500 BPS` bị hiểu là fraction 1500, dẫn đến tỷ lệ vượt xa miền hợp lệ.

**Suy đoán từ khoảng giá trị:** hệ thống tự coi giá trị nhỏ hơn 1 là fraction, lớn hơn 1 là percent. Cách đó sai vì `0.2 PERCENT` là 0,2% hoàn toàn hợp lệ; nhiều trường hợp có thể mang giá trị 0 hoặc 1 mà không phân biệt được thang đo.

**Thiếu scale:** cột `discount_value` có giá trị nhưng `discount_scale` rỗng. Không được tự thêm `PERCENT` vì dữ liệu có thể đến từ nguồn dùng fraction.

**Tỷ lệ so với điểm phần trăm:** tỷ lệ giảm từ 20% xuống 15% là **giảm 5 điểm phần trăm**, còn thay đổi tương đối là `(15 - 20)/20 = -25%`; hai con số không nên dùng thay thế nhau.

### 4.2. Quy tắc cặp value + scale

Với trường chiết khấu **tùy chọn** trong ví dụ:

- Cả `discount_value` và `discount_scale` cùng `NULL`: **không có chiết khấu**, sau khi contract xác nhận trạng thái này được phép.
- Có value nhưng thiếu scale: **lỗi hợp lệ**, chưa thể diễn giải.
- Có scale nhưng thiếu value: **lỗi không nhất quán trong bản ghi**.
- Có value và scale hợp lệ: tính `discount_fraction` rồi kiểm tra trong \([0,1]\).
- Scale không thuộc `FRACTION`, `PERCENT`, `BPS`: **lỗi miền giá trị**.

Trong một hệ thống khác, hai trường cùng rỗng có thể bị coi là thiếu dữ liệu bắt buộc. Điều này thuộc về **data contract**, không phải quy tắc cố định cho mọi bảng.

## 5. Thực hành PostgreSQL: profiling và đánh dấu lỗi

Tất cả SQL dưới đây sử dụng cú pháp **PostgreSQL**, chạy theo thứ tự trong **cùng một session** vì có bảng tạm. Dữ liệu mô phỏng 12 dòng giao dịch; số tiền là **đơn vị tiền chính**, số lượng là khối lượng sản phẩm, tỷ lệ là **chiết khấu** của đơn hàng.

### 5.1. Khởi tạo dữ liệu nguồn

~~~sql
CREATE TEMP TABLE raw_sales (
    ingest_row_id   bigint PRIMARY KEY,
    batch_id        text NOT NULL,
    event_id        text,
    amount          numeric(18, 4),
    currency        text,
    quantity        numeric(18, 6),
    quantity_unit   text,
    discount_value  numeric(18, 6),
    discount_scale  text,
    event_at        timestamptz,
    ingested_at     timestamptz
);

INSERT INTO raw_sales (
    ingest_row_id, batch_id, event_id, amount, currency,
    quantity, quantity_unit, discount_value, discount_scale,
    event_at, ingested_at
) VALUES
    (1, 'b001', 'S001', 150000, 'VND', 2,    'KG', 0.05,  'FRACTION',
     '2026-12-09 08:00+00', '2026-12-09 08:03+00'),
    (2, 'b001', 'S002', 125.50, 'USD', 500,  'G',  500,   'BPS',
     '2026-12-09 08:05+00', '2026-12-09 08:07+00'),
    (3, 'b001', 'S003', 80000, 'VNĐ', 3,     'KG', 10,    'PERCENT',
     '2026-12-09 08:10+00', '2026-12-09 08:11+00'),
    (4, 'b001', 'S004', 9900.50, 'VND', 0.5, 'KG', 15,    'PERCENT',
     '2026-12-09 08:15+00', '2026-12-09 08:17+00'),
    (5, 'b001', 'S005', 19.99, 'USD', 2000,  'ML', 0.1,   'FRACTION',
     '2026-12-09 08:20+00', '2026-12-09 08:21+00'),
    (6, 'b001', 'S006', 50000, 'VND', -3,    'G',  0,     'FRACTION',
     '2026-12-09 08:25+00', '2026-12-09 08:27+00'),
    (7, 'b001', 'S007', 67000, 'VND', 750,   'G',  130,   'PERCENT',
     '2026-12-09 08:30+00', '2026-12-09 08:33+00'),
    (8, 'b001', 'S008', 89.00, 'USD', 2,     'LB', 25,    'BPS',
     '2026-12-09 08:35+00', '2026-12-09 08:40+00'),
    (9, 'b001', 'S009', 60000, 'VND', 1000,  'G',  0.2,   'PERCENT',
     '2026-12-09 08:45+00', '2026-12-09 08:47+00'),
    (10,'b001', 'S010', 15.70, 'USD', 2,     'KG', 0.1,   NULL,
     '2026-12-09 08:50+00', '2026-12-09 08:55+00'),
    (11,'b001', 'S011', 7.25,  'USD', 400,   'G',  NULL,  NULL,
     '2026-12-09 09:00+00', '2026-12-09 09:45+00'),
    (12,'b001', 'S012', 100000,'VND', NULL,  NULL, 20,   'PERCENT',
     '2026-12-09 09:05+00', '2026-12-09 09:07+00');
~~~

Dữ liệu có bảy dòng lỗi chủ đích: `S003` mã tiền ngoài catalog; `S004` VND mang phần lẻ; `S005` dùng ML cho trường khối lượng; `S006` lượng âm; `S007` chiết khấu 130%; `S010` thiếu thang tỷ lệ; `S012` thiếu cả số lượng và đơn vị. `S009` có chiết khấu **0,2%** hợp lệ về scale nhưng có thể cần điều tra nếu chương trình bán hàng dự kiến 20%. `S011` đến muộn 45 phút, đồng thời cả hai trường chiết khấu đều rỗng và được policy minh họa cho phép.

### 5.2. Catalog đơn vị và tiền tệ

Trong thực tế catalog phải có version, hiệu lực, chủ sở hữu và alias đã được phê duyệt. Dùng bảng tạm để bài thực hành tái lập được:

~~~sql
CREATE TEMP TABLE currency_rules (
    currency_code text PRIMARY KEY,
    minor_digits integer NOT NULL CHECK (minor_digits BETWEEN 0 AND 6)
);

INSERT INTO currency_rules VALUES
    ('VND', 0),
    ('USD', 2);

CREATE TEMP TABLE unit_rules (
    unit_code text PRIMARY KEY,
    dimension text NOT NULL,
    factor_to_kg numeric(18, 9)
);

INSERT INTO unit_rules VALUES
    ('KG', 'MASS', 1.000000000),
    ('G',  'MASS', 0.001000000),
    ('LB', 'MASS', 0.453592370),
    ('ML', 'VOLUME', NULL);
~~~

Ta cố ý đưa `ML` vào catalog với `dimension='VOLUME'` để phân biệt **đơn vị có tồn tại** với **đơn vị phù hợp cho trường khối lượng**.

### 5.3. Chuẩn hóa ký hiệu, giữ nguyên giá trị raw

~~~sql
CREATE TEMP VIEW normalized_sales AS
SELECT
    r.*,
    NULLIF(UPPER(BTRIM(currency)), '') AS currency_code,
    NULLIF(UPPER(BTRIM(quantity_unit)), '') AS unit_code,
    NULLIF(UPPER(BTRIM(discount_scale)), '') AS scale_code
FROM raw_sales r;
~~~

Ở đây chỉ chuẩn hóa hoa/thường và khoảng trắng ở hai đầu. **Không tự thay `VNĐ` bằng `VND`**, không tự đổi `ML` thành `G` và không tự thêm scale cho dòng thiếu. Giá trị gốc vẫn có trong bảng raw để điều tra.

### 5.4. Tính cờ lỗi theo từng luật

~~~sql
CREATE TEMP VIEW sales_flags AS
SELECT
    n.*,
    c.minor_digits,
    u.dimension AS unit_dimension,
    u.factor_to_kg,

    (n.currency_code IS NULL OR c.currency_code IS NULL)
        AS invalid_currency,

    (n.amount IS NULL OR n.amount <= 0)
        AS invalid_amount,

    (
        c.minor_digits IS NOT NULL
        AND n.amount IS NOT NULL
        AND n.amount <> ROUND(n.amount, c.minor_digits)
    ) AS invalid_amount_precision,

    (n.quantity IS NULL OR n.quantity <= 0)
        AS invalid_quantity,

    (n.unit_code IS NULL OR u.unit_code IS NULL)
        AS missing_or_unknown_unit,

    (
        u.unit_code IS NOT NULL
        AND u.dimension <> 'MASS'
    ) AS wrong_dimension,

    (
        (n.discount_value IS NULL AND n.scale_code IS NOT NULL)
        OR (
            n.discount_value IS NOT NULL
            AND (
                n.scale_code IS NULL
                OR n.scale_code NOT IN ('FRACTION', 'PERCENT', 'BPS')
            )
        )
    ) AS invalid_discount_scale,

    CASE
        WHEN n.discount_value IS NULL OR n.scale_code IS NULL
            THEN FALSE
        WHEN n.scale_code = 'FRACTION'
            THEN n.discount_value < 0 OR n.discount_value > 1
        WHEN n.scale_code = 'PERCENT'
            THEN n.discount_value < 0 OR n.discount_value > 100
        WHEN n.scale_code = 'BPS'
            THEN n.discount_value < 0 OR n.discount_value > 10000
        ELSE FALSE
    END AS invalid_discount_range,

    CASE
        WHEN n.quantity > 0
         AND u.dimension = 'MASS'
         AND u.factor_to_kg IS NOT NULL
            THEN n.quantity * u.factor_to_kg
        ELSE NULL
    END AS quantity_kg,

    CASE
        WHEN n.discount_value IS NULL AND n.scale_code IS NULL
            THEN 0::numeric
        WHEN n.scale_code = 'FRACTION'
            THEN n.discount_value
        WHEN n.scale_code = 'PERCENT'
            THEN n.discount_value / 100
        WHEN n.scale_code = 'BPS'
            THEN n.discount_value / 10000
        ELSE NULL
    END AS discount_fraction
FROM normalized_sales n
LEFT JOIN currency_rules c
  ON c.currency_code = n.currency_code
LEFT JOIN unit_rules u
  ON u.unit_code = n.unit_code;
~~~

Truy vấn trên tạo hai loại kết quả:

- **Cờ vi phạm**: mỗi phép kiểm tra trả về true/false. Một bản ghi có thể vi phạm nhiều quy tắc.
- **Giá trị chuẩn hóa tạm**: `quantity_kg` và `discount_fraction`. Chỉ dùng các giá trị này để công bố khi **tất cả luật bắt buộc liên quan đã đạt**. Ví dụ một discount 130% vẫn có thể được tính là fraction 1,3 để điều tra, nhưng **không phải tỷ lệ được chấp nhận**.

Với `ROUND(amount, minor_digits)`, SQL xác định một amount có phần thập phân vượt chính sách hay không; **không dùng giá trị đã làm tròn để âm thầm sửa dữ liệu gốc**. Số tiền nguồn 9900,50 VND sẽ bị gắn lỗi thay vì được đổi thành 9901.

### 5.5. Gom cờ thành bảng vi phạm và đo ảnh hưởng

~~~sql
CREATE TEMP VIEW evaluated_sales AS
SELECT
    f.*,
    (
        f.invalid_currency
        OR f.invalid_amount
        OR f.invalid_amount_precision
        OR f.invalid_quantity
        OR f.missing_or_unknown_unit
        OR f.wrong_dimension
        OR f.invalid_discount_scale
        OR f.invalid_discount_range
    ) AS hard_failed,
    (
        f.event_at IS NOT NULL
        AND f.ingested_at IS NOT NULL
        AND f.ingested_at - f.event_at > INTERVAL '30 minutes'
    ) AS late_warning
FROM sales_flags f;

CREATE TEMP VIEW sales_violations AS
SELECT
    s.ingest_row_id,
    s.batch_id,
    s.event_id,
    v.rule_code
FROM evaluated_sales s
CROSS JOIN LATERAL (
    VALUES
        ('CURRENCY_UNKNOWN', s.invalid_currency),
        ('AMOUNT_INVALID', s.invalid_amount),
        ('AMOUNT_PRECISION', s.invalid_amount_precision),
        ('QUANTITY_INVALID', s.invalid_quantity),
        ('UNIT_REQUIRED_OR_UNKNOWN', s.missing_or_unknown_unit),
        ('WRONG_DIMENSION', s.wrong_dimension),
        ('DISCOUNT_SCALE_INVALID', s.invalid_discount_scale),
        ('DISCOUNT_RANGE_INVALID', s.invalid_discount_range)
) AS v(rule_code, violated)
WHERE v.violated IS TRUE;

SELECT rule_code, COUNT(*) AS violation_occurrences
FROM sales_violations
GROUP BY rule_code
ORDER BY rule_code;

SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS invalid_rows,
    COUNT(*) FILTER (WHERE NOT hard_failed) AS valid_rows,
    COUNT(*) FILTER (WHERE late_warning) AS late_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE NOT hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS valid_row_pct
FROM evaluated_sales;
~~~

Kết quả tham chiếu:

| Rule | Bản ghi | Số lượt |
| --- | --- | ---: |
| `CURRENCY_UNKNOWN` | S003 | 1 |
| `AMOUNT_PRECISION` | S004 | 1 |
| `WRONG_DIMENSION` | S005 | 1 |
| `QUANTITY_INVALID` | S006, S012 | 2 |
| `DISCOUNT_RANGE_INVALID` | S007 | 1 |
| `DISCOUNT_SCALE_INVALID` | S010 | 1 |
| `UNIT_REQUIRED_OR_UNKNOWN` | S012 | 1 |
| **Tổng** | | **8 lượt** |

Có **12 dòng**, **7 dòng vi phạm ít nhất một hard rule**, **5 dòng hợp lệ** về các quy tắc ở ví dụ và **1 dòng đến muộn** (S011). Tỷ lệ dòng đạt là **5/12 = 41,67%**. Tổng **8 lượt vi phạm** khác với **7 dòng lỗi** vì S012 thiếu cả số lượng và đơn vị. Đây là lý do khi đo số dòng ảnh hưởng phải dùng `COUNT(DISTINCT ingest_row_id)` hoặc cờ tổng `hard_failed`; không cộng lượt lỗi thành số dòng.

Trên tập này, `S009` có `discount_fraction = 0.002`; nếu chương trình khuyến mại kỳ vọng 20%, vấn đề sẽ được phát hiện bằng **đối soát accuracy với chính sách khuyến mại**, không phải bằng điều kiện miền giá trị 0–100%.

### 5.6. Profile theo nhóm để tìm nguồn lỗi tập trung

~~~sql
SELECT
    batch_id,
    COALESCE(currency_code, '<MISSING>') AS currency_group,
    COALESCE(scale_code, '<MISSING>') AS scale_group,
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS invalid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS invalid_row_pct
FROM evaluated_sales
GROUP BY
    batch_id,
    COALESCE(currency_code, '<MISSING>'),
    COALESCE(scale_code, '<MISSING>')
ORDER BY batch_id, currency_group, scale_group;
~~~

Việc tách theo tiền tệ và thang tỷ lệ có thể cho thấy lỗi tập trung ở một hệ thống gửi `BPS` hoặc một thị trường có mã tiền không đúng. Trong môi trường thật nên phân nhóm thêm theo `source_system`, `schema_version`, `partition` và chủ sở hữu. **Không lấy trung bình phần trăm giữa các nhóm có kích thước khác nhau**; khi tổng hợp phải cộng tử số và mẫu số rồi chia.

## 6. Quy đổi an toàn sau khi kiểm tra hợp lệ

### 6.1. Đơn vị đo

Đối với dòng vượt hard rules, có thể ghi số lượng quy đổi về kg:

~~~sql
SELECT
    event_id,
    quantity,
    unit_code,
    quantity_kg
FROM evaluated_sales
WHERE NOT hard_failed
ORDER BY ingest_row_id;
~~~

Một số kết quả dễ kiểm tra:

| Event | Giá trị nguồn | Giá trị chuẩn |
| --- | --- | --- |
| S001 | 2 KG | 2,000000000 kg |
| S002 | 500 G | 0,500000000 kg |
| S008 | 2 LB | 0,907184740 kg |
| S009 | 1000 G | 1,000000000 kg |

Nếu cần tổng hợp khối lượng, hãy cộng **giá trị đã chuẩn hóa theo cùng dimension**, không cộng số `2 + 500 + 2 + 1000` rồi gọi đó là kg.

### 6.2. Tỷ lệ biểu diễn

~~~sql
SELECT
    event_id,
    discount_value,
    scale_code,
    discount_fraction,
    discount_fraction * 100 AS discount_percent
FROM evaluated_sales
WHERE NOT hard_failed
ORDER BY ingest_row_id;
~~~

Một số kết quả:

| Event | Nguồn | Fraction | Phần trăm |
| --- | --- | ---: | ---: |
| S001 | 0,05 FRACTION | 0,05 | 5% |
| S002 | 500 BPS | 0,05 | 5% |
| S008 | 25 BPS | 0,0025 | 0,25% |
| S009 | 0,2 PERCENT | 0,002 | 0,2% |
| S011 | Không khai báo chiết khấu | 0 (theo contract) | 0% |

Một phép kiểm tra tốt vẫn lưu **giá trị ban đầu và mã scale**, vì kết quả chuẩn hóa 0,05 không cho biết nó đến từ 5% hay 500 BPS. Dữ liệu nguồn giúp điều tra khi mapping thay đổi.

### 6.3. Ngoại tệ và thời điểm tỷ giá

Ví dụ có một bảng tỷ giá **giả định**. Hệ thống thật phải lấy nguồn tỷ giá đã được nghiệp vụ phê duyệt và xác định loại tỷ giá (giao ngay, hạch toán, mua/bán, v.v.).

~~~sql
CREATE TEMP TABLE fx_quotes (
    fx_rate_id       text PRIMARY KEY,
    base_currency    text NOT NULL,
    quote_currency   text NOT NULL,
    quote_per_base   numeric(20, 8) NOT NULL
                     CHECK (quote_per_base > 0),
    effective_from   timestamptz NOT NULL,
    effective_to     timestamptz NOT NULL,
    CHECK (effective_from < effective_to)
);

INSERT INTO fx_quotes VALUES
    ('EDU-FX-001', 'USD', 'VND', 25000.00000000,
     '2026-12-09 00:00+00', '2026-12-10 00:00+00');

SELECT
    s.event_id,
    s.amount AS original_amount_usd,
    q.fx_rate_id,
    q.quote_per_base,
    s.amount * q.quote_per_base AS amount_vnd_unrounded
FROM evaluated_sales s
JOIN fx_quotes q
  ON q.base_currency = s.currency_code
 AND q.quote_currency = 'VND'
 AND s.event_at >= q.effective_from
 AND s.event_at < q.effective_to
WHERE s.currency_code = 'USD'
  AND NOT s.hard_failed
ORDER BY s.ingest_row_id;
~~~

Ví dụ S002: `125,50 USD × 25.000 = 3.137.500 VND`. Truy vấn cố ý trả về số **chưa làm tròn**; bước tính kết quả tài chính phải áp dụng đúng chính sách làm tròn và nghiệp vụ. Trong sản xuất còn phải kiểm tra **mỗi giao dịch khớp đúng một quote** và **không bị bỏ sót khi quote không tồn tại**. Một `INNER JOIN` chỉ trả về các dòng có quote, có thể che trường hợp thiếu tỷ giá. Dùng `LEFT JOIN` và đếm `missing_fx_quote_rows` trước quality gate.

**Sự có mặt của tỷ giá không chứng minh accuracy:** giá trị VND sau quy đổi vẫn có thể khác sổ kế toán vì nguồn sử dụng kỳ chốt khác, phí, hoàn tiền hoặc quy tắc làm tròn khác.

## 7. Kiểm tra bằng Java 17+ với BigDecimal

Ở tầng ứng dụng hoặc streaming pipeline, Java có thể kiểm tra các trường sớm. Ví dụ sau dùng **Java 17+**, chỉ sử dụng thư viện chuẩn. Cách xử lý đơn vị và thang tỷ lệ tương ứng với SQL ở trên, với mã lỗi ổn định để ghi vào báo cáo chất lượng.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class MeasurementValidity {
    record Sale(
        String eventId,
        BigDecimal amount,
        String currency,
        BigDecimal quantity,
        String quantityUnit,
        BigDecimal discountValue,
        String discountScale,
        Instant eventAt,
        Instant ingestedAt
    ) {}

    record Result(
        List<String> errors,
        List<String> warnings,
        BigDecimal quantityKg,
        BigDecimal discountFraction
    ) {
        boolean hardPassed() { return errors.isEmpty(); }
    }

    private static final Map<String, Integer> MINOR_DIGITS =
        Map.of("VND", 0, "USD", 2);

    private static final Map<String, BigDecimal> TO_KG =
        Map.of(
            "KG", BigDecimal.ONE,
            "G", new BigDecimal("0.001"),
            "LB", new BigDecimal("0.45359237")
        );

    private static final Set<String> DISCOUNT_SCALES =
        Set.of("FRACTION", "PERCENT", "BPS");

    private static String normalize(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static Result validate(Sale sale) {
        List<String> errors = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        String currency = normalize(sale.currency());
        String unit = normalize(sale.quantityUnit());
        String scale = normalize(sale.discountScale());

        Integer minorDigits = currency == null ? null : MINOR_DIGITS.get(currency);
        if (minorDigits == null) {
            errors.add("CURRENCY_UNKNOWN");
        }

        if (sale.amount() == null || sale.amount().signum() <= 0) {
            errors.add("AMOUNT_INVALID");
        } else if (minorDigits != null
                && sale.amount().stripTrailingZeros().scale() > minorDigits) {
            errors.add("AMOUNT_PRECISION");
        }

        if (sale.quantity() == null || sale.quantity().signum() <= 0) {
            errors.add("QUANTITY_INVALID");
        }

        BigDecimal factor = unit == null ? null : TO_KG.get(unit);
        if (factor == null) {
            errors.add("UNIT_REQUIRED_OR_WRONG_DIMENSION");
        }

        BigDecimal quantityKg =
            sale.quantity() != null && sale.quantity().signum() > 0
                && factor != null ? sale.quantity().multiply(factor) : null;

        BigDecimal discountFraction = null;
        if (sale.discountValue() == null && scale == null) {
            discountFraction = BigDecimal.ZERO;
        } else if (sale.discountValue() == null
                || scale == null || !DISCOUNT_SCALES.contains(scale)) {
            errors.add("DISCOUNT_SCALE_INVALID");
        } else {
            discountFraction = switch (scale) {
                case "FRACTION" -> sale.discountValue();
                case "PERCENT" -> sale.discountValue()
                    .divide(new BigDecimal("100"));
                case "BPS" -> sale.discountValue()
                    .divide(new BigDecimal("10000"));
                default -> throw new IllegalStateException("Unknown scale");
            };
            if (discountFraction.compareTo(BigDecimal.ZERO) < 0
                    || discountFraction.compareTo(BigDecimal.ONE) > 0) {
                errors.add("DISCOUNT_RANGE_INVALID");
            }
        }

        if (sale.eventAt() == null || sale.ingestedAt() == null) {
            errors.add("EVENT_TIME_REQUIRED");
        } else if (Duration.between(sale.eventAt(), sale.ingestedAt())
                .compareTo(Duration.ofMinutes(30)) > 0) {
            warnings.add("LATE_ARRIVAL");
        }

        return new Result(List.copyOf(errors), List.copyOf(warnings),
            quantityKg, discountFraction);
    }

    public static void main(String[] args) {
        Sale sample = new Sale(
            "S002", new BigDecimal("125.50"), "USD",
            new BigDecimal("500"), "G",
            new BigDecimal("500"), "BPS",
            Instant.parse("2026-12-09T08:05:00Z"),
            Instant.parse("2026-12-09T08:07:00Z")
        );

        Result result = validate(sample);
        System.out.println(result.hardPassed());      // true
        System.out.println(result.quantityKg());      // 0.500
        System.out.println(result.discountFraction()); // 0.05
    }
}
~~~

Lưu ý: ví dụ Java gom **mã đơn vị không được hỗ trợ** và **sai dimension** vào một lỗi `UNIT_REQUIRED_OR_WRONG_DIMENSION` vì bản demo chỉ cho phép khối lượng; SQL phân biệt hai loại này. Để kiểm tra tính tương đương giữa các điểm thực thi, hệ thống thực phải thống nhất **rule ID**, phạm vi, precision, phiên bản catalog, cách làm tròn và các test case chung.

Java `BigDecimal` giúp tránh sai số nhị phân khi cộng tiền, nhưng **không tự chọn tỷ giá hay quy tắc làm tròn**. Những quyết định đó thuộc hợp đồng nghiệp vụ.

## 8. Data profiling, bất thường và phân tích nguyên nhân

Kiểm tra từng dòng cho biết lỗi cụ thể. **Data profiling theo lô/nguồn/phân vùng** giúp xác định lỗi bùng phát ở đâu:

- Tỷ lệ mã tiền không nằm trong catalog tăng sau lần cập nhật SDK.
- Một nguồn chuyển từ `PERCENT` sang `FRACTION` mà không thông báo schema, làm phân bố giá trị thay đổi khoảng 100 lần.
- Khối lượng trung vị tăng từ vài kg lên hàng nghìn kg do lỗi mapping `G`/`KG`.
- Tỷ lệ giá trị VND có phần thập phân tăng bất thường.
- Số lượng bản ghi bị từ chối vì `ML` trong trường `MASS` tăng sau khi hợp nhất nguồn sản phẩm.
- Tỷ lệ chiết khấu tập trung tại 0,2% khi hợp đồng khuyến mại quy định 20%.

Các tín hiệu trên là **điểm bắt đầu điều tra**. Đừng tự động kết luận biến động lớn là lỗi: chương trình khuyến mại, sản phẩm mới hoặc thay đổi thị trường cũng có thể khiến phân bố thay đổi hợp lệ.

### 8.1. Phân biệt hợp lệ và chính xác

Giả sử S009 ghi `discount_value = 0.2`, `discount_scale = PERCENT`. Đây là **0,2% hợp lệ**, không phải 20%. Nếu chương trình khuyến mại đã được phê duyệt đặt 20%, ta cần một kiểm tra **accuracy/consistency giữa dữ liệu đơn và dữ liệu campaign**, ví dụ:

~~~sql
WITH campaign_terms(event_id, approved_discount_fraction) AS (
    VALUES
        ('S009', 0.20::numeric)
)
SELECT
    s.event_id,
    s.discount_value,
    s.scale_code,
    s.discount_fraction,
    c.approved_discount_fraction
FROM evaluated_sales s
JOIN campaign_terms c
  ON c.event_id = s.event_id
WHERE NOT s.hard_failed
  AND s.discount_fraction
      IS DISTINCT FROM c.approved_discount_fraction;
~~~

Truy vấn chỉ ra S009 có `0.002` so với kỳ vọng `0.20`. Kết luận nguồn nào sai cần dựa trên **thời điểm áp dụng campaign, rule version và nguồn xác thực**. Nếu campaign không có bản ghi đối chiếu, phải ghi nhận riêng `UNMATCHED` thay vì coi dòng đó là đúng.

### 8.2. Đối chiếu tập dữ liệu và pipeline

Sau khi normalize, nên đo các bất biến:

- **Không mất dòng ngoài ý muốn:** số dòng raw = số dòng accepted + quarantined nếu mỗi dòng phải thuộc đúng một trong hai nhánh.
- **Không cộng khác tiền tệ:** muốn tổng doanh thu cần quy đổi theo chính sách và lưu nguyên giá trị/currency.
- **Đúng dimension:** chỉ cộng `quantity_kg` cho nhóm có cùng ý nghĩa vật lý.
- **Đúng thang đo:** mọi discount được đưa về `FRACTION` với metadata nguồn; không cộng các giá trị percent/BPS thô.
- **Đúng thời gian:** kiểm tra độ trễ từng sự kiện và độ mới của tập curated, không đánh đồng với số bản ghi hợp lệ.
- **Đủ số lượng nguồn:** 0 bản ghi sai đơn vị không chứng minh nhận đủ sự kiện/partition; cần manifest và anti-join khóa để đo completeness.

## 9. Đặt quality gate và xử lý lỗi

Một chính sách minh họa:

| Rule | Cấp | Severity | Hành động |
| --- | --- | --- | --- |
| Không có currency hoặc currency ngoài catalog | Trường | BLOCK | Cách ly, xác minh mã tiền tệ tại nguồn. |
| Số tiền âm/sai precision cho loại giao dịch đã quy định | Trường + nghiệp vụ | BLOCK | Không tự làm tròn hoặc đổi dấu. |
| Đơn vị ngoài catalog hoặc sai dimension | Trường + data contract | BLOCK | Sửa mapping hoặc contract có kiểm soát. |
| Discount có value nhưng thiếu scale; rate ngoài miền | Bản ghi | BLOCK | Yêu cầu nguồn phát lại thông tin đầy đủ. |
| Không có FX quote ở kỳ cần đối soát | Quan hệ/đối soát | HOLD, quá hạn → BLOCK | Chờ nguồn quote hợp lệ, không đoán tỷ giá. |
| Phân bố discount/khối lượng dịch chuyển mạnh | Tập dữ liệu | WARN/INVESTIGATE | So baseline, chiến dịch và phiên bản nguồn. |
| Sự kiện đến muộn hơn 30 phút | Quy trình | WARN hoặc BLOCK theo SLA | Cảnh báo backlog, tính lại cửa sổ nếu cần. |

Với tập dữ liệu ví dụ có **7/12 dòng vi phạm hard rule**, một quality gate yêu cầu không có lỗi bắt buộc nên **BLOCK** việc công bố nguyên lô vào bảng dữ liệu tin cậy. Nếu consumer cho phép partial publish, cần công bố rõ số dòng accepted/quarantined, nguyên nhân thiếu, watermark và kế hoạch replay. **Không công bố như dữ liệu đầy đủ** khi chưa có bằng chứng.

### 9.1. Quy trình xử lý một bản ghi sai đơn vị/thang

1. **Phát hiện:** ghi `rule_code`, `run_id`, `batch_id`, `event_id`, raw value, raw unit/scale và snapshot.
2. **Cách ly:** giữ raw bất biến hoặc tham chiếu payload gốc; không sửa trực tiếp để “đẹp metric”.
3. **Xác minh nguồn:** kiểm tra data contract, phiên bản API, cấu hình mapping và nghiệp vụ liên quan.
4. **Sửa đúng nguyên nhân:** ví dụ nguồn gửi sai `G` thay vì `KG` thì sửa tại producer hoặc mapping có version; không sửa bằng suy đoán dựa trên độ lớn của số.
5. **Replay idempotent:** xử lý lại theo khóa sự kiện, tránh trùng hoặc tạo phiên bản sai.
6. **Đo lại và đối soát:** kiểm tra toàn bộ luật, nguồn khối lượng/tiền/tỷ lệ, số dòng, khóa và tổng nghiệp vụ.
7. **Mở gate:** chỉ khi policy cho phép; nếu dùng ngoại lệ phải có chủ sở hữu, thời hạn và ghi chú ảnh hưởng đến consumer.

Nếu dữ liệu lỗi đã vào báo cáo, cần xác định dashboard, mô hình, hóa đơn hay API bị ảnh hưởng để tính lại và xử lý theo quy trình tổ chức.

## 10. Bài tập thực hành

Chạy các truy vấn và đoạn Java trong bài, sau đó trả lời:

1. **Đơn vị:** quy đổi `500 G`, `2 LB` và `2 KG` sang kg. Tại sao `2000 ML` không được tự đổi sang kg?
2. **Tiền tệ:** vì sao `9900.50 VND` bị gắn cờ trong ví dụ? Khi nguồn dùng minor units thay vì major units, cần thêm metadata nào?
3. **Tỷ lệ:** tính fraction và percent của `0.2 PERCENT`, `0.2 FRACTION`, `500 BPS` và `25 BPS`. Giải thích vì sao không thể tự đoán scale từ giá trị.
4. **Profiling:** chạy `sales_violations`, xác nhận 8 lượt lỗi, 7 dòng bị ảnh hưởng và 5 dòng đạt hard rules; nêu nguyên nhân S012 tạo hai lượt lỗi.
5. **Đổi contract:** nếu sản phẩm được phép bán theo thể tích, đề xuất thay đổi `expected_dimension`, catalog và conversion phù hợp thay vì sửa mọi `ML` thành `G`.
6. **Đối soát accuracy:** S009 hợp lệ về discount scale nhưng sai so với chương trình khuyến mại giả định. Phép kiểm tra thuộc chiều nào và cần nguồn gì để xác nhận?
7. **Java:** sửa mẫu S002 thành `"VNĐ"` và chuyển `discountScale` thành `null`; dự kiến các mã lỗi nào?
8. **Đổi tỷ giá:** giả sử nguồn chỉ cung cấp quote USD/VND cho nửa đầu ngày. Nên xử lý thế nào khi giao dịch buổi chiều không tìm thấy quote có hiệu lực?
9. **Tổng hợp đa tiền tệ:** thiết kế một báo cáo gồm USD và VND sao cho không cộng raw amount trực tiếp, có thể kiểm toán tỷ giá và chính sách làm tròn.
10. **Quality gate:** thiết kế ít nhất ba kiểm tra hard và hai cảnh báo cho pipeline xử lý đơn hàng nhiều đơn vị đo/tỷ lệ biểu diễn; mô tả cách tính lại sau replay.

### Đáp án tham chiếu

- `500 G = 0,5 KG`; `2 LB = 0,90718474 KG`; `2 KG = 2 KG`. `ML` là đơn vị thể tích, khác dimension khối lượng.
- `0.2 PERCENT = 0.002 FRACTION = 0,2%`; `0.2 FRACTION = 20%`; `500 BPS = 5%`; `25 BPS = 0,25%`.
- `S004` bị lỗi độ chính xác VND theo chính sách ví dụ; `S012` thiếu cả quantity và unit.
- Bảng gồm **12 dòng**, **8 lượt vi phạm**, **7 dòng lỗi**, **5 dòng vượt hard rules** và **1 dòng đến muộn**.
- `S009` có discount hợp lệ về miền và scale, nhưng muốn kết luận đúng với chương trình thực tế phải đối soát với campaign được phê duyệt cùng thời điểm.
- S002 đổi sang `VNĐ` và thiếu `discountScale` (trong khi value vẫn có) sẽ phát hiện `CURRENCY_UNKNOWN` và `DISCOUNT_SCALE_INVALID`.
- Một tỷ giá không có hiệu lực tại thời điểm giao dịch cần được coi là **thiếu bằng chứng đối soát**; không dùng tỷ giá gần nhất nếu contract chưa cho phép.

## Ghi nhớ

**Validity của đơn vị đo, tiền tệ và tỷ lệ biểu diễn phụ thuộc vào cả giá trị lẫn metadata ngữ nghĩa.** Một số được parse đúng vẫn có thể thuộc sai dimension, sai currency, sai precision hoặc sai scale. Hãy lưu nguyên trạng dữ liệu nguồn, kiểm tra bằng catalog/contract có version, chuẩn hóa bằng phép chuyển đổi được phê duyệt, đo tỷ lệ vi phạm theo mẫu số rõ ràng và đối soát với nguồn có thẩm quyền. Chất lượng dữ liệu đáng tin đòi hỏi đủ cả sáu chiều: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
