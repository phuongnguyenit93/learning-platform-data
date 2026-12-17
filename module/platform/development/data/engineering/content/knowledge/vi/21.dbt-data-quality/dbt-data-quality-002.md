# Viết data test tùy chỉnh theo quy tắc nghiệp vụ

Một bảng có khóa duy nhất và các cột không null vẫn có thể chứa đơn đã hoàn tất nhưng chưa thu đủ tiền, một giá trị đơn không khớp các dòng hàng hoặc một báo cáo bỏ mất một ngày. Các điều kiện đó phụ thuộc vào ý nghĩa dữ liệu, nên cần được diễn đạt bằng quy tắc nghiệp vụ có thể kiểm chứng.

Data test tùy chỉnh trong dbt biến một quy tắc thành truy vấn tìm các trường hợp vi phạm. Thiết kế tốt phải chỉ rõ điều gì được coi là sai, phạm vi nào được kiểm tra và bằng chứng nào giúp người phụ trách giải quyết. Một truy vấn trả rỗng chỉ có giá trị khi nó thực sự đã đánh giá đúng tập dữ liệu và đúng hợp đồng.

Bài học xây dựng các kiểm tra cho giá trị đơn hàng, trạng thái thanh toán và một mart theo ngày. Các bảng, SQL, YAML và lệnh là ví dụ học tập; bài không thực thi dbt hoặc các truy vấn. Cú pháp kiểu dữ liệu, phép so null và khả năng cấu hình cần được xác nhận trên runtime, adapter và nền tảng sử dụng.

## 1. Bắt đầu bằng một quy tắc có thể bị bác bỏ

### 1.1. Từ phát biểu mơ hồ tới điều kiện kiểm tra

“Đơn hàng phải đúng” không tạo được một test hữu ích. Cần xác định grain, trường dữ liệu, miền áp dụng và trạng thái không đáp ứng quy tắc.

Ví dụ contract của bài:

```text
Một hàng orders là trạng thái hiện tại của một đơn checkout.
Mỗi đơn phải có ít nhất một dòng hàng trong snapshot nguồn đầy đủ.
Giá trị đơn = tổng(quantity × unit_price) - order_discount.
Đơn COMPLETED phải có captured amount bằng giá trị đơn đã khai báo.
Đơn OPEN được phép chưa thu hoặc thu một phần, không được thu vượt giá trị đơn.
```

Các quy tắc này chỉ áp cho mô hình học tập đã nêu. Một hệ thống thật có thuế, phí, hoàn tiền, thanh toán vượt, đa tiền tệ hoặc trạng thái đối soát khác cần công thức và ngoại lệ riêng. Không đặt điều kiện “captured không bao giờ vượt order total” như một chân lý cho mọi nguồn.

### 1.2. Viết cả phạm vi và ngoại lệ trước khi viết SQL

Một hồ sơ quy tắc nên trả lời:

| Câu hỏi | Ví dụ quyết định |
|---|---|
| Đối tượng nào bị kiểm? | Mỗi source/order trong snapshot S6 |
| Trạng thái nào áp dụng? | COMPLETED cần thu đủ; OPEN cho phép thu một phần |
| Dữ liệu nào là căn cứ? | Dòng hàng, discount header và payment state cùng snapshot |
| Thiếu dữ kiện có nghĩa gì? | Không có line là lỗi; không có payment có thể hợp lệ với OPEN |
| Sai số có được chấp nhận? | Amount chính xác, không dùng tolerance trong fixture |
| Có khoảng chờ không? | S6 đã chốt đầy đủ, không áp grace period cho bài |
| Ai xử lý kết quả? | Chủ nguồn hoặc model theo loại sai lệch đã được xác định |

Nếu các đội chưa thống nhất công thức, data test sẽ chỉ tự động hóa một giả định chưa được xác nhận. Giữ quy tắc và expected có thể review trước khi biến nó thành điều kiện chặn công bố.

### 1.3. Quy tắc nghiệp vụ bổ sung cho kiểm tra cấu trúc

Các kiểm tra khóa, kiểu và quan hệ vẫn cần thiết. Một test so captured với order total không tự phát hiện payment ID trùng nếu hai bản sao đã làm captured trông như vừa đủ.

Ngược lại, mọi payment ID đều duy nhất cũng không chứng minh một đơn COMPLETED đã có đủ khoản thu. Chọn các lớp kiểm tra có khả năng phát hiện những rủi ro khác nhau, tránh coi một test phức tạp là thay thế cho tất cả precondition.

## 2. Data test tùy chỉnh trả ra điều gì?

### 2.1. Truy vấn mô tả tập vi phạm

Một SQL data test thường viết theo hướng:

```sql
SELECT các_khóa_và_bằng_chứng
FROM dữ_liệu_cần_kiểm
WHERE điều_kiện_vi_phạm;
```

Truy vấn trả những trường hợp không đáp ứng contract, không phải các hàng hợp lệ. Theo cấu hình mặc định thông dụng, không có hàng vi phạm là điều kiện đạt; dự án có thể thay severity, ngưỡng hoặc cách tính failure nên phải xem cấu hình hiệu lực trước khi diễn giải.

Nếu viết SELECT COUNT(*) trên các hàng vi phạm, SQL vẫn có thể trả một hàng chứa số 0 khi không có lỗi. Với một test đánh giá số hàng trả về, nó có thể bị coi là có một failure. Không thay query hàng vi phạm bằng một bảng thống kê mà quên điều chỉnh cơ chế đánh giá.

### 2.2. Singular test và generic test

| Cách tổ chức | Phù hợp khi | Ví dụ trong bài |
|---|---|---|
| Singular SQL data test | Một quy tắc cụ thể, quan hệ/grain riêng | Order total khớp line và discount |
| Generic test có tham số | Cùng một quy tắc thực sự được dùng lại trên nhiều model | So hai biểu thức số với chính sách null/tolerance rõ |

Singular test nằm trong một SQL file ở test path của dự án và dùng ref/source để khai báo dữ liệu cần đọc. Generic test định nghĩa một test block có các tham số rồi được gắn vào tài nguyên qua property YAML theo cú pháp phiên bản hỗ trợ.

Không phải test nào dài cũng nên thành generic. Nếu tham số hóa làm ẩn join, trạng thái ngoại lệ hoặc thay grain tùy cờ, một test chuyên biệt dễ hiểu có thể tốt hơn một helper tổng quát khó kiểm chứng.

### 2.3. Data test không phải bước sửa dữ liệu

Test phát hiện O102 thiếu captured amount không tự tạo payment thêm 10. Test phát hiện amount header khác dòng hàng cũng không biết header hay dòng hàng là bên cần sửa chỉ từ phép trừ.

Cần giữ bằng chứng, phân loại nguyên nhân và điều phối hành động sửa theo thẩm quyền. Đừng đặt UPDATE/DELETE “sửa cho khớp” bên trong một query được người đọc nghĩ chỉ dùng để đánh giá chất lượng.

Một test có macro được gọi ở giai đoạn biên dịch cũng phải được review như code. Không giả định mọi file trong tests luôn hoàn toàn không có khả năng tạo tác động qua các helper tùy chỉnh.

## 3. Bộ dữ liệu thực hành

Nguồn checkout cung cấp snapshot S6 đã được xác nhận đầy đủ và nhất quán cho orders, order_lines và payments. Không có giao dịch đang chờ xuất hiện sau trong phạm vi S6 của bài.

Mọi ngày là UTC năm 2026. Amount, unit_price và discount dùng một đơn vị số tiền học tập chung, không chỉ định loại tiền. Giá đơn không gồm thuế, phí, vận chuyển, hoàn tiền hoặc nhiều đơn vị tiền.

### 3.1. Sáu đơn hàng hiện tại

| Order | Ngày tạo UTC | Status | Discount | Declared total |
|---|---|---|---:|---:|
| O101 | 2026-05-01 | COMPLETED | 20 | 100 |
| O102 | 2026-05-01 | COMPLETED | 0 | 80 |
| O103 | 2026-05-01 | OPEN | 5 | 50 |
| O104 | 2026-05-02 | OPEN | 0 | 40 |
| O105 | 2026-05-02 | COMPLETED | 0 | 30 |
| O106 | 2026-05-02 | OPEN | 0 | 60 |

Grain là một hàng cho mỗi `(source_system, order_id)`, với source_system = checkout trong toàn fixture. Declared total là giá trị được nguồn khai báo cho đơn, không phải một phép cộng tăng dần theo mỗi lần nhận.

### 3.2. Sáu dòng hàng

| Line | Order | Quantity | Unit price |
|---|---|---:|---:|
| L1011 | O101 | 2 | 50 |
| L1012 | O101 | 1 | 20 |
| L1021 | O102 | 1 | 80 |
| L1031 | O103 | 1 | 50 |
| L1051 | O105 | 3 | 10 |
| L1061 | O106 | 2 | 30 |

O104 không có dòng hàng. Theo contract S6, đây là thiếu dữ kiện bắt buộc, không được xem là đơn có gross bằng 0.

Line ID duy nhất trong nguồn, quantity dương và unit price không âm theo fixture. Các nguồn khác có dòng hoàn trả hoặc quantity âm hợp lệ cần điều kiện riêng, không sao chép miền giá trị của bài vô điều kiện.

### 3.3. Bảy payment record hiện tại

| Payment | Order | Status | Amount |
|---|---|---|---:|
| P1011 | O101 | CAPTURED | 60 |
| P1012 | O101 | CAPTURED | 40 |
| P1013 | O101 | FAILED | 100 |
| P1021 | O102 | CAPTURED | 70 |
| P1051 | O105 | CAPTURED | 20 |
| P1052 | O105 | CAPTURED | 10 |
| P1061 | O106 | CAPTURED | 65 |

Payment ID duy nhất trong nguồn. Hai payment CAPTURED khác ID của cùng order là các phần thanh toán hợp lệ, không phải bản sao. FAILED amount không được cộng vào captured amount.

Không có payment record cho O103 hoặc O104. Trong snapshot đã đủ, điều này có thể diễn giải là chưa có khoản capture cho các đơn OPEN. Nó không làm O104 vượt qua quy tắc bắt buộc có line.

### 3.4. Các precondition của phần SQL

Các model staging của bài cung cấp source_system, ID, date/status và các trường số đã được chuyển kiểu đúng. Khóa bắt buộc không null; order/line/payment keys đúng grain; các line/payment đều tham chiếu order trong S6.

Khi thực hành, phải kiểm các điều kiện đó hoặc ghi rõ chúng được nơi nào bảo đảm. Không bỏ qua một lỗi parse, thay null bằng 0 rồi áp expected của fixture như thể dữ kiện vẫn đủ.

### 3.5. Đề tự thực hành

Trước khi xem phần đối chiếu, hãy:

1. Tính gross từ line, expected total sau discount và số line của từng order.
2. Tính captured amount/count theo order, không cộng FAILED.
3. Tìm order vi phạm quy tắc tổng đơn và order vi phạm quy tắc thanh toán.
4. Thiết kế output test ở grain một order, có key, actual, expected và reason.
5. Giải thích test cần làm gì khi không có line, không có payment hoặc có null.

Không cộng các bảng line và payment bằng một join nhiều–nhiều trước khi tổng hợp. Hai tập dữ liệu có grain khác nhau; việc test cũng phải bảo vệ cardinality như khi viết model sản xuất.

## 4. Chuẩn bị các quan hệ kiểm tra ở grain order

Một DAG logic:

```mermaid
flowchart LR
    A[stg_orders] --> D[Test giá trị đơn]
    B[stg_order_lines] --> E[Tổng line theo order]
    E --> D
    A --> F[Test trạng thái và captured]
    C[stg_payments] --> G[Tổng captured theo order]
    G --> F
    A --> H[Fact hoặc mart candidate]
    H --> I[Test đối soát output]
```

Tổng line và captured có thể là CTE của singular test hoặc model intermediate dùng chung. Nếu dùng intermediate sản xuất, cần kiểm nó với expected/nguồn độc lập để tránh test và model cùng kế thừa một lỗi.

Không bắt buộc tạo một model mới chỉ để test có thêm ref. Chọn ranh giới theo logic và nhu cầu tái sử dụng, đồng thời giữ rõ các tài nguyên mà test cần đọc.
## 5. Singular test: tổng đơn khớp line và discount

### 5.1. Tính line totals trước khi so

Một file minh họa `tests/assert_order_total_matches_lines.sql`:

```sql
WITH line_totals AS (
    SELECT
        source_system,
        order_id,
        COUNT(*) AS line_count,
        SUM(
            CASE
                WHEN quantity IS NULL OR unit_price IS NULL
                  OR quantity <= 0 OR unit_price < 0
                THEN 1 ELSE 0
            END
        ) AS invalid_line_count,
        SUM(quantity * unit_price) AS gross_from_lines
    FROM {{ ref('stg_order_lines') }}
    GROUP BY source_system, order_id
), evaluated AS (
    SELECT
        o.source_system,
        o.order_id,
        o.declared_total AS actual_total,
        o.order_discount,
        l.line_count,
        l.gross_from_lines,
        CASE
            WHEN l.order_id IS NOT NULL
             AND l.invalid_line_count = 0
             AND o.order_discount IS NOT NULL
             AND o.order_discount >= 0
             AND o.order_discount <= l.gross_from_lines
            THEN l.gross_from_lines - o.order_discount
            ELSE NULL
        END AS expected_total,
        CASE
            WHEN l.order_id IS NULL THEN 'MISSING_LINES'
            WHEN l.invalid_line_count > 0 THEN 'INVALID_LINE_VALUES'
            WHEN o.declared_total IS NULL OR o.order_discount IS NULL
                THEN 'MISSING_HEADER_AMOUNT'
            WHEN o.declared_total < 0
              OR o.order_discount < 0
              OR o.order_discount > l.gross_from_lines
                THEN 'INVALID_HEADER_AMOUNT'
            WHEN o.declared_total <>
                 (l.gross_from_lines - o.order_discount)
                THEN 'TOTAL_MISMATCH'
            ELSE NULL
        END AS failure_reason
    FROM {{ ref('stg_orders') }} o
    LEFT JOIN line_totals l
        ON o.source_system = l.source_system
       AND o.order_id = l.order_id
)
SELECT
    source_system,
    order_id,
    line_count,
    gross_from_lines,
    order_discount,
    expected_total,
    actual_total,
    failure_reason
FROM evaluated
WHERE failure_reason IS NOT NULL
```

Số học giả định các trường numeric có miền/precision đủ cho phép nhân và tổng. Việc giữ invalid_line_count giúp phân biệt input line không hợp lệ với một chênh lệch số học đã đủ dữ kiện để tính.

LEFT JOIN bắt đầu từ orders để một order không có line vẫn được kiểm. Nếu dùng INNER JOIN, O104 biến mất khỏi tập đánh giá và test có thể bỏ qua chính trường hợp cần phát hiện.

### 5.2. Không dùng COALESCE để xóa nghĩa của dữ liệu thiếu

Đối với O104, không có line nên expected_total chưa xác định. Không lấy `COALESCE(gross_from_lines, 0) - discount` rồi chỉ báo actual khác 0 như thể giá trị đúng của đơn chắc chắn là 0.

Một reason MISSING_LINES chỉ ra dữ kiện chưa đủ. Người xử lý có thể kiểm tra nguồn dòng hàng, snapshot hoặc quan hệ khóa trước khi quyết định bên nào sai.

Query cũng kiểm null trước phép `<>`. Trong SQL, một phép so với null không tự trả TRUE để đi vào nhánh vi phạm. Chỉ viết `actual_total <> expected_total` có thể làm một hàng thiếu amount không xuất hiện trong kết quả.

### 5.3. Tự đối chiếu theo từng order

| Order | Line count | Gross từ line | Discount | Expected total | Declared total | Quyết định |
|---|---:|---:|---:|---:|---:|---|
| O101 | 2 | 120 | 20 | 100 | 100 | Đạt quy tắc này |
| O102 | 1 | 80 | 0 | 80 | 80 | Đạt quy tắc này |
| O103 | 1 | 50 | 5 | 45 | 50 | TOTAL_MISMATCH |
| O104 | Không có | Chưa biết | 0 | Chưa biết | 40 | MISSING_LINES |
| O105 | 1 | 30 | 0 | 30 | 30 | Đạt quy tắc này |
| O106 | 1 | 60 | 0 | 60 | 60 | Đạt quy tắc này |

Test trả hai hàng O103 và O104, với hai nguyên nhân khác nhau. Với O103, chênh lệch declared trừ expected là 5; phép so chỉ phát hiện không nhất quán, chưa tự xác nhận declared hay discount/line là dữ kiện cần sửa.

Không lấy tổng declared 360 so với tổng expected của các order có line rồi tự gán phần chênh thành một order. Một missing order và một amount mismatch cần bằng chứng theo khóa; số tổng không cung cấp đầy đủ quyết định sửa.

## 6. Singular test: điều kiện thu tiền theo trạng thái đơn

### 6.1. Tạo captured amount không nhân payment

Test này dựa trên declared_total, không tự dùng expected_total của test trước để sửa header. Hai quy tắc cần được báo riêng để biết cùng một order có thể vi phạm điều gì.

File minh họa `tests/assert_order_payment_state.sql`:

```sql
WITH payment_totals AS (
    SELECT
        source_system,
        order_id,
        COUNT(*) AS payment_record_count,
        SUM(
            CASE
                WHEN payment_status IS NULL
                  OR payment_status NOT IN ('CAPTURED', 'FAILED')
                  OR amount IS NULL OR amount < 0
                THEN 1 ELSE 0
            END
        ) AS invalid_payment_count,
        SUM(
            CASE WHEN payment_status = 'CAPTURED'
                 THEN amount ELSE 0 END
        ) AS captured_amount
    FROM {{ ref('stg_payments') }}
    GROUP BY source_system, order_id
), compared AS (
    SELECT
        o.source_system,
        o.order_id,
        o.order_status,
        o.declared_total,
        COALESCE(p.payment_record_count, 0) AS payment_record_count,
        COALESCE(p.invalid_payment_count, 0) AS invalid_payment_count,
        COALESCE(p.captured_amount, 0) AS captured_amount
    FROM {{ ref('stg_orders') }} o
    LEFT JOIN payment_totals p
        ON o.source_system = p.source_system
       AND o.order_id = p.order_id
), classified AS (
    SELECT
        *,
        CASE
            WHEN invalid_payment_count > 0 THEN 'INVALID_PAYMENT_INPUT'
            WHEN declared_total IS NULL OR declared_total < 0
                THEN 'INVALID_ORDER_AMOUNT'
            WHEN order_status IS NULL
              OR order_status NOT IN ('COMPLETED', 'OPEN')
                THEN 'UNSUPPORTED_ORDER_STATUS'
            WHEN order_status = 'COMPLETED'
             AND captured_amount <> declared_total
                THEN 'COMPLETED_NOT_FULLY_CAPTURED'
            WHEN order_status = 'OPEN'
             AND captured_amount > declared_total
                THEN 'OPEN_OVER_CAPTURED'
            ELSE NULL
        END AS failure_reason
    FROM compared
)
SELECT
    source_system,
    order_id,
    order_status,
    declared_total,
    captured_amount,
    captured_amount - declared_total AS captured_minus_declared,
    payment_record_count,
    failure_reason
FROM classified
WHERE failure_reason IS NOT NULL
```

Tổng hợp payment riêng theo source/order trước join tránh fan-out với line. Test không cần join line thô, vì quy tắc thu tiền trong ví dụ so với declared_total.

COALESCE captured về 0 chỉ có ý nghĩa nhờ snapshot S6 đã đủ và không có payment đồng nghĩa chưa có capture được ghi nhận. Nếu nguồn payment đang lỗi hoặc chưa tải đủ, đó có thể là “chưa biết”, không phải số 0 đã được xác nhận.

### 6.2. Kiểm trạng thái không thay ràng buộc danh tính

Hai payment cùng ID bị giao lại có thể làm SUM captured tăng dù SQL group đúng grain. Test cần precondition hoặc kiểm tra riêng rằng payment key duy nhất theo hợp đồng nguồn.

Nếu nguồn là log nhiều version của payment, trước hết cần dựng state có thẩm quyền hoặc tập sự kiện tác động đúng. Không áp thẳng query này lên log rồi SUM mọi ảnh CAPTURED như những khoản độc lập.

Mã trạng thái không nằm trong miền được phép được báo UNSUPPORTED_ORDER_STATUS. Không bỏ nó khỏi WHERE rồi coi test đã kiểm đủ mọi order; việc loại phạm vi phải có một quyết định rõ và bằng chứng coverage.

### 6.3. Tự đối chiếu thanh toán

| Order | Status | Declared total | Captured | Số payment record | Quyết định |
|---|---|---:|---:|---:|---|
| O101 | COMPLETED | 100 | 100 | 3 | Đạt; FAILED/100 không được cộng |
| O102 | COMPLETED | 80 | 70 | 1 | COMPLETED_NOT_FULLY_CAPTURED |
| O103 | OPEN | 50 | 0 | 0 | Đạt riêng quy tắc thanh toán |
| O104 | OPEN | 40 | 0 | 0 | Đạt riêng quy tắc thanh toán |
| O105 | COMPLETED | 30 | 30 | 2 | Đạt; hai payment độc lập được cộng |
| O106 | OPEN | 60 | 65 | 1 | OPEN_OVER_CAPTURED |

Test trả O102 với captured_minus_declared = -10 và O106 với +5. O103/O104 vẫn phải xử lý lỗi từ test tổng đơn; đạt một quy tắc không làm một order đạt mọi điều kiện.

### 6.4. Tổng hợp kết quả nhưng giữ grain của từng failure

Với fixture:

```text
Test tổng đơn: 2 order vi phạm, O103 và O104.
Test thanh toán: 2 order vi phạm, O102 và O106.
Hợp order có ít nhất một vi phạm: {O102,O103,O104,O106}.
Order không vi phạm hai nhóm trên: O101 và O105.
```

Các tập tình cờ không giao nhau trong dữ kiện này. Ở nguồn thật, một order có thể sai total và cũng thiếu capture, nên tổng số failure rows không tự bằng số order bị ảnh hưởng duy nhất.

Nếu một test trả một hàng cho mỗi line lỗi, còn test khác trả một hàng mỗi order, càng không cộng thẳng rồi gọi là số đơn lỗi. Báo rõ grain của output test và dùng tập key để tính mức ảnh hưởng chung.

## 7. Generic test cho một quy tắc thật sự lặp lại

Một số model có hai cột hoặc biểu thức số phải khớp trong sai số được công bố. Có thể tạo generic test với chính sách rõ: null ở một trong hai phía là vi phạm, và chênh lệch tuyệt đối lớn hơn tolerance là vi phạm.

### 7.1. Định nghĩa test block

Ví dụ `tests/generic/test_amounts_consistent.sql`:

```sql
{% test amounts_consistent(
    model,
    key_columns,
    left_expression,
    right_expression,
    tolerance=0
) %}

    {% if tolerance is not number or tolerance < 0 %}
        {% do exceptions.raise_compiler_error(
            'amounts_consistent requires a nonnegative numeric tolerance'
        ) %}
    {% endif %}

    SELECT
        {% for key in key_columns %}
            {{ adapter.quote(key) }},
        {% endfor %}
        ({{ left_expression }}) AS left_value,
        ({{ right_expression }}) AS right_value
    FROM {{ model }}
    WHERE ({{ left_expression }}) IS NULL
       OR ({{ right_expression }}) IS NULL
       OR ABS(
           ({{ left_expression }}) - ({{ right_expression }})
       ) > {{ tolerance }}

{% endtest %}
```

Hợp đồng tham số:

```text
model: relation do ngữ cảnh test cung cấp.
key_columns: danh sách tên cột đơn, không phải biểu thức SQL tùy ý.
left/right_expression: biểu thức SQL số ở cấp hàng, do code dự án kiểm soát.
tolerance: số không âm, cùng đơn vị với hai biểu thức.
```

Trong một helper triển khai dùng chung, kiểm thêm key_columns không rỗng/không trùng và đúng kiểu theo contract của dự án. Ví dụ giữ danh sách literal được review ở property file, không nhận các tên cột hoặc SQL expression từ payload không được kiểm soát.

`adapter.quote` dùng cho identifier key, không escape một biểu thức hoặc literal SQL tùy ý. Biểu thức được chèn như code đã được kiểm soát; nó không phải cơ chế parameter binding cho dữ liệu người dùng.

### 7.2. Gắn test ở cấp model

Giả sử model `int_order_amount_comparison` có một hàng mỗi source/order, cùng hai trường đã tính expected_total và declared_total. Có thể gắn test theo dạng property được môi trường hỗ trợ:

```yaml
version: 2

models:
  - name: int_order_amount_comparison
    description: Một hàng mỗi đơn để so expected total với declared total.
    data_tests:
      - amounts_consistent:
          arguments:
            key_columns: [source_system, order_id]
            left_expression: declared_total
            right_expression: expected_total
            tolerance: 0
```

Ví dụ dùng dạng khai báo `arguments` riêng cho các tham số của generic test. Một dự án dùng cú pháp phiên bản khác cần điều chỉnh property theo runtime được hỗ trợ, không trộn hai dạng tùy tiện trong cùng hướng dẫn thực thi.

Generic test này trả một vi phạm cho expected null của O104, nhưng không tự biết nguyên nhân là missing line. Nếu cần chẩn đoán như test tổng đơn, giữ reason column trong model hoặc dùng singular test chuyên biệt. Tái sử dụng ngắn hơn không được làm mất thông tin cần cho xử lý.

### 7.3. Khi không nên dùng generic equality

Không dùng nó cho rule COMPLETED phải thu đủ nhưng OPEN chỉ không vượt, nếu chưa biểu diễn rõ miền điều kiện. Ép hai trạng thái vào một equality chung sẽ báo lỗi cho OPEN chưa thanh toán hợp lệ.

Không dùng cùng tolerance cho các đơn vị khác nhau hoặc tự đổi số 0 thành một tỷ lệ. Nếu cần tolerance tương đối, phải có công thức và trường hợp denominator 0 riêng; tolerance tuyệt đối trong macro không tự có ý nghĩa phần trăm.

Fixture dùng số chính xác và expected độc lập, nên tolerance 0. Không tăng lên 5 để O103 qua test hoặc lên 10 để O102 không bị báo, vì đó là thay contract mà chưa có quyết định nghiệp vụ.
## 8. Test đối soát một đầu ra nghiệp vụ

### 8.1. So cùng định nghĩa và cùng snapshot

Giả sử mart candidate có metric số đơn COMPLETED và tổng declared_total, nhóm ngày tạo UTC. Nó không phải tổng captured hoặc doanh thu giao dịch.

Từ orders của S6, kỳ vọng số học của metric này là:

| Ngày UTC | Completed order count | Declared total sum |
|---|---:|---:|
| 2026-05-01 | 2 | 180 |
| 2026-05-02 | 1 | 30 |

Các con số không làm O102 tự hết lỗi thanh toán. Một mart nhất quán với header có thể vẫn dựa trên dữ kiện chưa đạt tất cả quy tắc nghiệp vụ. Test đối soát kiểm sự nhất quán đầu ra; test theo từng order kiểm các bất biến đầu vào khác.

Để thấy khả năng phát hiện, xét candidate mart thử có ngày 01-05 count 2/sum 170 và không có hàng ngày 02-05. Đây là ca sai riêng để kiểm query diff, không thay dữ liệu S6 hoặc tự sửa declared_total theo captured amount.

### 8.2. Dùng outer comparison để không bỏ nhóm thiếu

Ví dụ `tests/assert_completed_order_mart_matches_orders.sql`:

```sql
WITH expected AS (
    SELECT
        order_created_date,
        COUNT(*) AS completed_order_count,
        SUM(declared_total) AS declared_total_sum
    FROM {{ ref('stg_orders') }}
    WHERE order_status = 'COMPLETED'
    GROUP BY order_created_date
), actual AS (
    SELECT
        order_created_date,
        completed_order_count,
        declared_total_sum
    FROM {{ ref('mart_completed_orders_by_created_day') }}
)
SELECT
    COALESCE(e.order_created_date, a.order_created_date) AS order_created_date,
    e.completed_order_count AS expected_count,
    a.completed_order_count AS actual_count,
    e.declared_total_sum AS expected_amount,
    a.declared_total_sum AS actual_amount,
    CASE
        WHEN e.order_created_date IS NULL THEN 'UNEXPECTED_GROUP'
        WHEN a.order_created_date IS NULL THEN 'MISSING_GROUP'
        ELSE 'GROUP_VALUE_MISMATCH'
    END AS failure_reason
FROM expected e
FULL OUTER JOIN actual a
    ON e.order_created_date = a.order_created_date
WHERE e.order_created_date IS NULL
   OR a.order_created_date IS NULL
   OR e.completed_order_count IS DISTINCT FROM a.completed_order_count
   OR e.declared_total_sum IS DISTINCT FROM a.declared_total_sum
```

Query giả định ngày không null và actual duy nhất theo ngày, với cùng một source và đơn vị như fixture. Nếu nguồn có nhiều namespace hoặc đơn vị tiền, thêm các chiều vào grain và join; không cộng chéo đơn vị rồi đặt tên total chung.

FULL OUTER JOIN giữ cả ngày chỉ có ở một bên. INNER JOIN có thể phát hiện ngày 01-05 khác amount nhưng bỏ qua hoàn toàn ngày 02-05 đang thiếu.

`IS DISTINCT FROM` so sánh null theo cách phù hợp để phát hiện một phía thiếu giá trị. Dialect không hỗ trợ cần biểu thức tương đương. Không đổi mọi null amount thành 0 nếu contract chưa cho phép điều đó.

Với candidate thử, test trả hai ngày: ngày 01-05 GROUP_VALUE_MISMATCH và ngày 02-05 MISSING_GROUP. Không có nghĩa hai đơn nguồn bị lỗi; grain failure của test này là nhóm ngày, khác grain order ở hai test trước.

### 8.3. Kiểm tra uniqueness và phạm vi trước aggregate diff

Nếu actual có hai hàng ngày 01-05, query trên có thể trả nhiều dòng cho cùng group. Cần kiểm grain của mart riêng, không cộng actual thành một dòng rồi làm mất bằng chứng đích đã vi phạm key.

Nếu expected đọc S6 nhưng actual chứa thêm dữ liệu từ một mốc sau, group thừa có thể là dữ liệu mới hợp lệ. Đưa hai bên về cùng snapshot/input coverage trước khi kết luận model sai.

Đối soát đúng một ngày không tự chứng minh toàn bảng đã đúng. Ghi rõ coverage và các nhóm đã đánh giá; với nguồn lớn có thể chia phạm vi nhưng phải biết phần nào chưa được kiểm.

### 8.4. Tránh một phép so tự chứng minh chính mình

Một test lấy expected từ chính mart rồi so cùng cột của mart sẽ đạt ngay cả khi mart thiếu nhiều order. Một test gọi cùng macro filter sai với model cũng có thể cùng loại O102 hoặc cùng dùng sai ngày.

Không phải mọi phép dùng chung code đều sai. Có thể tái sử dụng cơ chế chuẩn hóa đã kiểm để giảm lệch định nghĩa. Nhưng cần một lớp expected hoặc invariant đủ độc lập với chính implementation đang được kiểm: bảng nhỏ tính tay, phép so từ nguồn khác có thẩm quyền hoặc các tình huống ranh giới đã được xác nhận.

Fixture S6 cung cấp các expected theo order và theo ngày. Nhờ vậy, việc model và query đối soát cùng tạo một tổng không đủ để che O102 thiếu capture hoặc O104 thiếu line.

## 9. Mức lỗi, số failure và bằng chứng lưu lại

### 9.1. Cấu hình phải phản ánh chính sách đã thống nhất

Có thể đặt cấu hình ở đầu một singular test trong môi trường hỗ trợ, ví dụ:

```sql
{{
    config(
        severity='error',
        error_if='> 0',
        warn_if='> 0',
        store_failures=true
    )
}}
```

Đây là đoạn config để đi cùng một query test, không phải toàn bộ SQL test độc lập. Các điều kiện bắt buộc của fixture dùng mục tiêu không có failure; không nới ngưỡng để biến dữ liệu đã biết sai thành đạt.

Severity và các biểu thức ngưỡng được đánh giá trên số failure mà test/configuration tính ra. Nếu dự án thay cách tính failure, nó có thể không còn bằng số hàng vi phạm; phải ghi định nghĩa đó rõ trong tài liệu và dashboard.

Một test severity warn có thể chỉ tạo cảnh báo theo policy, trừ khi invocation/workflow có quy tắc nâng cảnh báo thành lỗi. Cần đọc trạng thái thực tế, không suy mọi warning luôn chặn hoặc luôn cho phát hành.

### 9.2. Ngưỡng đếm không tự là tỷ lệ chất lượng

Hai hàng O103/O104 trong test tổng đơn tương ứng 2/6 order của S6. Nếu input tăng lên 6 triệu order, cùng số failure count có mức phủ khác, nhưng các lỗi cụ thể vẫn có thể có tác động nghiêm trọng.

Một ngưỡng đếm `> 10` không tự có nghĩa “chấp nhận lỗi dưới 1%”. Muốn dùng tỷ lệ cần xác định mẫu số, phạm vi, grain, thời điểm và cách tính, cùng xử lý trường hợp tập đầu vào rỗng.

Không chia số failure rows của test line cho số order rồi gọi đó là tỷ lệ đơn lỗi khi một order có thể có nhiều line vi phạm. Tính tập key bị ảnh hưởng hoặc thiết kế output một hàng mỗi đơn trước khi báo tỷ lệ đó.

Trong fixture, hai test chính trả một hàng mỗi order, nhưng test mart trả một hàng mỗi ngày. Ba số failure không được cộng thành một con số “số đơn sai”.

### 9.3. store_failures là bằng chứng, không phải hàng đợi đã được giải quyết

Khi được cấu hình và hỗ trợ, cơ chế lưu failure giúp xem các hàng vi phạm của một lần đánh giá. Cần biết relation được tạo ở đâu, ai có quyền đọc và lịch sử kết quả có được giữ hay bị thay bởi lần chạy sau.

Không mặc định nó là một kho audit bất biến, DLQ có workflow hoặc source snapshot đầy đủ. Nếu cần điều tra dài hạn, lưu invocation, test name, input coverage, reference tới tập failure và trạng thái xử lý theo chính sách vận hành.

Chỉ chọn các cột cần thiết để giải thích lỗi. Payload, thông tin khách hàng hoặc trường bí mật không nên được sao chép vào mọi failure relation/log cho tiện. Quyền đọc failure có thể phải tương đương quyền đọc dữ liệu gốc.

Một test không lưu failure vẫn có thể báo trạng thái, nhưng người xử lý cần cách tái truy vấn đúng snapshot. Nếu nguồn đã thay, chạy lại query có thể không còn tái hiện tập failure trước; giữ mốc đủ để biết sự khác biệt này.

### 9.4. Reason code giúp điều tra nhưng không thay số lỗi chi tiết

Test tổng đơn dùng một reason ưu tiên cho mỗi order: missing line trước, invalid value tiếp theo, rồi mismatch. Một order có nhiều vấn đề có thể chỉ được trả một reason chính.

Đây là lựa chọn có chủ đích để output giữ grain một order. Nếu cần đầy đủ mọi lỗi, có thể xuất các cờ riêng hoặc một bảng child một hàng mỗi rule/order, nhưng phải thay cách đếm và tài liệu tương ứng.

Không diễn giải số MISSING_LINES bằng 1 là mọi thuộc tính còn lại của O104 đã được chứng minh đúng. Query chỉ chỉ ra điều kiện chính làm order chưa đủ căn cứ để đánh giá tiếp.

## 10. Chọn phạm vi thực thi và cổng công bố

### 10.1. Chạy test trên relation đang có

Ví dụ trong môi trường phát triển đã cấu hình và tạo các tài nguyên tương ứng:

```shell
dbt test --select assert_order_total_matches_lines assert_order_payment_state --target dev
```

Lệnh chỉ minh họa cách chọn hai singular test. Nó không tự làm mới orders/lines/payments, không tự lấy S6 và không tự nạp các phụ thuộc ngoài phạm vi test trước khi đánh giá.

Nếu staging là table cũ, test đọc snapshot cũ. Nếu staging là view trên nguồn đang đổi, các query có thể cần một cơ chế đọc snapshot nhất quán hoặc candidate cố định để không so dữ liệu của những thời điểm khác nhau.

Ghi target, source resolution và input coverage của test. Tên target dev không tự chứng minh source cũng là dữ liệu thử hoặc credential không có quyền sửa sản xuất.

### 10.2. Build có thể phối hợp nhưng không thay toàn bộ release

Một workflow có thể build nhánh candidate và chạy test theo dependency/selection. Test trên staging có thể chặn node phụ thuộc khi được chọn và cấu hình làm lỗi; test nhiều parent như mart-versus-orders cần các relation liên quan đã tồn tại để đánh giá.

Cần xem node test thực sự đã chạy, fail/warn/error hay bị skipped. Một test ngoài selection không tạo bằng chứng cho lần công bố, và một node skipped không tương đương pass.

Build không phải transaction chung cho toàn DAG. Một relation có thể đã được ghi trước khi test phát hiện vi phạm; consumer có thể đã đọc nó nếu đó là nơi phục vụ trực tiếp.

Nếu yêu cầu chỉ phục vụ dữ liệu đạt, dùng candidate/schema/snapshot và một ranh giới công bố phù hợp khả năng nền tảng. Khi test fail, giữ dữ liệu đang phục vụ trước đó với trạng thái độ mới rõ, hoặc áp chính sách gián đoạn đã được thống nhất; đừng báo giờ ingestion mới như giờ mart đã được xác nhận.

### 10.3. PASS, FAIL, ERROR và không được đánh giá

```text
PASS:
    điều kiện test đã được đánh giá và không đạt ngưỡng thất bại theo cấu hình.

FAIL/WARN:
    có kết quả vi phạm theo cơ chế/ngưỡng, cần xử lý theo chính sách.

ERROR:
    không hoàn tất đánh giá, ví dụ relation, SQL, quyền hoặc dịch vụ có vấn đề.

SKIPPED hoặc không được chọn:
    không có bằng chứng đánh giá từ invocation đó.
```

Một query lỗi quyền không chứng minh không có vi phạm. Một test trả rỗng trên bảng nguồn rỗng cũng chưa chứng minh nguồn đủ dữ liệu. Cần kiểm coverage, row presence/nguồn và freshness theo trách nhiệm riêng.

Data test nghiệp vụ và source freshness giải quyết các câu hỏi khác nhau. Các query trong bài không tự đo độ mới, nên không dùng chúng để cam kết dữ liệu hiện tại nếu chưa có phép kiểm tiến độ phù hợp.

## 11. Phạm vi incremental và ngoại lệ có thời hạn

### 11.1. Chỉ kiểm những hàng mới có thể bỏ lỗi ở hàng cũ

Một cập nhật line của O101 hoặc một payment mới có thể làm order cũ vi phạm, dù hàng orders không đổi trong batch hiện tại. Phạm vi kiểm nên lấy từ mọi nguồn ảnh hưởng: order, line, payment và các quy tắc tham chiếu liên quan.

Có thể xác định tập order bị ảnh hưởng rồi đọc đủ state/line/payment của các order đó từ snapshot có thẩm quyền. Không so header với một phần line mới hoặc captured chỉ từ payment batch rồi coi đó là toàn trạng thái đơn.

Một lookback hữu hạn bảo vệ phần dữ liệu nằm trong khoảng đã chọn, không tự đảm bảo mọi sửa hồi tố đều được kiểm. Có thể cần đối soát rộng định kỳ hoặc nguồn change log để phát hiện phần lịch sử bị sửa.

Với S6, toàn bộ sáu order đều thuộc tập đánh giá đã chốt; không lọc bớt O104 hoặc O102 vì chúng làm test thất bại.

### 11.2. Khoảng chờ cần căn cứ nghiệp vụ

Trong một hệ thật, trạng thái COMPLETED có thể được nhận trước payment do hai luồng tải khác nhau. Nếu contract cho phép chờ, cần xác định mốc bắt đầu, thời hạn, trạng thái pending và test nào kiểm việc đã quá hạn.

Không thêm `WHERE created_date < current_date - N` chỉ để mọi lỗi hôm nay biến mất mà không có định nghĩa. Nó có thể bỏ những order đã đủ điều kiện kiểm hoặc tiếp tục trì hoãn một lỗi lâu dài.

Dùng một evaluation cutoff được chốt trong manifest khi cần tái lập. Nếu một test phụ thuộc vào now(), cùng input có thể cho kết quả khác theo thời gian; đó có thể là ý định kiểm quá hạn, nhưng phải được mô tả và lưu mốc đánh giá.

### 11.3. Ngoại lệ phải có grain, phạm vi và chủ sở hữu

Nếu một số trường hợp được phê duyệt ngoại lệ, có thể quản lý một bảng như:

```text
rule_id, source_system, order_id
valid_from, valid_to hoặc một mốc hết hạn rõ
reason, owner, approval_reference
input/version scope nếu cần
```

Đối chiếu failure với ngoại lệ bằng đúng key/rule và mốc đánh giá. Giữ cả raw violation lẫn trạng thái được miễn theo policy nếu cần audit; không để một key bị loại khỏi mọi test vĩnh viễn bằng một danh sách không có chủ sở hữu.

Một order được ngoại lệ ở rule thanh toán không tự được miễn rule missing line. Nếu nhiều bản ngoại lệ chồng lấn, xử lý cardinality trước khi anti-join hoặc đếm số case.

Fixture không có ngoại lệ hoặc grace period. Không tự áp một miễn trừ cho O102/O106 để biến expected fail thành pass.
## 12. Kiểm chứng chính truy vấn test

### 12.1. Một test cần bắt được lỗi đã biết và chấp nhận ca hợp lệ

Một query luôn trả tất cả order sẽ phát hiện cả những ca sai nhưng cũng báo sai cho O101/O105. Một query luôn trả rỗng sẽ không gây gián đoạn nhưng không cung cấp bảo vệ.

Dùng fixture có expected cụ thể để xác nhận cả hai chiều:

| Test | Key phải xuất hiện | Key không được xuất hiện với dữ kiện chính |
|---|---|---|
| Tổng đơn | O103, O104 | O101, O102, O105, O106 |
| Thanh toán | O102, O106 | O101, O103, O104, O105 |
| Mart trên candidate sai ở mục 8 | Hai ngày 01-05 và 02-05 với lý do khác nhau | Không tạo thêm một nhóm ngày ngoài phạm vi |

Expected này được suy từ contract và bảng dữ liệu, không lấy output của query rồi lưu thành chuẩn cho chính query đó. Cần so tập key, reason và các giá trị bằng chứng, không chỉ đếm có hai hàng fail.

O103 expected 45, actual 50; O104 chưa biết expected do thiếu line. O102 captured 70 so total 80; O106 captured 65 so total 60. Những giá trị giúp xác nhận query đang báo đúng nguyên nhân, không tình cờ trả cùng số lượng failure.

### 12.2. Tạo các ca ranh giới độc lập

Trong môi trường phát triển, có thể tạo fixture riêng cho các điều kiện sau:

- Một declared_total null để kiểm nhánh thiếu header không bị phép so null bỏ qua.
- Một line có quantity hoặc unit_price không hợp lệ để không nhầm với tổng số học đã đủ dữ kiện.
- Một đơn OPEN chưa có payment để xác nhận không báo thiếu capture sai.
- Một đơn COMPLETED chưa có payment trong snapshot đủ để xác nhận quy tắc thu đủ được đánh giá.
- Hai payment ID khác nhau có cùng amount để không dùng SUM DISTINCT làm mất khoản thật.
- Một payment ID lặp để kiểm precondition danh tính, thay vì để bản sao làm captured vừa đủ.
- Một ngày chỉ có ở actual hoặc expected để outer comparison không bỏ nhóm.
- Một key trùng ở mart để quality gate phát hiện grain sai trước payload diff.

Các tình huống này không được cộng dồn vào expected S6. Mỗi ca nên có mục tiêu, dữ kiện và expected riêng; thay input rồi quên cập nhật tên snapshot có thể làm báo cáo test không còn tái lập được.

Đối với generic test, kiểm thêm tolerance 0, đúng bằng tolerance, vượt tolerance và null ở từng phía theo chính sách đã nêu. Điều kiện trong macro là `> tolerance`, nên chênh lệch đúng bằng tolerance được chấp nhận; phải có chủ đích về biên này.

### 12.3. Kiểm cả SQL được tạo và dữ liệu trên nền tảng thật

Với generic test, Jinja có thể tạo dấu phẩy, quoting hoặc biểu thức không đúng kiểu. Xem compiled SQL của đúng invocation/target/arguments để kiểm cấu trúc, sau đó thực thi trong môi trường thử có dữ liệu đã chốt.

Biên dịch thành công không chứng minh query đọc được relation, có đủ quyền hoặc giữ đúng kiểu số. Query chạy thành công cũng chưa chứng minh expected đã khớp nếu không xem failure rows và trạng thái test theo cấu hình.

Không mô tả những kiểm chứng này như việc đã hoàn thành chỉ vì đã viết ví dụ SQL. Bài học đang cung cấp kế hoạch và expected để người thực hành điền actual khi chạy đúng môi trường.

### 12.4. Test đạt không có nghĩa nguồn đầy đủ trong mọi trường hợp

Nếu toàn bộ source orders rỗng, hai test theo order có thể trả rỗng. Điều này không tự chứng minh không có đơn trong nghiệp vụ hoặc ingestion đã đầy đủ.

Nếu line/payment đến chậm nhưng source được gắn nhãn đầy đủ sai, failure có thể phản ánh một sự cố coverage thay vì một đơn nghiệp vụ sai. Cần giữ mốc input, trạng thái nguồn và điều kiện readiness để phân loại đúng.

Một phép so từ staging và mart có thể cùng bỏ dữ liệu upstream, nên expected nhỏ, đối soát nguồn và kiểm tiến độ vẫn có vai trò. Không mở rộng kết luận của test vượt các điều kiện nó thật sự đánh giá.

## 13. Đưa failure vào một quy trình giải quyết

Một failure hữu ích nên dẫn tới hành động có trách nhiệm:

```text
Phát hiện:
    test, rule version, key và giá trị bằng chứng.

Khoanh phạm vi:
    input snapshot, source coverage, model/candidate và consumer ảnh hưởng.

Phân loại:
    thiếu dữ liệu, payload nguồn sai, biến đổi sai, phạm vi so lệch hay test sai.

Xử lý:
    sửa theo thẩm quyền, chờ dữ liệu hoặc áp ngoại lệ đã được duyệt.

Kiểm chứng lại:
    làm mới đúng phạm vi, chạy các kiểm tra có ý nghĩa và xác nhận bản công bố.
```

Với O103, không tự trừ thêm 5 ở mart chỉ để tổng khớp expected mà chưa biết dữ kiện nguồn nào cần sửa. Với O102, không tạo một payment giả 10. Với O104, không thêm line giá 40 không có căn cứ. Với O106, không giảm captured xuống 60 chỉ để vượt test.

Một correction có thể cần version hoặc một quy trình repair có audit để consumer không gặp lại dữ liệu cũ sai. Sau sửa, chạy lại đúng phạm vi order/nhóm bị ảnh hưởng và các kiểm tra liên quan. Không cần lặp mọi test không có liên quan chỉ để tăng số dấu pass.

Nếu lỗi nằm trong test, cập nhật contract/SQL và giữ giải thích vì sao các failure trước được phân loại lại. Không xóa lịch sử rồi gọi nguồn luôn sạch. Nếu có ngoại lệ hợp lệ, ghi nó như một quyết định riêng có giới hạn, không lặng lẽ xóa key khỏi WHERE.

Có thể điều phối quy trình này cùng các bước DataOps, mô hình SQL, Spark hoặc dbt và việc công bố snapshot lakehouse. Công cụ thực hiện và lưu kết quả; chủ dữ liệu vẫn cần quyết định sửa nguồn, sửa logic hoặc chấp nhận giới hạn trong phạm vi cụ thể.

## 14. Bài tập củng cố

Dùng đúng S6 và các quy tắc đã chốt. Candidate mart sai ở mục 8 là ca kiểm query riêng. Các tình huống bổ sung không được cộng vào số lượng failure của dữ liệu chính.

### Bài 1: Từ phát biểu tới contract

Phát biểu “đơn hoàn tất phải đúng tiền” còn thiếu những thông tin nào để viết test? Theo fixture, total được suy từ những trường nào, payment nào được tính và loại amount/snapshot nào phải được giữ cùng nhau?

### Bài 2: Test tổng đơn

Tính expected total của từng order có line. Test phải trả các key nào và reason nào? Vì sao O104 không được xử lý bằng cách coi gross thiếu là 0 rồi khẳng định đó là giá trị đúng của đơn?

### Bài 3: Test thanh toán

Tính captured amount của O101/O102/O105/O106. Vì sao không cộng payment FAILED của O101? Vì sao hai payment CAPTURED của O105 vẫn cùng được tính thay vì khử trùng theo order ID?

### Bài 4: Các tập vi phạm

Liệt kê key fail test tổng đơn và test thanh toán, cùng hợp key bị ảnh hưởng. O103/O104 đạt riêng payment test có chứng minh hai order đủ điều kiện công bố không? Trong dữ liệu khác, cộng số failure rows có tự bằng số order lỗi duy nhất không?

### Bài 5: Null, cardinality và grain

Vì sao `actual <> expected` có thể không báo một hàng chứa null? Vì sao join line thô với payment thô trước khi SUM có thể làm test sai? Kiểm uniqueness của order có đủ phát hiện một payment ID lặp trước aggregate không?

### Bài 6: Test aggregate

Từ orders S6, hai nhóm metric COMPLETED phải có count/sum nào? Candidate thử có ngày 01-05 count 2/sum 170 và thiếu ngày 02-05. FULL OUTER JOIN phát hiện những failure nào mà INNER JOIN có thể bỏ? Nếu mart khớp header hoàn toàn thì O102 có tự hết lỗi thanh toán không?

### Bài 7: Generic hay singular?

Khi nào amounts_consistent phù hợp? Vì sao nó không tự thay được một test phân biệt OPEN và COMPLETED hoặc reason MISSING_LINES? Tolerance 0 của fixture có nên nới lên chỉ để các key đang fail không còn xuất hiện không?

### Bài 8: Cấu hình failure

Một query `SELECT COUNT(*)` trên tập vi phạm trả một hàng chứa 0. Nếu test đánh giá số hàng trả về, nó có thể được hiểu thế nào? Severity warn, test error và node skipped có cùng là đã đạt chất lượng không? Cần ghi gì nếu dự án đổi cách tính failure?

### Bài 9: Phạm vi incremental và ngoại lệ

Một payment của order cũ thay đổi nhưng hàng orders không đổi trong batch. Chỉ test các order mới có thể bỏ vấn đề nào? Nếu cho phép ngoại lệ, vì sao cần rule ID, key, thời hạn và approval scope thay vì một danh sách key bị loại khỏi mọi test mãi mãi?

### Bài 10: Bằng chứng để công bố

Test đã chạy trên staging cũ và pass, nhưng candidate mới chưa được đánh giá. Có thể dùng pass đó để công bố candidate không? Nếu build ghi mart trước khi test nhiều parent fail, có thể mặc định mọi dữ liệu đã rollback hoặc consumer chưa đọc chưa?

## 15. Tự đối chiếu

**Bài 1.** Cần grain/key, định nghĩa hoàn tất, công thức total, loại payment, đơn vị/precision, nguồn/snapshot, null, khoảng chờ và ngoại lệ. Bài dùng tổng quantity nhân unit_price trừ header discount; chỉ CAPTURED góp amount; S6 đầy đủ và cùng một đơn vị học tập. Các quy tắc không tự mở rộng sang phí, thuế, hoàn tiền hoặc trạng thái khác chưa được cung cấp.

**Bài 2.** O101 expected100, O102 80, O103 45, O105 30, O106 60. O103 trả TOTAL_MISMATCH, O104 MISSING_LINES. O104 không có căn cứ để tính gross/expected, nên một số 0 tự gán sẽ đổi thiếu dữ kiện thành một giá trị nghiệp vụ chưa được chứng minh.

**Bài 3.** Captured lần lượt là 100, 70, 30 và 65. FAILED/100 của O101 không phải khoản capture theo contract. O105 có hai payment ID độc lập 20 và 10, cùng hợp lệ; khử theo order sẽ làm mất một phần thanh toán. Payment phải có danh tính đúng trước aggregate.

**Bài 4.** Tổng đơn fail O103/O104; thanh toán fail O102/O106. Hợp là bốn order đó, chỉ O101/O105 không vi phạm hai nhóm chính của bài. Đạt một test không miễn các test khác. Các rule có thể chồng lấp hoặc trả nhiều hàng cho cùng order, nên cần đếm distinct key theo grain thay vì cộng failure rows không có định nghĩa.

**Bài 5.** So với null có thể cho UNKNOWN thay vì TRUE nên hàng không đi vào WHERE vi phạm. Phải xử lý null có chủ đích. Join nhiều line với nhiều payment tạo nhiều tổ hợp, nhân cả hai measure. Order unique không tự chứng minh payment key unique; cần kiểm từng nguồn ở grain của nó trước tổng hợp.

**Bài 6.** Ngày 01-05 count2/sum180, ngày 02-05 count1/sum30. Candidate sai có GROUP_VALUE_MISMATCH ngày 01-05 và MISSING_GROUP ngày 02-05; INNER JOIN có thể bỏ hẳn ngày chỉ có ở expected. Metric khớp header chỉ chứng minh sự nhất quán đó, không làm O102 captured70 bằng declared80 hoặc giải quyết rule khác.

**Bài 7.** Generic phù hợp khi cùng một quan hệ số học cấp hàng có cùng null/tolerance policy được dùng lại. Rule theo trạng thái và missing line cần điều kiện/ngữ cảnh/reason riêng. Nới tolerance là đổi contract, không phải cách sửa dữ liệu. Fixture dùng exact numeric và tolerance0, nên chênh5 vẫn cần xử lý.

**Bài 8.** Query trả một hàng nên cơ chế mặc định đếm hàng có thể thấy một failure dù giá trị count bên trong là0. Nên trả hàng vi phạm hoặc cấu hình cơ chế tính failure đúng ý và có tài liệu. Warn phụ thuộc policy, error là chưa đánh giá xong, skipped là chưa chạy; không gộp thành pass. Ghi grain, công thức/mẫu số và ngưỡng của failure thực tế nếu thay mặc định.

**Bài 9.** Order cũ có thể trở thành thiếu/thừa captured mà không được chọn vào test. Lấy tập key ảnh hưởng từ các nguồn liên quan rồi đọc đủ state để đánh giá. Ngoại lệ cần đúng rule/key, căn cứ, thời hạn và chủ sở hữu; một miễn trừ thanh toán không tự miễn missing line, còn một danh sách vô hạn có thể che lỗi mới sau này.

**Bài 10.** Không. Kết quả phải gắn đúng target, relation/input snapshot và candidate. Test trên dữ liệu cũ không chứng minh candidate mới. Build không tự là transaction toàn DAG hay hàng rào đọc; test nhiều parent có thể chỉ đánh giá sau mart đã được ghi. Cần ranh giới candidate/công bố cùng trạng thái chất lượng và độ mới rõ ràng.

## 16. Hồ sơ của một custom data test

Một test có thể review nên có:

```text
Rule:
    tên/ID, chủ sở hữu, định nghĩa và lý do nghiệp vụ.

Phạm vi:
    model/source, input coverage, grain/key và trạng thái áp dụng.

Precondition:
    kiểu, đơn vị, timezone, completeness, uniqueness và quan hệ cần có.

SQL:
    trả các trường hợp vi phạm cùng key, actual, expected và reason.
    null/cardinality và nhóm thiếu được xử lý có chủ đích.

Cấu hình:
    severity, cách tính failure, ngưỡng, filter và mốc đánh giá.

Bằng chứng:
    fixture/expected độc lập, actual của đúng invocation và relation.
    failure reference, quyền đọc và thời hạn lưu phù hợp.

Xử lý:
    điều kiện chặn công bố, ngoại lệ, người giải quyết và cách kiểm lại.
```

Trong S6, hai order sai hoặc thiếu căn cứ tính tổng, hai order khác sai điều kiện thanh toán và hai order còn lại vượt qua hai nhóm quy tắc chính. Output test theo khóa và reason giữ được sự khác nhau này; một tổng số fail chung không cung cấp đủ thông tin để sửa.

Data test nghiệp vụ có giá trị khi nó biến một hợp đồng đã được xác nhận thành bằng chứng có thể bác bỏ, tái hiện và xử lý. Singular SQL giữ rõ các quy tắc chuyên biệt; generic test giúp dùng lại một contract thật sự giống nhau. Phạm vi dữ liệu, precondition và cổng công bố bảo đảm kết quả test được hiểu đúng trước khi người dùng dựa vào dữ liệu.