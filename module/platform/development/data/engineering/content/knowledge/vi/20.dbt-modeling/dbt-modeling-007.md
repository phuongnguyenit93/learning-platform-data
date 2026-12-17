# Viết macro và sử dụng Jinja để tái sử dụng logic

Khi nhiều model lặp lại một biểu thức, nhóm phát triển có thể sửa ở một nơi nhưng quên nơi khác. Một định nghĩa captured amount hoặc cách xử lý phép chia cho 0 khi đó có thể khác nhau giữa các mart dù chúng dùng cùng tên measure.

Macro giúp đóng gói phần logic tạo SQL có hợp đồng rõ và gọi lại từ các model. Jinja cung cấp biểu thức, biến, điều kiện và vòng lặp để xây dựng câu lệnh theo ngữ cảnh dự án. Lợi ích chỉ có khi phần được tái sử dụng có cùng ý nghĩa; một macro quá tổng quát có thể giấu grain, phép lọc và khác biệt nền tảng khỏi người review.

Bài học xây dựng các macro biểu thức, một helper trả metadata và một model tổng hợp payment. Các file, SQL và expected là ví dụ học tập, không phải dự án đã được tạo hoặc các lệnh dbt đã thực thi. Cú pháp SQL và khả năng adapter cần được xác nhận trên môi trường cụ thể trước khi sử dụng.

## 1. Phân biệt thời điểm Jinja được xử lý và lúc SQL đọc dữ liệu

### 1.1. Model SQL là một template trước khi biên dịch

Ví dụ:

```sql
SELECT
    merchant_id,
    SUM(amount) AS captured_amount
FROM {{ ref('stg_payment_events') }}
WHERE payment_status = 'CAPTURED'
GROUP BY merchant_id
```

`ref()` được xử lý theo ngữ cảnh dbt để giải quyết relation và biểu diễn phụ thuộc. Nền tảng SQL sau đó đọc dữ liệu và thực hiện SUM/GROUP BY trên câu lệnh được tạo.

Không gửi nguyên template có dấu `{{ ... }}` tới database rồi kỳ vọng database hiểu Jinja. Cũng không coi Jinja là một cơ chế tự chạy từng dòng dữ liệu như một vòng lặp trên các payment đang nằm trong bảng.

### 1.2. Hai vòng lặp có ý nghĩa khác nhau

```text
Vòng lặp Jinja:
    lặp một danh sách cấu hình để sinh ba biểu thức SELECT.

Thực thi SQL:
    nền tảng đọc các hàng fact và tính ba biểu thức đó theo GROUP BY.
```

Nếu template lặp qua ba channel, nó tạo ba cột/biểu thức theo thiết kế. Số hàng đầu vào có thể là bảy hoặc bảy triệu; Jinja không tự lặp từng hàng chỉ vì danh sách channel có ba phần tử.

Một macro có thể gọi cơ chế truy vấn qua dbt/adapter nếu được viết để làm vậy. Đó là một truy vấn riêng ở giai đoạn xử lý macro, không làm mọi vòng lặp Jinja biến thành vòng lặp xử lý từng hàng ở warehouse.

### 1.3. Macro tạo SQL không phải database function

Một macro biểu thức được mở rộng thành text SQL trong câu lệnh consumer. Nó không tự được cài như một UDF ở database chỉ vì có cú pháp gọi hàm trong template.

Một database function có vòng đời, quyền thực thi và khả năng sử dụng từ client khác riêng. Macro giúp tái sử dụng trong dự án/các consumer dbt phù hợp; truy vấn SQL bên ngoài muốn dùng cùng logic cần một giao diện được cung cấp theo cách khác.

Không trừu tượng hóa mọi phép tính chỉ vì có thể viết macro. Một biểu thức ngắn dùng một lần và dễ đọc có thể nên ở ngay trong model, nơi grain và ngữ cảnh metric được thấy rõ.

## 2. Những thành phần Jinja cần dùng

| Cú pháp | Vai trò | Ví dụ |
|---|---|---|
| `{{ ... }}` | Đánh giá biểu thức và đưa kết quả vào template | `{{ ref('stg_payment_events') }}` |
| `{% ... %}` | Điều khiển template, gán biến, khai báo vòng lặp/macro | `{% set channels = ['WEB', 'APP'] %}` |
| `{# ... #}` | Comment Jinja, không đưa nội dung comment vào SQL đầu ra | `{# Danh sách channel đã được phê duyệt #}` |
| `~` trong Jinja | Ghép các phần của chuỗi khi tạo SQL/tên | `prefix ~ '_amount'` |
| `loop.last` | Nhận diện phần tử cuối của vòng lặp | Không sinh dấu phẩy sau biểu thức cuối |

### 2.1. Chuỗi SQL khác biến Jinja

Trong lời gọi:

```sql
{{ sum_when('amount', "payment_status = 'CAPTURED'") }}
```

`'amount'` là chuỗi text truyền vào macro để nó chèn biểu thức SQL amount vào đầu ra. Nó không có nghĩa database sẽ cộng literal `'amount'`.

Nếu viết `sum_when(amount, ...)` mà không có biến Jinja tên amount được định nghĩa, template đang yêu cầu giá trị của một biến chưa có; nó không tự biết amount là một cột của relation.

Chuỗi điều kiện dùng dấu nháy kép ở lớp Jinja và nháy đơn cho literal SQL CAPTURED. Phân biệt hai lớp quoting giúp tránh tạo câu SQL mất dấu nháy hoặc so cột với một identifier thay vì giá trị.

### 2.2. SQL comment không tắt xử lý Jinja

Một dòng như:

```sql
-- {{ some_macro() }}
```

vẫn có thể làm biểu thức Jinja được xử lý trước khi database nhận SQL comment. Nếu mục đích là ngăn Jinja chạy, dùng comment Jinja hoặc bỏ lời gọi theo một thay đổi có kiểm soát.

Điều này quan trọng nếu macro gọi metadata hoặc thực hiện truy vấn. Đừng xem việc thêm `--` là một cách chắc chắn vô hiệu hóa tác động ở giai đoạn template.

### 2.3. Whitespace control phải giữ SQL hợp lệ

Dấu `-` trong các delimiter Jinja có thể bỏ khoảng trắng trước/sau block. Nó hữu ích để SQL biên dịch dễ đọc, nhưng có thể nối hai token thành một nếu dùng quá mạnh.

Giữ ưu tiên cho SQL đúng và có thể review trước vẻ gọn của template. Khi gặp lỗi cú pháp, xem compiled SQL để biết dấu phẩy, ngoặc và khoảng trắng thực sự đã tạo ra, thay vì chỉ đọc template.

## 3. Hợp đồng của macro cần cụ thể

Một macro biểu thức nên ghi rõ:

```text
Đầu vào là tên cột, biểu thức SQL, literal hay một relation?
Đầu ra là biểu thức SQL, một đoạn query hay giá trị metadata Jinja?
Nó có chứa aggregate, đổi grain hoặc tạo alias không?
Null, số 0 và kiểu dữ liệu được xử lý ra sao?
Có query/DDL hoặc phụ thuộc môi trường ở giai đoạn biên dịch không?
Adapter/nền tảng nào đã được hỗ trợ và kiểm chứng?
```

Macro có SUM và macro chỉ trả `amount - discount` không thể được dùng thay nhau trong cùng vị trí GROUP BY. Tên và tài liệu cần cho biết đầu ra thuộc cấp hàng hay cấp tổng hợp.

### 3.1. Tái sử dụng cú pháp và tái sử dụng khái niệm khác nhau

Một helper tạo conditional SUM tái sử dụng cấu trúc SQL, nhưng consumer vẫn phải quyết định predicate nghiệp vụ. Một macro chuyên biệt captured amount có thể đóng gói cả predicate nếu mọi consumer thật sự dùng cùng contract.

Nếu các nguồn có định nghĩa CAPTURED khác nhau, một macro dùng chung không nên âm thầm coi mọi mã giống tên đều có cùng ý nghĩa. Chuẩn hóa nguồn hoặc truyền contract đúng trước khi tái sử dụng.

Macro cũng không tự sửa join sai cardinality. Nếu fact đã bị nhân, SUM được sinh đẹp vẫn cộng amount lặp. Giữ grain và phụ thuộc relation rõ ở model.

### 3.2. Đừng giấu quá nhiều hành vi sau tham số boolean

Một macro có nhiều cờ như use_current, ignore_missing, include_cancelled và historical có thể tạo nhiều query khác nhau khó review. Cần mô tả các trường hợp được hỗ trợ và tránh các tổ hợp vô nghĩa.

Khi hai consumer thực sự cần hai khái niệm khác nhau, có thể cung cấp hai giao diện có tên rõ thay vì thêm một cờ khiến cùng macro đổi grain hoặc đổi định nghĩa metric âm thầm.

## 4. Bộ dữ liệu thực hành

Nguồn `checkout` đã được chuẩn hóa thành `stg_payment_events`. Một hàng là một sự kiện logic có event ID duy nhất trong namespace nguồn. Không có retry lặp, xung đột payload hoặc chỉnh sửa trong fixture này.

Tất cả sự kiện thuộc ngày UTC 2026-05-01. Amount có kiểu số chính xác, cùng một đơn vị học tập và không chỉ định loại tiền. Status và channel đều không null; các trạng thái được phép là CAPTURED/FAILED, channel là WEB/APP/STORE.

| Event | Merchant | Channel | Status | Amount |
|---|---|---|---|---:|
| P1 | M1 | WEB | CAPTURED | 100 |
| P2 | M1 | APP | CAPTURED | 60 |
| P3 | M1 | WEB | FAILED | 40 |
| P4 | M2 | STORE | CAPTURED | 80 |
| P5 | M2 | APP | CAPTURED | 20 |
| P6 | M2 | WEB | FAILED | 10 |
| P7 | M3 | WEB | FAILED | 30 |

Tổng raw amount là 340. Phần CAPTURED có bốn sự kiện với tổng 260; FAILED có ba sự kiện với tổng 80. Không gọi tổng mọi trạng thái là captured amount hoặc doanh thu thực thu.

Đầu ra cần một hàng cho mỗi source/merchant/ngày, có:

```text
Số sự kiện nguồn, số sự kiện CAPTURED.
Captured amount, failed amount.
Captured amount riêng WEB, APP, STORE.
Average captured amount = captured amount / captured event count;
    nếu captured count = 0 thì average chưa xác định, trả null.
```

M3 là trường hợp cần giữ: nó có hoạt động FAILED nhưng không có capture. Model không được loại M3 chỉ vì predicate CAPTURED không khớp sự kiện nào của merchant đó.

### 4.1. Đề tự thực hành

Trước khi xem expected, hãy tính đầu ra M1/M2/M3. Xác định macro nào nên sinh aggregate, macro nào nên sinh phép chia trên các measure đã tổng hợp và danh sách channel nào phải được giữ ổn định để schema đầu ra không đổi giữa các lần chạy.

Sau đó xem xét tình huống độc lập: một nhóm không có hàng đầu vào hoặc amount của một capture là null. Chúng có cùng ý nghĩa với một nhóm có hàng FAILED và captured amount bằng 0 không?

Các tình huống bổ sung chỉ dùng để phân tích contract, không thêm dữ liệu vào bảy sự kiện chính.
## 5. Macro aggregate: conditional SUM

Ví dụ file `macros/sum_when.sql`:

```sql
{% macro sum_when(value_expression, predicate_expression) -%}
    SUM(
        CASE
            WHEN ({{ predicate_expression }}) THEN ({{ value_expression }})
            ELSE 0
        END
    )
{%- endmacro %}
```

Hợp đồng của macro:

```text
Đầu vào:
    hai chuỗi biểu thức SQL do người phát triển dự án kiểm soát.

Đầu ra:
    một biểu thức aggregate SUM, không có alias và không có GROUP BY.

Ngữ nghĩa:
    predicate đúng -> đóng góp value_expression;
    predicate không đúng theo CASE -> đóng góp 0.

Precondition:
    consumer đã xác nhận grain, kiểu số và chính sách null của các trường.
```

### 5.1. Cách gọi và SQL được tạo

```sql
SELECT
    merchant_id,
    {{ sum_when('amount', "payment_status = 'CAPTURED'") }}
        AS captured_amount,
    {{ sum_when('1', "payment_status = 'CAPTURED'") }}
        AS captured_event_count
FROM {{ ref('stg_payment_events') }}
GROUP BY merchant_id
```

Lời gọi thứ hai đóng góp 1 cho mỗi hàng CAPTURED, nên trả số hàng CAPTURED theo grain hiện có. Nó không tự khử trùng Event ID hoặc đếm số customer khác nhau.

SQL tương đương ở mức biểu thức:

```sql
SUM(CASE WHEN payment_status = 'CAPTURED' THEN amount ELSE 0 END)
SUM(CASE WHEN payment_status = 'CAPTURED' THEN 1 ELSE 0 END)
```

Compiled output có thể có ngoặc/khoảng trắng khác và relation được adapter resolve theo môi trường. Ví dụ này giải thích semantics, không phải một file compiled đã được thu từ một invocation thật.

### 5.2. Những trường hợp macro không tự giải quyết

Nếu một hàng CAPTURED có amount null, SQL SUM có thể bỏ đóng góp null; khi có những hàng khác đóng góp 0, output có thể vẫn là một số khiến vấn đề bị che. Macro không thay kiểm tra amount bắt buộc của fixture.

Nếu một group có các hàng nhưng không hàng nào thỏa predicate, các ELSE 0 cho tổng 0. Nếu hoàn toàn không có hàng cho một merchant/ngày, GROUP BY không tự tạo group đó. Một aggregate không group trên tập rỗng còn có semantics khác cần được đánh giá theo SQL sử dụng.

Không bọc COALESCE về 0 trong mọi trường hợp chỉ để đầu ra không null. Cần biết 0 biểu thị không có capture đã xác nhận hay đang thiếu dữ liệu nguồn. Nếu cần chuỗi ngày liên tục, tạo calendar/key spine và chính sách chất lượng ở lớp phù hợp; macro SUM không tự tạo các hàng thiếu.

Nếu gọi macro trong WHERE như một biểu thức cấp hàng, SQL có thể không hợp lệ vì đầu ra chứa aggregate. Người gọi cần biết cấp độ biểu thức, không chỉ tên helper có vẻ chung.

## 6. Macro phép chia với chính sách rõ ràng

Ví dụ `macros/ratio_or_null.sql`:

```sql
{% macro ratio_or_null(numerator_expression, denominator_expression) -%}
    (
        CAST(({{ numerator_expression }}) AS DECIMAL(20, 6))
        / NULLIF(({{ denominator_expression }}), 0)
    )
{%- endmacro %}
```

Macro nhận các biểu thức số và trả null khi denominator bằng 0; null từ các toán hạng tiếp tục theo quy tắc SQL. Nó không tự coi denominator âm là lỗi hoặc ép mọi numerator thiếu thành 0.

CAST được đưa vào để tránh phép chia số nguyên ở những nền tảng có cách diễn giải như vậy. DECIMAL(20,6) là lựa chọn minh họa đủ cho số liệu nhỏ của fixture, không phải precision/scale nên áp mặc định cho mọi metric. Cần xác nhận kiểu kết quả, overflow, độ chính xác và cú pháp trên adapter/engine thực.

### 6.1. Đặt phép chia sau khi tạo measure

```sql
WITH merchant_totals AS (
    SELECT
        merchant_id,
        {{ sum_when('amount', "payment_status = 'CAPTURED'") }}
            AS captured_amount,
        {{ sum_when('1', "payment_status = 'CAPTURED'") }}
            AS captured_event_count
    FROM {{ ref('stg_payment_events') }}
    GROUP BY merchant_id
)
SELECT
    merchant_id,
    captured_amount,
    captured_event_count,
    {{ ratio_or_null('captured_amount', 'captured_event_count') }}
        AS average_captured_amount
FROM merchant_totals
```

CTE tạo các measure trước để outer SELECT dùng alias rõ, thay vì dựa vào khả năng tham chiếu cùng SELECT alias không giống nhau giữa các dialect.

M3 có captured amount/count đều 0. Average trả null vì không có capture để lấy trung bình, khác một nhóm có capture amount 0 hợp lệ theo một hợp đồng nguồn khác.

Không lấy trung bình các average cấp nhóm để thay average toàn tập nếu các nhóm có số phần tử khác nhau. Khi tổng hợp tiếp, cần giữ sum/count hoặc một thống kê đủ theo contract; việc dùng macro không thay quy tắc số học đó.

### 6.2. Tên safe không đủ mô tả chính sách

Một macro tên safe_divide có thể trả 0, null hoặc lỗi khi denominator bằng 0 tùy cách viết. Consumer cần biết chính sách cụ thể và kiểu đầu ra.

Trong bài, ratio_or_null không trả 0 cho một tỷ lệ chưa xác định. Nếu metric khác cần 0 theo quy ước, nên cung cấp contract/giao diện rõ thay vì đổi helper dùng chung rồi âm thầm sửa mọi consumer.

## 7. Helper trả metadata thay vì SQL

Một danh sách channel đã được quản lý có thể dùng chung khi sinh cột và kiểm tra đầu ra. Ví dụ `macros/payment_channel_specs.sql`:

```sql
{% macro payment_channel_specs() %}
    {% do return([
        {'code': 'WEB', 'alias': 'web'},
        {'code': 'APP', 'alias': 'app'},
        {'code': 'STORE', 'alias': 'store'}
    ]) %}
{% endmacro %}
```

`return` ở đây là cơ chế macro dbt trả giá trị metadata có kiểu cho người gọi; helper trả một danh sách các dictionary để template xử lý. Nó không đưa chuỗi có dấu ngoặc danh sách vào SELECT như một biểu thức SQL.

Macro sum_when/ratio_or_null phía trước lại chủ đích render SQL text. Phân biệt loại đầu ra tránh việc một consumer cố lặp qua text hoặc chèn một object metadata nguyên dạng vào database query.

Có thể gọi:

```sql
{% set channel_specs = payment_channel_specs() %}
```

Danh sách cố định, thứ tự và alias là một phần contract schema. Không tự đọc những channel đang có trong nguồn rồi tạo cột mới bất kỳ ở mỗi run nếu consumer cần schema ổn định.

Nếu dùng var để cấu hình danh sách, kiểm tra kiểu, tập code/alias được phép, uniqueness và version của cấu hình. Một giá trị do môi trường override cũng có thể thay schema/metric dù file model không đổi.

## 8. Kết hợp macro và vòng lặp trong một model

Đặt tên model minh họa là `fct_merchant_payment_day`. Input là staging đã có source_system, merchant_id, payment_event_date, payment_status, channel_code và amount như fixture.

```sql
{% set channel_specs = payment_channel_specs() %}

WITH aggregated AS (
    SELECT
        source_system,
        merchant_id,
        payment_event_date,
        COUNT(*) AS payment_event_count,
        {{ sum_when('1', "payment_status = 'CAPTURED'") }}
            AS captured_event_count,
        {{ sum_when('amount', "payment_status = 'CAPTURED'") }}
            AS captured_amount,
        {{ sum_when('amount', "payment_status = 'FAILED'") }}
            AS failed_amount,
        {% for spec in channel_specs %}
            {% set predicate =
                "payment_status = 'CAPTURED' AND channel_code = '"
                ~ spec['code'] ~ "'"
            %}
            {{ sum_when('amount', predicate) }}
                AS {{ adapter.quote(spec['alias'] ~ '_captured_amount') }}
            {% if not loop.last %},{% endif %}
        {% endfor %}
    FROM {{ ref('stg_payment_events') }}
    GROUP BY source_system, merchant_id, payment_event_date
)
SELECT
    source_system,
    merchant_id,
    payment_event_date,
    payment_event_count,
    captured_event_count,
    captured_amount,
    failed_amount,
    {% for spec in channel_specs %}
        {{ adapter.quote(spec['alias'] ~ '_captured_amount') }},
    {% endfor %}
    {{ ratio_or_null('captured_amount', 'captured_event_count') }}
        AS average_captured_amount
FROM aggregated
```

Trong CTE, loop.last ngăn dấu phẩy cuối danh sách channel. Ở SELECT ngoài, mỗi channel có dấu phẩy vì phía sau còn cột average. Cách bố trí cần giữ đúng khi danh sách hoặc các cột tĩnh đổi.

### 8.1. Vì sao dùng hai lớp SELECT?

Lớp aggregated chịu trách nhiệm group và tính sum/count. SELECT ngoài tính tỷ lệ từ các measure đã tồn tại, giữ grain một source/merchant/ngày.

Không có join hoặc thay đổi danh tính fact ẩn trong macro. Người review vẫn thấy relation đầu vào, GROUP BY và các predicate nghiệp vụ chính tại model/helper đã được định nghĩa.

Nếu cần thêm một phép join, model phải bảo vệ cardinality trước aggregate. Macro không làm COUNT(*) tự biến thành số Event ID duy nhất khi bảng đã bị nhân.

### 8.2. Code channel và alias là cấu hình được kiểm soát

Chuỗi predicate được tạo từ các code cố định WEB/APP/STORE trong helper đã được review. Đây không phải mẫu cho phép nối mọi text từ payload hoặc người dùng vào SQL.

`adapter.quote()` xử lý identifier theo adapter; alias là tên cột, khác literal SQL như `'WEB'` hoặc một biểu thức SQL đầy đủ. Quote identifier không phải cơ chế escape cho mọi loại dữ liệu.

Nếu code lấy từ một nguồn không kiểm soát, cần một cơ chế kiểm tra/biểu diễn literal phù hợp dialect hoặc một bảng mapping được join như dữ liệu. Không mở rộng helper thành bộ nối SQL tùy ý chỉ vì template có thể ghép chuỗi.

### 8.3. Compiled SQL phải có đúng cấu trúc kỳ vọng

Sau khi mở rộng template, có ba biểu thức channel, tương đương:

```sql
SUM(CASE
    WHEN payment_status = 'CAPTURED' AND channel_code = 'WEB'
    THEN amount ELSE 0
END) AS web_captured_amount
```

Hai biểu thức APP/STORE có cùng cấu trúc với code/alias tương ứng. Alias có thể được quote khác nhau theo adapter; cấu hình không biến code channel thành các cột nguồn cần có sẵn.

Các model vẫn có thể biên dịch ra SQL sai nếu thiếu dấu phẩy, dùng sai kiểu biểu thức hoặc relation/column không đúng. Xem compiled SQL giúp tìm lỗi ở lớp sinh câu lệnh, nhưng cần thực thi và kiểm dữ liệu đúng môi trường để kết luận số liệu.

## 9. Tự đối chiếu output của fixture

Mọi hàng sau thuộc checkout và ngày UTC 2026-05-01:

| Merchant | Event count | Captured count | Captured amount | Failed amount | WEB captured | APP captured | STORE captured | Average captured |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M1 | 3 | 2 | 160 | 40 | 100 | 60 | 0 | 80 |
| M2 | 3 | 2 | 100 | 10 | 0 | 20 | 80 | 50 |
| M3 | 1 | 0 | 0 | 30 | 0 | 0 | 0 | Chưa xác định, null |

Captured amount theo channel cộng bằng captured amount trong mỗi hàng vì fixture có đủ ba channel được phép và mỗi sự kiện chỉ thuộc một channel. Toàn tập: captured 260, failed 80, sum hai measure bằng amount nguồn 340.

Đó là những bất biến theo contract của fixture. Nếu có trạng thái khác hoặc channel mới hợp lệ chưa nằm trong helper, điều kiện phủ cần được sửa có chủ đích; không coi mọi chênh lệch là lỗi số học của SUM.

M3 vẫn có một hàng vì model group toàn bộ nguồn rồi tính conditional aggregate. Nếu lọc WHERE payment_status = 'CAPTURED' trước GROUP BY, M3 không còn hàng và event count/failed amount cũng đổi ý nghĩa. Macro giống nhau không bù được việc consumer đổi tập hàng đầu vào.
## 10. Dùng biến và điều kiện có giới hạn

### 10.1. set và var không có cùng vòng đời

`set` tạo một giá trị trong ngữ cảnh template đang được xử lý. `var()` đọc một biến dự án được cung cấp qua cơ chế cấu hình của môi trường/lệnh, với giá trị mặc định nếu lời gọi định nghĩa như vậy.

```sql
{% set metric_label = 'captured_payment' %}
{% set requested_channels = var('payment_channels', ['WEB', 'APP', 'STORE']) %}
```

`metric_label` là chuỗi Jinja trong template. Nó không tự tạo một cột hoặc một biến SQL. Muốn dùng chuỗi đó trong SQL cần quyết định nó là identifier, literal hay một phần metadata và biểu diễn theo đúng loại.

`payment_channels` có thể bị override. Nếu dùng nó để chọn cột, thay giá trị biến có thể đổi schema đầu ra dù file model không đổi. Giữ giá trị hiệu lực cùng run manifest và review tác động lên consumer trước khi thay.

Không dùng var để nhận một điều kiện SQL bất kỳ từ nguồn không tin cậy. Cấu hình có thể tạo code SQL, nên nó thuộc cùng phạm vi kiểm soát/review với code dự án, không chỉ là dữ liệu nghiệp vụ bình thường.

### 10.2. Phát hiện cấu hình sai trước khi tạo SQL

Tình huống mở rộng độc lập: một model thử cần cho phép chọn một tập con channel từ ba code đã biết. Có thể thêm helper có kiểm tra, thay vì trực tiếp lặp mọi chuỗi mà var trả về.

```sql
{% macro selected_payment_channel_specs() %}
    {% set requested = var('payment_channels', ['WEB', 'APP', 'STORE']) %}
    {% set allowed = ['WEB', 'APP', 'STORE'] %}

    {% if requested is string or requested is not sequence %}
        {% do exceptions.raise_compiler_error(
            'payment_channels must be a list of approved channel codes'
        ) %}
    {% endif %}

    {% if requested | length == 0 %}
        {% do exceptions.raise_compiler_error(
            'payment_channels cannot be empty for this model'
        ) %}
    {% endif %}

    {% set seen = [] %}
    {% for code in requested %}
        {% if code not in allowed or code in seen %}
            {% do exceptions.raise_compiler_error(
                'payment_channels contains an unsupported or duplicate code'
            ) %}
        {% endif %}
        {% do seen.append(code) %}
    {% endfor %}

    {% set selected = [] %}
    {% for spec in payment_channel_specs() %}
        {% if spec['code'] in requested %}
            {% do selected.append(spec) %}
        {% endif %}
    {% endfor %}
    {% do return(selected) %}
{% endmacro %}
```

Hợp đồng đầu vào ở đây là một danh sách code đã phê duyệt. Phép kiểm sequence là một hàng rào kiểu ban đầu; vòng kiểm membership/duplicate áp tiếp miền giá trị cụ thể. Một chuỗi `'WEB'` không được coi là danh sách chỉ vì Jinja có thể lặp các ký tự của nó.

Helper trả các spec theo thứ tự chuẩn WEB, APP, STORE trong metadata gốc, không phụ thuộc thứ tự người truyền var. Điều này giữ thứ tự cột xác định cho cùng tập được chọn. Nếu hợp đồng muốn bảo toàn thứ tự yêu cầu thay vì thứ tự chuẩn, phải đổi và kiểm chứng quy tắc đó có chủ đích.

Đây là một mở rộng cho model cho phép schema theo tập con. Nó không tự áp vào model cố định ở mục 8: model chính vẫn dùng đủ ba channel qua `payment_channel_specs()`. Không thay lời gọi ở model công khai chỉ để thêm tính linh hoạt mà chưa đánh giá schema/consumer.

`raise_compiler_error` dừng việc tạo SQL khi cấu hình không đáp ứng contract. Nó không kiểm được những code bất thường chỉ xuất hiện trong các hàng dữ liệu, vì helper chưa đọc bảng nguồn. Cần data test cho miền channel của fact riêng.

### 10.3. Điều kiện Jinja chọn SQL, CASE chọn hành vi theo hàng

Ví dụ điều kiện Jinja:

```sql
{% if var('include_failed_metric', true) %}
    -- sinh thêm một biểu thức failed_amount theo giao diện model được thiết kế
{% endif %}
```

Điều kiện được đánh giá từ ngữ cảnh cấu hình khi tạo SQL, không từ giá trị payment_status của từng hàng. Nếu mục tiêu là chọn đóng góp từng payment, dùng CASE hoặc điều kiện SQL phù hợp.

Một cờ cấu hình làm cột biến mất khác một cột có giá trị 0. Consumer có thể phụ thuộc schema, nên không bật/tắt các cột public theo từng attempt như một thao tác vận hành tùy ý.

Với nhánh tạo SQL có điều kiện, cả hai nhánh cần cú pháp và contract hợp lệ. Thử riêng cấu hình mặc định không chứng minh mọi tổ hợp var đã được hỗ trợ.

## 11. Macro gọi metadata và vai trò của execute

### 11.1. Không mặc định luôn có kết quả truy vấn

Một macro có thể cần gọi `run_query()` để lấy metadata hoặc một giá trị hỗ trợ. Khi dùng nó, cần biết dbt có giai đoạn phân tích dự án mà ngữ cảnh `execute` chưa cho phép thực thi truy vấn theo cách người viết đang mong đợi.

Nếu gọi truy vấn hoặc truy cập `results.columns` vô điều kiện, parse có thể lỗi vì không có bảng kết quả. Một mô hình phân nhánh cần tách đường không truy vấn với đường thực thi.

Mã giả:

```text
nếu execute:
    tạo truy vấn metadata theo relation đã được kiểm soát
    results = run_query(query)
    kiểm tra results có bảng kết quả mong muốn
    chuyển dữ liệu metadata sang giá trị Jinja có kiểu phù hợp
ngược lại:
    trả giá trị mặc định không thực hiện truy vấn
```

Giá trị mặc định phải giúp dự án được phân tích mà không tạo phụ thuộc/schema sai. Nếu logic cần dữ kiện thực để tạo output, cần ghi rõ parse chỉ có thể biểu diễn phần nào và dùng cơ chế khai báo phụ thuộc phù hợp.

`run_query()` dùng cho một câu không trả tập kết quả không tự cung cấp table có columns. Cũng không giả định nó tự mở transaction cho mọi câu lệnh. Khi hiện thực, phải xử lý đúng loại kết quả và ranh giới giao dịch mà thao tác yêu cầu.

### 11.2. execute không có nghĩa chỉ dbt run mới đi vào nhánh đó

Một lần compile cũng có thể đi vào giai đoạn mà macro truy vấn metadata. Do đó, bọc `run_query()` bằng execute không biến compile thành một lời hứa tuyệt đối không kết nối hoặc không gây tác động.

Nếu macro có DDL/DML hoặc gọi helper tạo tác động, nó cần mục đích rõ và quy trình thực thi phù hợp. Không chôn việc xóa hoặc ghi dữ liệu vào một macro nghe như chỉ định dạng biểu thức.

Các macro của model chính trong bài chỉ sinh SQL hoặc trả danh sách tĩnh. Chúng không cần truy vấn metadata để biết ba channel đã được phê duyệt. Giữ cấu trúc tĩnh này giúp schema và compiled output dễ review hơn.

### 11.3. Tránh để dữ liệu hiện có quyết định schema công khai ngầm

Một macro có thể đọc distinct channel từ bảng rồi sinh cột. Khi bảng rỗng, có code mới hoặc một quyền đọc tạm thời mất, schema có thể đổi theo một cách consumer không dự kiến.

Nếu thực sự cần pivot động, hãy thiết kế một hợp đồng riêng: miền code được chốt ở đâu, cách đặt/quote alias, giới hạn số cột, kiểm tra schema và thời điểm công bố thay đổi. Đừng đưa mọi giá trị payload vào identifier chỉ vì một vòng lặp làm được.

Với một danh sách được quản lý trong code/seed/reference, cần version và kiểm chứng đồng bộ giữa code và dữ liệu. Một code mới đến nguồn có thể là vấn đề coverage cần giải quyết trước khi thêm cột cho người dùng.

### 11.4. Phụ thuộc nên hiện rõ trong dự án

Giữ `ref()`/`source()` ở vị trí mà dự án có thể phân tích phụ thuộc đúng. Nếu mọi tham chiếu bị giấu trong nhánh chỉ chạy khi execute, đồ thị lúc parse có thể không thấy quan hệ cần cho thứ tự thực thi.

Trong model chính, `ref('stg_payment_events')` vẫn xuất hiện rõ ở FROM; helper không âm thầm chọn một bảng khác theo dữ liệu. Khi có phụ thuộc động cần khai báo bổ sung, dùng cơ chế được dbt hỗ trợ và xác nhận đồ thị đã resolve đúng, không suy chỉ từ một query chạy thành công.

## 12. Namespace, package và adapter

### 12.1. Gọi đúng macro cần dùng

Macro cục bộ có thể được gọi theo tên trong ngữ cảnh phù hợp. Với package, namespace giúp nhận diện chủ sở hữu và tránh nhầm một helper cùng tên:

```sql
{{ company_payment_rules.sum_when('amount', "payment_status = 'CAPTURED'") }}
```

`company_payment_rules` là namespace package giả định, không phải một package được yêu cầu cài trong bài. Phải có package thực, API tương ứng và dependency được giải quyết nếu dùng kiểu lời gọi này trong dự án thật.

Một file có nhiều macro khác nhau không tạo namespace từ tên file. Tên macro và project/package được nạp mới quyết định cách gọi. Chọn tên mô tả cấp biểu thức và chính sách giúp người review biết mình đang dùng logic nào.

### 12.2. Adapter dispatch phục vụ những khác biệt được quản lý

Một macro công khai có thể ủy quyền qua dispatch để chọn triển khai theo adapter và thứ tự tìm kiếm của dự án. Nó hữu ích khi cùng contract cần cách viết SQL khác trên các nền tảng.

Điều cần giữ là ngữ nghĩa chung được kiểm chứng: null, kiểu số, denominator 0 và alias có thể được diễn giải khác giữa engine. Chỉ tạo hai nhánh có SQL biên dịch được chưa chứng minh chúng tương đương.

Model mẫu quote alias channel bằng adapter. Nếu consumer hoặc test tham chiếu những cột này, dùng quy tắc identifier tương ứng, chẳng hạn cùng biểu thức `adapter.quote('web_captured_amount')`, để không dựa vào case folding khác nhau giữa database.

Không quote một biểu thức như `amount * quantity` bằng identifier quoting rồi mong database thực hiện phép nhân. Identifier, SQL literal và SQL expression là ba loại đầu vào khác nhau; macro cần nói rõ loại được nhận.

### 12.3. Macro tái sử dụng không tự đồng nghĩa portable

DECIMAL precision, phép chia và khả năng cú pháp cần được kiểm tra trên adapter/engine thực. Một dự án chỉ hỗ trợ một nền tảng có thể ghi rõ phạm vi đó thay vì thêm fallback chưa được kiểm chứng.

Nếu thay một macro package dùng chung, chốt version và kiểm các consumer bị ảnh hưởng. Cùng tên/tham số nhưng đổi denominator-0 từ null sang 0 là thay contract dù model vẫn compile và tổng captured không đổi.

Một macro tạo surrogate key hoặc xử lý timezone cũng có thể thay danh tính/nhóm dữ liệu của toàn dự án. Cần một kế hoạch backfill/công bố nếu thay logic làm dữ liệu cũ khác, không chỉ chạy lại các hàng mới rồi để hai định nghĩa cùng tồn tại.

## 13. Kiểm chứng macro ở ba lớp

### 13.1. Template và compiled SQL

Biên dịch model consumer đúng target/vars giúp xem macro tạo những biểu thức nào, dấu phẩy/ngoặc ra sao và relation/alias được giải quyết thế nào.

Ví dụ lệnh để thực hiện trong môi trường thử đã cấu hình:

```shell
dbt compile --select fct_merchant_payment_day --target dev
```

Đây không phải lệnh đã chạy trong bài. Output biên dịch có thể cho biết lỗi sinh SQL hoặc nhánh cấu hình không mong muốn, nhưng chưa chứng minh platform thực thi được và dữ liệu đúng.

Nếu đổi danh sách channel hoặc nhánh điều kiện, kiểm các cấu hình được dự án thật sự hỗ trợ. Không sinh một ma trận cờ vô hạn; giữ giao diện vừa đủ và từ chối các tổ hợp không có contract.

### 13.2. Thực thi trên đúng nền tảng

Có thể chạy model/nhánh thử trên input fixture và target cách ly, cùng các kiểm tra đã quản lý. Compile không phát hiện mọi lỗi tên cột, kiểu dữ liệu, chia số hoặc quyền tại database.

Ví dụ phạm vi build, sau khi tài nguyên/test đã được tạo trong dự án thử:

```shell
dbt build --select +fct_merchant_payment_day --target dev
```

Cần review selection và kết quả từng node. Build thành công chỉ bao phủ công việc/test thực sự đã được chọn; nó không chứng minh mọi adapter hoặc mọi metric consumer khác đã đúng.

Một test fail sau khi model đã ghi không tự rollback mọi relation hoặc thu hồi mọi lần đọc của consumer. Nếu chỉ được phục vụ dữ liệu đạt, dùng candidate và ranh giới công bố phù hợp với nền tảng.

### 13.3. Expected độc lập với macro đang kiểm

Dùng bảng expected M1/M2/M3 đã tính tay ở mục 9. So key, count, captured/failed/channel amount và average theo đúng chính sách null. Nếu tạo expected bằng cách gọi chính sum_when và ratio_or_null, hai bên có thể cùng đổi sai mà vẫn khớp.

Một thay đổi `denominator = 0 -> 0` thay vì null sẽ chỉ lộ ở M3 nếu test kiểm cả giá trị này. Một test chỉ SUM captured toàn tập 260 có thể bỏ qua việc M3 bị mất hàng hoặc average sai.

Các phép so cần xử lý null có chủ đích. Dùng null-safe equality hoặc biểu thức tương đương theo engine khi kiểm expected average null; một phép `actual_average <> expected_average` không tự phát hiện mọi trường hợp liên quan null.

Với average của fixture là số nguyên 80 và 50, có thể so chính xác trong kiểu số đã thiết kế. Metric float/ước lượng khác có thể cần tolerance được công bố; không dùng tolerance số học để bỏ lỗi thiếu key hoặc denominator policy sai.

### 13.4. Invariant bổ trợ theo hợp đồng

Có thể kiểm:

```text
Một hàng mỗi source/merchant/ngày.
Payment event count = captured count + failed count trên miền status của fixture.
Captured amount = WEB + APP + STORE trên miền channel đã xác nhận.
Tổng captured = 260; tổng failed = 80; tổng hai phần = 340.
M3 có captured count 0 và average null, nhưng vẫn có event count 1.
```

Invariant channel chỉ đúng khi các channel loại trừ nhau và bao phủ đầy đủ các hàng CAPTURED. Nếu một code mới tới, phải báo coverage theo policy thay vì để cột tổng tiếp tục đúng còn các cột channel thiếu mà không có tín hiệu.

Unique key/row count cũng cần đối chiếu với tập merchant có hoạt động của nguồn. Chỉ kiểm sum có thể không thấy M3 bị loại vì nó không góp captured amount; kiểm failed tổng hoặc tập key giúp phát hiện phần mất đó.
## 14. Review và vận hành logic dùng chung

### 14.1. Nhận diện tác động của một lần sửa macro

Đổi một macro dùng bởi nhiều model có thể đổi SQL/output của tất cả các consumer đó, dù diff trong repository chỉ có vài dòng. Cần biết model nào gọi macro trực tiếp, macro nào gọi gián tiếp và có dispatch/override nào ảnh hưởng đường đi.

Đồ thị dữ liệu dựa trên ref/source không tự là danh sách đầy đủ mọi consumer của một helper text SQL. Kết hợp phân tích dự án, tìm lời gọi và metadata phù hợp để xác định phạm vi review; đừng suy không có ref mới nghĩa là không có downstream bị ảnh hưởng.

Một thay đổi đơn giản như thêm COALESCE trong sum_when có thể đổi trường hợp tập rỗng/null. Đổi ratio_or_null sang trả 0 cho denominator 0 có thể làm một dashboard không còn phân biệt không có capture với average thật bằng 0.

Mô tả thay đổi nên nêu hành vi trước/sau ở những trường hợp đó. Tên macro giữ nguyên không phải bằng chứng compatibility được giữ nguyên.

### 14.2. Giữ code và cấu hình đi cùng input

Để tái tạo kết quả, lưu code/package version, adapter/runtime và vars có ý nghĩa, cùng input/reference snapshot. Compiled SQL của đúng invocation giúp giải thích các biểu thức đã được sinh, nhưng không tự giữ toàn bộ dữ liệu nguồn.

Nếu helper channel được thay hoặc override var khác, schema có thể đổi. Consumer cần được thông báo/cập nhật theo contract và candidate phải được kiểm trước công bố. Một test chỉ kiểm sum hiện tại chưa đánh giá tác động lên dashboard đang chọn cột STORE.

Khi macro sửa một lỗi tính toán, các bảng đã materialize có thể cần tính lại phạm vi lịch sử bị ảnh hưởng. Chỉ chạy incremental trên hàng mới có thể để một phần lịch sử dùng định nghĩa cũ. Cần kế hoạch backfill hoặc công bố snapshot phù hợp, không đổi tên key hay gán run ID mới để cộng lại mọi kết quả cũ.

### 14.3. Phân biệt lỗi template, SQL và dữ liệu

| Dấu hiệu | Lớp cần xem | Hành động có ý nghĩa |
|---|---|---|
| Biến Jinja không tồn tại hoặc sai kiểu | Contract đầu vào template | Kiểm set/var, cách quote tham số và cấu hình hiệu lực |
| Dấu phẩy/ngoặc thiếu trong query sinh ra | SQL generation | Xem compiled output và nhánh loop/if đã thực sự chạy |
| Macro không tìm thấy hoặc sai tham số | Namespace/dependency/API | Kiểm package resolution, tên public và signature |
| Identifier/literal bị quote nhầm | Ranh giới loại đầu vào | Phân biệt tên cột, giá trị SQL và biểu thức SQL |
| Query không hỗ trợ kiểu số/hàm | Adapter/engine | Kiểm triển khai/dispatch và kiểu thực tế trên target |
| Query chạy nhưng measure sai | Grain và contract dữ liệu | So key, predicate, null policy và expected độc lập |
| Schema thay giữa các run | Metadata động/vars | Chốt tập cột hoặc công bố thay đổi có version |
| Compile tạo tác động ngoài dự kiến | Macro truy vấn/thao tác | Review execute, run_query, quyền và vòng đời side effect |

Không chữa một lỗi data bằng cách sửa macro bỏ qua mọi null nếu nguồn bắt buộc có amount. Không chữa một lỗi template bằng cách hard-code relation production vào model rồi mất phụ thuộc/môi trường.

Giữ bằng chứng đủ để sửa đúng lớp: template/version, compiled SQL, target/vars, input scope và tập key có kết quả khác. Tránh đưa token hoặc toàn payload không cần thiết vào log khi debug.

## 15. Bài tập củng cố

Dùng đúng bảy sự kiện và ba macro/helper của ví dụ. Các tình huống ngoài fixture được nêu riêng là độc lập, không cộng thêm vào expected chính.

### Bài 1: Hai thời điểm xử lý

Một vòng lặp Jinja lặp ba channel có chạy ba lần cho mỗi payment row ở Python không? Nó thực sự tạo ra gì? Thành phần nào đọc bảy hàng nguồn và thực hiện SUM/GROUP BY?

### Bài 2: Truyền biểu thức vào macro

Phân biệt `sum_when('amount', "payment_status = 'CAPTURED'")` với việc truyền biến Jinja tên amount không được định nghĩa. Dấu nháy ở hai lớp phục vụ việc gì? Nếu macro trả một aggregate, có thể tự dùng nó như predicate cấp hàng trong WHERE không?

### Bài 3: Conditional SUM và dữ liệu thiếu

Trong fixture, M3 có một hàng FAILED và không có capture. Captured amount/count là bao nhiêu? Nếu hoàn toàn không có hàng M3, GROUP BY có tự tạo hàng M3 bằng 0 không? Nếu amount của một capture bị null, macro có tự xác nhận đó là 0 hợp lệ không?

### Bài 4: Tỷ lệ và chia cho 0

Tính average captured amount của M1/M2/M3. Vì sao cần null cho M3 theo contract? Tại sao model dùng một CTE aggregate rồi tính ratio ở SELECT ngoài thay vì dựa vào cùng SELECT alias trên mọi engine?

### Bài 5: Vòng lặp và metadata có kiểu

Helper payment_channel_specs trả SQL text hay một danh sách Jinja? `do return(...)` phục vụ mục tiêu nào? Vì sao danh sách code/alias được quản lý tĩnh giúp giữ contract schema tốt hơn việc đọc distinct channel từ nguồn vào mỗi run?

### Bài 6: Quoting và cấu hình

`adapter.quote()` xử lý alias channel hay escape một literal SQL tùy ý? Vì sao không truyền mọi text từ payload vào predicate string của macro? Nếu var là chuỗi `'WEB'` thay vì danh sách, helper kiểm tra cần làm gì?

### Bài 7: execute và run_query

Vì sao không truy cập results.columns vô điều kiện khi parse? Bọc truy vấn trong execute có đồng nghĩa compile chắc chắn không chạm database không? Một câu DDL qua run_query có luôn trả một bảng kết quả và tự có transaction chung với model không?

### Bài 8: Comment và whitespace

Thêm `--` trước `{{ some_macro() }}` có chắc ngăn macro được xử lý không? Khi loop sinh SQL có lỗi dấu phẩy hoặc hai token bị nối liền, nên xem bằng chứng nào thay vì chỉ đoán từ template?

### Bài 9: Expected và thay đổi macro

Nếu test tạo expected average bằng chính ratio_or_null đang được sửa, thay đổi denominator-0 từ null sang 0 có thể bị bỏ qua ra sao? Nêu các expected độc lập của M3 và một kiểm tra key/measure khác giúp phát hiện M3 biến mất.

### Bài 10: Phạm vi tái sử dụng

Một macro SUM được nhiều model dùng nhưng một consumer join fact với bảng nhiều–nhiều trước khi gọi. Macro có tự làm sum đúng không? Nếu đổi logic macro dùng chung, cần review điều gì ngoài file macro để phát hành và tính lại dữ liệu lịch sử an toàn?

## 16. Tự đối chiếu

**Bài 1.** Loop tạo ba nhóm biểu thức/cột trong SQL từ metadata channel; nó không tự chạy trên từng payment row ở Python. Database/engine đích thực thi SQL được tạo để đọc các hàng, group theo key và tính aggregate. Số phần tử cấu hình và số hàng dữ liệu là hai trục khác nhau.

**Bài 2.** Chuỗi `'amount'` là text biểu thức SQL được macro chèn vào query. Biến Jinja amount phải được định nghĩa riêng nếu muốn truyền như một giá trị template. Nháy của predicate bảo vệ chuỗi Jinja và literal CAPTURED trong SQL theo hai lớp khác nhau. Đầu ra sum_when chứa SUM nên không tự là một biểu thức predicate cấp hàng có thể đặt vào mọi WHERE.

**Bài 3.** M3 có captured amount/count đều 0 vì hàng FAILED đóng góp ELSE 0. Không có hàng thì GROUP BY không tự tạo một nhóm M3; nếu cần hàng đó phải có spine/quy trình riêng. Amount capture null là dữ liệu vi phạm precondition của fixture, không được macro tự xác nhận như một số 0 nghiệp vụ.

**Bài 4.** M1 là 160/2 = 80, M2 là 100/2 = 50, M3 trả null vì denominator 0 và chưa có capture để lấy trung bình. CTE tạo measure có tên trước, giúp outer SELECT dùng các cột đó mà không dựa vào quy tắc alias khác nhau giữa dialect. Kiểu CAST/precision cần được kiểm trên engine dùng thật.

**Bài 5.** Helper trả danh sách dictionary có code và alias, không phải một đoạn SQL. Return giữ loại giá trị để template có thể lặp các spec. Danh sách tĩnh có miền, thứ tự và tên cột được review; schema không đổi ngầm chỉ vì nguồn rỗng hoặc xuất hiện một code mới. Nếu thực sự cần schema động, phải có contract/phát hành tương ứng.

**Bài 6.** Quote xử lý identifier theo adapter, không tự escape mọi SQL literal hoặc expression. Predicate text là code được kiểm soát; nhận text bất kỳ có thể tạo SQL sai hoặc không được phép. Helper cần từ chối một chuỗi khi contract yêu cầu danh sách, rồi kiểm code hợp lệ/không trùng; không lặp ký tự W/E/B như ba channel.

**Bài 7.** Parse có thể không có kết quả truy vấn, nên results có thể chưa là bảng để đọc columns. Execute bảo vệ nhánh phù hợp của macro nhưng compile vẫn có thể đi vào giai đoạn có truy vấn metadata; không là cam kết không kết nối. Câu không trả rows không mặc định có results.columns, và run_query không tự tạo transaction đầu cuối chung cho mọi thao tác/model.

**Bài 8.** SQL comment chưa tắt giai đoạn Jinja phía trước, nên macro vẫn có thể được xử lý. Dùng comment Jinja hoặc thay code có chủ đích khi muốn bỏ lời gọi. Xem compiled SQL của đúng target/vars/nhánh để kiểm dấu phẩy, ngoặc và khoảng trắng; template chỉ cho biết cách sinh, chưa phải text thực tế gửi tới engine.

**Bài 9.** Model và expected có thể cùng dùng policy mới sai với contract, nên vẫn khớp. Expected độc lập phải giữ M3 tồn tại với event count 1, captured count 0, captured amount 0, failed amount 30 và average null. So tập merchant hoặc tổng failed 80 giúp phát hiện M3 bị loại dù tổng captured vẫn 260.

**Bài 10.** Không; macro aggregate vẫn cộng các hàng sau join, nên fact bị nhân có thể làm sum sai. Cần bảo vệ grain/cardinality trong model. Khi đổi macro, xác định consumer trực tiếp/gián tiếp, package/dispatch, compiled SQL, policy null/zero/type và dữ liệu/reference scope; kiểm output độc lập và kế hoạch cập nhật các bảng lịch sử/candidate trước công bố.

## 17. Hồ sơ macro có thể review

Một macro dùng chung nên có mô tả đủ ngắn để consumer hiểu, nhưng đủ cụ thể để kiểm chứng:

```text
Tên và trách nhiệm:
    sinh aggregate, biểu thức cấp hàng hay metadata template?

Tham số:
    identifier, literal, SQL expression, relation hoặc giá trị cấu hình
    miền được phép và nguồn của tham số

Đầu ra:
    SQL text hay giá trị metadata có kiểu
    có alias, aggregate, query hoặc thay đổi grain không?

Ngữ nghĩa:
    null, số 0, tập rỗng, kiểu số và giới hạn precision
    predicate/metric nào được macro sở hữu, phần nào do model quyết định?

Phụ thuộc:
    namespace/package, version, adapter/dispatch và ref/source
    có gọi metadata hoặc tạo tác động ở giai đoạn template không?

Kiểm chứng:
    compiled SQL, thực thi trên đúng nền tảng và expected độc lập
    consumer bị ảnh hưởng, input/reference coverage và công bố/backfill
```

Với ví dụ này, sum_when chỉ tạo conditional aggregate trên grain mà model cung cấp; ratio_or_null định nghĩa chính sách chia cho 0; helper channel quản lý danh sách cột theo metadata có kiểu. Model vẫn làm rõ nguồn, key nhóm và các measure được công bố.

Ba merchant cho expected khác nhau có chủ đích: M1 average 80, M2 average 50, M3 không có average nhưng vẫn có một hàng FAILED. Những điểm biên đó bảo vệ ý nghĩa logic dùng chung tốt hơn một kiểm tra tổng captured duy nhất. Khi macro có contract rõ và compiled SQL vẫn đọc được, tái sử dụng giúp các model nhất quán mà không che mất cách dữ liệu được tính.