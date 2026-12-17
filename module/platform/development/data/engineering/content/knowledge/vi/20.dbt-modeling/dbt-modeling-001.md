# Thiết kế model staging, intermediate và mart theo trách nhiệm

Một dự án dbt có thể biên dịch và chạy thành công nhưng vẫn nhân số tiền vì join sai grain, làm mất đơn chưa có thanh toán hoặc dùng hai định nghĩa trạng thái khác nhau trong hai báo cáo. Chia SQL thành các thư mục staging, intermediate và marts chỉ hữu ích khi mỗi model có một trách nhiệm có thể giải thích và kiểm chứng.

Thiết kế theo trách nhiệm bắt đầu từ sản phẩm dữ liệu cần phục vụ, xác định một hàng đại diện cho gì, rồi phân rã những quyết định cần thiết để tạo hàng đó. Mỗi ranh giới model nên giúp kiểm soát một loại biến đổi, tái sử dụng một khái niệm hoặc cung cấp một giao diện ổn định.

Bài học sử dụng ví dụ đơn hàng có nhiều dòng hàng và nhiều bản ghi thanh toán để thiết kế một DAG dbt. Các bảng, file và SQL là ví dụ học tập; bài không tạo dự án hoặc thực thi dbt, Spark hay truy vấn trên một nền tảng dữ liệu cụ thể.

## 1. Xác định trách nhiệm trước khi đặt tiền tố

### 1.1. Staging: diễn giải một nguồn theo hợp đồng rõ

Staging đưa các cột của nguồn về tên gọi, kiểu dữ liệu và quy ước nhất quán. Những việc thường có ở lớp này gồm chọn cột, đổi tên, chuẩn hóa mã theo hợp đồng nguồn và giữ khóa/metadata truy vết.

Trong thiết kế của bài, mỗi staging model đọc một bảng nguồn và giữ grain của bảng đó. Nó chưa trộn dòng hàng với thanh toán hoặc quyết định metric nào phải loại đơn CANCELLED.

Đây là hợp đồng của ví dụ, không phải quy tắc cứng rằng mọi staging trong mọi dự án phải bảo toàn số hàng. Nếu cần khử các lần giao của một nguồn tại staging, phải ghi rõ grain trước/sau, quy tắc danh tính và cách giữ bằng chứng. Không dùng tên staging để biện minh cho việc loại hàng không được mô tả.

### 1.2. Intermediate: tạo các khối logic có thể kiểm chứng

Intermediate thực hiện những phép biến đổi để đưa dữ liệu về grain hoặc khái niệm cần cho đầu ra: tổng dòng hàng theo đơn, tổng thanh toán theo đơn, trạng thái có thẩm quyền hoặc một tập khóa ảnh hưởng.

Một model intermediate không bắt buộc phải join nhiều bảng. Một phép group chuyển từ dòng hàng sang đơn có thể chính là trách nhiệm đáng tách. Ngược lại, một model join rất nhiều bảng mà không có grain rõ vẫn khó dùng dù được đặt tên `int_all_data`.

Không cần tạo một model cho từng CTE. Tách khi có một hợp đồng dữ liệu đáng giữ: đầu ra được tái sử dụng, phép đổi grain cần kiểm tra hoặc một logic đủ độc lập để điều tra. Các bước nhỏ chỉ phục vụ một phép tính có thể nằm trong cùng model.

### 1.3. Mart: cung cấp giao diện nghiệp vụ

Mart chứa các mô hình mà người tiêu thụ có thể dùng theo định nghĩa ổn định: fact chi tiết, dimension hoặc bảng tổng hợp cho một nhu cầu cụ thể.

Một fact một hàng mỗi đơn là một mart hữu ích dù chưa group theo ngày. Một bảng aggregate theo ngày cũng thuộc lớp phục vụ nhưng có grain khác. Không đồng nhất mart với “bảng phải có ít hàng nhất”.

Giao diện cần mô tả grain, key, đơn vị, thời gian, trạng thái dữ liệu và cách cập nhật. Tên cột `amount` không đủ để biết đó là giá trị dòng hàng, tổng đơn hay số đã thu.

| Lớp | Câu hỏi cần trả lời | Đầu ra trong bài |
|---|---|---|
| Staging | Mỗi bảng nguồn được đọc và chuẩn hóa thế nào? | Đơn, dòng hàng, bản ghi thanh toán có khóa/kiểu rõ |
| Intermediate | Đưa dữ liệu về grain nào trước khi kết hợp? | Một tổng dòng hàng và một tổng thanh toán cho mỗi đơn |
| Mart chi tiết | Một người dùng cần nhìn một đơn với measure nào? | Fact tài chính đơn hàng, một hàng mỗi đơn |
| Mart tổng hợp | Metric nào cần tính trên fact, theo ngày nào? | Tình trạng thu tiền của đơn CONFIRMED theo ngày tạo UTC |

### 1.4. Ranh giới logic không bắt buộc là một bảng vật lý

Một model có thể được hiện thực bằng view, table hoặc cách materialization khác phù hợp môi trường. Thư mục không tự quyết định độ bền, transaction, hiệu năng hay quyền truy cập.

Thiết kế trách nhiệm trước; sau đó chọn cách lưu và cập nhật dựa vào tái sử dụng, chi phí, độ mới và khả năng kiểm chứng. Tạo nhiều bảng vật lý không tự tạo nhiều hợp đồng tốt hơn. Giữ mọi bước trong một truy vấn cũng không tự là tối ưu nếu khó review và lặp logic ở nhiều nơi.

## 2. Bắt đầu từ đầu ra cần phục vụ

### 2.1. Hợp đồng fact đơn hàng

Mục tiêu đầu tiên là một hàng cho mỗi `(source_system, order_id)` trong snapshot đầu vào đã chốt, chứa:

```text
Ngày tạo đơn và trạng thái hiện tại của nguồn.
Giá trị hàng đặt = tổng quantity × unit_price của các dòng hàng.
Tổng amount của các bản ghi thanh toán CAPTURED.
Số bản ghi thanh toán CAPTURED và FAILED.
Phần còn chưa được thanh toán = max(giá trị hàng đặt - captured amount, 0).
Phần captured vượt giá trị hàng đặt = max(captured amount - giá trị hàng đặt, 0).
Cờ chất lượng và lineage cần để giải thích kết quả.
```

Tập đơn hàng là phía quyết định sự hiện diện của hàng fact. Đơn chưa có thanh toán vẫn phải có một hàng. Đơn CANCELLED cũng được giữ để một người dùng khác có thể xem số đã thu cần được xử lý theo nghiệp vụ.

Các tên “phần chưa được thanh toán” và “phần vượt” ở đây là các đại lượng số học của fixture. Chúng không thay mô hình công nợ, phí, thuế, hoàn tiền hoặc quy trình kế toán mà dữ liệu chưa cung cấp.

### 2.2. Hợp đồng mart theo ngày

Nhu cầu thứ hai chỉ xét các đơn có trạng thái hiện tại CONFIRMED:

```text
Nhóm theo ngày tạo đơn UTC.
Đếm số đơn CONFIRMED.
Cộng giá trị hàng đặt, captured amount và phần còn chưa được thanh toán.
```

Đây là snapshot metric về các đơn đủ điều kiện ở mốc nguồn đã chốt. Nó không phải metric giao dịch thu tiền theo ngày capture hoặc doanh thu thực thu.

Bộ lọc CONFIRMED thuộc định nghĩa mart này, không phải lý do xóa CANCELLED khỏi staging hoặc fact dùng chung. Một metric khác có thể cần chính các đơn đã hủy nhưng còn captured amount.

## 3. Bộ dữ liệu thực hành

Nguồn `checkout` cung cấp ba bảng tại input snapshot S1. Bài giả định S1 đã được bên cấp dữ liệu xác nhận là đủ và nhất quán cho quan hệ giữa các bảng. Không có các bản ghi khác trong phạm vi fixture.

Mọi ngày là UTC năm 2026. Amount và unit price dùng một đơn vị tiền học tập chung, không chỉ định loại tiền. Unit price là giá mỗi đơn vị hàng, quantity là số đơn vị; tích của chúng là giá trị dòng hàng. Fixture không có thuế, chiết khấu, hoàn tiền hoặc xóa dòng.

### 3.1. Bảng orders

Grain là một hàng hiện tại cho mỗi order ID trong checkout. Các phiên bản nguồn đã được xử lý trước khi tạo snapshot này; đây không phải log có nhiều version cho cùng order.

| Order | Customer | Created date UTC | Status nguồn |
|---|---|---|---|
| O1 | C1 | 2026-05-01 | ` confirmed ` |
| O2 | C2 | 2026-05-01 | `CANCELLED` |
| O3 | C1 | 2026-05-02 | `confirmed` |
| O4 | C3 | 2026-05-02 | `confirmed` |

Hợp đồng status cho phép trim hai đầu và đổi chữ ASCII sang hoa. Kết quả là CONFIRMED hoặc CANCELLED. Không tự chuẩn hóa các ID bằng cùng thao tác nếu miền định danh không cho phép.

### 3.2. Bảng order_lines

Grain là một dòng hàng có line ID duy nhất trong nguồn. Một order có thể có nhiều dòng:

| Line | Order | Quantity | Unit price |
|---|---|---:|---:|
| L11 | O1 | 2 | 50 |
| L12 | O1 | 1 | 20 |
| L21 | O2 | 1 | 80 |
| L31 | O3 | 1 | 50 |
| L41 | O4 | 1 | 40 |

Có năm dòng, giá trị hàng đặt lần lượt theo đơn là 120, 80, 50 và 40. Tổng giá trị dòng là 290.

### 3.3. Bảng payments_current

Grain là một bản ghi yêu cầu thanh toán có payment ID duy nhất, với trạng thái hiện tại CAPTURED hoặc FAILED trong snapshot. Nhiều payment ID khác nhau của một order có thể đều hợp lệ; không khử chúng chỉ vì cùng order ID.

| Payment | Order | Trạng thái nguồn | Amount |
|---|---|---|---:|
| P1 | O1 | captured | 70 |
| P2 | O1 | CAPTURED | 50 |
| P3 | O1 | failed | 120 |
| P4 | O2 | captured | 80 |
| P5 | O3 | captured | 30 |

O4 không có payment record trong S1. Không có bản giao lặp hoặc xung đột cùng payment ID trong fixture. P1 và P2 là hai phần thanh toán độc lập, không phải retry của một yêu cầu.

Amount của P3 bị FAILED không được cộng vào captured amount. P4 đã CAPTURED dù order O2 đang CANCELLED; không tự đổi giá trị 80 đó thành 0. Trạng thái đơn và sự kiện/tình trạng thu tiền là hai dữ kiện khác nhau.

### 3.4. Đề tự thực hành

Trước khi xem các kết quả đối chiếu, hãy:

1. Viết grain và key cho từng source, staging, intermediate và mart.
2. Xác định vì sao join trực tiếp dòng hàng với từng payment record có thể nhân số liệu của O1.
3. Tính riêng giá trị hàng đặt và captured amount theo đơn trước khi join.
4. Tạo fact đủ bốn order, giữ CANCELLED và order chưa có payment.
5. Tính mart CONFIRMED theo ngày tạo và giải thích chênh lệch giữa captured amount toàn fact với captured amount trong mart.

Những dữ kiện thiếu ở nguồn thực phải được làm rõ trước khi mở rộng mô hình: discount, thuế, hoàn tiền, version, xóa và ý nghĩa payment amount có thể làm thay công thức. Không tự thêm các trường hợp đó vào expected của fixture.

## 4. Tổ chức dự án để nhìn được trách nhiệm

Một cấu trúc minh họa:

```text
models/
    staging/
        checkout/
            _checkout__sources.yml
            _checkout__models.yml
            stg_checkout__orders.sql
            stg_checkout__order_lines.sql
            stg_checkout__payments.sql
    intermediate/
        orders/
            int_orders__item_totals.sql
            int_orders__payment_totals.sql
    marts/
        orders/
            fct_order_financials.sql
            mart_confirmed_orders_by_created_day.sql
            _orders__models.yml

tests/
    assert_order_line_totals_match_facts.sql
    assert_order_fact_preserves_order_keys.sql
```

Tên file property bắt đầu bằng `_` chỉ là quy ước sắp xếp. Chúng mô tả tài nguyên và kiểm tra; tiền tố không tạo một loại schema hoặc quyền đặc biệt.

```mermaid
flowchart LR
    A[source orders] --> B[stg_checkout__orders]
    C[source order_lines] --> D[stg_checkout__order_lines]
    E[source payments_current] --> F[stg_checkout__payments]
    D --> G[int_orders__item_totals]
    F --> H[int_orders__payment_totals]
    B --> I[fct_order_financials]
    G --> I
    H --> I
    I --> J[mart_confirmed_orders_by_created_day]
```

Hai intermediate cùng có grain order nhưng measure và điều kiện khác nhau. Tách chúng giúp kiểm tra mỗi bên đã có một hàng mỗi order trước khi ghép.

Không thêm một intermediate tổng quát chỉ để fact có đúng một parent nếu nó không tạo thêm một hợp đồng cần giữ. Trong thiết kế này, fact là nơi kết hợp những đầu vào đã cùng grain và đưa ra giao diện nghiệp vụ.
## 5. Staging: giữ nguồn dễ hiểu và có thể truy vết

### 5.1. Khai báo source đã tồn tại

Ví dụ property YAML:

```yaml
version: 2

sources:
  - name: checkout
    schema: raw_checkout_lab
    description: Snapshot đầu vào đã được đường thu thập cung cấp cho bài thực hành.
    tables:
      - name: orders
        description: Một hàng trạng thái hiện tại cho mỗi order.
      - name: order_lines
        description: Một hàng cho mỗi line ID trong nguồn checkout.
      - name: payments_current
        description: Một hàng trạng thái hiện tại cho mỗi payment ID.
```

`raw_checkout_lab` chỉ là tên minh họa. Source declaration không thực hiện ingestion hoặc tự chốt snapshot S1. Khi chạy thật, cấu hình source phải trỏ đúng các relation/version đã được bên cấp dữ liệu xác nhận, đồng thời lưu reference của chúng trong run metadata.

Ba bảng phải có khóa và kiểu đúng như hợp đồng. Dữ liệu đọc được qua cùng schema chưa tự tạo snapshot giao dịch nhất quán giữa chúng; nếu nền tảng cần một cơ chế snapshot riêng, phải dùng cơ chế đó.

### 5.2. Chuẩn hóa đơn hàng

Giả định cột nguồn lần lượt là order_id, customer_id, created_date và status:

```sql
-- models/staging/checkout/stg_checkout__orders.sql
SELECT
    'checkout' AS source_system,
    order_id,
    customer_id,
    created_date AS order_created_date,
    status AS source_order_status,
    UPPER(TRIM(status)) AS order_status
FROM {{ source('checkout', 'orders') }}
```

Model không lọc CANCELLED và không join thanh toán. Nó công bố một hàng cho mỗi source/order theo source contract, cùng raw status để truy vết cách chuẩn hóa.

Nếu source có nhiều version cho một order, model này không còn đủ để cam kết grain trên. Cần thêm bước xử lý danh tính/version theo hợp đồng nguồn thay vì `SELECT DISTINCT` trên mọi cột để loại tùy ý.

### 5.3. Chuẩn hóa dòng hàng

```sql
-- models/staging/checkout/stg_checkout__order_lines.sql
SELECT
    'checkout' AS source_system,
    line_id AS order_line_id,
    order_id,
    quantity,
    unit_price AS unit_price_amount
FROM {{ source('checkout', 'order_lines') }}
```

Quantity và unit price đã có kiểu hợp lệ trong fixture. Nguồn thực cần kiểm tra parse, precision/scale và giá trị không hợp lệ. Đừng để một cast lỗi được đổi thành 0 rồi làm mất cả giá trị dòng mà không có cờ chất lượng.

Phép `quantity * unit_price_amount` được đặt trong intermediate của bài để đi cùng định nghĩa giá trị hàng đặt. Một dự án có thể đặt phép tính nguồn đơn giản này tại staging nếu grain và contract của nó rõ. Điều cần tránh là hai lớp tự tính với hai cách xử lý discount/null khác nhau nhưng cùng tên measure.

### 5.4. Chuẩn hóa payment record

```sql
-- models/staging/checkout/stg_checkout__payments.sql
SELECT
    'checkout' AS source_system,
    payment_id,
    order_id,
    status AS source_payment_status,
    UPPER(TRIM(status)) AS payment_status,
    amount AS payment_amount
FROM {{ source('checkout', 'payments_current') }}
```

Không đổi tất cả amount thành captured amount ở lớp này. P3 FAILED/120 vẫn là một payment record hợp lệ trong nguồn, chỉ không đóng góp vào measure captured.

Không đặt kiểm tra order_id duy nhất lên staging dòng hàng hoặc payment: O1 có nhiều line và nhiều payment hợp lệ. Key của hai model là source/line ID và source/payment ID; quan hệ về order là nhiều–một.

### 5.5. Các kiểm tra tại ranh giới staging

Các điều kiện của fixture gồm:

```text
Orders:
    source/order ID không null và duy nhất;
    ngày tạo hợp lệ; trạng thái thuộc CONFIRMED hoặc CANCELLED.

Lines:
    source/line ID không null và duy nhất;
    quantity dương và unit price không âm theo hợp đồng của ví dụ;
    khóa order tham chiếu một order có trong S1.

Payments:
    source/payment ID không null và duy nhất;
    amount không null, không âm theo hợp đồng của ví dụ;
    trạng thái thuộc CAPTURED hoặc FAILED;
    khóa order tham chiếu một order có trong S1.
```

Nếu các bảng chưa đồng bộ ở nguồn thực, một foreign key chưa khớp có thể là dữ liệu chưa tới, không chỉ lỗi ID. Cần policy pending/cách ly/công bố theo độ phủ, nhưng không được để LEFT JOIN âm thầm che mọi orphan khi tính fact.

Mô tả trong YAML không tự cưỡng chế các điều kiện trên. Cần kiểm tra thực sự được thực thi và có hành vi chặn hoặc xử lý ngoại lệ phù hợp khi không đạt.

## 6. Intermediate: đưa mỗi nhánh về grain của đầu ra

### 6.1. Tổng dòng hàng theo đơn

```sql
-- models/intermediate/orders/int_orders__item_totals.sql
WITH line_amounts AS (
    SELECT
        source_system,
        order_id,
        order_line_id,
        quantity * unit_price_amount AS line_amount
    FROM {{ ref('stg_checkout__order_lines') }}
)
SELECT
    source_system,
    order_id,
    COUNT(*) AS order_line_count,
    SUM(line_amount) AS order_amount
FROM line_amounts
GROUP BY source_system, order_id
```

CTE line_amounts vẫn có grain line; kết quả cuối có grain order. Việc group được đặt trong cùng model vì trách nhiệm là tính thống kê dòng hàng cho đơn, không cần công khai một model riêng nếu chưa có consumer khác cần line_amount.

Kết quả đối chiếu:

| Order | Line count | Order amount |
|---|---:|---:|
| O1 | 2 | 120 |
| O2 | 1 | 80 |
| O3 | 1 | 50 |
| O4 | 1 | 40 |

Mỗi order có tối đa một hàng intermediate. Đây là điều kiện quan trọng để join vào fact mà không nhân order. Sum order_amount bằng 290 khớp sum giá trị năm dòng trong phạm vi S1.

### 6.2. Tổng payment theo đơn và trạng thái

```sql
-- models/intermediate/orders/int_orders__payment_totals.sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS payment_record_count,
    SUM(CASE WHEN payment_status = 'CAPTURED' THEN 1 ELSE 0 END)
        AS captured_payment_count,
    SUM(CASE WHEN payment_status = 'FAILED' THEN 1 ELSE 0 END)
        AS failed_payment_count,
    SUM(
        CASE
            WHEN payment_status = 'CAPTURED' THEN payment_amount
            ELSE 0
        END
    ) AS captured_amount
FROM {{ ref('stg_checkout__payments') }}
GROUP BY source_system, order_id
```

Conditional aggregation giữ được cả thông tin FAILED và CAPTURED trên một hàng order. P3 không bị coi là lỗi dữ liệu và không được cộng 120 vào captured amount.

| Order | Payment records | Captured count | Failed count | Captured amount |
|---|---:|---:|---:|---:|
| O1 | 3 | 2 | 1 | 120 |
| O2 | 1 | 1 | 0 | 80 |
| O3 | 1 | 1 | 0 | 30 |

O4 không có hàng trong intermediate này vì không có payment record ở input. Fact sẽ giữ O4 bằng cách bắt đầu từ orders, thay vì dùng payment totals làm danh sách đơn có thẩm quyền.

Bảng payment nguồn có tổng amount mọi trạng thái là 350, nhưng tổng captured chỉ là 230. Hai measure khác điều kiện; không yêu cầu chúng bằng nhau hoặc gán mọi chênh lệch là lỗi mất dữ liệu.

### 6.3. Vì sao không join hai phía nhiều hàng trước rồi group?

Riêng O1 có hai line và ba payment record. Join trực tiếp theo order ID tạo sáu tổ hợp. Mỗi line xuất hiện ba lần; mỗi payment xuất hiện hai lần.

Nếu cộng line_amount trên kết quả này, order_amount thành `120 × 3 = 360`. Nếu chỉ cộng payment CAPTURED từ sáu hàng, captured amount thành `120 × 2 = 240`. Cả hai đều sai so với expected 120.

Ngay cả khi lọc payment chỉ còn hai bản CAPTURED trước join, vẫn có `2 × 2 = 4` tổ hợp: order amount thành 240 và captured amount thành 240. Bộ lọc trạng thái không sửa được quan hệ nhiều–nhiều.

`SUM(DISTINCT payment_amount)` cũng không phải giải pháp. Hai payment hợp lệ có thể có cùng amount; loại theo giá trị sẽ làm mất một khoản thật. Khử trùng và kiểm soát cardinality cần dựa trên danh tính/grain, không dựa vào số tiền trùng nhau.

Trong bài, đưa từng nhánh về một hàng mỗi order rồi join tạo quan hệ một–một theo key. Đây là quyết định mô hình hóa bảo vệ cả hai measure, không chỉ một thủ thuật tối ưu SQL.

## 7. Mart chi tiết: kết hợp các đầu vào cùng grain

### 7.1. Giữ orders làm tập khóa của fact

```sql
-- models/marts/orders/fct_order_financials.sql
WITH assembled AS (
    SELECT
        o.source_system,
        o.order_id,
        o.customer_id,
        o.order_created_date,
        o.order_status,
        i.order_line_count,
        i.order_amount,
        COALESCE(p.payment_record_count, 0) AS payment_record_count,
        COALESCE(p.captured_payment_count, 0) AS captured_payment_count,
        COALESCE(p.failed_payment_count, 0) AS failed_payment_count,
        COALESCE(p.captured_amount, 0) AS captured_amount,
        CASE
            WHEN i.order_id IS NULL THEN 'MISSING'
            ELSE 'MATCHED'
        END AS item_data_status,
        CASE
            WHEN p.order_id IS NULL THEN 'NO_RECORD'
            ELSE 'MATCHED'
        END AS payment_data_status
    FROM {{ ref('stg_checkout__orders') }} o
    LEFT JOIN {{ ref('int_orders__item_totals') }} i
        ON o.source_system = i.source_system
       AND o.order_id = i.order_id
    LEFT JOIN {{ ref('int_orders__payment_totals') }} p
        ON o.source_system = p.source_system
       AND o.order_id = p.order_id
)
SELECT
    source_system,
    order_id,
    customer_id,
    order_created_date,
    order_status,
    order_line_count,
    order_amount,
    payment_record_count,
    captured_payment_count,
    failed_payment_count,
    captured_amount,
    CASE
        WHEN order_amount IS NULL THEN NULL
        WHEN order_amount > captured_amount THEN order_amount - captured_amount
        ELSE 0
    END AS unpaid_amount,
    CASE
        WHEN order_amount IS NULL THEN NULL
        WHEN captured_amount > order_amount THEN captured_amount - order_amount
        ELSE 0
    END AS excess_captured_amount,
    item_data_status,
    payment_data_status
FROM assembled
```

Các mã MISSING và NO_RECORD cố ý khác nhau. Hợp đồng bài yêu cầu order có line; thiếu line làm order_amount chưa được xác định và cần lỗi chất lượng. Chưa có payment là tình huống nghiệp vụ hợp lệ trong S1 đầy đủ, nên có thể biểu diễn captured/count bằng 0.

Không dùng cùng cách COALESCE về 0 cho mọi measure. Nếu payment source bị lỗi hoặc chưa đủ phạm vi, không nhìn thấy payment chưa chứng minh captured amount bằng 0. Phải xác nhận độ đầy đủ nguồn trước khi áp quy tắc của fixture.

Điều kiện LEFT JOIN giữ orders, nhưng không thay các kiểm tra uniqueness của intermediate. Nếu intermediate có hai hàng một key, fact vẫn có thể bị nhân. Orphan line/payment không xuất hiện trong orders cũng cần kiểm tra riêng vì fact lấy orders làm phía chính sẽ không tự hiển thị chúng.

### 7.2. Kết quả fact expected

| Order | Status | Order amount | Captured amount | Captured count | Failed count | Unpaid | Excess |
|---|---|---:|---:|---:|---:|---:|---:|
| O1 | CONFIRMED | 120 | 120 | 2 | 1 | 0 | 0 |
| O2 | CANCELLED | 80 | 80 | 1 | 0 | 0 | 0 |
| O3 | CONFIRMED | 50 | 30 | 1 | 0 | 20 | 0 |
| O4 | CONFIRMED | 40 | 0 | 0 | 0 | 40 | 0 |

Fact có đúng bốn order. Tổng order_amount là 290; captured_amount là 230; unpaid_amount là 60. O4 có payment_data_status NO_RECORD; cả bốn có item_data_status MATCHED.

O2 vẫn mang captured amount 80, vì dữ liệu nguồn xác nhận đã thu theo trạng thái payment của fixture. Trạng thái CANCELLED làm nó không thuộc mart CONFIRMED, nhưng không làm một dữ kiện tài chính biến mất khỏi fact dùng chung.

### 7.3. Một fact không phải một bảng trộn mọi grain

Không thêm line ID hoặc payment ID vào fact order rồi vẫn cam kết một hàng mỗi order. Nếu consumer cần chi tiết, cung cấp fact/model line hoặc payment ở grain tương ứng với quan hệ rõ.

Một fact order có thể giữ các measure đã tổng hợp theo order như trên, cùng key để truy về các bảng chi tiết. Khi join ngược xuống line, người dùng phải biết order-level amount có thể lặp theo từng line; tài liệu không được khuyến khích cộng measure ở grain sai.
## 8. Mart tổng hợp: metric nằm sau fact có grain ổn định

### 8.1. Aggregate các đơn đủ điều kiện

```sql
-- models/marts/orders/mart_confirmed_orders_by_created_day.sql
SELECT
    order_created_date,
    COUNT(*) AS confirmed_order_count,
    SUM(order_amount) AS confirmed_order_amount,
    SUM(captured_amount) AS confirmed_captured_amount,
    SUM(unpaid_amount) AS confirmed_unpaid_amount
FROM {{ ref('fct_order_financials') }}
WHERE order_status = 'CONFIRMED'
GROUP BY order_created_date
```

Model giả định cổng chất lượng đã xác nhận amount và grain fact đủ điều kiện công bố. SQL SUM có thể bỏ qua null mà vẫn trả ra một số; không xem việc query có output là bằng chứng các order thiếu item data đã được giải quyết.

Không lọc item_data_status MISSING một cách âm thầm để tạo một mart trông đầy đủ. Nếu sản phẩm cho phép số liệu sơ bộ trên tập đã chấp nhận, cần contract riêng về coverage, phần bị loại và hành vi bổ sung sau đó.

Kết quả theo S1:

| Ngày tạo UTC | Confirmed order count | Order amount | Captured amount | Unpaid amount |
|---|---:|---:|---:|---:|
| 2026-05-01 | 1 | 120 | 120 | 0 |
| 2026-05-02 | 2 | 90 | 30 | 60 |

Có ba order CONFIRMED, tổng giá trị hàng 210, captured 150 và unpaid 60. Hai dòng mart là hai nhóm ngày, không phải hai order.

Captured amount của toàn fact là 230, còn mart này chỉ có 150. Phần 80 bị loại đúng theo điều kiện trạng thái order O2. Nó không phải chênh lệch cần cộng vào mart cho tới khi mọi tổng đều bằng nhau.

### 8.2. Metric khác nên dùng chung khái niệm, không dùng nhầm bộ lọc

Một báo cáo xử lý đơn CANCELLED có thể đọc cùng fact để tìm order còn captured amount. Nó không nên lấy mart CONFIRMED rồi cố suy ra O2 đã bị loại từ trước.

Một metric giao dịch theo ngày capture cần thời gian và grain payment phù hợp; bảng fixture chỉ cung cấp current payment state, không có capture timestamp. Không thể đổi tên cột ngày tạo đơn thành ngày capture để trả lời một câu hỏi khác.

Các mart chia sẻ fact/order totals để thống nhất định nghĩa measure. Điều kiện metric riêng có thể nằm ở từng mart hoặc một model nghiệp vụ dùng chung khi có nhu cầu thật sự, nhưng phải tránh ba nơi viết ba định nghĩa khác nhau cho captured amount.

## 9. Tài liệu model phải nêu điều kiện dùng đúng

Một property YAML có thể mô tả giao diện:

```yaml
version: 2

models:
  - name: fct_order_financials
    description: >-
      Một hàng cho mỗi đơn checkout trong snapshot đầu vào đã chốt.
      Giữ cả CONFIRMED và CANCELLED. Các measure dòng hàng và payment
      được tổng hợp về grain order trước khi kết hợp.
    columns:
      - name: order_id
        description: Khóa đơn trong namespace source_system.
      - name: order_created_date
        description: Ngày tạo đơn UTC, không phải ngày thu tiền.
      - name: order_amount
        description: Tổng quantity nhân unit price, chưa có thuế hoặc discount trong fixture.
      - name: captured_amount
        description: Tổng amount của payment record có trạng thái CAPTURED trong snapshot.
      - name: unpaid_amount
        description: Phần dương của order_amount trừ captured_amount, khi item data hợp lệ.
      - name: payment_data_status
        description: Phân biệt đã có payment record với không có record trong nguồn đầy đủ.
  - name: mart_confirmed_orders_by_created_day
    description: >-
      Một hàng mỗi ngày tạo UTC có order hiện tại CONFIRMED.
      Không bao gồm captured amount của order CANCELLED và không phải metric theo ngày capture.
```

Các description không tự tạo database constraint hoặc test. Chúng là hợp đồng để consumer và người review hiểu quy tắc; cơ chế kiểm chứng phải được thực hiện riêng.

Tài liệu cũng nên cho biết nguồn/mốc đầu vào, chủ sở hữu, lịch làm mới và chính sách sửa kết quả cũ. Một model snapshot trạng thái có thể thay metric ngày tạo đã qua khi trạng thái hoặc amount đổi hôm nay.

Tên public nên đủ cụ thể để hạn chế hiểu nhầm. Nếu trường được công bố là `revenue` nhưng dữ kiện chỉ có giá hàng và payment state, mô tả mơ hồ không sửa được sai định nghĩa; cần đổi contract theo câu hỏi thực sự được nguồn hỗ trợ.

## 10. Kiểm chứng ở các ranh giới grain

### 10.1. Tính duy nhất của intermediate và fact

Ví dụ một SQL data test cho item totals:

```sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS row_count
FROM {{ ref('int_orders__item_totals') }}
GROUP BY source_system, order_id
HAVING COUNT(*) > 1
```

Cùng loại điều kiện áp cho payment totals và fact theo key của chúng. Test cần trả không có hàng vi phạm theo hợp đồng này. Key null và key thiếu được kiểm riêng; uniqueness không chứng minh completeness.

Một GROUP BY order có thể tạo đúng một hàng cho mỗi order nhưng công thức bên trong vẫn sai. Vì vậy, còn cần expected theo line/payment và kiểm tra measure, không chỉ kiểm đích đã có ít hàng.

### 10.2. Fact phải giữ đúng tập order nguồn

Có thể kiểm khóa order nguồn thiếu ở fact:

```sql
SELECT o.source_system, o.order_id
FROM {{ ref('stg_checkout__orders') }} o
LEFT JOIN {{ ref('fct_order_financials') }} f
    ON o.source_system = f.source_system
   AND o.order_id = f.order_id
WHERE f.order_id IS NULL
```

Kiểm chiều ngược để tìm key fact không có nguồn tương ứng:

```sql
SELECT f.source_system, f.order_id
FROM {{ ref('fct_order_financials') }} f
LEFT JOIN {{ ref('stg_checkout__orders') }} o
    ON f.source_system = o.source_system
   AND f.order_id = o.order_id
WHERE o.order_id IS NULL
```

Hai query giả định key bắt buộc đã được kiểm không null, và cả hai phía đọc cùng input S1. Kết quả cần rỗng. Nếu nguồn và fact được quan sát ở hai mốc khác nhau, một key mới hợp lệ có thể bị báo thiếu chỉ vì phạm vi không khớp.

Đếm bốn hàng ở cả hai phía chưa thay hai phép kiểm tập khóa. Một fact thiếu O4 và thừa một order khác vẫn có thể có count 4.

### 10.3. Đối soát measure theo đúng tập dữ liệu

Các expected số học độc lập của fixture:

```text
Source lines:
    5 line, sum(quantity × unit_price) = 290.

Source payments:
    5 payment record, 4 CAPTURED và 1 FAILED.
    Captured amount = 230.

Order fact:
    4 order, order amount = 290, captured = 230, unpaid = 60.

Mart CONFIRMED:
    3 order trong 2 nhóm ngày.
    Order amount = 210, captured = 150, unpaid = 60.
```

Kiểm source lines với toàn fact, source CAPTURED với toàn fact, rồi fact CONFIRMED với mart. Không so captured 230 của mọi trạng thái với mart 150 mà quên điều kiện loại O2.

Tổng khớp vẫn có thể che hai lỗi bù nhau. Với fixture nhỏ, so expected từng order và hai nhóm ngày. Với dữ liệu lớn, giữ khả năng khoanh diff theo key, phạm vi nguồn và các đầu vào đã tạo measure.

### 10.4. Các tình huống cần thử để bảo vệ thiết kế

Có thể tạo fixture riêng trong môi trường phát triển cho:

- Một order có nhiều line và nhiều payment để phát hiện join nhân hàng.
- Hai payment ID khác nhau có cùng amount để phát hiện SUM DISTINCT dùng sai.
- Order có line nhưng chưa có payment để xác nhận vẫn giữ fact.
- Order thiếu line hoặc payment source chưa đủ để kiểm tra không báo amount 0 giả.
- Key trung gian trùng hoặc orphan để kiểm tra cardinality và tập nguồn.
- Order CANCELLED có captured amount để xác nhận bộ lọc chỉ ở đúng metric.
- Payment hoặc order sửa muộn để xác nhận phạm vi aggregate cũ được làm mới.

Đây là các đề xuất kiểm chứng, không phải các test đã chạy trong bài. Expected phải được suy từ contract, không tạo bằng chính query model đang được kiểm rồi coi việc hai bên cùng sai là đạt.

## 11. Chọn ranh giới model đủ dùng

### 11.1. Khi nên tách một intermediate

Tách có giá trị khi một phép tính có grain mới cần kiểm tra riêng, được nhiều consumer dùng, khó hiểu trong model lớn hoặc có phạm vi cập nhật/chi phí cần quản lý độc lập.

Hai order totals trong bài đáp ứng điều đó: chúng chuyển hai phía nhiều hàng về grain order và có expected riêng. Consumer của payment totals còn có thể cần failed/captured count mà không phải đọc mọi line hàng.

Tên model nên nói hành động hoặc khái niệm, như item_totals hay payment_totals. Một dãy tên step_1, step_2 không giúp người review hiểu vì sao ranh giới đó tồn tại.

### 11.2. Khi giữ CTE trong cùng model

Một CTE chuẩn bị phép nhân line amount chỉ dùng cho một tổng có thể nằm trong item totals. Không bắt buộc tạo một relation riêng chỉ để phép tính có tên file.

Nếu sau này cần một fact order line công khai cho nhiều phân tích, có thể tách một model có contract line rõ. Quyết định thay đổi theo nhu cầu sử dụng, nhưng grain và công thức phải giữ nhất quán trong giai đoạn chuyển đổi.

Không gộp hai lớp chỉ vì mỗi lớp có ít dòng SQL. Một projection public ngắn có thể bảo vệ contract khỏi thay đổi helper bên trong; một query ngắn khác có thể không cần model riêng nếu không tạo giao diện hoặc phép đổi grain đáng giữ.

### 11.3. Tránh cả lặp logic lẫn model dùng chung quá rộng

Nếu hai mart đều tự viết điều kiện CAPTURED, một lần thay miền status có thể khiến chúng lệch nhau. Payment totals dùng chung giảm nguy cơ đó.

Nhưng không nên ép mọi nghiệp vụ vào một bảng khổng lồ có nhiều grain, hàng loạt cờ và những join không cần cho consumer. Khái niệm dùng chung nên nhỏ vừa đủ, có key/measure rõ và không mang sẵn bộ lọc chỉ đúng với một báo cáo.

Một DAG tốt có thể giải thích bằng câu: node này tạo khái niệm gì và vì sao downstream cần nó. Không cần độ sâu cố định ba hoặc năm tầng cho mọi nhánh dữ liệu.

## 12. Materialization và cách cập nhật không thay trách nhiệm model

Một cấu hình minh họa cho project giả định `commerce_analytics`:

```yaml
models:
  commerce_analytics:
    +materialized: view
    marts:
      +materialized: table
```

Cấu hình chọn view cho mặc định và table cho marts theo namespace/thư mục phù hợp. Nó không tự chốt source S1, tạo test hoặc bảo đảm transaction chung giữa mọi model.

View có thể làm consumer đọc lại query từ nguồn tại lúc truy vấn; table giữ kết quả theo lần tạo/cập nhật. Một intermediate dùng nhiều lần hoặc có chi phí lớn có thể cần materialization khác sau khi đo trên tải đại diện.

Chuyển model sang incremental cần thiết kế thêm cách tìm key thay đổi, version/xóa, phạm vi tính lại và retry. Không chỉ thêm materialization rồi kỳ vọng source snapshot hiện tại sẽ tự cung cấp mọi thay đổi và hard delete.

### 12.1. Một payment mới ảnh hưởng những node nào?

Nếu một payment mới của O3 được xác nhận, cần cập nhật payment totals của O3, fact O3 và nhóm ngày tạo 2026-05-02 của mart CONFIRMED nếu trạng thái đơn còn phù hợp.

Không chỉ refresh ngày payment được nhận. Candidate thay cả ngày 02-05 phải giữ các đóng góp không đổi của O4, không lấy riêng phần mới của O3 để ghi đè toàn nhóm.

Đối với source current-state, phải có cách phát hiện các bản ghi đã sửa và đã xóa. Nếu thiếu một tín hiệu xóa, chỉ đọc ID mới sẽ để lại payment/line cũ trong intermediate hoặc fact.

### 12.2. Một order đổi trạng thái ảnh hưởng metric dù payment không đổi

O2 chuyển CANCELLED thành một trạng thái khác có thể thay việc nó thuộc mart nào mà không tạo payment mới. Cần cập nhật fact/order state và các nhóm phụ thuộc theo key/ngày cũ và mới nếu các chiều thay đổi.

Không đặt nguồn tiến độ duy nhất vào bảng payment rồi bỏ các thay đổi ở orders hoặc lines. Các nhánh có tốc độ và thời điểm thay đổi khác nhau; run cần biết input coverage của từng nguồn.

### 12.3. Làm giàu, replay và công bố cần lineage

Nếu thêm dimension khách hàng, phải chọn thuộc tính hiện tại hay thuộc tính có hiệu lực tại sự kiện và kiểm tra mỗi order khớp bao nhiêu hàng. Thêm một join downstream có thể phá grain đã được bảo vệ ở các model trước.

Replay cần chốt source/reference versions và logic. Một run ID mới mô tả lần tính, không làm cùng order trở thành một order mới trong fact chuẩn.

Khi các model được ghi trực tiếp vào nơi consumer đọc, các bảng có thể tạm ở các mốc khác nhau nếu không có giao thức chung. Nếu hợp đồng yêu cầu chỉ phục vụ một tập dữ liệu đã kiểm chứng, tạo candidate/snapshot và công bố bằng cơ chế phù hợp với nền tảng. Test thất bại sau ghi không tự rollback mọi model đã thành công hoặc mọi lần đọc đã xảy ra.
## 13. Bài tập củng cố

Dùng đúng snapshot S1 của bài. Những tình huống bổ sung được nêu riêng là độc lập, không thêm payment hoặc line mới vào các tổng expected chính.

### Bài 1: Grain và key

Nêu grain, key của ba staging, hai intermediate và hai mart. Vì sao order_id có thể lặp hợp lệ trong staging lines/payments nhưng không được lặp trong fact order? Hai model có cùng key order có bắt buộc mang cùng measure không?

### Bài 2: Join trước khi tổng hợp

Riêng O1 có hai line và ba payment record. Tính số tổ hợp khi join trực tiếp. Order amount và captured amount có thể bị nhân thành bao nhiêu nếu cộng trên tập đó? Lọc payment chỉ còn CAPTURED trước join đã đủ sửa cardinality chưa?

### Bài 3: Khử trùng theo giá trị

Tình huống độc lập: một order có hai payment ID hợp lệ khác nhau, mỗi payment amount 60. SUM DISTINCT amount trả bao nhiêu và captured amount đúng là bao nhiêu nếu cả hai CAPTURED? Vì sao đây không phải cách thay thế cho việc hiểu grain?

### Bài 4: Bộ lọc trạng thái đặt ở đâu?

Vì sao fact vẫn giữ O2 CANCELLED với captured amount 80? Nếu staging orders loại O2 trước, những nhu cầu phân tích nào có thể mất dữ kiện? Tính captured amount toàn fact và trong mart CONFIRMED, giải thích phần chênh lệch.

### Bài 5: Không có payment và thiếu dữ liệu

Trong S1 đầy đủ, O4 không có payment record. Fact cần có hàng không, và captured/count được biểu diễn thế nào? Nếu payment source chưa hoàn tất tải, có thể dùng cùng kết luận 0 mà không thêm điều kiện không? Khi thiếu line bắt buộc, có nên COALESCE order amount thành 0 không?

### Bài 6: Expected theo từng lớp

Tính line count/tổng giá trị line, số payment record/captured amount, số order fact và metric theo ngày. Vì sao không đòi mọi lớp có cùng số hàng hoặc cùng tổng amount mọi trạng thái?

### Bài 7: Tách model hay giữ CTE?

Vì sao hai model order totals có ranh giới đáng giữ trong thiết kế? Có bắt buộc tách line_amount thành một model riêng không? Một fact projection ngắn có thể vẫn đáng giữ vì lý do gì?

### Bài 8: Kiểm tra và công bố

Hai bảng đều có bốn order nhưng tập key khác nhau. Kiểm tra count có phát hiện chắc chắn không? Ngoài uniqueness cần kiểm tra gì? Nếu model đã ghi trực tiếp rồi test thất bại, có thể mặc định mọi relation quay về bản trước không?

### Bài 9: Cập nhật muộn

Một payment của O3 đổi trạng thái vào ngày khác với ngày tạo order. Theo metric của bài, nhóm ngày nào phải được làm mới? Nếu chỉ dùng batch payment mới để ghi đè toàn ngày, đóng góp nào trong snapshot chính có thể bị mất? Đổi model thành incremental đã tự giải quyết các việc này chưa?

## 14. Tự đối chiếu

**Bài 1.** Orders staging là một source/order; lines staging là một source/line; payments staging là một source/payment. Hai intermediate đều một source/order nhưng một bên chứa measure dòng hàng, bên kia chứa thống kê payment. Fact có một source/order với giao diện kết hợp. Mart tổng hợp có một ngày tạo UTC có order CONFIRMED. Nhiều line/payment cùng order là quan hệ nguồn đúng; nhiều hàng cùng order trong fact vi phạm grain đã cam kết.

**Bài 2.** Có sáu tổ hợp. Tổng line bị lặp ba lần thành 360; tổng captured bị lặp hai lần thành 240, thay vì mỗi measure bằng 120. Lọc CAPTURED còn hai payment nhưng vẫn tạo bốn tổ hợp với hai line, làm hai tổng đều thành 240. Cần đưa hai nhánh về grain order hoặc một thiết kế khác chứng minh không tính chồng, không chỉ thêm điều kiện trạng thái.

**Bài 3.** SUM DISTINCT trả 60, trong khi hai khoản hợp lệ cộng thành 120. Danh tính payment khác nhau dù giá trị số giống nhau. Distinct theo amount làm mất một đóng góp thật; pre-aggregate theo đúng key/grain và khử trùng theo danh tính nếu nguồn có retry mới bảo vệ được ý nghĩa dữ liệu.

**Bài 4.** Nguồn đã ghi P4 CAPTURED/80 nên fact giữ dữ kiện đó dù order CANCELLED. Báo cáo rà soát đơn hủy còn captured amount cần thấy nó. Captured toàn fact là 230, còn mart CONFIRMED là 150; chênh lệch 80 do bộ lọc metric loại O2, không phải lỗi cần sửa để hai số bằng nhau. Staging dùng chung không nên xóa dữ kiện vì một metric cụ thể không dùng.

**Bài 5.** Giữ O4 trong fact, payment record/captured/failed count bằng 0, captured amount 0 và payment_data_status NO_RECORD theo S1 đã xác nhận đủ. Nếu nguồn chưa đủ, vắng record có thể chỉ là chưa tải xong, nên không có bằng chứng để báo số 0 cuối cùng. Thiếu line theo contract là MISSING, order amount chưa biết; không đổi null thành 0 rồi coi đơn có giá trị 0 hợp lệ.

**Bài 6.** Có năm line tổng 290; năm payment record với bốn CAPTURED và một FAILED, captured 230. Fact có bốn order, order amount 290, captured 230, unpaid 60. Mart ngày 01-05 có count 1/order amount 120/captured 120/unpaid 0; ngày 02-05 có count 2/order amount 90/captured 30/unpaid 60. Grain và bộ lọc khác nhau làm count/sum thay đổi có lý do; đối soát phải chọn đúng tập và đúng measure.

**Bài 7.** Hai totals chuyển hai phía nhiều hàng về grain order, có thể dùng/kiểm độc lập và ngăn fan-out khi join. Line amount có thể là CTE nội bộ nếu chỉ phục vụ phép tổng đó. Một projection fact ngắn vẫn có thể là contract public giúp consumer ổn định trước thay đổi helper, nhưng không bắt buộc lưu một table vật lý riêng nếu không cần.

**Bài 8.** Không; thiếu một key và thừa một key có thể giữ nguyên count. Cần kiểm key không null/không trùng, tập key thiếu/thừa, payload/measure theo key và sự nhất quán input snapshot. Test fail sau ghi không tự tạo transaction/rollback toàn DAG hoặc thu hồi lần đọc của consumer. Cần candidate/cổng công bố phù hợp nếu chỉ phục vụ bản đã đạt kiểm chứng.

**Bài 9.** O3 thuộc ngày tạo UTC 2026-05-02, nên metric nhóm đó cần được cập nhật nếu order vẫn CONFIRMED. Candidate thay toàn ngày phải giữ đóng góp O4; aggregate chỉ từ payment batch có thể làm mất order amount hoặc captured/measure khác của các order không đổi. Incremental materialization chưa tự định nghĩa cursor, tập key, phạm vi nhóm cũ/mới hoặc giao thức ghi lặp an toàn.

## 15. Hồ sơ thiết kế model có thể review

Một hồ sơ ngắn cho nhánh dữ liệu này nên ghi được:

```text
Đầu vào:
    snapshot S1 của ba nguồn checkout, mức đầy đủ/nhất quán đã xác nhận
    key, kiểu, status và đơn vị của từng source

Staging:
    một model mỗi bảng nguồn trong thiết kế này
    tên cột/status được chuẩn hóa; grain không đổi
    không loại CANCELLED/FAILED vì nhu cầu của một mart riêng

Intermediate:
    line -> order totals theo công thức đã định nghĩa
    payment -> order totals với điều kiện CAPTURED và các count riêng
    mỗi đầu ra duy nhất theo source/order

Mart chi tiết:
    orders làm tập khóa chính
    kết hợp các đầu vào cùng grain; giữ missing/no-record khác nhau
    một hàng mỗi order, kể cả CANCELLED hoặc chưa có payment

Mart tổng hợp:
    metric CONFIRMED theo ngày tạo UTC
    filter có chủ đích, các measure không được gọi nhầm là doanh thu theo ngày capture

Thực thi và vận hành:
    ref/source, materialization và relation names đúng môi trường
    source coverage, lineage, chất lượng và điểm công bố
    key/nhóm bị ảnh hưởng khi update/delete/replay
```

Khi review, hãy yêu cầu người thiết kế giải thích một hàng đi qua mỗi model như thế nào và vì sao nó thay grain hoặc không đi tiếp. Với O1, câu trả lời phải cho thấy hai line và ba payment được tổng hợp độc lập, rồi mới tạo một fact. Với O2, dữ kiện captured không biến mất mà chỉ bị loại khỏi metric CONFIRMED. Với O4, việc chưa có payment không làm mất order.

Các quyết định đó là lý do để giữ ranh giới model. `source()` và `ref()` làm quan hệ phụ thuộc hiện rõ; SQL, hợp đồng và kiểm chứng bảo vệ grain và measure; cách materialize/công bố quyết định người dùng đọc được bản dữ liệu nào. Khi từng trách nhiệm được ghi rõ, cấu trúc staging, intermediate và mart trở thành một thiết kế có thể duy trì, đối soát và mở rộng.