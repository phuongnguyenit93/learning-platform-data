# Phát hiện khóa ứng viên và phụ thuộc giữa các cột

> **Chương:** Khảo sát dữ liệu  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Dùng **data profiling** để đề xuất và kiểm chứng khóa ứng viên (*candidate keys*), phụ thuộc hàm (*functional dependencies*) và một số quan hệ giữa các cột; chuyển phát hiện thành quy tắc chất lượng có thể vận hành bằng SQL/Java.

## 1. Vì sao phải khảo sát khóa và phụ thuộc?

Khi nhận một bảng dữ liệu mới, đội phát triển thường biết kiểu cột nhưng chưa chắc biết **một dòng đại diện cho điều gì**. Cột tên `id` chưa chắc duy nhất, còn tổ hợp hai cột tưởng như khóa có thể lặp khi hệ thống gửi lại dữ liệu hoặc khi thao tác `JOIN` nhân bản dòng.

Ba câu hỏi cần trả lời sớm:

1. **Có thể nhận diện chính xác một bản ghi bằng cột hoặc tổ hợp cột nào?** Đây là bài toán khảo sát khóa ứng viên.
2. **Khi biết giá trị một số cột, giá trị của cột khác có bắt buộc được xác định duy nhất không?** Đây là bài toán phụ thuộc hàm.
3. **Các quan hệ được quan sát có phải quy tắc nghiệp vụ thật, hay chỉ tình cờ đúng trong mẫu hiện có?** Đây là bước xác nhận ngữ nghĩa và phạm vi áp dụng.

Trong DATA_QUALITY, kết quả này hỗ trợ các chiều chất lượng:

| Chiều chất lượng | Vai trò của khảo sát |
| --- | --- |
| **Duy nhất (uniqueness)** | Tìm khóa đơn/khóa ghép và phát hiện giá trị khóa lặp. |
| **Đầy đủ (completeness)** | Xác định thành phần khóa bắt buộc, các giá trị rỗng hoặc không hợp lệ. |
| **Nhất quán (consistency)** | Kiểm tra cùng giá trị xác định có đang ánh xạ đến nhiều giá trị phụ thuộc mâu thuẫn không. |
| **Hợp lệ (validity)** | Kiểm tra định dạng, miền giá trị, phạm vi khóa và quy tắc tham chiếu. |
| **Chính xác (accuracy)** | Dùng quan hệ đã xác nhận để tìm nghi vấn, nhưng cần nguồn chuẩn để chứng minh giá trị đúng/sai. |
| **Kịp thời (timeliness)** | Xét thời điểm và phiên bản bản ghi khi kiểm khóa, quan hệ và biến động theo từng đợt dữ liệu. |

Điểm mấu chốt: **phát hiện thống kê không tự động trở thành ràng buộc nghiệp vụ**. Một mẫu dữ liệu chưa có phản ví dụ chỉ cho thấy quan hệ **chưa bị bác bỏ trong phạm vi đã quan sát**.

## 2. Bộ dữ liệu xuyên suốt: dòng hàng trong đơn hàng

Giả sử bảng staging `stg_order_lines` lưu **mỗi dòng hàng hiện tại của một đơn**, với các cột:

| Cột | Ý nghĩa dự kiến |
| --- | --- |
| `order_id` | Mã đơn hàng trong hệ thống bán hàng nguồn. |
| `line_no` | Số thứ tự dòng hàng **trong phạm vi một đơn**. |
| `customer_id` | Mã khách hàng của đơn, có thể thiếu theo một chính sách được xác nhận. |
| `currency_code` | Đồng tiền áp dụng cho đơn. |
| `product_id` | Mã sản phẩm của dòng hàng. |
| `quantity` | Số lượng ở dòng hàng. |
| `unit_price_minor` | Đơn giá tính bằng đơn vị tiền nhỏ nhất của `currency_code`. |
| `updated_at` | Thời điểm bản ghi được cập nhật tại hệ thống nguồn. |
| `ingested_at` | Thời điểm hệ thống nhận bản ghi vào pipeline. |

Ngữ cảnh bài học giả định: bảng sau chuẩn hóa là **snapshot** (mỗi dòng hàng hiện tại chỉ xuất hiện một lần), một đơn có thể có nhiều dòng hàng; mỗi đơn gắn với một khách hàng và một đồng tiền trong cùng phạm vi phiên bản nguồn.

Mẫu khảo sát giả định:

| Dòng | `order_id` | `line_no` | `customer_id` | `currency_code` | `product_id` |
| ---: | --- | ---: | --- | --- | --- |
| 1 | O100 | 1 | C01 | VND | P10 |
| 2 | O100 | 2 | C01 | VND | P11 |
| 3 | O101 | 1 | C02 | VND | P12 |
| 4 | O101 | 1 | C02 | VND | P12 |
| 5 | O102 | 1 | C03 | USD | P13 |
| 6 | O102 | 2 | C99 | USD | P14 |
| 7 | O103 | 1 | `NULL` | VND | P15 |

Ở đây, dòng 3–4 trùng `(order_id, line_no)`, còn O102 có hai `customer_id` khác nhau. Đó là **dấu hiệu** vi phạm hai giả thuyết:

- `(order_id, line_no)` có thể là **khóa ứng viên dự kiến**, nhưng mẫu hiện tại **không thỏa** vì trùng O101–1.
- `order_id → customer_id` có thể là **phụ thuộc hàm nghiệp vụ**, nhưng O102 là **phản ví dụ** nếu bảng thực sự có grain và phạm vi như đã chốt.

Riêng O103 có `customer_id = NULL`: phải kiểm quy định khách vãng lai/khách chưa xác định trước khi kết luận là lỗi đầy đủ. Không được gộp mọi dòng rỗng vào nhóm vi phạm phụ thuộc hàm.

## 3. Khóa ứng viên là gì?

Gọi `R` là tập các dòng của một quan hệ, `K` là tập một hoặc nhiều cột. Về mặt lý thuyết, `K` là **khóa ứng viên** khi:

1. **Duy nhất:** Không có hai dòng khác nhau trong quan hệ có cùng bộ giá trị `K`.
2. **Tối thiểu:** Bỏ bất kỳ cột nào khỏi `K` đều làm mất tính duy nhất.

Trong hệ thống dữ liệu thực tế, còn phải xác định **thành phần khóa bắt buộc** và cách chuẩn hóa giá trị rỗng. Một cột có `NULL` không nên được xem là khóa đáng tin của bản ghi trong pipeline nếu không có chính sách nhận diện đặc biệt được thiết kế rõ.

### 3.1. Phân biệt các khái niệm gần nhau

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Candidate key (khóa ứng viên)** | Tập cột tối thiểu, có khả năng nhận diện một dòng theo mô hình nghiệp vụ. | `(order_id, line_no)` của dòng hàng sau khi xử lý trùng. |
| **Primary key (khóa chính)** | Một khóa ứng viên được chọn làm khóa chính trong thiết kế quan hệ. | Chọn `(order_id, line_no)` để khai báo `PRIMARY KEY`. |
| **Alternate key (khóa thay thế)** | Khóa ứng viên khác không được chọn làm khóa chính. | `line_item_uuid` nếu được hệ thống nguồn cấp duy nhất và ổn định. |
| **Superkey (siêu khóa)** | Tập cột đủ để nhận diện dòng, có thể chứa cột thừa. | `(order_id, line_no, product_id)` nếu cặp đầu đã là khóa. |
| **Surrogate key (khóa kỹ thuật)** | Mã định danh tạo thêm, thường không mang ý nghĩa nghiệp vụ. | `row_sk` được cấp khi nạp vào kho dữ liệu. |
| **Business/natural key (khóa nghiệp vụ)** | Mã hoặc tổ hợp mã được định nghĩa trong nghiệp vụ. | `(source_system, order_id, line_no)` nếu nhiều nguồn có cùng mã đơn. |

Khóa kỹ thuật `row_sk` không tự bảo đảm dữ liệu không chứa hai lần cùng dòng hàng nghiệp vụ: hai bản sao được cấp hai `row_sk` khác nhau vẫn có thể **trùng theo business key**.

### 3.2. Khóa phụ thuộc grain và phạm vi

Trước khi đánh giá tính duy nhất, cần chốt:

- **Grain:** một dòng hàng hiện tại, một sự kiện thay đổi, một bản ghi CDC hay một dòng hàng theo từng ngày?
- **Phạm vi:** mã đơn có duy nhất toàn doanh nghiệp hay chỉ trong `source_system`, `tenant_id` hoặc `store_id`?
- **Thời gian:** dữ liệu là snapshot hay lịch sử nhiều phiên bản? Nếu là lịch sử SCD2, cùng mã nghiệp vụ có thể xuất hiện ở nhiều khoảng hiệu lực.
- **Quy ước rỗng:** `NULL`, chuỗi rỗng, chuỗi chỉ chứa khoảng trắng, mã `UNKNOWN` có nghĩa giống nhau hay không?
- **Quy ước chuẩn hóa:** chữ hoa/thường, khoảng trắng, dấu Unicode, tiền tố và định dạng số có được coi là khác khóa?

Ví dụ trong bảng sự kiện `order_line_events`, cặp `(order_id, line_no)` **không duy nhất** vì mỗi lần cập nhật có một sự kiện mới. Có thể cần `event_id` hoặc `(order_id, line_no, event_version)`; tuy nhiên tính đúng của `event_version` cũng phải được kiểm chứng.

## 4. Khảo sát khóa bằng SQL

Các truy vấn sau minh họa **PostgreSQL**. Giả định dữ liệu đã được đọc vào `stg_order_lines`, `order_id` kiểu text và `line_no` kiểu integer. Trong pipeline thực tế cần thay tên bảng, cột, chuẩn hóa và phạm vi lọc đúng hợp đồng nguồn.

### 4.1. Profiling nhanh: quy mô, giá trị rỗng và độ phân biệt

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE line_no IS NULL OR line_no <= 0
    ) AS invalid_line_no_rows,
    COUNT(DISTINCT order_id) AS distinct_non_null_order_ids,
    COUNT(DISTINCT line_no) AS distinct_non_null_line_nos
FROM stg_order_lines;
```

`COUNT(DISTINCT c)` trong PostgreSQL **bỏ qua `NULL`**, nên phải báo số `NULL` riêng. Tỷ lệ `COUNT(DISTINCT c) / COUNT(*)` chỉ giúp **xếp hạng cột đáng khảo sát**, không khẳng định khóa hợp lệ: cột có nhiều giá trị khác nhau vẫn có thể trùng ở một số dòng hoặc thiếu dữ liệu.

Ví dụ `order_id` được lặp lại ở nhiều dòng hàng nên khó là khóa của bảng này, trong khi `line_no` chỉ đánh số 1, 2, 3 trong từng đơn và cũng không thể là khóa một mình.

### 4.2. Tìm giá trị trùng ở khóa đơn

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM stg_order_lines
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

Truy vấn này trả các `order_id` xuất hiện nhiều lần, **không mặc định đó là lỗi**. Trong bảng dòng hàng, một đơn có nhiều sản phẩm là chuyện bình thường; đây là bằng chứng **`order_id` không thể là khóa đơn của dòng hàng**.

### 4.3. Kiểm tra cặp khóa `(order_id, line_no)`

```sql
SELECT order_id, line_no, COUNT(*) AS occurrences
FROM stg_order_lines
WHERE order_id IS NOT NULL
  AND BTRIM(order_id) <> ''
  AND line_no IS NOT NULL
GROUP BY order_id, line_no
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id, line_no;
```

Nếu có kết quả, giả thuyết khóa ghép **bị bác bỏ trên tập dữ liệu đang xét**. Nếu không có kết quả, vẫn phải kiểm riêng các dòng **thiếu thành phần khóa**, kiểm tính duy nhất trên **toàn phạm vi cần bảo đảm** và xác nhận ngữ nghĩa với chủ sở hữu nghiệp vụ.

Truy vấn tổng hợp cho một batch/snapshot:

```sql
WITH missing AS (
    SELECT COUNT(*) AS missing_key_rows
    FROM stg_order_lines
    WHERE order_id IS NULL
       OR BTRIM(order_id) = ''
       OR line_no IS NULL
       OR line_no <= 0
),
valid_key_groups AS (
    SELECT order_id, line_no, COUNT(*) AS occurrences
    FROM stg_order_lines
    WHERE order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
      AND line_no IS NOT NULL
      AND line_no > 0
    GROUP BY order_id, line_no
),
duplicate_summary AS (
    SELECT
        COALESCE(
            SUM(occurrences - 1) FILTER (WHERE occurrences > 1),
            0
        ) AS duplicate_extra_rows,
        COUNT(*) FILTER (WHERE occurrences > 1)
            AS duplicate_key_groups
    FROM valid_key_groups
)
SELECT
    (SELECT COUNT(*) FROM stg_order_lines) AS total_rows,
    missing.missing_key_rows,
    duplicate_summary.duplicate_key_groups,
    duplicate_summary.duplicate_extra_rows
FROM missing CROSS JOIN duplicate_summary;
```

Ở đây `duplicate_extra_rows` là **số dòng dư** so với chính sách giữ một dòng cho mỗi khóa trong tập có khóa hợp lệ: nhóm trùng 3 dòng đóng góp 2 dòng dư. `duplicate_key_groups` là **số giá trị khóa bị trùng**, khác với số dòng dư. Đây là những mẫu số khác nhau, cần ghi rõ trước khi tính tỷ lệ lỗi.

### 4.4. Kiểm tra tính tối thiểu của khóa

Với cặp `(order_id, line_no)`, cần chứng minh trên dữ liệu khảo sát:

- `order_id` **một mình không duy nhất** (một đơn có nhiều dòng).
- `line_no` **một mình không duy nhất** (nhiều đơn có dòng số 1).
- Cặp `(order_id, line_no)` **duy nhất và đầy đủ** sau khi giải quyết dữ liệu sai.

Nếu một cột đơn đã duy nhất, thêm cột khác chỉ tạo ra **siêu khóa**, không còn tối thiểu. Với ba cột hoặc nhiều hơn, phải kiểm các tập con thích hợp; việc bỏ một cột rồi thấy trùng là bằng chứng cho tính tối thiểu **trên dữ liệu hiện tại**, chưa thay cho đặc tả nghiệp vụ.

Không được khẳng định `(order_id, line_no)` là khóa thực tế **ngay trong mẫu 7 dòng** vì O101–1 đang trùng. Đầu ra đúng lúc này là: **khóa ứng viên theo thiết kế nghiệp vụ, vi phạm thực tế cần điều tra**.

### 4.5. Khóa có điều kiện và khóa theo phiên bản

Có trường hợp yêu cầu chỉ áp dụng cho tập con, ví dụ mỗi sản phẩm chỉ có một giá đang hiệu lực trong một cửa hàng:

```sql
SELECT store_id, product_id, COUNT(*) AS active_versions
FROM product_prices
WHERE is_current IS TRUE
GROUP BY store_id, product_id
HAVING COUNT(*) > 1;
```

Đây là kiểm tra **tính duy nhất có điều kiện** trên `is_current = true`, không có nghĩa `(store_id, product_id)` là khóa của **toàn bộ lịch sử giá**. Tùy nền tảng và định nghĩa, có thể triển khai unique index theo điều kiện hoặc kiểm khoảng hiệu lực không chồng lấn. Khi áp dụng vào hệ thống thật, phải kiểm cả cột rỗng và quy tắc nhiều tenant/nguồn.

## 5. Phụ thuộc hàm giữa các cột

### 5.1. Định nghĩa và cách đọc

Với tập cột `X` và `Y` trong cùng một quan hệ, ký hiệu:

\[
X \rightarrow Y
\]

được đọc là **“X xác định Y”** (*X functionally determines Y*): với **mọi cặp dòng** có cùng giá trị X, chúng phải có cùng giá trị Y. Trong mô hình quan hệ lý thuyết, định nghĩa áp dụng cho các giá trị của quan hệ; trong dữ liệu thực có `NULL`, cần công bố rõ chính sách so sánh hoặc tách trường hợp chưa biết khỏi mâu thuẫn đã xác nhận.

Các giả thuyết trong bảng dòng hàng:

- `(order_id, line_no) → product_id, quantity, unit_price_minor`: khi cặp này xác định một dòng duy nhất, về mặt logic nó xác định toàn bộ các cột khác trong cùng snapshot.
- `order_id → customer_id`: nếu theo mô hình nghiệp vụ, một đơn chỉ thuộc một khách hàng trong phiên bản đang xét.
- `order_id → currency_code`: nếu mỗi đơn chỉ được dùng một đồng tiền.
- **Không suy ra** `product_id → unit_price_minor`: cùng sản phẩm có thể có nhiều giá theo thời gian, thị trường, khách hàng hay chương trình khuyến mại.

Một quan hệ `X → Y` **không đồng nghĩa** `Y → X`. Ví dụ nhiều đơn hàng có cùng `customer_id`, nên `customer_id` không xác định duy nhất `order_id`.

### 5.2. Trường hợp không phải phụ thuộc hàm

| Hiện tượng quan sát | Vì sao chưa đủ? |
| --- | --- |
| Hai cột số có tương quan cao | Tương quan đo quan hệ thống kê, không bảo đảm **mỗi giá trị X chỉ có một Y**. |
| 95% đơn có cùng `currency_code` theo quốc gia | Một quốc gia có thể giao dịch nhiều đồng tiền; tỷ lệ cao không thiết lập quy tắc tuyệt đối. |
| `product_id` đi cùng một tên sản phẩm trong tháng này | Tên có thể đổi, có phiên bản/ngôn ngữ; phải xác nhận phạm vi thời gian và locale. |
| Cột X có giá trị duy nhất trong mẫu 100 dòng | Khi mọi X chỉ xuất hiện một lần, `X → Y` đúng **một cách hình thức trên mẫu** với mọi Y; gần như chưa chứng minh ngữ nghĩa X → Y. |
| Bảng lịch sử có `order_id` và nhiều `status` | Có thể phù hợp mô hình sự kiện; muốn kiểm trạng thái hiện tại phải xác định phiên bản/mốc thời gian. |

**Nguy cơ lớn của phát hiện tự động:** Thuật toán có thể trả hàng nghìn phụ thuộc hàm đúng ngẫu nhiên, do khóa kỹ thuật, cột gần duy nhất, mẫu nhỏ hoặc thiếu sự đa dạng. Vì vậy cần xếp hạng kết quả theo mức hỗ trợ, độ tin cậy, phạm vi và tính hợp lý nghiệp vụ.

## 6. Phát hiện vi phạm phụ thuộc hàm bằng SQL

Giả thuyết cần kiểm: `order_id → customer_id` trong snapshot đã chốt grain. Nếu cùng một đơn có hai **mã khách xác định khác nhau**, có bằng chứng mâu thuẫn.

### 6.1. Đếm số giá trị Y khác nhau theo X

```sql
SELECT
    order_id,
    COUNT(*) AS rows_in_order,
    COUNT(DISTINCT customer_id) AS known_customer_variants,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) AS missing_customer_rows
FROM stg_order_lines
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(DISTINCT customer_id) > 1
    OR COUNT(*) FILTER (
        WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
    ) > 0
ORDER BY order_id;
```

Truy vấn đưa ra **hai loại bằng chứng cần tách biệt**:

- `known_customer_variants > 1`: có ít nhất hai giá trị `customer_id` **khác nhau và không NULL**, là phản ví dụ cho phụ thuộc hàm nếu đã chuẩn hóa giá trị và mô hình đã được xác nhận.
- `missing_customer_rows > 0`: có giá trị thiếu, cần kiểm **completeness** và chính sách khách vãng lai; bản thân thiếu thông tin chưa chứng minh có hai khách hàng khác nhau.

Lưu ý: `COUNT(DISTINCT customer_id)` đếm chuỗi rỗng như một giá trị nếu nó hiện diện; trong môi trường thực nên chuẩn hóa chuỗi rỗng về `NULL` hoặc chỉ đếm `NULLIF(BTRIM(customer_id), '')` theo hợp đồng. Truy vấn dưới đây minh họa cách chuẩn hóa **ngay khi khảo sát** để tránh kết luận sai:

```sql
WITH normalized AS (
    SELECT
        NULLIF(BTRIM(order_id), '') AS order_key,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM stg_order_lines
)
SELECT
    order_key,
    COUNT(DISTINCT customer_key) AS known_customer_variants,
    COUNT(*) FILTER (WHERE customer_key IS NULL) AS unknown_customer_rows
FROM normalized
WHERE order_key IS NOT NULL
GROUP BY order_key
HAVING COUNT(DISTINCT customer_key) > 1
ORDER BY order_key;
```

Trường hợp `customer_id` phân biệt chữ hoa/thường, thao tác `BTRIM` chưa đủ để chuẩn hóa. Chỉ nên dùng `UPPER` hoặc chuẩn hóa khác khi ngữ nghĩa mã cho phép; nếu không, thao tác đó có thể gộp nhầm hai khóa thực sự khác nhau.

### 6.2. Kiểm nhiều phụ thuộc theo một khóa

```sql
SELECT
    order_id,
    COUNT(DISTINCT NULLIF(BTRIM(customer_id), ''))
        AS distinct_known_customers,
    COUNT(DISTINCT NULLIF(BTRIM(currency_code), ''))
        AS distinct_known_currencies
FROM stg_order_lines
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
GROUP BY order_id
HAVING COUNT(DISTINCT NULLIF(BTRIM(customer_id), '')) > 1
    OR COUNT(DISTINCT NULLIF(BTRIM(currency_code), '')) > 1;
```

Nếu `currency_code` không nhất quán giữa các dòng của cùng đơn, cần tìm nguồn phát sinh: sai ánh xạ, đơn dùng nhiều loại tiền, lỗi hợp nhất nguồn hoặc định nghĩa sai rằng mỗi đơn chỉ có một đồng tiền. Truy vấn cho biết **đơn nào cần điều tra**, không thể tự quyết định nguồn nào là đúng.

### 6.3. Ước lượng mức độ vi phạm theo những giá trị đã biết

Để ưu tiên sửa, có thể tính **số nhóm X có nhiều Y** và **số dòng nằm ngoài giá trị Y phổ biến nhất**. Đoạn sau chỉ xét các mã khách không rỗng, mỗi dòng được tính một lần trong tập đầu vào:

```sql
WITH observed_pairs AS (
    SELECT
        NULLIF(BTRIM(order_id), '') AS order_key,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM stg_order_lines
),
frequencies AS (
    SELECT order_key, customer_key, COUNT(*) AS rows_for_pair
    FROM observed_pairs
    WHERE order_key IS NOT NULL AND customer_key IS NOT NULL
    GROUP BY order_key, customer_key
),
per_order AS (
    SELECT
        order_key,
        SUM(rows_for_pair) AS known_rows,
        MAX(rows_for_pair) AS majority_rows,
        COUNT(*) AS customer_variants
    FROM frequencies
    GROUP BY order_key
)
SELECT
    COUNT(*) AS orders_with_known_customer,
    COUNT(*) FILTER (WHERE customer_variants > 1)
        AS conflicting_orders,
    COALESCE(SUM(known_rows - majority_rows), 0)
        AS minority_rows,
    ROUND(
        COALESCE(SUM(known_rows - majority_rows), 0)::numeric
        / NULLIF(COALESCE(SUM(known_rows), 0), 0),
        4
    ) AS minority_row_share
FROM per_order;
```

Nếu một đơn có các giá trị khách `C01, C01, C99`, số dòng “thiểu số” là 1. **Tuy nhiên, giá trị xuất hiện nhiều nhất chưa chắc đúng**. Chỉ số `minority_row_share` giúp sắp xếp mức độ bất thường, **không** cho phép tự sửa `C99` thành `C01` hoặc gọi đó là “tỷ lệ lỗi chính xác” khi chưa có nguồn chuẩn.

Nếu `orders_with_known_customer = 0`, tỷ lệ trả `NULL`; cần xử lý tình huống tập dữ liệu rỗng/không có mẫu số. Cũng phải báo riêng **số dòng thiếu `customer_id`** vì chúng đã bị loại khỏi thống kê quan hệ này.

### 6.4. Kiểm phụ thuộc hàm ở phạm vi có điều kiện

Một phụ thuộc có thể chỉ đúng trong một lát cắt. Ví dụ `product_id → product_name` chỉ được kỳ vọng trong cùng `language_code` và `effective_date` của danh mục. Khi đó, ứng viên quan hệ hợp lý hơn là:

```text
(product_id, language_code, effective_version) -> product_name
```

Không nên phát hiện trên bản ghi theo ngày rồi biến quan hệ thành quy tắc áp dụng vĩnh viễn. Các chiều `tenant_id`, thị trường, nguồn, loại đơn và phiên bản là **thành phần ngữ cảnh**, đôi khi cần thêm vào vế trái của phụ thuộc.

## 7. Các dạng phụ thuộc khác đáng khảo sát

### 7.1. Phụ thuộc bao hàm (*inclusion dependency*) và khóa ngoại

Một quan hệ liên bảng thường gặp:

```text
order_lines.order_id ⊆ orders.order_id
```

Nghĩa là mỗi `order_id` có trong tập dòng hàng phải tồn tại trong tập đơn hàng cùng phạm vi. Đây là **phụ thuộc bao hàm**, liên quan đến tham chiếu/khóa ngoại; nó **khác** phụ thuộc hàm `X → Y` trong một bảng.

```sql
SELECT
    l.order_id,
    COUNT(*) AS orphan_line_rows
FROM stg_order_lines AS l
WHERE l.order_id IS NOT NULL
  AND BTRIM(l.order_id) <> ''
  AND NOT EXISTS (
      SELECT 1
      FROM orders_snapshot AS o
      WHERE o.order_id = l.order_id
  )
GROUP BY l.order_id
ORDER BY orphan_line_rows DESC, l.order_id;
```

Trước khi báo lỗi “dòng hàng không có đơn cha”, phải xét **độ trễ tải bảng cha**, phạm vi tenant/nguồn, xóa mềm và mốc snapshot. Nếu đơn cha chưa đến do pipeline chậm, đây có thể là trạng thái chưa xác định trong thời gian chờ hoặc lỗi kịp thời; không mặc định dòng hàng sai thực tế.

### 7.2. Ràng buộc điều kiện giữa các cột

Ví dụ, “đơn `PAID` phải có `paid_at`” là quy tắc nghiệp vụ liên cột:

```sql
SELECT order_id
FROM orders_snapshot
WHERE status = 'PAID'
  AND paid_at IS NULL;
```

Quy tắc này là **điều kiện logic/quality rule**, không nên gọi là phụ thuộc hàm chỉ vì nó dùng hai cột. Nếu nguồn còn độ trễ làm giàu, cần đánh giá cùng watermark và hợp đồng để xác định có vi phạm tại thời điểm kiểm hay chưa.

### 7.3. Tương quan và quan hệ số học

Khảo sát hệ số tương quan `quantity` và `line_amount_minor`, hay kiểm `line_amount_minor = quantity * unit_price_minor - discount_minor`, có thể phát hiện bất thường tính toán. Chúng khác với phụ thuộc hàm theo nghĩa “cùng X luôn có cùng Y”. Khi triển khai phép đối soát số tiền, cần xét thuế, làm tròn, đơn vị tiền và chính sách chiết khấu đã thống nhất.

## 8. Quy trình tự động phát hiện khóa và phụ thuộc

Khi có hàng chục hoặc hàng trăm cột, thử mọi tổ hợp là tốn kém. Với `n` cột, có tới `2^n - 1` tập cột không rỗng; kiểm mọi phụ thuộc có thể còn lớn hơn nhiều. Một quy trình có kiểm soát nên:

1. **Chốt phạm vi dữ liệu.** Chọn bảng, partition, tenant, snapshot hay lịch sử; ghi `dataset_version`, thời điểm khảo sát và số dòng.
2. **Profiling cột đơn.** Kiểm kiểu, tỷ lệ rỗng, phân phối, cardinality, số giá trị khác nhau và giá trị thường gặp; tách cột kỹ thuật, cột đo lường, cột định danh.
3. **Đề xuất khóa đơn.** Ưu tiên cột `id`, UUID, mã nghiệp vụ có tỷ lệ khác nhau cao và rỗng thấp; kiểm **trùng thực tế**, không dựa trên tỷ lệ gần 100% để khẳng định.
4. **Mở rộng có chọn lọc sang khóa ghép.** Chỉ thêm cột khi tổ hợp có ý nghĩa trong grain/nguồn; dừng mở rộng một tập đã duy nhất khi tìm **khóa tối thiểu**, vì mọi tập siêu lớn hơn chỉ là siêu khóa.
5. **Khám phá phụ thuộc hàm từ cột được xác nhận có ý nghĩa.** Với `X`, nhóm theo `X`, đo số giá trị `Y` khác nhau và số lần `X` lặp đủ để kiểm quan hệ; xem riêng `NULL`.
6. **Xếp hạng và xác minh nghiệp vụ.** Ưu tiên phụ thuộc dễ giải thích, nhiều nhóm `X` lặp, phạm vi bao phủ tốt, ổn định qua nhiều đợt và có chủ sở hữu xác nhận.
7. **Chuyển thành rule và đo theo thời gian.** Gắn mã quy tắc, ngữ cảnh áp dụng, phạm vi, ngưỡng, phiên bản, chủ sở hữu, cách xử lý vi phạm; giám sát các chỉ số sau mỗi lần tải.

```mermaid
flowchart TD
    A["Chốt grain, phạm vi, thời điểm"] --> B["Profiling null / cardinality / phân phối"]
    B --> C["Sinh giả thuyết khóa và phụ thuộc"]
    C --> D["Kiểm phản ví dụ trên dữ liệu đầy đủ"]
    D --> E{"Có bằng chứng vi phạm?"}
    E -->|Có| F["Ghi nhóm/bản ghi vi phạm và điều tra"]
    E -->|Chưa| G["Xác minh ngữ nghĩa với chủ sở hữu"]
    F --> G
    G --> H{"Quy tắc được xác nhận?"}
    H -->|Có| I["Định nghĩa test, metric, SLA và xử lý"]
    H -->|Không/chưa đủ| J["Giữ giả thuyết, thu thập thêm bằng chứng"]
    I --> K["Kiểm tra theo batch/partition và giám sát drift"]
    K --> B
```

### 8.1. Dùng dữ liệu mẫu thế nào cho đúng?

- Lấy mẫu có phân tầng theo **nguồn, thời gian, khách hàng, trạng thái và partition** để tránh bỏ sót góc dữ liệu; phải biết có bao nhiêu bản ghi chưa được khảo sát.
- Có thể dùng ước lượng cardinality hoặc thuật toán gần đúng để **ưu tiên** cột khóa, nhưng **xác nhận ràng buộc khóa** cần kiểm chính xác trên phạm vi yêu cầu.
- Kết quả “không có vi phạm” trên mẫu 10.000 dòng **không đủ để cam kết** không có vi phạm trên 100 triệu dòng; một giá trị trùng ở phần chưa lấy mẫu là phản ví dụ.
- Với phụ thuộc hàm, báo cả số nhóm vế trái có **từ hai dòng trở lên**. Nếu mọi `X` chỉ có một dòng, việc đếm 0 vi phạm gần như không có giá trị xác minh ngữ nghĩa.
- Khi phát hiện đột biến theo ngày, kiểm thay đổi schema, phiên bản nguồn, phương án ingest, late arrivals và hiệu ứng đổi grain trước khi kết luận quy tắc nghiệp vụ thay đổi.

### 8.2. Mức hỗ trợ cho một phụ thuộc hàm

Một báo cáo hữu ích cho `order_id → customer_id` có thể có:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `evaluated_rows` | Số dòng nằm trong phạm vi kiểm. |
| `known_value_rows` | Số dòng có cả khóa `order_id` và giá trị `customer_id` xác định. |
| `repeated_order_groups` | Số `order_id` có từ 2 dòng có giá trị khách xác định trở lên. |
| `conflicting_order_groups` | Số nhóm `order_id` có trên 1 giá trị khách khác nhau. |
| `missing_customer_rows` | Số dòng thiếu mã khách cần đánh giá riêng theo chính sách. |
| `minority_row_share` | Phần dòng nằm ngoài giá trị Y phổ biến nhất; thước đo mức khác biệt, không phải accuracy. |

Không có một ngưỡng “confidence > 99%” nào tự biến quan hệ quan sát thành phụ thuộc hàm bắt buộc. Một **phụ thuộc hàm tuyệt đối** bị bác bỏ nếu có một phản ví dụ hợp lệ trong phạm vi quan hệ; các “phụ thuộc gần đúng” (*approximate FDs*) là **mô hình phân tích riêng**, phải định nghĩa rõ dung sai và lý do chấp nhận sai lệch.

## 9. Java 17: kiểm khóa và phụ thuộc trong một batch

SQL thích hợp cho kiểm trên kho dữ liệu. Khi nhận một batch vừa phải qua Java, có thể gom giá trị khóa và phụ thuộc để phát hiện sớm. Đoạn dưới dùng `record` và bộ sưu tập chuẩn của **Java 17**:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class OrderLineProfiler {
    record Line(String orderId, Integer lineNo, String customerId) {}
    record BusinessKey(String orderId, Integer lineNo) {}

    static List<String> profile(List<Line> rows) {
        List<String> findings = new ArrayList<>();
        Map<BusinessKey, Integer> keyOccurrences = new HashMap<>();
        Map<String, Set<String>> customersByOrder = new HashMap<>();
        int missingCustomerRows = 0;

        for (int i = 0; i < rows.size(); i++) {
            Line line = rows.get(i);
            String orderId = normalize(line.orderId());
            String customerId = normalize(line.customerId());

            if (orderId == null || line.lineNo() == null
                    || line.lineNo() <= 0) {
                findings.add("INVALID_KEY row=" + i);
                continue;
            }

            BusinessKey key = new BusinessKey(orderId, line.lineNo());
            keyOccurrences.merge(key, 1, Integer::sum);

            if (customerId == null) {
                missingCustomerRows++;
            } else {
                customersByOrder
                    .computeIfAbsent(orderId, ignored -> new HashSet<>())
                    .add(customerId);
            }
        }

        keyOccurrences.forEach((key, occurrences) -> {
            if (occurrences > 1) {
                findings.add("DUPLICATE_KEY " + key
                    + " occurrences=" + occurrences);
            }
        });
        customersByOrder.forEach((orderId, customers) -> {
            if (customers.size() > 1) {
                findings.add("FD_CONFLICT order_id=" + orderId
                    + " known_customer_variants=" + customers.size());
            }
        });
        findings.add("MISSING_CUSTOMER_ROWS=" + missingCustomerRows);
        return findings;
    }

    private static String normalize(String value) {
        if (value == null) return null;
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
```

Đây là **ví dụ profiling trong một batch**, không phải bộ kiểm chất lượng hoàn chỉnh:

- Các dòng **thiếu khóa** được ghi thành `INVALID_KEY`, rồi bỏ qua khỏi thống kê khóa/FD. Trong hệ thống thật nên lưu riêng số lượng và nguyên nhân bị loại để không làm lệch mẫu số.
- `FD_CONFLICT` chỉ báo có **nhiều mã khách xác định** trên cùng đơn, không tự lựa chọn mã nào đúng. Trường hợp thiếu `customer_id` phải kiểm điều kiện khách vãng lai riêng.
- Nếu cùng business key nằm ở **hai batch khác nhau**, kiểm tra từng batch độc lập sẽ không phát hiện trùng xuyên batch. Cần kiểm trạng thái bảng đích, khóa unique hoặc idempotent `upsert` trên toàn phạm vi.
- `HashMap` và `HashSet` giữ dữ liệu trong bộ nhớ, không phù hợp trực tiếp với hàng trăm triệu dòng. Với khối lượng lớn, ưu tiên thực thi SQL phân tán, chỉ mục duy nhất, cơ chế streaming/state store hoặc thuật toán profiling phù hợp.
- Quy tắc chuẩn hóa (`trim`, chữ hoa/thường) phải khớp hợp đồng. `String.trim()` không xử lý mọi dạng khoảng trắng Unicode; không đồng nhất các mã nếu hệ thống nguồn xem chúng khác nhau.

## 10. Đọc kết quả để xử lý đúng nguyên nhân

| Phát hiện | Các khả năng cần kiểm | Hướng xử lý |
| --- | --- | --- |
| Trùng `(order_id, line_no)` trong snapshot | Replay batch, nạp lại không idempotent, `JOIN` 1-nhiều, sai mapping khóa, dữ liệu nguồn trùng | Kiểm nguồn, `run_id`, lịch sử ingest, thứ tự bản ghi và chiến lược upsert; cách ly hoặc xử lý lại theo chính sách. |
| `order_id` không duy nhất | Bảng đúng là dòng hàng có nhiều sản phẩm; hoặc sai grain | Kiểm grain trước; không gắn nhãn lỗi chỉ từ trùng `order_id`. |
| Một `order_id` có nhiều `customer_id` | Sai phép nối, gộp nhiều tenant, thay đổi khách theo lịch sử, mã nguồn không ổn định, dữ liệu sai | Phân vùng theo tenant/version/as-of; đối soát nguồn chuẩn, xác nhận FD và sửa logic. |
| Nhiều `customer_id` rỗng | Khách vãng lai, luồng chưa làm giàu, lỗi đồng bộ | Phân loại theo chính sách; báo riêng lỗi completeness và trường hợp chưa xác định. |
| `product_id → product_name` bị phá | Đổi tên, dịch ngôn ngữ, dữ liệu lịch sử, nhập liệu sai | Thêm `language_code` và phiên bản vào ngữ cảnh hoặc sửa nguồn nếu thực sự sai. |
| Dòng hàng không có đơn cha | Bảng cha đến muộn, xóa dữ liệu, sai nguồn/tenant, khóa bị hỏng | So watermark, lịch ingest, nguồn chuẩn; kiểm lại sau thời gian chờ trước khi kết luận. |
| Số khóa khác nhau giảm mạnh theo ngày | Thiếu batch, đổi grain, thay đổi mức độ hoạt động kinh doanh | Đối chiếu lịch chạy, nguồn upstream, partition và phân phối theo thời gian. |

**Tìm đúng nguyên nhân trước khi tự sửa:** Không nên tự xóa một dòng trùng bất kỳ, lấy `MAX(customer_id)` làm mã khách chuẩn, hoặc lấp khóa trống bằng số ngẫu nhiên rồi tuyên bố dữ liệu đã đạt chất lượng. Những cách này che mất vi phạm và có thể làm sai số lượng đơn, doanh thu hoặc liên kết bảng.

### 10.1. Chuyển phát hiện thành quy tắc có thể vận hành

Một bộ quy tắc minh họa cho snapshot:

| Mã quy tắc | Quy tắc áp dụng | Chỉ số cần lưu | Phản ứng |
| --- | --- | --- | --- |
| `KEY_NOT_NULL_V1` | `order_id` và `line_no` phải có giá trị; `line_no > 0` | Số dòng thiếu/không hợp lệ trên tổng dòng | Cách ly dòng, yêu cầu sửa tại nguồn. |
| `KEY_UNIQUE_V1` | Cặp `(order_id, line_no)` duy nhất trong snapshot theo nguồn/tenant đã chốt | Số nhóm trùng, số dòng dư và tổng dòng | Chặn nhập đích hoặc xử lý idempotency theo hợp đồng. |
| `ORDER_CUSTOMER_FD_V1` | Với mỗi `order_id`, các `customer_id` **đã xác định** phải giống nhau | Nhóm mâu thuẫn/tổng nhóm đủ bằng chứng, số dòng thiếu Y riêng | Đối soát, cách ly xung đột; không tự chọn giá trị phổ biến. |
| `ORDER_CURRENCY_FD_V1` | Một đơn có một `currency_code` trong phạm vi đã chốt | Nhóm đơn có nhiều mã tiền tệ, tỷ lệ thiếu | Kiểm ngữ nghĩa đơn và nguồn tài chính. |
| `ORDER_PARENT_INCLUSION_V1` | Mọi dòng hàng có đơn cha tương ứng sau khi watermark đã bao phủ | Dòng mồ côi/tổng dòng đủ điều kiện | Chờ dữ liệu đúng hạn; cảnh báo/chặn nếu quá hạn. |

Lưu tối thiểu `run_id`, `rule_id`, `rule_version`, `evaluated_at`, phiên bản bảng, phạm vi partition/tenant, mẫu số, số vi phạm, số trường hợp thiếu chứng cứ, khóa dòng/nhóm bị ảnh hưởng và bằng chứng có thể truy vết. Các ngưỡng cảnh báo, mức chặn và thời gian chờ phải theo mức độ rủi ro của consumer, **không sao chép từ ví dụ này**.

### 10.2. Giám sát theo pipeline và biến động thời gian

Theo mỗi batch hoặc snapshot, nên theo dõi:

- Tỷ lệ dòng thiếu thành phần khóa, số nhóm trùng và số dòng dư.
- Số **nhóm có đủ bằng chứng** để kiểm FD và số nhóm có nhiều giá trị phụ thuộc mâu thuẫn.
- Số quan hệ khóa/FD mới được đề xuất nhưng chưa phê duyệt; số rule bị vi phạm.
- Mức thay đổi cardinality, số dòng/đơn, tỷ lệ `NULL` và tính phân bố theo ngày/nguồn.
- Độ mới dữ liệu, watermark của bảng cha và bảng con, số phiên nạp thất bại/được chạy lại.
- Thời gian phát hiện đến khắc phục, số lỗi cần tái xử lý và tính ổn định sau backfill.

Đặc biệt, khi **không nhận được dữ liệu**, truy vấn kiểm trùng có thể trả 0 dòng vi phạm và tạo cảm giác “đã đạt”. Phải kiểm số bản ghi, kỳ vọng phát sinh, lịch chạy và trạng thái nguồn; **0 lỗi trên 0 bản ghi** không có nghĩa chất lượng tốt.

## 11. Thực hành: phát hiện và xác nhận giả thuyết

### Bài 1 — Khóa ứng viên

Trên bảng mẫu ở mục 2:

1. Kiểm `order_id`, `line_no` và `(order_id, line_no)` bằng các truy vấn `GROUP BY/HAVING`.
2. Viết số nhóm trùng và số dòng dư theo cặp khóa.
3. Nêu vì sao cặp khóa **chưa đạt** trong mẫu nhưng **vẫn là giả thuyết có ý nghĩa** theo grain được cung cấp.
4. Nếu thêm cột `source_system` và có hai nguồn cùng cấp `order_id`, khóa theo phạm vi toàn hệ thống cần được điều chỉnh thế nào?

**Gợi ý:** `order_id` và `line_no` riêng lẻ đều lặp hợp lệ; O101–1 là nhóm trùng hai dòng nên có **1 nhóm khóa trùng và 1 dòng dư**; khóa trên toàn nguồn có thể cần `(source_system, order_id, line_no)` nếu mỗi nguồn bảo đảm đúng cặp khóa riêng, sau khi đã xác nhận không có trường hợp đồng mã trong một nguồn.

### Bài 2 — Phụ thuộc hàm

1. Kiểm `order_id → customer_id` và `order_id → currency_code`.
2. Chỉ ra nhóm có **phản ví dụ đã biết**, nhóm chỉ có giá trị `NULL` và trường hợp không cần nghi ngờ.
3. Nếu `customer_id` thay đổi hợp lệ khi đơn được chuyển quyền sở hữu, cần sửa **mô hình hoặc phạm vi thời gian** ra sao?
4. Có được gọi `product_id → unit_price_minor` là quy tắc chắc chắn nếu không có phản ví dụ trong 7 dòng? Vì sao?

**Gợi ý:** O102 phản ví dụ cho `order_id → customer_id`; O103 thiếu bằng chứng về `customer_id`, cần điều kiện nghiệp vụ để xác nhận. Các giá trị `currency_code` theo từng `order_id` trong mẫu không mâu thuẫn. Nếu nghiệp vụ có chuyển quyền sở hữu, có thể cần kiểm theo `(order_id, effective_version)` thay vì tuyên bố phụ thuộc cũ có hiệu lực mọi thời điểm. Không suy ra quy tắc giá sản phẩm từ mẫu nhỏ.

### Bài 3 — Thực hành SQL/Java

Giả sử pipeline nhận lại O101–1 ở batch ngày hôm sau, còn mỗi batch riêng rẽ đều không chứa khóa trùng. Hãy mô tả cách kiểm xuyên batch để phát hiện sự cố, và vì sao `HashSet` tạo mới cho mỗi batch hoặc `GROUP BY` trong từng file riêng không đủ.

Sau đó:

- Bổ sung kiểm `order_id` rỗng, chuẩn hóa chuỗi và điều kiện `line_no > 0` trong Java.
- Viết SQL trả hai danh sách: nhóm `order_id` có từ hai mã khách **đã xác định khác nhau**, và nhóm có `customer_id` rỗng nhưng chưa có mâu thuẫn giá trị đã biết.
- Xây dựng một bảng kết quả `run_id/rule_id/status/reason` để phân biệt `DATA_ERROR`, ngoại lệ được chấp nhận và trường hợp chưa đủ dữ liệu.
- Tính tỷ lệ vi phạm với **mẫu số rõ ràng**, đo riêng các dòng không có khóa và báo trạng thái khi batch rỗng.

### Bài 4 — Suy luận đúng/sai

| Phát biểu | Đáp án | Giải thích |
| --- | --- | --- |
| “Cột có 100% giá trị khác nhau trong mẫu chắc chắn là khóa ứng viên của toàn bộ hệ thống.” | **Sai** | Có thể xuất hiện trùng ngoài mẫu, ở tenant khác hoặc trong batch sau. |
| “Một khóa ứng viên ghép phải là tối thiểu.” | **Đúng** | Nếu bỏ một thành phần vẫn duy nhất thì tổ hợp ban đầu chỉ là siêu khóa. |
| “Nếu `order_id → customer_id` thì `customer_id → order_id`.” | **Sai** | Phụ thuộc hàm không đối xứng. |
| “`COUNT(DISTINCT customer_id) = 1` bảo đảm không có giá trị thiếu.” | **Sai** | `COUNT(DISTINCT)` bỏ qua `NULL`; có thể có mã đã biết và nhiều dòng chưa biết. |
| “Dòng hàng không có đơn cha luôn là lỗi dữ liệu chắc chắn ngay khi vừa ingest.” | **Sai** | Có thể bảng cha chưa đến; cần watermark và thời hạn đối soát. |
| “Giá trị Y xuất hiện nhiều nhất trong mỗi nhóm X luôn là giá trị đúng.” | **Sai** | Mức phổ biến không thay thế nguồn đối soát đáng tin. |

## 12. Ghi nhớ

- **Khóa ứng viên** là tập cột nhận diện dòng **duy nhất và tối thiểu**, gắn với **grain, phạm vi nguồn, thời gian và quy tắc rỗng**. Độ khác biệt cao chỉ là tín hiệu profiling.
- **Phụ thuộc hàm** `X → Y` đòi hỏi những dòng có cùng X phải nhất quán Y trong **ngữ cảnh được xác nhận**. Một phản ví dụ hợp lệ bác bỏ phụ thuộc tuyệt đối; không có phản ví dụ trên mẫu không chứng minh quy tắc mãi đúng.
- **`NULL`/thiếu dữ liệu, mâu thuẫn đã biết và ngoại lệ nghiệp vụ** là các tình huống khác nhau. Hãy đo riêng, giữ bằng chứng và xác định cách xử lý.
- Kết quả khảo sát chỉ thực sự hữu ích khi được **xác minh với nghiệp vụ**, triển khai thành SQL/Java rule, giám sát theo batch/pipeline, xử lý bản ghi lỗi có dấu vết và kiểm lại sau thay đổi nguồn dữ liệu.
