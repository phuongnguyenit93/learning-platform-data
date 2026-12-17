# Xử lý JSON, mảng và dữ liệu bán cấu trúc

Một thông điệp đơn hàng có thể chứa khách hàng lồng bên trong, danh sách mặt hàng và một số thuộc tính chỉ xuất hiện ở vài phiên bản ứng dụng. Đưa toàn bộ thông điệp vào một cột JSON giúp tiếp nhận linh hoạt, nhưng chưa tạo ra bảng có thể cộng tiền, nối dữ liệu và kiểm tra chất lượng một cách tin cậy.

Công việc kỹ thuật dữ liệu là giữ được thông tin cần thiết của nguồn, hiểu cấu trúc và chuyển nó thành những đầu ra có hợp đồng rõ ràng. Khi làm việc với JSON và mảng, các lỗi thường gặp là nhầm trường thiếu với giá trị rỗng, ép kiểu quá sớm, làm nhân dòng khi bung nhiều mảng hoặc bỏ qua một phần đơn hàng bị lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt chuỗi JSON, giá trị JSON đã phân tích, mảng JSON và mảng có kiểu của SQL.
- Trích xuất đường dẫn lồng nhau, đồng thời phân biệt trường vắng mặt, JSON `null`, SQL `NULL` và mảng rỗng.
- Bung mảng thành dòng mà vẫn giữ khóa cha và vị trí phần tử.
- Kiểm tra kiểu, phạm vi và quy tắc nghiệp vụ trước khi tính toán.
- Tránh nhân bản giá trị khi bung hai danh sách độc lập.
- Thiết kế lớp thô, chuẩn hóa và nghiệp vụ cho dữ liệu bán cấu trúc trong warehouse hoặc lakehouse.

## 2. Dữ liệu bán cấu trúc có cấu trúc, nhưng không nhất thiết cố định như bảng

JSON có các loại giá trị cơ bản: object, array, string, number, boolean và `null`.

```json
{
  "schema_version": 1,
  "order_id": "O1",
  "customer": {
    "customer_id": "C1",
    "region": "south"
  },
  "items": [
    {"line_id": "L1", "sku": "A", "quantity": 2, "unit_price_vnd": 100000},
    {"line_id": "L2", "sku": "B", "quantity": 1, "unit_price_vnd": 50000}
  ],
  "tags": ["web", "promo"],
  "coupon": null
}
```

Object chứa các cặp tên/giá trị. Array là danh sách có thứ tự. Một mảng JSON hợp lệ về cú pháp có thể chứa nhiều kiểu khác nhau, nhưng hợp đồng nghiệp vụ có thể yêu cầu mọi phần tử `items` phải là object đúng cấu trúc.

Các tên trường, kiểu, cấp lồng và việc trường có bắt buộc hay không tạo thành schema ở mức hợp đồng. Gọi dữ liệu là bán cấu trúc không có nghĩa có thể bỏ qua schema.

### 2.1. Chuỗi chứa JSON khác với giá trị JSON

Một cột văn bản có nội dung `{"order_id":"O1"}` chưa chắc đã được engine phân tích thành JSON. Nó có thể chứa văn bản sai cú pháp hoặc một tài liệu không đúng loại gốc.

Ngay cả JSON hợp lệ cũng có thể chỉ là một chuỗi:

```json
"{\"order_id\":\"O1\"}"
```

Giá trị trên là JSON string chứa văn bản nhìn giống object, không phải object đơn hàng. Phân tích cú pháp thành công chưa chứng minh đúng cấu trúc nghiệp vụ.

### 2.2. Object không phải danh sách có thứ tự nghiệp vụ

Không dùng thứ tự các thuộc tính của object để xác định trình tự sự kiện. Nếu cần thứ tự, nguồn phải cung cấp mảng, số phiên bản, sequence hoặc thông tin thích hợp khác.

Với tên thuộc tính bị lặp trong cùng object, các parser và kiểu lưu trữ có thể xử lý khác nhau. Hợp đồng nên ngăn hoặc xử lý rõ trường hợp này. Khi đã chuyển sang biểu diễn chuẩn hóa làm mất thông tin trùng khóa, có thể không còn phát hiện được từ cột đích.

## 3. Quy ước SQL và bộ dữ liệu thực hành

Các ví dụ cụ thể dùng **PostgreSQL với kiểu `jsonb`**. Các engine warehouse và Spark có toán tử/hàm khác; khi chuyển, cần kiểm tra kiểu trả về, cách đánh số phần tử, xử lý thiếu/`null` và cơ chế bung mảng.

`jsonb` là biểu diễn JSON đã phân tích, không giữ nguyên định dạng văn bản như khoảng trắng hoặc thứ tự thuộc tính. Với thuộc tính lặp, biểu diễn này không giữ đầy đủ mọi lần xuất hiện. Nếu mục tiêu cần lưu nguyên văn thông điệp trong phạm vi được phép, phải thiết kế lớp lưu văn bản/tệp nguồn riêng cùng metadata phù hợp.

Bộ dữ liệu là giả định học tập. Grain của `source_events` là một tài liệu nhận từ nguồn, khóa là `event_id`. Trong bộ mẫu, mỗi `order_id` chỉ có một tài liệu; chưa có cập nhật hoặc gửi lại. Số tiền dùng VND nguyên.

```sql
CREATE TABLE source_events (
    event_id VARCHAR(10) PRIMARY KEY,
    payload JSONB NOT NULL
);

INSERT INTO source_events (event_id, payload)
VALUES
(
    'E1',
    '{
      "schema_version": 1,
      "order_id": "O1",
      "customer": {"customer_id": "C1", "region": "south"},
      "items": [
        {"line_id": "L1", "sku": "A", "quantity": 2, "unit_price_vnd": 100000},
        {"line_id": "L2", "sku": "B", "quantity": 1, "unit_price_vnd": 50000}
      ],
      "tags": ["web", "promo"],
      "coupon": null
    }'::jsonb
),
(
    'E2',
    '{
      "schema_version": 1,
      "order_id": "O2",
      "customer": {"customer_id": "C2"},
      "items": [],
      "tags": []
    }'::jsonb
),
(
    'E3',
    '{
      "schema_version": 1,
      "order_id": "O3",
      "customer": {"customer_id": "C3", "region": "north"},
      "tags": ["app"],
      "coupon": "VIP"
    }'::jsonb
);
```

O1 có hai mặt hàng. O2 có danh sách mặt hàng rỗng. O3 không có trường `items`. Bài tập chủ động giữ cả ba để phân biệt các tình trạng đó.

Các lệnh tạo bảng dùng cho môi trường thực hành riêng. Các chuỗi ở đây đều là JSON hợp lệ; dữ liệu sai cú pháp cần được xử lý trước bước nạp vào cột `jsonb`, như phần kiểm tra bên dưới.

## 4. Trích xuất đường dẫn và giữ đúng kiểu

### 4.1. Lấy JSON khác lấy văn bản

Trong cú pháp PostgreSQL:

| Biểu thức | Kết quả mong đợi |
|---|---|
| `payload -> 'customer'` | Giá trị JSON tại trường customer |
| `payload ->> 'order_id'` | Giá trị trường được trả thành văn bản |
| `payload #> '{customer,region}'` | Giá trị JSON tại đường dẫn lồng |
| `payload #>> '{customer,region}'` | Giá trị tại đường dẫn được trả thành văn bản |
| `jsonb_typeof(payload -> 'items')` | Loại JSON của trường items nếu có |
| `payload ? 'coupon'` | Kiểm tra có trường coupon ở cấp gốc trong ngữ cảnh object |

```sql
SELECT
    event_id,
    payload ->> 'order_id' AS order_id,
    payload #>> '{customer,customer_id}' AS customer_id,
    payload #>> '{customer,region}' AS region,
    payload -> 'items' AS items_json,
    jsonb_typeof(payload -> 'items') AS items_type
FROM source_events
ORDER BY event_id;
```

`->>` giúp lấy văn bản, nhưng không bảo đảm dữ liệu nguồn là JSON string. Một số giá trị kiểu khác cũng có thể được biểu diễn thành text. Nếu hợp đồng yêu cầu chuỗi, phải kiểm tra `jsonb_typeof` bên cạnh việc trích xuất.

### 4.2. Trường thiếu, JSON `null` và SQL `NULL`

Xét `coupon` trong bộ mẫu:

```sql
SELECT
    event_id,
    payload ->> 'order_id' AS order_id,
    payload ? 'coupon' AS has_coupon_field,
    jsonb_typeof(payload -> 'coupon') AS coupon_json_type,
    payload ->> 'coupon' AS coupon_text
FROM source_events
ORDER BY event_id;
```

| Đơn | Có trường coupon? | coupon_json_type | coupon_text |
|---|---|---|---|
| O1 | true | Chuỗi `null` | SQL NULL |
| O2 | false | SQL NULL | SQL NULL |
| O3 | true | Chuỗi `string` | VIP |

`jsonb_typeof` trả tên kiểu dưới dạng text; vì vậy chữ `null` ở dòng O1 không phải SQL `NULL`. Chỉ nhìn cột `coupon_text` sẽ không phân biệt được O1 và O2.

Phân biệt này có thể quan trọng với cập nhật từng phần: không gửi trường có thể nghĩa là giữ nguyên, còn gửi trường với `null` có thể nghĩa là xóa giá trị. Đó là ngữ nghĩa phải do hợp đồng nguồn xác định, không phải quy tắc tự động của mọi JSON.

### 4.3. Bảng ý nghĩa cho các trạng thái thường gặp

| Giá trị trong tài liệu | Đặc điểm | Không nên tự suy ra |
|---|---|---|
| Không có `items` | Trường vắng mặt | Không tự coi đơn không có mặt hàng |
| `"items": null` | Trường tồn tại với JSON null | Không tự coi tương đương mảng rỗng |
| `"items": []` | Mảng có 0 phần tử | Không tự coi là dữ liệu lỗi nếu hợp đồng cho phép |
| `"items": {}` | Object thay vì array | Không biến thành danh sách rỗng để cho qua |
| `"quantity": "2"` | Chuỗi chứa chữ số | Không tự coi giống số JSON 2 nếu hợp đồng không cho phép |
| `"quantity": 2` | Số JSON | Chưa chứng minh số nguyên dương hoặc trong giới hạn |

## 5. Phân tích cú pháp và kiểm tra schema là hai bước

Một chuỗi JSON có dấu ngoặc thiếu là lỗi cú pháp. Một object có `quantity` là chuỗi thay vì số có thể đúng cú pháp nhưng sai schema. Một dòng có số lượng -2 có thể đúng kiểu số nhưng sai quy tắc nghiệp vụ.

Có thể tổ chức kiểm tra theo tầng:

```text
Văn bản/tệp nhận được
→ phân tích cú pháp
→ kiểm tra loại gốc và phiên bản hợp đồng
→ kiểm tra trường bắt buộc, kiểu và hình dạng lồng
→ kiểm tra phạm vi, khóa và quan hệ
→ chuẩn hóa và tính chỉ tiêu
```

### 5.1. Không ép kiểu cả lô rồi hy vọng dòng lỗi tự thành NULL

Trong PostgreSQL, ép một chuỗi JSON sai cú pháp sang `jsonb` có thể làm câu lệnh thất bại. Một phép ép text sang số hoặc timestamp không hợp lệ cũng có thể gây lỗi. Không mặc định mọi engine có `TRY_CAST` hoặc hàm phân tích an toàn với cùng ngữ nghĩa.

Với đầu vào văn bản, cần một bước phân tích có thể nhận diện tài liệu lỗi và ghi nhận nguyên nhân, bằng cơ chế engine hỗ trợ hoặc mã tiếp nhận phù hợp. Nếu chọn cơ chế trả `NULL` khi phân tích thất bại, vẫn phải giữ chỉ báo lỗi để phân biệt lỗi parser với một giá trị thiếu hợp lệ.

`WHERE` không phải cơ chế bảo vệ tổng quát cho một phép ép kiểu không an toàn: optimizer có thể thay đổi cách thực hiện biểu thức. Hãy dùng cơ chế chuyển kiểu an toàn được hỗ trợ hoặc biểu thức bảo vệ có ngữ nghĩa rõ, và kiểm tra trên engine đang dùng.

### 5.2. Dữ liệu cách ly vẫn là dữ liệu cần quản trị

Một bản ghi lỗi nên có định danh nguồn, lần nhận, phiên bản schema, mã lỗi và đủ thông tin để xử lý lại. Nếu giữ payload chi tiết, phải giới hạn quyền và thời hạn phù hợp.

Không in toàn bộ thông điệp có email, số điện thoại hoặc token vào log chỉ để tiện tìm lỗi. Kết quả kiểm tra và vùng cách ly có thể tạo thêm bản sao nhạy cảm ngoài bảng chính.

## 6. Bung mảng thành các dòng có grain rõ ràng

### 6.1. Kiểm tra hình dạng trước khi gọi hàm mảng

```sql
SELECT
    event_id,
    payload ->> 'order_id' AS order_id,
    jsonb_typeof(payload -> 'items') AS items_type,
    CASE
        WHEN jsonb_typeof(payload -> 'items') = 'array'
        THEN jsonb_array_length(payload -> 'items')
        ELSE NULL
    END AS item_count
FROM source_events
ORDER BY event_id;
```

Kết quả là O1 có 2, O2 có 0, O3 có SQL `NULL` cho số phần tử. `NULL` ở đây biểu thị không có mảng hợp lệ để đếm, không phải số mặt hàng bằng 0.

### 6.2. `CROSS JOIN LATERAL` tạo một dòng cho mỗi phần tử

```sql
SELECT
    e.event_id,
    e.payload ->> 'order_id' AS order_id,
    item.item_position,
    item.value AS line_payload,
    item.value ->> 'line_id' AS line_id,
    item.value ->> 'sku' AS sku
FROM source_events AS e
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(e.payload -> 'items') = 'array'
        THEN e.payload -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS item(value, item_position)
ORDER BY e.event_id, item.item_position;
```

Kết quả có hai dòng, đều của O1, với vị trí 1 và 2. Mảng rỗng không tạo phần tử; O3 cũng không tạo dòng trong biểu thức bảo vệ này.

Việc dùng `[]` trong nhánh bảo vệ chỉ giúp hàm không nhận sai kiểu. Nó **không** tuyên bố O3 hợp lệ hoặc tương đương O2. Phải giữ và kiểm tra tài liệu cha ở một bước riêng, nếu không lỗi thiếu `items` sẽ biến mất khỏi kết quả sau bung mảng.

Trong PostgreSQL, `WITH ORDINALITY` ở ví dụ đánh số từ 1. Truy cập phần tử JSON theo chỉ số lại thường dùng chỉ số từ 0. Không dùng giả định đánh số của một engine cho công cụ khác.

### 6.3. Vị trí phần tử không mặc định là khóa nghiệp vụ

`item_position` hữu ích để truy vết và khôi phục thứ tự. Nếu nguồn có thể sắp lại mảng giữa các phiên bản, phần tử vị trí 2 hôm nay chưa chắc là cùng mặt hàng vị trí 2 hôm qua.

Khi cần cập nhật một dòng hàng qua nhiều lần gửi, ưu tiên khóa ổn định do hợp đồng nguồn xác định, chẳng hạn `(source_system, order_id, line_id)`. Chỉ dùng vị trí như danh tính nếu nguồn thực sự bảo đảm điều đó trong phạm vi cần thiết.

### 6.4. `LEFT JOIN LATERAL` giữ tài liệu cha nhưng tạo dòng giữ chỗ

Thay `CROSS JOIN LATERAL` bằng `LEFT JOIN LATERAL ... ON TRUE` sẽ giữ O2 dù không có phần tử. Khi đó các cột của phần tử là SQL `NULL`.

Điều này có ích khi báo cáo theo cha, nhưng cần phân biệt:

- `COUNT(*)` đếm cả dòng giữ chỗ của O2.
- `COUNT(item.item_position)` đếm phần tử thật, nên bằng 0 cho O2.
- Bảng chi tiết mặt hàng không nên lưu dòng giữ chỗ như một mặt hàng có khóa thiếu.

Nếu chỉ giữ bảng dòng hàng sau bung mảng, sẽ không thể phân biệt một đơn hợp lệ có mảng rỗng với một tài liệu bị bỏ sót. Mô hình thường cần cả bảng cha và bảng con.

## 7. Kiểm tra kiểu và giá trị trước khi tính tiền

Hợp đồng tính giá trị hàng của phần thực hành:

- Loại gốc là object, `schema_version` là số 1.
- `order_id` là chuỗi không rỗng; khoảng trắng hai đầu được chuẩn hóa bỏ.
- `items` bắt buộc là array; mảng rỗng được phép và có giá trị hàng bằng 0.
- Mỗi phần tử là object; `line_id` và `sku` là chuỗi không rỗng sau chuẩn hóa.
- `quantity` là số JSON, nguyên, trong khoảng 1–1000.
- `unit_price_vnd` là số JSON, nguyên, trong khoảng 0–1000000000.
- Trong một tài liệu, `line_id` không được lặp.
- Nếu một dòng hàng sai, không công bố tổng tiền một phần của tài liệu đó.

Đây là hợp đồng minh họa, không phải giới hạn cho mọi hệ thống bán hàng. Giá trị hàng trong tài liệu chưa đồng nghĩa với tiền đã thu, doanh thu kế toán hoặc lợi nhuận.

Các trường khách hàng, tags và coupon được trích xuất để minh họa cấu trúc; chúng không tham gia phép tính tiền này. Nếu dùng chúng cho một đầu ra khác, cần hợp đồng và kiểm tra tương ứng.

### 7.1. Tạo kết quả kiểm tra tài liệu cha

```sql
CREATE VIEW order_document_checks AS
SELECT
    event_id,
    payload,
    NULLIF(BTRIM(payload ->> 'order_id'), '') AS order_id,
    CASE
        WHEN jsonb_typeof(payload) = 'object'
         AND payload -> 'schema_version' = '1'::jsonb
         AND jsonb_typeof(payload -> 'order_id') = 'string'
         AND NULLIF(BTRIM(payload ->> 'order_id'), '') IS NOT NULL
         AND jsonb_typeof(payload -> 'items') = 'array'
        THEN TRUE
        ELSE FALSE
    END AS document_is_valid
FROM source_events;
```

Phép so sánh với số JSON 1 không nhận chuỗi JSON `"1"` như cùng một kiểu. O1 và O2 đạt điều kiện tài liệu cha; O3 không đạt vì thiếu `items`.

### 7.2. Tạo các cột đã định kiểu và cờ hợp lệ của dòng hàng

```sql
CREATE VIEW order_line_checks AS
WITH expanded AS (
    SELECT
        d.event_id,
        d.order_id,
        item.item_position,
        item.value AS line_payload
    FROM order_document_checks AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'items') = 'array'
            THEN d.payload -> 'items'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS item(value, item_position)
    WHERE d.document_is_valid
),
typed AS (
    SELECT
        event_id,
        order_id,
        item_position,
        line_payload,
        NULLIF(BTRIM(line_payload ->> 'line_id'), '') AS line_id,
        NULLIF(BTRIM(line_payload ->> 'sku'), '') AS sku,
        CASE
            WHEN jsonb_typeof(line_payload -> 'quantity') = 'number'
            THEN (line_payload ->> 'quantity')::numeric
            ELSE NULL
        END AS quantity_num,
        CASE
            WHEN jsonb_typeof(line_payload -> 'unit_price_vnd') = 'number'
            THEN (line_payload ->> 'unit_price_vnd')::numeric
            ELSE NULL
        END AS unit_price_num
    FROM expanded
)
SELECT
    event_id,
    order_id,
    item_position,
    line_payload,
    line_id,
    sku,
    quantity_num,
    unit_price_num,
    CASE
        WHEN jsonb_typeof(line_payload) = 'object'
         AND jsonb_typeof(line_payload -> 'line_id') = 'string'
         AND line_id IS NOT NULL
         AND jsonb_typeof(line_payload -> 'sku') = 'string'
         AND sku IS NOT NULL
         AND quantity_num BETWEEN 1 AND 1000
         AND quantity_num = TRUNC(quantity_num)
         AND unit_price_num BETWEEN 0 AND 1000000000
         AND unit_price_num = TRUNC(unit_price_num)
        THEN TRUE
        ELSE FALSE
    END AS line_is_valid
FROM typed;
```

Ở đây phép chuyển sang `numeric` được bảo vệ bằng kiểu JSON number đã được `jsonb` phân tích trong PostgreSQL. Không dùng nguyên cách này cho một engine mà JSON number không có cùng giới hạn và cơ chế chuyển kiểu.

Chưa ép xuống số nguyên kích thước nhỏ trước khi kiểm tra phạm vi. Chuỗi `"2"`, giá trị `null`, mảng hoặc object trong `quantity` sẽ không trở thành một số lượng hợp lệ theo hợp đồng này.

Nếu tổ chức cho phép nhận số từ chuỗi, cần viết quy tắc riêng về dấu, dấu phân cách, số mũ, phần thập phân và giới hạn. Tự xóa mọi ký tự không phải chữ số có thể biến dữ liệu sai thành giá trị khác mà không ai nhận biết.

### 7.3. Chỉ công bố tổng khi toàn tài liệu đạt

```sql
WITH summary AS (
    SELECT
        d.event_id,
        d.order_id,
        d.document_is_valid,
        COUNT(l.item_position) AS line_count,
        COUNT(*) FILTER (
            WHERE l.item_position IS NOT NULL
              AND l.line_is_valid IS NOT TRUE
        ) AS invalid_line_count,
        COUNT(l.line_id) - COUNT(DISTINCT l.line_id)
            AS duplicate_line_id_count,
        SUM(
            CASE
                WHEN l.line_is_valid
                THEN l.quantity_num * l.unit_price_num
                ELSE 0
            END
        ) AS validated_line_amount_vnd
    FROM order_document_checks AS d
    LEFT JOIN order_line_checks AS l
        ON l.event_id = d.event_id
    GROUP BY
        d.event_id,
        d.order_id,
        d.document_is_valid
),
classified AS (
    SELECT
        *,
        document_is_valid
            AND invalid_line_count = 0
            AND duplicate_line_id_count = 0 AS order_is_accepted
    FROM summary
)
SELECT
    event_id,
    order_id,
    line_count,
    invalid_line_count,
    duplicate_line_id_count,
    order_is_accepted,
    CASE
        WHEN order_is_accepted THEN validated_line_amount_vnd
        ELSE NULL
    END AS order_item_amount_vnd
FROM classified
ORDER BY event_id;
```

Kết quả mong đợi:

| Tài liệu | Đơn | Dòng hàng | Được chấp nhận? | Giá trị hàng, VND |
|---|---|---:|---|---:|
| E1 | O1 | 2 | true | 250000 |
| E2 | O2 | 0 | true | 0 |
| E3 | O3 | 0 sau bước bung | false | NULL |

O3 vẫn được giữ trong kết quả kiểm tra, nên việc không tạo dòng con không làm tài liệu bị mất dấu. Một triển khai vận hành nên thêm mã lỗi cụ thể như `ITEMS_MISSING`, `QUANTITY_WRONG_TYPE` hoặc `DUPLICATE_LINE_ID`, thay vì chỉ có cờ chung.

Trong mô hình chấp nhận ở trên, một tài liệu có dòng sai không được công bố tổng bằng cách cộng riêng các dòng đúng. Nếu nghiệp vụ muốn cách xử lý khác, phải mô tả rõ đầu ra tạm và phần bị thiếu.

## 8. Tránh tích Descartes khi bung nhiều mảng

O1 có hai mặt hàng và hai tag. Nếu bung độc lập cả hai danh sách trong cùng một tập dòng:

```text
L1 × web
L1 × promo
L2 × web
L2 × promo
```

Có bốn dòng. Giá trị hàng L1 là 200000 xuất hiện hai lần; L2 là 50000 cũng xuất hiện hai lần. Cộng tiền trên kết quả đó cho **500000**, gấp đôi giá trị đúng 250000.

Đây không phải lỗi của JSON. Nó là hệ quả grain của phép nối: mỗi dòng đang đại diện một cặp mặt hàng/tag.

### 8.1. Các cách tổ chức phù hợp hơn

- Bảng `order_headers`: một dòng cho một phiên bản đơn đã được chọn theo hợp đồng.
- Bảng `order_lines`: một dòng cho một dòng hàng của đơn.
- Bảng `order_tags`: một dòng cho một quan hệ đơn/tag, với quy tắc xử lý tag lặp.
- Tổng giá trị hàng được tính ở grain đơn trước khi kết hợp với nhu cầu khác.

Nếu chỉ cần biết đơn có tag `promo`, có thể dùng phép kiểm tra tồn tại phù hợp thay vì bung tag rồi nối mọi dòng hàng. Nếu cần phân bổ doanh thu cho nhiều tag, phải có quy tắc phân bổ hoặc quy ước rằng doanh thu theo tag có thể chồng lấn và không được cộng trực tiếp thành tổng toàn bộ.

### 8.2. Hai mảng song song không phải hai danh sách độc lập

Nguồn đôi khi gửi:

```json
{
  "sku": ["A", "B"],
  "quantity": [2, 1]
}
```

Nếu hợp đồng nói phần tử cùng vị trí đi cùng nhau, cần ghép theo vị trí và kiểm tra độ dài. Bung độc lập bằng hai phép cross join sẽ tạo bốn cặp sai.

Không tự zip theo vị trí nếu nguồn không bảo đảm hai danh sách tương ứng. Nếu có thể ảnh hưởng thiết kế nguồn, một mảng object chứa cả SKU và quantity thường biểu đạt quan hệ rõ hơn.

## 9. Mảng SQL có kiểu và mảng JSON

Một mảng SQL bản địa thường có kiểu phần tử do engine xác định; một mảng JSON có thể trộn nhiều loại giá trị. Cơ chế hỗ trợ số chiều, phần tử `NULL`, chỉ số và phép bung cũng tùy engine.

Ví dụ PostgreSQL:

```sql
SELECT
    element.position,
    element.value
FROM unnest(ARRAY[10, 20, 30])
    WITH ORDINALITY AS element(value, position)
ORDER BY element.position;
```

Kết quả có ba dòng với vị trí 1–3. Trong engine khác, API tương đương có thể gọi là `UNNEST`, `EXPLODE` hoặc một hàm bảng khác, với cách xử lý `NULL` và mảng rỗng không hoàn toàn giống nhau.

Cần kiểm tra riêng ít nhất bốn đầu vào: mảng có phần tử, mảng rỗng, mảng SQL `NULL` và mảng có phần tử `NULL`. Không dùng số dòng sau bung như bằng chứng trực tiếp rằng đã nhận đủ tài liệu cha.

### 9.1. Khi gom lại mảng, giữ thứ tự bằng yêu cầu rõ ràng

Nếu cần khôi phục mảng, trong PostgreSQL có thể dùng dạng:

```sql
SELECT
    event_id,
    jsonb_agg(line_payload ORDER BY item_position) AS items_rebuilt
FROM order_line_checks
GROUP BY event_id;
```

Đây là minh họa cơ chế sắp xếp trong phép gom. Nó không tạo dòng cho tài liệu có mảng rỗng và chưa áp dụng cổng chấp nhận toàn tài liệu ở phần trước. Để xây đầu ra công bố, cần kết hợp lại bảng cha và trạng thái kiểm tra phù hợp.

Không dựa vào thứ tự vật lý của dòng đầu vào để mong `array_agg` hoặc `jsonb_agg` tự cho thứ tự ổn định. Khi thứ tự quan trọng, phải đưa nó vào phép gom theo khả năng engine.

## 10. Chuẩn hóa thành mô hình dữ liệu có hợp đồng

### 10.1. Không nhất thiết bung mọi cấp lồng ngay lập tức

Lớp thô có thể giữ payload được phép cùng nguồn, thời điểm, phiên bản và vị trí tiếp nhận. Lớp chuẩn hóa tách những trường cần kiểm tra, nối hoặc sử dụng thường xuyên. Những cấu trúc ít dùng có thể giữ dạng lồng nếu nền tảng và mục tiêu phù hợp.

Lớp nghiệp vụ cần grain và định nghĩa rõ. Có thể xây bảng dòng hàng với quantity và unit_price đã định kiểu, rồi tạo bảng giá trị hàng theo đơn. Không để mọi báo cáo tự viết lại đường dẫn JSON và quy tắc ép kiểu vì dễ tạo nhiều cách hiểu.

### 10.2. Cập nhật toàn tài liệu khác cập nhật từng phần

Nếu nguồn gửi ảnh chụp toàn đơn, trường không có có thể mang ý nghĩa khác với thông điệp chỉ gửi các trường thay đổi. Không được coi mọi tài liệu mới là một bản thay thế hoàn chỉnh nếu hợp đồng nguồn là partial update.

Với mảng mặt hàng, cần biết nguồn đang gửi:

- Toàn bộ danh sách hiện tại.
- Một dòng hàng thay đổi.
- Một thao tác thêm/xóa theo khóa.
- Hay một danh sách thao tác patch có ngữ nghĩa riêng.

Thêm mọi phần tử mới vào bảng con có thể tạo trùng hoặc giữ mặt hàng đã bị xóa. Thay toàn bộ bảng con lại có thể xóa nhầm khi đầu vào chỉ chứa phần thay đổi.

### 10.3. Phiên bản tài liệu không phải phiên bản schema

`schema_version` cho biết cách hiểu cấu trúc. `source_version` hoặc thông tin thứ tự khác có thể cho biết phiên bản của một đơn hàng. Một `event_id` lại có thể định danh sự kiện gửi. Ba khái niệm này không tự thay thế nhau.

Trước khi bung mảng của dữ liệu thật, cần xác định xử lý gửi lại, chọn phiên bản và áp dụng thay đổi ở cấp cha. Nếu bung tất cả phiên bản rồi cộng mọi dòng thành công, cùng một mặt hàng có thể bị tính nhiều lần.

### 10.4. Đổi schema cần kiểm soát

Một trường mới tùy chọn có thể không ảnh hưởng mô hình hiện tại. Đổi `quantity` từ number sang string hoặc đổi `items` từ array thành object có thể làm logic cũ không còn đúng.

Nên phân loại thay đổi, theo dõi phiên bản, giữ các trường chưa biết theo chính sách và chặn những thay đổi không tương thích. Tự nhận mọi cột mới cũng có thể đưa thêm dữ liệu nhạy cảm vào vùng chưa được phép.

## 11. Thời gian, số tiền và kiểu dữ liệu cần quy ước riêng

### 11.1. Timestamp là chuỗi cho đến khi được hiểu đúng

Ví dụ `2026-05-01T09:00:00+07:00` có offset. Một chuỗi `2026-05-01 09:00:00` không tự cho biết múi giờ. Timestamp dạng số có thể là giây, mili giây hoặc đơn vị khác theo hợp đồng.

Cần xác định định dạng, đơn vị, múi giờ, phạm vi hợp lệ và cách xử lý giá trị không đọc được. Đừng tự nhân hoặc chia theo độ dài chuỗi mà không có căn cứ nguồn.

Khi chuyển sang ngày nghiệp vụ, phải dùng múi giờ đã thống nhất. Cùng một thời điểm có thể rơi vào ngày lịch khác nhau giữa các múi giờ.

### 11.2. JSON number chưa quyết định đơn vị tiền

Một giá trị 100000 có thể là VND nguyên, đơn vị nhỏ nhất của tiền tệ khác hoặc một đại lượng không phải tiền. Cần giữ currency và đơn vị theo hợp đồng.

Đối với các phép tính tiền cần chính xác thập phân, chọn kiểu decimal/numeric và chính sách làm tròn phù hợp. Không mặc định chuyển mọi số JSON sang số dấu phẩy động; độ chính xác và phạm vi biểu diễn có thể thay đổi qua parser hoặc engine.

Bộ mẫu dùng VND nguyên để tập trung vào cấu trúc. Không lấy quy tắc đó làm mặc định cho mọi tiền tệ hoặc hệ thống nguồn.

## 12. Hiệu năng và phối hợp dbt, Spark, lakehouse

### 12.1. Hạn chế phân tích lặp lại và bung quá sớm

Đọc cùng một đường dẫn từ văn bản rồi phân tích lại trong nhiều mô hình có thể tốn tài nguyên và tạo quy tắc không nhất quán. Có thể chuẩn hóa một lần những trường dùng chung, giữ provenance và tái sử dụng mô hình đó.

Bung một mảng lớn làm tăng số dòng và có thể tạo shuffle hoặc join nặng. Hãy chọn đúng phạm vi tài liệu, giữ các cột cần thiết và đo số phần tử trung bình/tối đa. Một tài liệu có mảng cực lớn có thể tạo tải lệch dù số tài liệu nhỏ.

### 12.2. dbt tổ chức mô hình, nhưng engine quyết định cú pháp JSON

Trong một dự án dbt, việc trích xuất và bung mảng thực thi trên engine đích. Cần viết hoặc đóng gói biểu thức phù hợp với adapter, không coi cú pháp PostgreSQL trong bài là cú pháp chung của dbt.

Các kiểm tra hữu ích gồm khóa cha/con, tập giá trị, cờ hợp lệ, số phần tử và đối soát tổng. Kiểm tra không rỗng trên bảng con không phát hiện được một tài liệu cha đã biến mất do mảng rỗng hoặc lỗi trước khi bung.

### 12.3. Spark cần schema và chính sách lỗi rõ ràng

Khi dùng Spark để đọc JSON hoặc chuyển chuỗi sang cấu trúc lồng, cần định nghĩa schema phù hợp, theo dõi dữ liệu không phân tích được và kiểm chứng cách xử lý trường thiếu hoặc sai kiểu trong cấu hình đang dùng.

Schema suy luận từ một mẫu có thể không gặp trạng thái hiếm, trường mới hoặc số vượt phạm vi. Việc một cột trở thành `NULL` sau phân tích cần được phân biệt với giá trị nguồn thực sự thiếu.

Khi ghi bảng lakehouse, cần quản lý schema bảng, quyền, giao thức và các engine cùng truy cập. Khả năng lưu cấu trúc lồng không thay thế hợp đồng về grain, khóa và cập nhật.

### 12.4. Quan sát phải theo cả tài liệu và phần tử

Nên đo các chỉ số theo phạm vi nguồn và kỳ:

- Số tài liệu nhận, phân tích được, đạt schema và được chấp nhận.
- Số tài liệu thiếu mảng, mảng sai kiểu và mảng rỗng.
- Số phần tử bung ra, phần tử sai và khóa dòng hàng trùng.
- Tổng tiền được công bố, phần bị cách ly và kết quả đối soát.
- Độ trễ từ nguồn đến lớp phục vụ và phiên bản code/schema.

DataOps giúp đưa các phép kiểm tra và thay đổi schema vào quy trình có phiên bản. Lineage cần lần được từ bảng nghiệp vụ về tài liệu, nguồn và quy tắc biến đổi mà không nhất thiết chép toàn payload vào mọi bảng đầu ra.

## 13. Bài tập tự kiểm tra

Các ca lỗi dưới đây là thử nghiệm riêng, không cộng vào bộ dữ liệu chuẩn khi đối chiếu O1 = 250000.

### Bài 1: Phân biệt các giá trị thiếu

Ba tài liệu lần lượt có `items` vắng mặt, `"items": null` và `"items": []`.

Theo hợp đồng thực hành, tài liệu nào đạt điều kiện về mảng? Vì sao chỉ nhìn kết quả sau `CROSS JOIN` bung mảng không đủ để phân biệt ba trường hợp?

### Bài 2: Tính ảnh hưởng của hai mảng

O1 có hai dòng hàng với giá trị 200000 và 50000, cùng hai tag độc lập. Một truy vấn bung cả items và tags bằng cross join rồi cộng giá trị dòng hàng.

Có bao nhiêu dòng kết quả? Tổng sai bằng bao nhiêu? Hãy đề xuất một mô hình không làm mất tag và không nhân tổng giá trị hàng.

### Bài 3: Kiểm tra số lượng

Một dòng hàng có `"quantity": "2"`, dòng khác có `"quantity": 2.5`, dòng khác có `"quantity": 2`.

Theo hợp đồng của bài, dòng nào đạt yêu cầu số lượng? Nếu muốn nhận chuỗi số từ nguồn cũ, cần bổ sung quy tắc và bằng chứng gì thay vì chỉ ép kiểu trực tiếp?

### Bài 4: Không công bố tổng một phần

Một tài liệu có hai dòng hàng: dòng đúng trị giá 100000 và dòng sai kiểu số lượng. Pipeline bỏ dòng sai rồi công bố tổng 100000 dưới nhãn “giá trị hàng đầy đủ”.

Vì sao nhãn đó không phù hợp? Cần giữ những chỉ số và trạng thái nào để phản ánh tình hình?

### Bài 5: Vị trí phần tử và khóa

Nguồn đổi thứ tự hai mặt hàng giữa hai phiên bản đơn nhưng vẫn giữ cùng `line_id`. Một pipeline dùng vị trí mảng làm khóa cập nhật.

Có thể xảy ra điều gì? Nên dùng khóa nào trong phạm vi hợp đồng và giữ vị trí để làm gì?

## 14. Gợi ý tự đối chiếu

**Bài 1:** Chỉ mảng rỗng đạt điều kiện `items` là array và được phép có giá trị hàng 0. Thiếu trường và JSON null không đạt hợp đồng này. Cả ba có thể không tạo dòng con trong một biểu thức bung đã bảo vệ, nên phải giữ bảng cha và kết quả kiểm tra hình dạng.

**Bài 2:** Có `2 × 2 = 4` dòng. Tổng là `2 × 200000 + 2 × 50000 = 500000`. Có thể giữ bảng dòng hàng và bảng đơn/tag riêng, tính giá trị hàng theo đơn trước; khi lọc theo tag thì dùng quan hệ đúng mục đích. Nếu báo cáo cộng theo nhiều tag, phải xác định cách xử lý sự chồng lấn hoặc phân bổ.

**Bài 3:** Chỉ số JSON 2 là số nguyên trong phạm vi và đạt phần điều kiện số lượng. Chuỗi `"2"` sai kiểu; 2.5 sai tính nguyên. Nếu nhận chuỗi, cần quy tắc định dạng, khoảng trắng, dấu, số mũ, dấu phân cách, phạm vi, lỗi và cách chuyển an toàn được kiểm tra trên engine. Điều đó phải là một thay đổi hợp đồng có chủ đích.

**Bài 4:** Chưa biết giá trị đầy đủ của tài liệu; 100000 chỉ là phần đã tính được. Theo hợp đồng của bài, toàn tài liệu không được chấp nhận để công bố tổng. Cần số dòng thật, số lỗi, mã lỗi, định danh nguồn và trạng thái cách ly/chưa đủ điều kiện; không đổi lỗi thành 0 để làm tổng có vẻ đầy đủ.

**Bài 5:** Hai mặt hàng có thể bị coi là thay thế lẫn nhau khi vị trí đổi, dẫn đến ghi đè hoặc lịch sử sai. Dùng phạm vi nguồn, order_id và line_id ổn định nếu đó là khóa nguồn bảo đảm; thêm phiên bản khi giữ lịch sử. Vị trí phục vụ truy vết và thứ tự của một tài liệu cụ thể, không tự là danh tính xuyên phiên bản.

## 15. Ghi nhớ

Xử lý dữ liệu bán cấu trúc cần tách phân tích cú pháp, kiểm tra hình dạng, chuẩn hóa kiểu và áp dụng quy tắc nghiệp vụ. Trường vắng mặt, JSON null, SQL NULL và mảng rỗng là những trạng thái khác nhau cho đến khi hợp đồng chủ động quy định cách xử lý.

Khi bung mảng, luôn giữ grain, khóa cha, khóa phần tử và phạm vi phiên bản. Kiểm tra tác động nhân dòng, giữ được tài liệu không có phần tử và không công bố âm thầm một tổng thiếu. Những nguyên tắc này giúp SQL, dbt và Spark tạo ra dữ liệu warehouse hoặc lakehouse có thể đối soát, truy vết và vận hành đáng tin cậy.