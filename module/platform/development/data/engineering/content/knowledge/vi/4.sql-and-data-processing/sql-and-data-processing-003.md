# Xử lý null, dữ liệu trùng và quan hệ nhiều đối nhiều

Một truy vấn SQL có thể chạy thành công nhưng vẫn tạo ra số liệu sai: điều kiện lọc bỏ những dòng có giá trị chưa biết, bản ghi gửi lại bị đếm thêm một lần hoặc phép nối nhân số tiền của một đơn hàng theo số nhãn được gắn. Ba vấn đề này thường xuất hiện cùng nhau trong pipeline dữ liệu.

Muốn xử lý đúng, cần xác định **ý nghĩa của giá trị thiếu, mức chi tiết của một dòng và quan hệ giữa các tập dữ liệu** trước khi chọn hàm SQL. `COALESCE`, `DISTINCT` và `SUM` chỉ thực hiện thao tác; chúng không tự quyết định quy tắc nghiệp vụ.

Trong chương SQL và xử lý dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Dự đoán ảnh hưởng của `NULL` đến lọc, nối và tổng hợp.
- Phân biệt bản ghi trùng vật lý, lần nhận lại và nhiều phiên bản hợp lệ.
- Chọn bản ghi theo khóa cùng thứ tự nghiệp vụ rõ ràng.
- Nhận diện việc nhân dòng khi nối các quan hệ nhiều đối nhiều.
- Tổng hợp, lọc hoặc phân bổ số liệu theo mục đích sử dụng.
- Đặt kiểm tra tại các ranh giới biến đổi trong kho dữ liệu hoặc lakehouse.

Các truy vấn dùng những cấu trúc SQL phổ biến. Khi triển khai bằng SQL trên kho dữ liệu, mô hình dbt hoặc Spark SQL, cần điều chỉnh kiểu dữ liệu và cú pháp theo bộ máy. Quy tắc về grain, ngữ nghĩa thiếu và tính cộng được của chỉ số phải được giữ nhất quán.

## 1. Bắt đầu bằng grain, khóa và hợp đồng

Grain trả lời câu hỏi: một dòng đại diện cho điều gì? Một số grain thường gặp:

| Bảng | Một dòng đại diện cho | Khóa kỳ vọng |
| --- | --- | --- |
| Lần nhận thay đổi | Một lần nền tảng tiếp nhận thông tin | `ingest_record_id` |
| Phiên bản đơn hàng | Một trạng thái của đơn tại một phiên bản nguồn | `order_id, source_version` |
| Đơn hàng hiện hành | Trạng thái mới nhất của một đơn | `order_id` |
| Dòng sản phẩm trong đơn | Một dòng hàng cụ thể | `order_id, line_id` |
| Quan hệ đơn-chiến dịch | Một quan hệ gán giữa đơn và chiến dịch | `order_id, campaign_id` |

Hai dòng có cùng `order_id` không nhất thiết là trùng. Chúng có thể là hai dòng hàng, hai phiên bản trạng thái hoặc hai quan hệ chiến dịch hợp lệ. Ngược lại, một dòng có ID tiếp nhận khác vẫn có thể chứa cùng thay đổi nguồn đã được gửi lại.

Trước khi viết xử lý, cần biết:

1. Khóa nào bắt buộc và duy nhất ở grain này?
2. Trường thiếu có nghĩa là gì và có được phép không?
3. Nguồn có update, delete hoặc gửi lại không?
4. Có phiên bản hoặc thứ tự thay đổi đáng tin cậy không?
5. Quan hệ nối là một-một, một-nhiều hay nhiều đối nhiều?
6. Chỉ số có được phép cộng sau phép nối không?

## 2. NULL: giá trị chưa có, không tự đồng nghĩa với số 0

`NULL` biểu thị sự thiếu vắng giá trị trong SQL. Ý nghĩa nghiệp vụ có thể là chưa biết, chưa cung cấp, chưa áp dụng hoặc không tìm thấy sau phép nối. Nếu các lý do cần được phân biệt, nên có trường trạng thái hoặc mã lý do bổ sung.

Ví dụ:

- `amount_vnd = 0`: giá trị được ghi nhận là 0 VND.
- `amount_vnd IS NULL`: chưa có giá trị tiền theo dữ liệu hiện tại.
- `customer_id IS NULL`: có thể chưa nhận diện khách; không tự có nghĩa là đơn không tồn tại.
- Cột phía phải của `LEFT JOIN` là `NULL`: có thể không có bản ghi khớp hoặc bản ghi khớp có cột đó đang thiếu.

Chuỗi rỗng, chuỗi chỉ có khoảng trắng và `NULL` cũng không nên được coi là giống nhau nếu chưa có quy tắc chuẩn hóa. Cách bộ máy xử lý một số trường hợp có thể khác nhau; cần quy định giá trị chuẩn của sản phẩm dữ liệu.

## 3. Logic ba giá trị trong điều kiện SQL

Trong điều kiện SQL, so sánh với giá trị chưa biết có thể tạo ra trạng thái `UNKNOWN`, ngoài `TRUE` và `FALSE`. `WHERE` chỉ giữ những dòng mà điều kiện là `TRUE`.

| Biểu thức | Khi `amount_vnd` là NULL |
| --- | --- |
| `amount_vnd > 0` | UNKNOWN |
| `amount_vnd = 0` | UNKNOWN |
| `amount_vnd <> 0` | UNKNOWN |
| `NOT (amount_vnd > 0)` | UNKNOWN |
| `amount_vnd IS NULL` | TRUE |
| `amount_vnd IS NOT NULL` | FALSE |

Do đó, truy vấn sau không lấy được các dòng thiếu số tiền:

```sql
SELECT order_id, amount_vnd
FROM orders
WHERE amount_vnd = NULL;
```

Cần dùng:

```sql
SELECT order_id, amount_vnd
FROM orders
WHERE amount_vnd IS NULL;
```

### 3.1. Phủ định không tự bao gồm giá trị thiếu

Nếu cần lấy các đơn không có trạng thái `CANCELLED`, phải xác định có muốn giữ trạng thái chưa biết không.

```sql
-- Chỉ giữ những trạng thái đã biết và khác CANCELLED.
SELECT order_id, status
FROM orders
WHERE status <> 'CANCELLED';
```

```sql
-- Giữ cả những dòng chưa biết trạng thái, nếu đó là yêu cầu.
SELECT order_id, status
FROM orders
WHERE status <> 'CANCELLED'
   OR status IS NULL;
```

Hai truy vấn đáp ứng hai quy tắc khác nhau. Không nên bổ sung `OR ... IS NULL` như một thao tác sửa chung cho mọi điều kiện; trạng thái thiếu có thể phải được cách ly thay vì đưa vào chỉ số.

### 3.2. Cẩn thận với NOT IN

Giả sử một truy vấn con trả về tập `(1, NULL)`. Với một ID bằng 2, điều kiện `2 NOT IN (1, NULL)` không được xác định là `TRUE` vì có so sánh với giá trị chưa biết. Khi đặt trong `WHERE`, dòng có thể bị loại dù không trùng ID đã biết nào.

Nếu mục đích là chọn những đơn không có bản ghi loại trừ khớp theo khóa, có thể viết:

```sql
SELECT o.order_id
FROM orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM excluded_orders AS e
    WHERE e.order_id = o.order_id
);
```

Với quy tắc so sánh thông thường, khóa đơn `NULL` không khớp khóa `NULL` trong truy vấn con. Nếu khóa đầu vào bắt buộc không rỗng, cần kiểm tra hoặc cách ly trước; không nên coi `NOT EXISTS` là cách xử lý khóa bị thiếu.

## 4. NULL trong phép tính và tổng hợp

Phép tính như `amount_vnd - discount_vnd` thường cho kết quả `NULL` nếu một toán hạng là `NULL`. Các hàm tổng hợp phổ biến như `SUM`, `AVG`, `MIN` và `MAX` bỏ qua giá trị `NULL` của biểu thức được tổng hợp; chúng không tự coi giá trị thiếu là 0.

Xét bảng giả định sau, dùng VND và grain một dòng mỗi đơn:

| order_id | customer_id | amount_vnd | discount_vnd |
| --- | --- | ---: | ---: |
| N01 | C01 | 100 | 0 |
| N02 | C02 | NULL | NULL |
| N03 | NULL | 60 | 10 |
| N04 | C01 | 0 | NULL |

```sql
SELECT
    COUNT(*) AS order_count,
    COUNT(amount_vnd) AS known_amount_count,
    COUNT(CASE WHEN amount_vnd IS NULL THEN 1 END)
        AS missing_amount_count,
    SUM(amount_vnd) AS known_amount_sum_vnd,
    AVG(amount_vnd) AS known_amount_average_vnd
FROM orders;
```

Kết quả theo dữ liệu trên:

- `order_count = 4`.
- `known_amount_count = 3`.
- `missing_amount_count = 1`.
- Tổng số tiền đã biết là `100 + 60 + 0 = 160 VND`.
- Trung bình trên ba giá trị đã biết là `160 / 3`, xấp xỉ `53,33 VND`; cách làm tròn và kiểu kết quả tùy bộ máy.

Tổng 160 VND chưa chứng minh tổng giá trị của cả bốn đơn là 160 VND. Một đơn chưa có số tiền; cần trình bày phạm vi đã biết hoặc áp dụng chính sách công bố phù hợp.

### 4.1. COUNT(*) và COUNT(cột) trả lời câu hỏi khác nhau

`COUNT(*)` đếm dòng. `COUNT(column)` đếm dòng có giá trị không `NULL` ở cột đó. `COUNT(DISTINCT column)` đếm các giá trị khác nhau không `NULL` của cột theo ngữ nghĩa phổ biến của SQL.

Nếu bảng đã bị nhân dòng sau phép nối, `COUNT(*)` đếm những dòng đã nhân. Dùng `COUNT(DISTINCT order_id)` có thể trả đúng số đơn cho một mục đích, nhưng không tự sửa những phép cộng số tiền trong cùng truy vấn.

### 4.2. COALESCE cần có cơ sở nghiệp vụ

```sql
SELECT
    order_id,
    amount_vnd - COALESCE(discount_vnd, 0) AS net_amount_vnd
FROM orders;
```

Biểu thức này chỉ phù hợp nếu hợp đồng quy định giảm giá thiếu nghĩa là không có giảm giá. Nếu `NULL` nghĩa là giảm giá chưa được giao, thay bằng 0 tạo ra một giả định không có bằng chứng.

Tương tự, thay số tiền thiếu bằng 0 sẽ làm trung bình của ví dụ thành `160 / 4 = 40 VND`. Đây là một chỉ số khác với trung bình trên ba đơn có số tiền đã biết.

### 4.3. Tập rỗng và mẫu số bằng 0

Nếu truy vấn tổng hợp không có `GROUP BY` nhận đầu vào rỗng, `COUNT(*)` trả 0; `SUM` thường trả `NULL`. Có thể hiển thị 0 cho tổng của tập không có bản ghi nếu sản phẩm chấp nhận ngữ nghĩa đó:

```sql
SELECT COALESCE(SUM(amount_vnd), 0) AS display_amount_vnd
FROM orders
WHERE order_business_date = DATE '2026-09-01';
```

Tuy nhiên, biểu thức này cũng trả 0 khi có bản ghi nhưng mọi số tiền đều `NULL`. Nếu cần phân biệt, phải giữ thêm số dòng và số giá trị đã biết.

Khi tính tỷ lệ:

```sql
SELECT
    CAST(paid_order_count AS DECIMAL(18, 4))
        / NULLIF(eligible_order_count, 0) AS paid_order_ratio
FROM daily_order_metrics;
```

`NULLIF` tránh mẫu số bằng 0 bằng cách tạo `NULL`. Việc trả `NULL`, hiển thị “không áp dụng” hay dùng quy ước khác là quyết định sản phẩm; không tự mặc định tỷ lệ phải bằng 0.

## 5. NULL tại ranh giới phép nối

Với điều kiện `a.customer_id = b.customer_id`, hai giá trị `NULL` không được coi là khớp theo phép so sánh thông thường. Điều này giúp tránh việc nối tất cả khách hàng chưa biết với nhau.

Một số bộ máy hỗ trợ phép so sánh an toàn với `NULL` theo cú pháp riêng hoặc chuẩn tương ứng. Chỉ dùng khi nghiệp vụ thực sự coi hai giá trị thiếu là cùng khóa. Nếu một triệu dòng đều thiếu ID, nối chúng với nhau theo quy tắc “NULL khớp NULL” có thể tạo số dòng rất lớn và sai ý nghĩa.

### 5.1. Điều kiện ở WHERE có thể đổi ý nghĩa LEFT JOIN

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id
WHERE c.is_active = 1;
```

Dòng không khớp có `c.is_active = NULL` và không qua điều kiện `WHERE`. Truy vấn vì thế không còn giữ mọi đơn như người đọc có thể mong đợi từ `LEFT JOIN`.

Nếu cần giữ mọi đơn nhưng chỉ bổ sung thông tin của khách đang hoạt động:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id
   AND c.is_active = 1;
```

Cách viết thứ hai không loại đơn có khách không hoạt động; nó để thông tin khách ở phía phải là `NULL`. Nếu mục đích thật sự là chỉ lấy đơn của khách đang hoạt động, cần thể hiện điều kiện đó rõ ràng.

### 5.2. Phân biệt thiếu khóa và không tìm thấy tham chiếu

Giả sử `customers.customer_id` được kiểm tra là không rỗng và duy nhất:

```sql
SELECT
    o.order_id,
    CASE
        WHEN o.customer_id IS NULL THEN 'MISSING_SOURCE_KEY'
        WHEN c.customer_id IS NULL THEN 'UNMATCHED_REFERENCE'
        ELSE 'MATCHED'
    END AS customer_match_status
FROM orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id;
```

Hai tình trạng lỗi cần hướng xử lý khác nhau. Một bên là nguồn thiếu khóa, bên còn lại có thể do bảng tham chiếu giao chậm, sai ánh xạ hoặc khóa không hợp lệ.

Nếu bảng tham chiếu không duy nhất ở khóa nối, truy vấn còn có thể nhân dòng. Kiểm tra `NULL` không thay thế kiểm tra quan hệ.

## 6. Dữ liệu trùng: phải xác định đang trùng ở grain nào

| Loại hiện tượng | Ví dụ | Cách xem xét |
| --- | --- | --- |
| Trùng toàn bộ cột được xét | Hai dòng xuất có cùng nội dung | Có thể loại trùng theo nội dung khi hợp đồng cho phép |
| Nhận lại cùng sự kiện | Cùng `event_id`, khác thời điểm nhận | Nhận diện sự kiện và kiểm tra nội dung nhất quán |
| Nhận lại cùng phiên bản | Cùng khóa thực thể và phiên bản nguồn | Giữ một biểu diễn hợp lệ, phát hiện mâu thuẫn |
| Nhiều phiên bản hợp lệ | Đơn v1 được sửa thành v2 | Giữ lịch sử hoặc chọn phiên bản theo mục tiêu |
| Nhiều chi tiết hợp lệ | Một đơn có ba dòng sản phẩm | Không loại như dữ liệu trùng |
| Nhiều quan hệ hợp lệ | Một đơn gắn hai chiến dịch | Thiết kế chỉ số theo quan hệ và cách phân bổ |

`SELECT DISTINCT` loại những dòng giống nhau trên các biểu thức được chọn. Nó không tự tìm được phiên bản mới nhất và không phân biệt một sự kiện gửi lại với hai sự kiện hợp lệ có cùng số tiền.

Nếu đưa `ingested_at` vào danh sách, hai lần nhận cùng thay đổi có thời gian khác nhau sẽ không bị loại. Nếu bỏ quá nhiều cột, hai bản ghi hợp lệ khác nhau có thể bị gộp sai.

## 7. Chọn phiên bản theo quy tắc rõ ràng

Xét dữ liệu tiếp nhận giả định sau. Mỗi phiên bản chứa đầy đủ trạng thái đơn; `source_version` tăng dần trong từng `order_id`. Cùng khóa và phiên bản phải có nội dung nghiệp vụ giống nhau.

| ingest_record_id | order_id | source_version | amount_vnd | Thời điểm nhận |
| --- | --- | ---: | ---: | --- |
| R01 | O01 | 1 | 90 | 09:00 |
| R02 | O01 | 1 | 90 | 09:02 |
| R03 | O01 | 2 | 100 | 09:04 |
| R04 | O02 | 1 | 100 | 09:05 |
| R05 | O03 | 1 | 60 | 09:06 |

Grain của bảng hiện hành cần là một dòng mỗi đơn. R01 và R02 là hai lần nhận của cùng phiên bản; R03 là một phiên bản mới hợp lệ.

```sql
WITH ranked AS (
    SELECT
        ingest_record_id,
        order_id,
        source_version,
        amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY
                source_version DESC,
                ingested_at DESC,
                ingest_record_id DESC
        ) AS row_rank
    FROM raw_order_versions
    WHERE order_id IS NOT NULL
      AND source_version IS NOT NULL
)
SELECT
    order_id,
    source_version,
    amount_vnd
FROM ranked
WHERE row_rank = 1;
```

Kết quả là O01 phiên bản 2 với 100 VND, O02 với 100 VND và O03 với 60 VND. Tổng là 260 VND.

### 7.1. Hiểu vai trò của từng cột sắp xếp

`source_version` quyết định phiên bản nghiệp vụ mới nhất theo hợp đồng. `ingested_at` và `ingest_record_id` chỉ chọn ổn định giữa các lần nhận của phiên bản giống nhau.

Nếu hai dòng cùng khóa và cùng phiên bản nhưng khác nội dung, thứ tự nhận không đủ để kết luận nội dung nào đúng. Đó là vi phạm hợp đồng cần phát hiện. Chọn một dòng bằng `ROW_NUMBER` không làm mâu thuẫn biến mất.

Nếu nguồn chỉ gửi phần trường thay đổi thay vì trạng thái đầy đủ, chọn dòng mới nhất chưa đủ để dựng lại thực thể. Cần áp dụng chuỗi thay đổi trên trạng thái nền theo ngữ nghĩa nguồn.

### 7.2. Không âm thầm gộp những khóa thiếu

Trong cửa sổ `PARTITION BY order_id`, các dòng `NULL` thuộc cùng một nhóm phân vùng. Chọn một dòng có thể làm mất nhiều thực thể chưa biết khóa. Vì vậy ví dụ lọc khóa thiếu khỏi nhánh tạo bảng hiện hành.

Những dòng bị loại cần được ghi nhận ở nhánh kiểm tra hoặc cách ly, kèm lý do và metadata; không nên âm thầm bỏ rồi báo dữ liệu đã đầy đủ.

### 7.3. Điều kiện nghiệp vụ thường đặt sau chọn phiên bản

Nếu phiên bản mới nhất là `CANCELLED`, lọc `PAID` trước khi chọn phiên bản có thể giữ sai một phiên bản thanh toán cũ. Cách xử lý cần là dựng trạng thái đúng trước rồi áp dụng điều kiện chỉ số, trừ khi mục tiêu thực sự là tìm một sự kiện hoặc trạng thái lịch sử cụ thể.

Tương tự, với bản ghi xóa, cần áp dụng ngữ nghĩa xóa theo hợp đồng. Không nên bỏ thông tin xóa trước khi cập nhật bảng hiện hành.

## 8. Kiểm tra khóa và mâu thuẫn trước khi chọn dòng

Tìm các khóa đang có nhiều dòng trong bảng được kỳ vọng là hiện hành:

```sql
SELECT order_id, COUNT(*) AS row_count
FROM current_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Cần có kiểm tra riêng cho `order_id IS NULL`. Một khóa rỗng xuất hiện một lần không bị truy vấn `COUNT(*) > 1` phát hiện nhưng vẫn có thể vi phạm hợp đồng.

Đối với bảng tiếp nhận, có thể phân biệt nhiều lần nhận và nhiều nội dung của cùng phiên bản. Ví dụ kiểm tra các trường nghiệp vụ đang được xét:

```sql
WITH business_variants AS (
    SELECT DISTINCT
        order_id,
        source_version,
        status,
        amount_vnd
    FROM raw_order_versions
    WHERE order_id IS NOT NULL
      AND source_version IS NOT NULL
)
SELECT
    order_id,
    source_version,
    COUNT(*) AS variant_count
FROM business_variants
GROUP BY order_id, source_version
HAVING COUNT(*) > 1;
```

Truy vấn dùng `DISTINCT` để tìm biến thể nội dung, không dùng nó để chọn phiên bản. Cần bổ sung mọi trường nghiệp vụ có liên quan; ví dụ chưa kiểm tra `currency` thì chưa phát hiện mâu thuẫn ở đơn vị tiền.

`GROUP BY` và `DISTINCT` gom các giá trị `NULL` theo ngữ nghĩa của chúng, khác với điều kiện nối `NULL = NULL`. Không nên áp dụng máy móc hành vi của phép so sánh vào cách nhóm dữ liệu.

## 9. Quan hệ nhiều đối nhiều và hiện tượng nhân dòng

Quan hệ nhiều đối nhiều xuất hiện khi một đối tượng có thể liên quan nhiều đối tượng phía kia và ngược lại. Ví dụ, một đơn hàng gắn nhiều chiến dịch; một chiến dịch gắn nhiều đơn hàng.

Cách biểu diễn thường dùng là bảng nối, hay bridge table, có grain một dòng mỗi quan hệ. Bảng nối cần khóa quan hệ, các thuộc tính có hiệu lực nếu cần và những điều kiện duy nhất tương ứng.

Tiếp tục dùng bảng đơn hiện hành đã xử lý ở trên:

| order_id | amount_vnd |
| --- | ---: |
| O01 | 100 |
| O02 | 100 |
| O03 | 60 |

Bảng nối:

| order_id | campaign_id |
| --- | --- |
| O01 | A |
| O01 | B |
| O02 | A |
| O03 | B |

```mermaid
flowchart LR
    O1[O01: 100 VND] --> A[Chiến dịch A]
    O1 --> B[Chiến dịch B]
    O2[O02: 100 VND] --> A
    O3[O03: 60 VND] --> B
```

Sau phép nối theo `order_id`, O01 xuất hiện hai lần. Đây là kết quả đúng của quan hệ, không nhất thiết là dữ liệu trùng.

```sql
SELECT
    b.campaign_id,
    COUNT(*) AS membership_row_count,
    SUM(o.amount_vnd) AS member_order_value_vnd
FROM current_orders AS o
JOIN bridge_order_campaign AS b
    ON o.order_id = b.order_id
GROUP BY b.campaign_id;
```

Kết quả:

| campaign_id | Số quan hệ | Tổng giá trị các đơn thuộc chiến dịch |
| --- | ---: | ---: |
| A | 2 | 200 |
| B | 2 | 160 |

Tổng 200 + 160 = 360 VND lớn hơn giá trị ba đơn là 260 VND. Hai nhóm chồng lấn vì O01 thuộc cả A và B.

Kết quả theo nhóm có thể đúng nếu câu hỏi là “các đơn thuộc chiến dịch này có tổng giá trị bao nhiêu?”. Nhưng không được cộng hai nhóm rồi gọi đó là tổng giá trị đơn toàn bộ. Cần thể hiện chỉ số không cộng được qua chiều chiến dịch trong cách phân nhóm này.

## 10. Chọn cách xử lý theo câu hỏi cần trả lời

### 10.1. Chỉ cần lọc đơn có tham gia chiến dịch: dùng EXISTS

Nếu mục tiêu là tổng giá trị những đơn có ít nhất một quan hệ chiến dịch, không cần giữ nhiều dòng quan hệ:

```sql
SELECT
    COUNT(*) AS order_count,
    SUM(o.amount_vnd) AS order_value_vnd
FROM current_orders AS o
WHERE EXISTS (
    SELECT 1
    FROM bridge_order_campaign AS b
    WHERE b.order_id = o.order_id
);
```

Với dữ liệu trên, kết quả là ba đơn và 260 VND. `EXISTS` kiểm tra có quan hệ mà không nhân dòng bảng đơn.

Nếu chỉ lấy đơn thuộc A, thêm điều kiện `b.campaign_id = 'A'` trong truy vấn con. Mẫu này cũng không cần khử trùng quan hệ để tính đúng số đơn, nhưng bảng nối trùng vẫn là vấn đề chất lượng cần được kiểm tra.

### 10.2. Muốn phân loại chồng lấn: giữ nhiều quan hệ và công bố giới hạn

Khi mỗi chiến dịch cần xem đầy đủ các đơn liên quan, có thể giữ phép nối ở trên. Tên và tài liệu phải nói rõ số liệu theo nhóm có phần giao nhau.

Cùng một nguyên tắc áp dụng với khách hàng có nhiều nhãn hoặc sản phẩm thuộc nhiều danh mục. Tổng theo nhãn không tự là những phần rời nhau của tổng chung.

### 10.3. Muốn số liệu cộng được: cần quy tắc phân bổ

Nếu người dùng muốn chia 260 VND cho các chiến dịch sao cho tổng vẫn là 260 VND, phải thống nhất một quy tắc phân bổ. Ví dụ minh họa chia đều giá trị đơn giữa các chiến dịch được gắn:

| order_id | campaign_id | allocation_weight |
| --- | --- | ---: |
| O01 | A | 0,5 |
| O01 | B | 0,5 |
| O02 | A | 1,0 |
| O03 | B | 1,0 |

```sql
SELECT
    b.campaign_id,
    SUM(o.amount_vnd * b.allocation_weight)
        AS allocated_order_value_vnd
FROM current_orders AS o
JOIN bridge_order_campaign AS b
    ON o.order_id = b.order_id
GROUP BY b.campaign_id;
```

Kết quả:

- A nhận `100 × 0,5 + 100 × 1 = 150 VND`.
- B nhận `100 × 0,5 + 60 × 1 = 110 VND`.
- Tổng phân bổ là `150 + 110 = 260 VND`.

Chia đều là một giả định học tập, không chứng minh chiến dịch tạo ra giá trị tương ứng. Các quy tắc khác cần được chủ sở hữu nghiệp vụ chấp nhận, quản lý phiên bản và kiểm tra.

Để đối soát tổng, mỗi đơn thuộc phạm vi phải được phân bổ đủ, tổng trọng số là 1 và không có quan hệ bị nhân ngoài ý muốn. Đơn chưa có chiến dịch cần chính sách riêng, chẳng hạn nhóm chưa phân bổ được định nghĩa rõ; bỏ chúng khỏi phép nối sẽ làm tổng phân bổ thiếu so với tổng đơn.

## 11. Những cách sửa tạo cảm giác đúng nhưng vẫn sai

### 11.1. SUM(DISTINCT amount) không khử trùng theo đơn

```sql
SELECT SUM(DISTINCT o.amount_vnd)
FROM current_orders AS o
JOIN bridge_order_campaign AS b
    ON o.order_id = b.order_id;
```

Với dữ liệu trên, các giá trị tiền khác nhau là 100 và 60 nên kết quả là 160 VND. O01 và O02 đều hợp lệ với cùng số tiền 100; truy vấn đã gộp hai đơn chỉ vì giá trị giống nhau.

Muốn tổng một lần mỗi đơn, cần tạo hoặc giữ đúng grain đơn, rồi tổng hợp trên tập đó. Không nên dùng giá trị đo lường làm khóa khử trùng.

### 11.2. DISTINCT ở cuối không đảo ngược một phép cộng sai

Nếu tổng đã cộng số tiền bị nhân, thêm `DISTINCT` vào danh sách kết quả không phục hồi lại giá trị đúng. Cần sửa quan hệ, grain hoặc quy tắc tổng hợp trước bước tính.

### 11.3. Đếm DISTINCT một cột không sửa toàn bộ truy vấn

```sql
SELECT
    COUNT(DISTINCT o.order_id) AS order_count,
    SUM(o.amount_vnd) AS order_value_vnd
FROM current_orders AS o
JOIN bridge_order_campaign AS b
    ON o.order_id = b.order_id;
```

Kết quả là ba đơn nhưng tổng tiền 360 VND. Số đơn có vẻ đúng có thể che lỗi tổng tiền. Mỗi chỉ số phải được đánh giá theo grain và quan hệ sau nối.

## 12. Hai quan hệ một-nhiều cũng có thể tạo tích số dòng

Giả sử một đơn có hai dòng hàng và ba khoản thanh toán. Nối trực tiếp cả hai bảng chi tiết qua `order_id` có thể tạo `2 × 3 = 6` dòng cho đơn đó.

Khi muốn so sánh tổng giá trị dòng hàng và tổng thanh toán ở grain đơn, có thể tổng hợp riêng mỗi nhánh trước khi nối:

```sql
WITH item_totals AS (
    SELECT order_id, SUM(item_amount_vnd) AS item_total_vnd
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id, SUM(payment_amount_vnd) AS payment_total_vnd
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    i.item_total_vnd,
    p.payment_total_vnd
FROM current_orders AS o
LEFT JOIN item_totals AS i
    ON o.order_id = i.order_id
LEFT JOIN payment_totals AS p
    ON o.order_id = p.order_id;
```

Mỗi bảng tổng hợp có một dòng mỗi đơn nên không tạo tích giữa hai nhánh. Tuy nhiên, trước đó vẫn cần xử lý trùng, phiên bản, hủy và ý nghĩa số tiền trong từng nhánh.

Dùng `COALESCE` cho khoản thanh toán không khớp chỉ phù hợp nếu “không có bản ghi” thực sự có nghĩa là chưa thanh toán trong phạm vi dữ liệu đầy đủ. Nếu nguồn thanh toán chưa giao đủ, thay `NULL` bằng 0 sẽ che vấn đề.

## 13. Kiểm tra bảng nối và tính cộng được

Tìm quan hệ bị lặp:

```sql
SELECT
    order_id,
    campaign_id,
    COUNT(*) AS relation_count
FROM bridge_order_campaign
GROUP BY order_id, campaign_id
HAVING COUNT(*) > 1;
```

Nếu bảng lưu lịch sử hiệu lực, grain có thể bao gồm phiên bản hoặc khoảng hiệu lực. Khi đó nhiều dòng cùng cặp khóa có thể hợp lệ ở những khoảng khác nhau, nhưng cần tránh các khoảng chồng lấn ngoài quy tắc.

Kiểm tra trọng số trong phạm vi cần phân bổ:

```sql
SELECT
    order_id,
    SUM(allocation_weight) AS weight_sum
FROM bridge_order_campaign
GROUP BY order_id
HAVING SUM(allocation_weight) IS NULL
    OR ABS(SUM(allocation_weight) - 1) > 0.000001;
```

Dung sai trên là ví dụ; chọn dung sai theo kiểu số và hợp đồng. Kiểm tra tổng trọng số chưa đủ: cần kiểm tra riêng trọng số không `NULL`, nằm trong miền giá trị cho phép, khóa không rỗng, cặp quan hệ đúng grain và mọi đơn trong phạm vi đều được bao phủ. Một trọng số âm và một trọng số lớn hơn 1 vẫn có thể cộng thành 1.

Cần dùng kiểu số chính xác phù hợp cho tiền hoặc trọng số khi sản phẩm yêu cầu. Làm tròn theo từng quan hệ có thể khiến tổng sau làm tròn khác tổng gốc; phải xác định quy tắc xử lý phần chênh và không tự làm tròn ở những bước không cần thiết.

## 14. Tổ chức kiểm tra trong pipeline

| Ranh giới | Kiểm tra trọng tâm | Hướng xử lý |
| --- | --- | --- |
| Tiếp nhận | Khóa, phiên bản, cấu trúc, lần nhận lại | Giữ metadata; cách ly lỗi và xác định phạm vi thiếu |
| Chuẩn hóa | Kiểu, đơn vị, lý do NULL, mâu thuẫn cùng phiên bản | Chuẩn hóa theo hợp đồng; không tự điền giả định |
| Bảng hiện hành | Grain, duy nhất, trạng thái mới nhất, xóa | Ngăn công bố trạng thái sai hoặc điều tra ngoại lệ |
| Phép nối | Độ duy nhất bên tham chiếu, số khớp, quan hệ không khớp | Phân biệt thiếu khóa, thiếu tham chiếu và nhân quan hệ |
| Tổng hợp | Mẫu số, tính cộng được, bao phủ, trọng số | Đối soát ở cùng phạm vi và ngữ nghĩa |
| Phục vụ | Định nghĩa, phần dữ liệu chưa biết, trạng thái hoàn tất | Cung cấp metadata để người dùng hiểu giới hạn |

Số dòng tăng sau nối không luôn là lỗi; nó có thể là quan hệ hợp lệ. Điều cần kiểm tra là mức tăng có phù hợp với grain dự kiến và các chỉ số có còn được tính đúng không.

Trong dbt, các kiểm tra khóa, quan hệ và quy tắc bổ sung có thể được đặt cạnh mô hình theo khả năng môi trường. Trong Spark hoặc một pipeline SQL khác, cần đưa những điều kiện tương tự vào luồng xử lý và quan sát. DataOps giúp quản lý phiên bản, thực hiện kiểm tra trước thay đổi và ghi nhận kết quả vận hành; công cụ không thay thế việc xác định quy tắc nghiệp vụ.

## 15. Bài tập tự đánh giá

Một bảng đơn hiện hành có bốn đơn:

| Đơn | Giá trị VND |
| --- | ---: |
| T01 | 100 |
| T02 | 100 |
| T03 | NULL |
| T04 | 50 |

Quan hệ với nhãn:

| Đơn | Nhãn |
| --- | --- |
| T01 | X |
| T01 | Y |
| T02 | X |
| T03 | Y |

Hãy trả lời:

1. `COUNT(*)`, `COUNT(amount_vnd)` và `SUM(amount_vnd)` trên bảng đơn là bao nhiêu?
2. Khi nối trong với bảng nhãn, có bao nhiêu dòng? Tổng tiền đã biết sau nối là bao nhiêu?
3. Vì sao tổng sau nối không thể được dùng làm tổng của cả bốn đơn?
4. `SUM(DISTINCT amount_vnd)` sau nối trả về bao nhiêu và vì sao sai mục đích?
5. Nếu muốn phân bổ tiền theo nhãn, cần làm rõ những quy tắc nào cho T01, T03 và T04?
6. Nếu T02 có hai phiên bản cùng số phiên bản nhưng khác giá trị tiền, có nên chọn dòng nhận sau rồi tiếp tục không?

**Gợi ý tự đối chiếu:**

- Bảng đơn có bốn dòng, ba số tiền đã biết và tổng đã biết `100 + 100 + 50 = 250 VND`. Tổng giá trị đầy đủ chưa được xác định vì T03 thiếu số tiền.
- Phép nối trong tạo bốn dòng quan hệ. T01 xuất hiện hai lần, T02 một lần, T03 một lần; tổng tiền đã biết sau nối là 300 VND. T04 không có nhãn nên bị loại.
- Có cả sự nhân số tiền T01 và sự loại T04. Đây là hai tác động khác nhau; không thể chỉ nhìn chênh lệch tổng rồi kết luận nguồn nào sai.
- `SUM(DISTINCT amount_vnd)` sau nối chỉ cộng giá trị 100 một lần, trả 100 VND. Nó gộp tiền bằng nhau của những đơn khác nhau và vẫn không khôi phục T04.
- Cần quy tắc chia trọng số cho T01, chính sách về tiền thiếu của T03 và phạm vi hoặc nhóm chưa phân bổ cho T04. Trọng số không làm cho số tiền chưa biết trở thành đã biết.
- Cùng khóa và phiên bản nhưng khác nội dung là mâu thuẫn cần được kiểm tra theo hợp đồng. Thời điểm nhận sau chỉ xác định lần nhận, không tự chứng minh nội dung đúng.
