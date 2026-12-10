# Kiểm tra miền giá trị, khoảng giá trị và tập mã cho phép

> **Chương:** Tính hợp lệ  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế, thực thi và giám sát quy tắc **validity** bằng SQL/Java: kiểm miền dữ liệu, khoảng giá trị, tập mã được phép và phiên bản hiệu lực. Người học biết phân biệt giá trị không hợp lệ, trường còn thiếu và trường hợp thiếu bằng chứng; tính chỉ số đúng mẫu số và xử lý bản ghi lỗi trong pipeline.

## 1. Tính hợp lệ là gì, khác gì với các chiều chất lượng khác?

Một giá trị **hợp lệ** khi nó thỏa các điều kiện được **định nghĩa và áp dụng** cho trường dữ liệu trong một ngữ cảnh cụ thể. Điều kiện có thể liên quan đến kiểu, cấu trúc, miền giá trị, khoảng số, mã tham chiếu, tổ hợp trường hoặc thời điểm có hiệu lực.

Ví dụ:

- `order_status = 'PAID'` có thể hợp lệ nếu `PAID` thuộc tập trạng thái được hợp đồng cho phép.
- `quantity = 3` hợp lệ với quy tắc “số lượng là số nguyên dương”.
- `discount_pct = 150` không hợp lệ nếu trường biểu diễn phần trăm chiết khấu và miền được chốt là từ 0 đến 100.
- `currency_code = 'VND'` có thể hợp lệ nếu mã này được chấp nhận bởi hệ thống đang xét và tại thời điểm giao dịch.

Tính hợp lệ không đồng nghĩa dữ liệu **chính xác**. Một `total_amount_minor = 200000` thỏa quy tắc không âm nhưng vẫn có thể bị tính sai so với chứng từ. Dữ liệu có mã trạng thái đúng nhưng thiếu đơn hàng nguồn là vấn đề **đầy đủ cấp tập dữ liệu**; hai bản ghi cùng khóa là vấn đề **duy nhất**; trạng thái xung đột giữa hai hệ thống là vấn đề **nhất quán**; dữ liệu đúng nhưng đến quá muộn là vấn đề **kịp thời**.

| Chiều chất lượng | Câu hỏi | Ví dụ với số tiền đơn |
| --- | --- | --- |
| **Hợp lệ (validity)** | Giá trị thuộc miền, khoảng và quy tắc được phép không? | `total_amount_minor >= 0`. |
| **Đầy đủ (completeness)** | Giá trị bắt buộc có hiện diện không? | `total_amount_minor IS NOT NULL`. |
| **Chính xác (accuracy)** | Có phản ánh đúng nghiệp vụ và nguồn chuẩn không? | Số tiền khớp chứng từ, thuế, giảm giá. |
| **Nhất quán (consistency)** | Có mâu thuẫn với dữ liệu liên quan không? | Đồng tiền đơn khớp đồng tiền dòng hàng theo chính sách. |
| **Duy nhất (uniqueness)** | Khóa có lặp sai grain không? | Một đơn chỉ có một dòng trong snapshot đã chốt. |
| **Kịp thời (timeliness)** | Giá trị/batch có đến đúng hạn không? | Timestamp cập nhật và watermark đáp ứng SLA. |

**Điểm quan trọng:** Không được gọi một giá trị “sai” chỉ vì nó hiếm, khác mẫu quen thuộc hoặc không nằm trong một danh sách mã **đã lỗi thời**. Phải xác minh ý nghĩa, phạm vi, thời điểm và phiên bản quy tắc.

## 2. Phân biệt ba nhóm kiểm tra trọng tâm

### 2.1. Miền giá trị (*domain constraint*)

**Miền giá trị** là tập các giá trị được phép của một thuộc tính theo định nghĩa dữ liệu. Nó có thể được mô tả bằng kiểu dữ liệu, một điều kiện logic, một danh sách hữu hạn, một khoảng hoặc tổ hợp các ràng buộc.

Ví dụ miền cho `quantity`: số nguyên dương, không nhận 0 hoặc số thập phân; `is_guest`: boolean `true/false` khi đã phân loại; `order_status`: một trong các trạng thái được công bố. Một cột kiểu `text` chưa có nghĩa tất cả chuỗi đều hợp lệ.

**Độ rộng miền** phải đủ theo nghiệp vụ: cột `refund_adjustment_minor` được quy ước mang dấu có thể nhận số âm, dù `orders.total_amount_minor` không được âm.

### 2.2. Khoảng giá trị (*range constraint*)

Là điều kiện đặt **cận dưới**, **cận trên** hoặc cả hai lên giá trị có thứ tự (số, ngày, thời điểm...), có thể bao gồm hoặc loại trừ các cận:

| Điều kiện | Cách đọc | Ví dụ |
| --- | --- | --- |
| `x >= 0` | Không âm, có thể bằng 0. | Tổng tiền đơn cho phép đơn 0 đồng. |
| `x > 0` | Dương nghiêm ngặt. | Số lượng mua của một dòng hàng. |
| `0 <= x AND x <= 100` | Khoảng đóng `[0, 100]`. | Phần trăm giảm giá khi dùng thang 0–100. |
| `0 <= x AND x < 1` | Khoảng nửa kín `[0, 1)`. | Một tỷ lệ có chính sách loại 1. |
| `valid_from <= d AND d < valid_to` | Khoảng hiệu lực nửa kín `[from, to)`. | Phiên bản bảng mã hoặc bản giá. |

**Cẩn thận với đơn vị:** `discount_rate = 0.15` trên thang `[0,1]` và `discount_pct = 15` trên thang `[0,100]` đều có thể cùng nghĩa 15%. Áp `BETWEEN 0 AND 100` cho trường thang `[0,1]` sẽ bỏ lọt giá trị sai như 50.

### 2.3. Tập mã cho phép (*allowed code set / enumeration / reference code list*)

Là tập các mã được nghiệp vụ hoặc hợp đồng dữ liệu chấp nhận. Có hai cách phổ biến:

- **Tập cố định tại rule:** `status IN ('CREATED','CONFIRMED','PAID','SHIPPED','CANCELLED')`, phù hợp ví dụ nhỏ hoặc một tập ít thay đổi.
- **Bảng tham chiếu có quản trị:** `ref_status_codes`, `ref_currency_codes`, `ref_payment_methods` chứa mã, nguồn, phiên bản, mốc hiệu lực, trạng thái sử dụng và người sở hữu.

Tập mã cho phép **không phải** danh sách mọi giá trị từng quan sát. Mã `'UNRECOGNIZED'` xuất hiện 1.000 lần trong dữ liệu vẫn không hợp lệ nếu hợp đồng không cho phép. Ngược lại, mã mới được thêm theo chính sách có hiệu lực có thể hợp lệ dù chưa từng có trong dữ liệu cũ.

### 2.4. Quan hệ của ba nhóm

**Miền giá trị** là khái niệm rộng; **khoảng giá trị** và **tập mã** là hai cách cụ thể hóa miền. Một trường có thể phải thỏa đồng thời nhiều điều kiện:

```text
quantity:
  type: integer
  allowed_range: (0, +infinity)

order_status:
  type: text
  allowed_codes: status_codes_for_source_and_effective_date

discount_pct:
  type: decimal
  allowed_range: [0, 100]
  unit: percent_points
```

Không nên chỉ kiểm kiểu và regex. Ví dụ mã `'P01'` khớp định dạng `P[0-9]{2}` nhưng vẫn có thể không nằm trong danh mục sản phẩm hợp lệ hoặc đã bị ngừng sử dụng.

## 3. Xác định ngữ cảnh trước khi thiết kế rule

Giả sử bảng `stg_orders` trong pipeline là **snapshot một dòng cho mỗi đơn hàng của một nguồn**:

| Trường | Kiểu dự kiến | Ngữ nghĩa và điều kiện minh họa |
| --- | --- | --- |
| `order_id` | text | Mã đơn, bắt buộc; tính duy nhất được kiểm bằng rule độc lập. |
| `source_system` | text | Hệ thống nguồn để biết phiên bản/tập mã áp dụng. |
| `order_status` | text | Trạng thái theo hợp đồng của hệ thống nguồn. |
| `quantity` | integer | Số đơn vị được đặt trên dòng đã tổng hợp; phải `> 0` nếu trường này thực sự dùng nghĩa số lượng mua. |
| `total_amount_minor` | bigint | Tổng tiền của đơn, tính bằng **đơn vị tiền nhỏ nhất**, phải `>= 0`. |
| `discount_pct` | numeric | Phần trăm chiết khấu trên thang `[0,100]`. |
| `currency_code` | text | Mã tiền tệ được nguồn/địa bàn cho phép tại ngày giao dịch. |
| `occurred_on` | date | Ngày nghiệp vụ dùng để chọn **bảng mã có hiệu lực**. |
| `updated_at` | timestamptz | Thời điểm cập nhật dùng kiểm hợp lý thời gian; quy tắc độ mới là phép kiểm khác. |

**Lưu ý về grain:** nếu `quantity` là **tổng số lượng của đơn có thể chứa đơn hàng dịch vụ** hoặc hoàn trả thì quy tắc số nguyên dương ở trên có thể không phù hợp. Phải xác nhận đơn vị, loại bản ghi và ngoại lệ trước khi triển khai.

Trong ví dụ bài học, giả định `order_status` cho nguồn `WEB_A` tại ngày quy tắc đang áp dụng có các mã:

```text
CREATED, CONFIRMED, PAID, SHIPPED, CANCELLED
```

Đây là **tập mã giả định của bài học**, không phải danh sách chuẩn cho mọi nền tảng bán hàng. Một nguồn khác có thể dùng `PROCESSING`, `REFUNDED` hay một bộ mã hoàn toàn khác; phải quản lý phiên bản và ánh xạ ngữ nghĩa.

### 3.1. Bộ dữ liệu ví dụ để phân loại

| Đơn | `order_status` | `quantity` | `total_amount_minor` | `discount_pct` | Nhận định sơ bộ |
| --- | --- | ---: | ---: | ---: | --- |
| O101 | `PAID` | 2 | 300000 | 10 | Đều đạt theo miền/range ví dụ. |
| O102 | `PENDING_X` | 1 | 150000 | 0 | Mã trạng thái chưa có trong tập; cần xác nhận phiên bản áp dụng. |
| O103 | `CANCELLED` | 0 | 0 | 100 | `quantity = 0` không đạt **nếu** rule số lượng dương áp dụng cho loại đơn này. |
| O104 | `CREATED` | 3 | -500 | 5 | Tiền âm không hợp lệ ở trường tổng tiền đơn. |
| O105 | `SHIPPED` | 2 | 450000 | 120 | `discount_pct` vượt cận trên 100. |
| O106 | `NULL` | 1 | 100000 | 0 | Trạng thái thiếu; rule bắt buộc và rule mã hợp lệ cần phân biệt. |
| O107 | `PAID` | 1 | 0 | 100 | Có thể hợp lệ cho đơn khuyến mại 100%; kiểm nghiệp vụ độc lập. |

Đừng vội gắn O102 là lỗi chắc chắn khi chưa biết bảng mã nguồn đã được đồng bộ đủ chưa. Ngược lại, nếu hợp đồng đã chốt và không có mã `PENDING_X`, đó là phản ví dụ cho rule mã. O103 cho thấy **có thể cần điều kiện**: đơn đã hủy không còn dòng hàng có hiệu lực, tùy grain và định nghĩa `quantity`.

## 4. Thiết kế cận và miền giá trị đúng

### 4.1. Dấu biên `<`, `<=`, `>`, `>=`

Viết rõ **bao gồm hay không bao gồm cận**. `BETWEEN 0 AND 100` trong SQL bao gồm **cả 0 lẫn 100**. Với một discount 100% hợp lệ, rule `discount_pct < 100` sẽ tạo **báo sai**.

Các kiểm thử biên nên có:

| Trường | Giá trị thử | Kỳ vọng theo rule ví dụ |
| --- | ---: | --- |
| `total_amount_minor` | `-1` | `FAIL` |
| `total_amount_minor` | `0` | `PASS` về range, chưa chứng minh accuracy |
| `total_amount_minor` | `1` | `PASS` |
| `quantity` | `0` | `FAIL` khi yêu cầu `> 0` thực sự áp dụng |
| `quantity` | `1` | `PASS` |
| `discount_pct` | `-0.01` | `FAIL` |
| `discount_pct` | `0`, `100` | `PASS` |
| `discount_pct` | `100.01` | `FAIL` |

Với số thập phân, nên dùng `NUMERIC` trong PostgreSQL hoặc `BigDecimal` trong Java cho dữ liệu tiền/tỷ lệ cần chính xác. So sánh số thực dấu phẩy động cần tính tới sai số biểu diễn nếu nguồn dùng `double`, và định nghĩa rõ quy tắc làm tròn trước khi kiểm.

### 4.2. Tránh nhầm đơn vị và tính hợp lý

`total_amount_minor = 500000` có thể là 500.000 đơn vị nhỏ nhất của VND, nhưng cũng có thể là 5.000 đơn vị lớn nhất của loại tiền có hai chữ số thập phân. Khoảng kiểm phải áp dụng cho **đúng đơn vị đo**. Không đặt một cận trên tuyệt đối cho mọi loại tiền hoặc mọi nhóm khách chỉ dựa vào cảm tính; có thể cần cận theo loại hàng/nguồn hoặc mô hình phát hiện bất thường riêng.

Một giá trị cao bất thường là **tín hiệu profiling**. Nếu không có hợp đồng cấm giá trị đó, nên kiểm lại bằng chứng thay vì tự động ghi `FAIL` cho mọi outlier.

### 4.3. Khoảng thời gian và múi giờ

Với timestamp, ví dụ “không được ở tương lai quá 2 phút” cần chốt:

- Clock nào là nguồn tham chiếu đáng tin?
- Timestamp đã dùng `timestamptz` hay chuỗi có/không có timezone?
- Dung sai lệch đồng hồ bao nhiêu và ai phê duyệt?
- So với `evaluation_time` cố định của batch hay `NOW()` ở thời điểm chạy lại?

Một timestamp vượt xa tương lai có thể không hợp lệ; timestamp **đã cũ** có thể vi phạm **timeliness** chứ không nhất thiết vi phạm định dạng hoặc miền giá trị. Hai yêu cầu phải ghi thành hai rule riêng.

### 4.4. Giá trị rỗng không phải lúc nào cũng là lỗi validity

Đối với rule `quantity > 0`, nếu `quantity IS NULL`, **không đủ số để xác định có lớn hơn 0 không**. Rule `QUANTITY_REQUIRED` độc lập có thể `FAIL` vì thiếu trường bắt buộc.

Ngược lại, nếu rule đã được định nghĩa gộp cả điều kiện “phải có và phải dương”, nó có thể `FAIL` ngay khi `NULL`. Nhưng phải ghi rõ đây là **rule gộp**, không so chỉ số với một rule chỉ kiểm range.

## 5. Quản trị tập mã cho phép

### 5.1. Vì sao danh sách `IN (...)` cố định có giới hạn?

Một danh sách hardcode đơn giản dễ đọc và chạy nhanh:

```sql
order_status IN ('CREATED','CONFIRMED','PAID','SHIPPED','CANCELLED')
```

Tuy nhiên, khi nhà cung cấp thêm mã `RETURNED`, đổi định nghĩa `PAID` hoặc ngừng `CANCELLED` ở một nguồn, tất cả rule hardcode có thể bắt đầu báo sai hoặc bỏ sót. Dữ liệu **lịch sử** còn có thể mang mã từng hợp lệ nhưng đã bị ngừng ở hiện tại.

Một tập mã được quản trị thường có:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `code` | Mã đúng chính tả nguồn. |
| `source_system` / `domain_name` | Mã thuộc nguồn và miền nào. |
| `valid_from`, `valid_to` | Khoảng thời gian mã có hiệu lực, thường `[from,to)`. |
| `code_set_version` | Phiên bản được consumer dùng để đối soát. |
| `canonical_code` | Mã chuẩn nội bộ nếu nguồn có từ điển ánh xạ riêng. |
| `status` / `deprecated` | Mã được phát hành, ngừng dùng hay dành riêng. |
| `owner`, `approved_at` | Chủ sở hữu và căn cứ phê duyệt. |

**Version** chỉ hữu ích khi có chính sách đồng bộ: mã mới chỉ hợp lệ từ ngày/phiên bản được công bố; quá trình triển khai phải đảm bảo nguồn, rule và kho tham chiếu thống nhất.

### 5.2. Phân biệt mã không nhận diện với mã chưa được cập nhật

Gặp một `order_status = 'RETURNED'` chưa có trong bảng mã local:

1. **Kiểm phiên bản/hợp đồng:** có thông báo mở rộng mã từ producer chưa?
2. **Kiểm độ đầy đủ của bảng tham chiếu:** job sync code set có chạy thành công không, watermark/version có đủ không?
3. **Xác định hiệu lực:** giao dịch xảy ra ngày nào? Mã hợp lệ vào ngày đó hay chỉ ở hiện tại?
4. **Ra kết luận:** nếu bảng mã đáng tin và đầy đủ nhưng mã không thuộc tập cho phép, `FAIL`; nếu bảng mã chưa sẵn sàng, `INSUFFICIENT_DATA` và báo lỗi đồng bộ tham chiếu; nếu đã được chấp nhận thì cập nhật mapping/phiên bản theo quy trình phê duyệt.

Không tự coi mọi mã không có trong local list là **ngoại lệ nghiệp vụ hợp lệ**. Cũng không tự thêm tất cả mã vừa xuất hiện vào allowed set vì như vậy rule không còn khả năng phát hiện mã sai.

### 5.3. Danh sách mã và ánh xạ sang mã chuẩn

Ví dụ nguồn `WEB_A` dùng `PAID`, nguồn `POS_B` dùng `SETTLED` cho cùng ngữ nghĩa “đã thu tiền”. Có thể định nghĩa:

```text
WEB_A: PAID    -> CAPTURED
POS_B: SETTLED -> CAPTURED
```

Mã `'SETTLED'` không nên bị gọi là lỗi chỉ vì không có trong tập mã của `WEB_A`. Ngược lại, việc hai mã ánh xạ tới cùng canonical value không đảm bảo hai nguồn có **ngữ nghĩa và thời điểm** hoàn toàn giống nhau. Đó là phần cần chủ sở hữu hợp đồng xác nhận.

## 6. Data profiling trước khi áp quy tắc

Profiling giúp hiểu **điều gì đang xuất hiện**, nhưng không thay cho đặc tả **điều gì được phép**.

| Câu hỏi profiling | Chỉ số/hành động | Hạn chế |
| --- | --- | --- |
| Trường có giá trị gì? | `DISTINCT`, `GROUP BY`, top-N giá trị, tần suất | Thấy nhiều không chứng minh hợp lệ. |
| Có `NULL`, rỗng, placeholder? | Số dòng thiếu / tổng dòng | Presence là phép kiểm riêng với validity. |
| Khoảng số thực tế? | `MIN`, `MAX`, phân vị, tỷ lệ âm/0/vượt ngưỡng | Outlier không tự chứng minh vi phạm. |
| Phân phối thay đổi khi nào? | So theo batch/source/tenant/ngày | Cần xét chiến dịch, mùa vụ, đổi phiên bản. |
| Mã nào chưa thuộc bảng tham chiếu? | Anti-join hoặc `NOT EXISTS` có lọc đúng hiệu lực | Bảng tham chiếu chưa đồng bộ gây báo sai. |
| Rule có được chạy đủ nguồn? | Manifest, số lượng kỳ vọng, watermark | Bảng rỗng có thể khiến mọi kiểm kiểu/range báo 0 lỗi giả. |

### 6.1. Profiling với PostgreSQL

```sql
SELECT
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (
        WHERE order_status IS NULL OR BTRIM(order_status) = ''
    ) AS missing_status_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_status), ''))
        AS distinct_known_statuses,
    COUNT(*) FILTER (WHERE quantity IS NULL) AS missing_quantity_rows,
    MIN(quantity) AS min_quantity,
    MAX(quantity) AS max_quantity,
    COUNT(*) FILTER (WHERE total_amount_minor < 0)
        AS negative_total_amount_rows,
    COUNT(*) FILTER (
        WHERE discount_pct < 0 OR discount_pct > 100
    ) AS out_of_range_discount_rows
FROM stg_orders
WHERE batch_id = :batch_id;
```

`COUNT(DISTINCT ...)` không đếm `NULL`; `MIN/MAX` cũng bỏ qua `NULL`. Nếu tất cả dòng trống, các phép thống kê có thể không có kết quả có nghĩa. Cần công bố số dòng được đo, nhóm bị thiếu và manifest nguồn.

Truy vấn phân phối trạng thái:

```sql
SELECT
    NULLIF(BTRIM(order_status), '') AS normalized_status,
    COUNT(*) AS row_count
FROM stg_orders
WHERE batch_id = :batch_id
GROUP BY NULLIF(BTRIM(order_status), '')
ORDER BY row_count DESC, normalized_status NULLS FIRST;
```

Chuẩn hóa bằng `BTRIM` chỉ là ví dụ; có hay không phân biệt chữ hoa/thường và Unicode phải tuân theo hợp đồng. `PAID` và `paid` có thể bị coi là khác nhau nếu code set phân biệt chữ hoa/thường.

## 7. SQL PostgreSQL: kiểm miền, khoảng và tập mã

Các truy vấn dưới đây dùng các trường minh họa tại mục 3. `:batch_id`, `:code_set_version` là **tham số do ứng dụng/driver truyền vào**, không phải biến có sẵn trong PostgreSQL. Khi chạy trực tiếp, dùng bind parameter của công cụ hoặc thay bằng giá trị phù hợp.

### 7.1. Rule miền trạng thái bằng danh sách cố định

```sql
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status IS NULL OR BTRIM(order_status) = ''
            THEN 'INSUFFICIENT_DATA'
        WHEN order_status IN (
            'CREATED', 'CONFIRMED', 'PAID', 'SHIPPED', 'CANCELLED'
        )
            THEN 'PASS'
        ELSE 'FAIL'
    END AS status_code_result
FROM stg_orders
WHERE batch_id = :batch_id;
```

`INSUFFICIENT_DATA` là kết luận cho **riêng rule membership** khi không có mã để tra. Một rule khác, `ORDER_STATUS_REQUIRED`, sẽ trả `FAIL` nếu mã trạng thái bắt buộc nhưng thiếu. Nếu code set chưa được xác nhận cho `source_system` tương ứng, không nên dùng danh sách cố định để kết luận `FAIL` trên mọi nguồn.

Không dùng:

```sql
-- Dễ bỏ sót NULL vì SQL có logic ba giá trị.
WHERE order_status NOT IN (
    'CREATED', 'CONFIRMED', 'PAID', 'SHIPPED', 'CANCELLED'
)
```

Với `order_status IS NULL`, phép so sánh `NOT IN` trả `UNKNOWN`, nên `WHERE` không giữ dòng đó. Phải kiểm `NULL` riêng theo policy; nếu danh sách bên phải lấy từ subquery chứa `NULL`, `NOT IN` còn có thể cho kết quả bất ngờ. Với bảng mã tham chiếu nên cân nhắc `NOT EXISTS`, và vẫn xử lý thiếu giá trị nguồn độc lập.

### 7.2. Kiểm range số và điều kiện rỗng

```sql
SELECT
    order_id,
    quantity,
    total_amount_minor,
    discount_pct,
    CASE
        WHEN quantity IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN quantity > 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS quantity_positive_result,
    CASE
        WHEN total_amount_minor IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN total_amount_minor >= 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS non_negative_total_result,
    CASE
        WHEN discount_pct IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN discount_pct BETWEEN 0 AND 100 THEN 'PASS'
        ELSE 'FAIL'
    END AS discount_range_result
FROM stg_orders
WHERE batch_id = :batch_id;
```

Lưu ý `BETWEEN` gồm hai đầu mút; nếu hợp đồng cần `0 <= discount_pct < 100`, phải viết riêng `discount_pct >= 0 AND discount_pct < 100`. Với cột có giá trị rỗng, rule bắt buộc tương ứng phải theo dõi riêng.

**Một record có thể vi phạm đồng thời nhiều rule**; không chỉ lưu một `overall_is_valid` rồi đánh mất nguyên nhân. Có thể tổng hợp để điều phối, nhưng vẫn lưu từng `rule_id`, `outcome` và `reason_code`.

### 7.3. Kiểm mã theo bảng tham chiếu có hiệu lực

Giả sử bảng `ref_status_codes` có:

```text
source_system text
code text
valid_from date
valid_to date  -- NULL: chưa có ngày kết thúc
code_set_version text
```

Mỗi dòng cho biết `code` được phép trong khoảng **`[valid_from, valid_to)`** cho một nguồn/phiên bản. Rule áp dụng khi tham chiếu của `run_id` đã được xác minh đầy đủ. Ví dụ:

```sql
SELECT
    o.order_id,
    o.source_system,
    o.order_status,
    o.occurred_on,
    CASE
        WHEN o.order_status IS NULL OR BTRIM(o.order_status) = ''
            THEN 'INSUFFICIENT_DATA'
        WHEN o.source_system IS NULL OR o.occurred_on IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM ref_status_codes AS r
            WHERE r.source_system = o.source_system
              AND r.code = o.order_status
              AND r.code_set_version = :code_set_version
              AND o.occurred_on >= r.valid_from
              AND (r.valid_to IS NULL OR o.occurred_on < r.valid_to)
        )
            THEN 'PASS'
        ELSE 'FAIL'
    END AS status_membership_result
FROM stg_orders AS o
WHERE o.batch_id = :batch_id;
```

**Tiền đề bắt buộc:** bảng mã cho `source_system` và `:code_set_version` phải tồn tại, không bị nạp thiếu và đã được xác nhận **đủ tới mốc đánh giá**. Nếu bảng tham chiếu trống do lỗi đồng bộ, mọi mã có thể bị trả `FAIL` giả. Hãy kiểm manifest/version của tham chiếu **trước khi chạy rule**; nếu không đạt thì trả `INSUFFICIENT_DATA` ở cấp rule cùng `execution_status`/lý do nguồn chưa sẵn sàng, thay vì dùng truy vấn này để tuyên bố mã sai.

Mỗi mã nên có **khoảng hiệu lực nhất quán, không chồng lấn sai quy định**. Sử dụng `EXISTS` tránh việc `JOIN` nhân bản dòng đơn hàng khi bảng tham chiếu có nhiều dòng trùng. Dù vậy, bản thân sự trùng/chồng lấn của bảng mã phải có rule chất lượng độc lập.

### 7.4. Tìm mã ngoài tập và thống kê theo nhóm

Khi đã kiểm chứng tham chiếu sẵn sàng, có thể xem các mã chưa hợp lệ theo rule:

```sql
WITH assessed AS (
    SELECT
        o.order_id,
        o.order_status,
        o.source_system,
        o.occurred_on,
        CASE
            WHEN o.order_status IS NULL OR BTRIM(o.order_status) = ''
              OR o.source_system IS NULL OR o.occurred_on IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1
                FROM ref_status_codes AS r
                WHERE r.source_system = o.source_system
                  AND r.code = o.order_status
                  AND r.code_set_version = :code_set_version
                  AND o.occurred_on >= r.valid_from
                  AND (r.valid_to IS NULL OR o.occurred_on < r.valid_to)
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS result_code
    FROM stg_orders AS o
    WHERE o.batch_id = :batch_id
)
SELECT
    source_system,
    order_status,
    COUNT(*) AS violating_rows
FROM assessed
WHERE result_code = 'FAIL'
GROUP BY source_system, order_status
ORDER BY violating_rows DESC, source_system, order_status;
```

Đầu ra này giúp phân biệt một mã sai lẻ tẻ với mã mới xuất hiện ở hàng nghìn đơn. Tuy nhiên, **tần suất lớn không khiến mã tự hợp lệ**; đó là tín hiệu ưu tiên đối soát với producer.

### 7.5. Kiểm thời điểm hợp lý

Giả sử cột `updated_at` có kiểu `timestamptz`, đồng hồ nguồn có dung sai 2 phút. Kết quả trên một run cần dùng mốc `evaluation_time` cố định do job cung cấp:

```sql
SELECT
    order_id,
    updated_at,
    CASE
        WHEN updated_at IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN updated_at > :evaluation_time + INTERVAL '2 minutes'
            THEN 'FAIL'
        ELSE 'PASS'
    END AS plausible_updated_at_result
FROM stg_orders
WHERE batch_id = :batch_id;
```

Điều kiện “không quá tương lai” là **quy tắc tính hợp lý của miền timestamp**, không tự thay thế rule freshness. Lịch nguồn, timezone, lệch clock và thời điểm xử lý lại cần được nêu trong hợp đồng.

## 8. Đo tỷ lệ kết quả có mẫu số và bao phủ rõ

Giả sử một rule validity sau khi chạy trên **9.800** bản ghi đã nhận có:

| Kết quả | Số dòng | Ý nghĩa |
| --- | ---: | --- |
| `PASS` | 9.480 | Đã kiểm và hợp lệ theo rule. |
| `FAIL` | 150 | Đã kiểm và vi phạm rule. |
| `INSUFFICIENT_DATA` | 120 | Chưa đủ dữ liệu/tiền đề để kết luận. |
| `NOT_APPLICABLE` | 50 | Được xác nhận ngoài phạm vi rule. |
| **Tổng quan sát** | **9.800** | Chỉ là dữ liệu đã vào tập kiểm. |

Nếu nguồn có manifest kỳ vọng **10.000** bản ghi (cùng grain và phạm vi, không trùng khóa), ta có:

```text
arrival_coverage = 9,800 / 10,000 = 98.00%
candidate_rows   = 9,480 + 150 + 120 = 9,750
decided_rows     = 9,480 + 150 = 9,630
decision_coverage = 9,630 / 9,750 ≈ 98.77%
confirmed_invalid_rate_on_candidates = 150 / 9,750 ≈ 1.54%
invalid_rate_among_decided = 150 / 9,630 ≈ 1.56%
```

Không được nói “98,46% dữ liệu toàn nguồn hợp lệ” bằng cách lấy `9480/9630`: kết quả đó chỉ nói về **các dòng đã quyết định của riêng rule**, bỏ qua 120 chưa xác định, 50 ngoài phạm vi và 200 chưa đến.

Với một rule đã có phạm vi ứng viên `N = PASS + FAIL + INSUFFICIENT_DATA`:

```text
lower_possible_failure_share = FAIL / N
upper_possible_failure_share = (FAIL + INSUFFICIENT_DATA) / N
```

Khoảng này là **biên kịch bản bảo thủ**, không phải khoảng tin cậy thống kê. Nếu một phần chưa xác định sau này được chứng minh **ngoài phạm vi**, mẫu số áp dụng cuối cùng thay đổi và phải tính lại. Nếu tập rỗng hoặc mẫu số bằng 0, báo **không xác định** thay vì 0%/100%.

### 8.1. SQL tổng hợp P/F/U/A theo một rule

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN discount_pct IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN discount_pct BETWEEN 0 AND 100 THEN 'PASS'
        ELSE 'FAIL'
    END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
),
counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
)
SELECT
    total_rows,
    pass_rows, fail_rows, insufficient_rows, not_applicable_rows,
    pass_rows + fail_rows + insufficient_rows AS candidate_rows,
    ROUND(
        (pass_rows + fail_rows)::numeric
        / NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS decision_coverage,
    ROUND(
        fail_rows::numeric
        / NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS confirmed_invalid_rate_on_candidates,
    CASE
        WHEN total_rows = 0 THEN 'INSUFFICIENT_DATA'
        WHEN fail_rows > 0 THEN 'FAIL'
        WHEN insufficient_rows > 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS zero_tolerance_rule_result
FROM counts;
```

Rule `discount_pct` trong ví dụ **áp dụng cho mọi dòng đã nhận**, vì thế `not_applicable_rows` sẽ bằng 0. Ở rule có điều kiện (ví dụ `tracking_number` chỉ cho giao hàng), phải sinh `NOT_APPLICABLE` khi có bằng chứng rõ và loại nhóm đó khỏi mẫu số áp dụng.

Kết quả `FAIL` ở cấp **zero tolerance** có nghĩa ít nhất một dòng đã được xác nhận vi phạm, không có nghĩa 100% dòng đều vi phạm. Nếu nghiệp vụ cho phép tỷ lệ vi phạm tối đa, phải định nghĩa một **quy tắc tổng hợp theo ngưỡng** thay vì sao chép chính sách zero tolerance.

### 8.2. Ngưỡng phải xét phần chưa đánh giá

Giả sử mục tiêu là “tỷ lệ mã sai không quá 1%” và “bao phủ quyết định ít nhất 99%”. Khi `F/N = 0,8%` nhưng `(F+U)/N = 3%`, chưa thể xác nhận đạt mục tiêu vì những dòng `U` có thể trở thành lỗi. Ngược lại, nếu `F/N > 1%` thì mục tiêu đã bị bác bỏ trên tập ứng viên ngay cả khi một số dòng chưa kết luận.

Nếu có **mã quan trọng** mà một vi phạm có thể ảnh hưởng tiền hoặc tuân thủ, chính sách có thể chặn ngay không phụ thuộc tỷ lệ chung. Không được hạ thấp cảnh báo bằng cách bỏ nguồn/partition khó kiểm khỏi mẫu số.

## 9. Java 17: thiết kế kiểm tra range và code set

Java hỗ trợ kiểm đầu vào tại điểm ingest, trước khi dữ liệu được nạp vào kho. Ví dụ dưới đây dùng `BigDecimal` để so khoảng phần trăm và danh mục mã có **khoảng hiệu lực**. Tập code window được cung cấp từ nguồn đã quản trị; ví dụ không tự truy cập API.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;

public final class OrderValidityValidator {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA
    }

    public record Decision(
        String ruleId, Outcome outcome, String reasonCode
    ) {}

    public record CodeWindow(
        String sourceSystem,
        String code,
        LocalDate validFrom,
        LocalDate validToExclusive
    ) {}

    public record OrderRow(
        String sourceSystem,
        String status,
        LocalDate occurredOn,
        Integer quantity,
        Long totalAmountMinor,
        BigDecimal discountPct
    ) {}

    public static Decision quantityPositive(OrderRow row) {
        Objects.requireNonNull(row, "row");
        if (row.quantity() == null) {
            return new Decision(
                "QUANTITY_POSITIVE", Outcome.INSUFFICIENT_DATA,
                "QUANTITY_MISSING"
            );
        }
        if (row.quantity() <= 0) {
            return new Decision(
                "QUANTITY_POSITIVE", Outcome.FAIL,
                "QUANTITY_OUTSIDE_POSITIVE_RANGE"
            );
        }
        return new Decision(
            "QUANTITY_POSITIVE", Outcome.PASS, "QUANTITY_IN_RANGE"
        );
    }

    public static Decision amountNonNegative(OrderRow row) {
        Objects.requireNonNull(row, "row");
        if (row.totalAmountMinor() == null) {
            return new Decision(
                "AMOUNT_NON_NEGATIVE", Outcome.INSUFFICIENT_DATA,
                "AMOUNT_MISSING"
            );
        }
        return row.totalAmountMinor() >= 0
            ? new Decision("AMOUNT_NON_NEGATIVE", Outcome.PASS,
                           "AMOUNT_IN_RANGE")
            : new Decision("AMOUNT_NON_NEGATIVE", Outcome.FAIL,
                           "AMOUNT_NEGATIVE");
    }

    public static Decision discountPercentage(OrderRow row) {
        Objects.requireNonNull(row, "row");
        BigDecimal pct = row.discountPct();
        if (pct == null) {
            return new Decision(
                "DISCOUNT_PCT_RANGE", Outcome.INSUFFICIENT_DATA,
                "DISCOUNT_PCT_MISSING"
            );
        }
        if (pct.compareTo(BigDecimal.ZERO) < 0
                || pct.compareTo(BigDecimal.valueOf(100)) > 0) {
            return new Decision(
                "DISCOUNT_PCT_RANGE", Outcome.FAIL,
                "DISCOUNT_OUTSIDE_ZERO_TO_100"
            );
        }
        return new Decision(
            "DISCOUNT_PCT_RANGE", Outcome.PASS, "DISCOUNT_IN_RANGE"
        );
    }

    public static Decision statusMembership(
        OrderRow row,
        List<CodeWindow> approvedCodes,
        boolean referenceComplete
    ) {
        Objects.requireNonNull(row, "row");
        Objects.requireNonNull(approvedCodes, "approvedCodes");

        if (row.status() == null || row.status().isBlank()
                || row.sourceSystem() == null
                || row.occurredOn() == null) {
            return new Decision(
                "STATUS_ALLOWED_SET", Outcome.INSUFFICIENT_DATA,
                "STATUS_OR_CONTEXT_MISSING"
            );
        }
        if (!referenceComplete) {
            return new Decision(
                "STATUS_ALLOWED_SET", Outcome.INSUFFICIENT_DATA,
                "REFERENCE_CODE_SET_NOT_READY"
            );
        }

        boolean allowed = approvedCodes.stream().anyMatch(code ->
            Objects.equals(code.sourceSystem(), row.sourceSystem())
            && Objects.equals(code.code(), row.status())
            && !row.occurredOn().isBefore(code.validFrom())
            && (code.validToExclusive() == null
                || row.occurredOn().isBefore(code.validToExclusive()))
        );

        return allowed
            ? new Decision("STATUS_ALLOWED_SET", Outcome.PASS,
                           "STATUS_APPROVED_AT_EVENT_DATE")
            : new Decision("STATUS_ALLOWED_SET", Outcome.FAIL,
                           "STATUS_NOT_IN_APPROVED_SET");
    }
}
```

**Giới hạn có chủ đích của ví dụ:**

- `referenceComplete` phải được xác minh **bằng manifest/version, phạm vi nguồn và hiệu lực** từ pipeline, không thể đặt `true` chỉ vì danh sách không rỗng.
- Đoạn mã kiểm tính thuộc tập cho **một nguồn, một ngày**. Nếu hệ thống có `code_set_version` cần thêm trường phiên bản vào `CodeWindow`, `OrderRow` hoặc tham số theo run và lọc đúng version.
- `OrderRow.status()` không được tự `toUpperCase()` hoặc `trim()` để sửa dữ liệu nếu hợp đồng phân biệt mã theo chữ hoa/thường; cùng một quy tắc chuẩn hóa phải được dùng nhất quán tại SQL và Java.
- `quantityPositive` và `amountNonNegative` chỉ kiểm **range của giá trị đã biết**; kiểm trường bắt buộc là rule completeness độc lập. Nếu `quantity` không áp dụng cho một loại đơn, phải thêm nhánh phạm vi riêng trước khi gọi rule.
- Java `Long` và `BigDecimal` tránh một số vấn đề biểu diễn, nhưng dữ liệu đầu vào vẫn cần được parse với kiểm lỗi, đơn vị và phạm vi tối đa phù hợp.
- Các rule ở mức dòng không tự phát hiện **khóa trùng**, **thiếu cả batch**, **mâu thuẫn liên bảng** hoặc **nguồn đến muộn**; cần kiểm tập dữ liệu bằng SQL và giám sát pipeline.

### 9.1. Các ca kiểm thử bắt buộc

| Tình huống | Rule | Kỳ vọng |
| --- | --- | --- |
| `quantity = null` | `QUANTITY_POSITIVE` | `INSUFFICIENT_DATA`; rule `QUANTITY_REQUIRED` có thể `FAIL`. |
| `quantity = 0` | `QUANTITY_POSITIVE` | `FAIL` nếu quy tắc áp dụng. |
| `quantity = 1` | `QUANTITY_POSITIVE` | `PASS`. |
| `totalAmountMinor = -1` | `AMOUNT_NON_NEGATIVE` | `FAIL`. |
| `totalAmountMinor = 0` | `AMOUNT_NON_NEGATIVE` | `PASS`. |
| `discountPct = 100.00` | `DISCOUNT_PCT_RANGE` | `PASS` theo khoảng đóng. |
| `discountPct = 100.01` | `DISCOUNT_PCT_RANGE` | `FAIL`. |
| Mã có hiệu lực tại `occurredOn` | `STATUS_ALLOWED_SET` | `PASS` khi tham chiếu đầy đủ. |
| Mã hết hiệu lực trước `occurredOn` | `STATUS_ALLOWED_SET` | `FAIL` nếu tham chiếu đã xác nhận đủ. |
| Bảng mã chưa đồng bộ | `STATUS_ALLOWED_SET` | `INSUFFICIENT_DATA`, không báo mọi mã sai. |

## 10. Tích hợp rule vào pipeline, xử lý lỗi và giám sát

```mermaid
flowchart TD
    A["Hợp đồng dữ liệu và phiên bản bảng mã"] --> B["Ingest + manifest + watermark"]
    B --> C["Profiling: phân phối, NULL, min/max, mã lạ"]
    C --> D["Kiểm range/domain/code set SQL hoặc Java"]
    D --> E{"Kết quả rule"}
    E -->|PASS| F["Ghi kết quả, tiếp tục các rule khác"]
    E -->|FAIL| G["Ghi vi phạm, cách ly / sửa nguồn"]
    E -->|INSUFFICIENT| H["Kiểm tham chiếu, chờ dữ liệu và recheck"]
    G --> I["Xử lý lại idempotent + kiểm hồi quy"]
    H --> D
    I --> D
    F --> J["Tổng hợp chỉ số + theo dõi drift"]
    J --> C
```

### 10.1. Bản ghi kết quả nên giữ gì?

Một ví dụ minh họa, không phải schema bắt buộc:

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.orders_snapshot"
dataset_version: "snapshot-20261210-0955"
record_key: "O102"
rule_id: "STATUS_ALLOWED_SET"
rule_version: "2.0"
outcome: "INSUFFICIENT_DATA"
reason_code: "REFERENCE_CODE_SET_NOT_READY"
source_system: "WEB_A"
observed_value: "PENDING_X"
code_set_version: "2026-12-10"
effective_on: "2026-12-10"
evaluated_at: "2026-12-10T10:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "order-data-producer"
recheck_at: "2026-12-10T10:15:00+07:00"
```

Khi bảng mã đã sẵn sàng, rule được chạy lại trên cùng snapshot và ngữ cảnh để cập nhật kết luận mới, đồng thời **giữ lịch sử kết quả**. Trong log thực tế cần tránh lưu dữ liệu cá nhân không cần thiết; có thể giữ giá trị mã nghiệp vụ và khóa truy vết với quyền truy cập phù hợp.

### 10.2. Chọn hành động cho từng kết luận

| Trạng thái | Hành động |
| --- | --- |
| **`PASS`** | Lưu kết quả cùng rule/version và tiếp tục kiểm các chiều chất lượng khác. |
| **`FAIL`** | Chỉ rõ giá trị, rule, biên hoặc tập mã bị vi phạm; đánh giá ảnh hưởng và chặn/quarantine/alert theo severity. |
| **`INSUFFICIENT_DATA`** | Ghi tiền đề thiếu (giá trị, nguồn, watermark, code set), owner và hạn đánh giá lại. |
| **`NOT_APPLICABLE`** | Ghi chính sách loại khỏi phạm vi, không coi là bản ghi `PASS` của rule này. |
| **Lỗi thực thi rule** | Ghi `execution_status` và lỗi hạ tầng riêng; không gọi dữ liệu sai khi SQL timeout. |

Khi sửa dữ liệu, cần **sửa tại nguồn hoặc theo quy trình được phê duyệt**, lưu bản gốc, phát hành lại theo cách idempotent và đo kết quả sau xử lý. Không tự đổi mọi trạng thái lạ thành `'CREATED'`, cắt `discount_pct = 150` xuống 100 hoặc đổi tổng tiền âm thành 0 để “qua được rule”: việc đó có thể làm sai ý nghĩa giao dịch và che giấu lỗi nguồn.

### 10.3. Tránh báo sai và bỏ sót

| Vấn đề | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| **Báo sai** mã mới hợp lệ | Local allowed set chưa cập nhật đúng version | Quản trị bảng mã hiệu lực, kiểm version/watermark trước khi đánh giá. |
| **Báo sai** `discount_pct = 100` | Dùng `< 100` dù chính sách cho phép 100% | Test biên và ghi rõ khoảng đóng/mở. |
| **Báo sai** số âm ở bảng hoàn tiền | Áp miền của tổng tiền đơn cho số điều chỉnh có dấu | Chốt grain và ngữ nghĩa trường trước khi chọn range. |
| **Bỏ sót** dữ liệu thiếu | `WHERE value NOT IN (...)` bỏ qua `NULL` | Kiểm `NULL`/placeholder riêng và rule completeness. |
| **Bỏ sót** mã sai | Tự cập nhật allowed set bằng mọi mã mới quan sát | Chỉ dùng tập được duyệt, có owner và lịch sử thay đổi. |
| **Bỏ sót** nguồn không đến | Chỉ kiểm trên bảng đã nhận và thấy 0 dòng vi phạm | Đối soát manifest, số khóa, watermark và lịch nguồn. |
| **Sai lệch SQL/Java** | Chuẩn hóa chuỗi hoặc thang đơn vị khác nhau | Tập test chung, rule version và quy ước parse/normalize thống nhất. |

### 10.4. Dashboard theo batch và theo rule

Nên công bố: số đầu vào dự kiến và đã nhận, số `PASS/FAIL/U/N/A`, mẫu số, tỷ lệ lỗi theo rule, số mã mới, số mã hết hiệu lực, số giá trị ngoài cận, số dòng thiếu tiền đề, độ mới bảng tham chiếu, lỗi chạy rule, thời gian xử lý và tỷ lệ sau khi sửa.

Đối với drift, hãy phân tích theo nguồn/tenant/ngày/loại giao dịch thay vì chỉ nhìn một phần trăm toàn doanh nghiệp. Một giá trị hiếm bất thường không nhất thiết là sai, nhưng tăng đột biến số mã chưa xác định có thể là dấu hiệu **schema/code set mới**, lỗi mapping hoặc ingest không đồng bộ.

## 11. Bài thực hành

### Bài 1 — Phân biệt miền, khoảng và tập mã

Cho các quy tắc:

1. `quantity` là số nguyên và lớn hơn 0.
2. `discount_pct` nằm trong `[0,100]`.
3. `order_status` thuộc tập trạng thái của `WEB_A` có hiệu lực tại ngày đơn.
4. `customer_id` bắt buộc với khách đã đăng ký.

**Yêu cầu:** Phân loại quy tắc nào thiên về miền/kiểu, khoảng, tập mã và completeness có điều kiện.

**Đáp án:** (1) miền kiểu số nguyên kèm range dương; (2) range đóng; (3) allowed code set có hiệu lực thời gian; (4) completeness có điều kiện, không tự đồng nhất với validity.

### Bài 2 — Xét giá trị biên

Rule `discount_pct BETWEEN 0 AND 100` áp dụng trên trường kiểu `NUMERIC`. Phân loại:

| Giá trị | Kết luận của **rule range** | Lý do |
| --- | --- | --- |
| `-0.1` | `FAIL` | Nhỏ hơn 0. |
| `0` | `PASS` | Cận dưới được bao gồm. |
| `50.5` | `PASS` | Nằm trong khoảng. |
| `100` | `PASS` | Cận trên được bao gồm. |
| `100.01` | `FAIL` | Vượt cận trên. |
| `NULL` | `INSUFFICIENT_DATA` | Không đủ giá trị để so range; rule bắt buộc riêng có thể `FAIL`. |

**Câu hỏi thêm:** Nếu nguồn lưu tỷ lệ trên thang `[0,1]`, kết luận với 50.5 có còn `PASS` không? **Không**, vì đơn vị/thang đo khác; phải đổi định nghĩa rule và test tương ứng.

### Bài 3 — Tập mã thay đổi theo thời gian

Một mã `RETURNED` được bổ sung cho nguồn `WEB_A` với `valid_from = 2026-12-01`, `valid_to = NULL` (chưa có hạn kết thúc), và phiên bản tham chiếu đã được duyệt đầy đủ.

**Yêu cầu:** Đánh giá `RETURNED` ở ngày 2026-11-30, 2026-12-01 và 2026-12-05. Giả sử không có cửa sổ hiệu lực nào khác.

**Đáp án:** 2026-11-30 `FAIL` vì chưa có hiệu lực; 2026-12-01 và 2026-12-05 `PASS`. Nếu bảng mã chưa đồng bộ đầy đủ tại thời điểm chạy, **chưa được** kết luận `FAIL` chỉ từ việc không tìm thấy mã; cần `INSUFFICIENT_DATA` và yêu cầu đối soát.

### Bài 4 — Tính tỷ lệ đúng mẫu số

Một batch kỳ vọng 5.000 bản ghi theo manifest độc lập, mới nhận 4.800. Rule trạng thái có `P=4.500`, `F=120`, `U=130`, `A=50`.

Tính arrival coverage, decision coverage, tỷ lệ `FAIL` đã xác nhận trên tập ứng viên và cận trên bảo thủ của tỷ lệ lỗi.

**Đáp án:**

```text
arrival_coverage = 4,800 / 5,000 = 96%
N = 4,500 + 120 + 130 = 4,750
D = 4,500 + 120 = 4,620
decision_coverage = 4,620 / 4,750 ≈ 97.26%
confirmed_invalid_rate = 120 / 4,750 ≈ 2.53%
upper_possible_invalid_rate = (120 + 130) / 4,750 ≈ 5.26%
```

Không có quyền kết luận về **200 bản ghi chưa đến**. Nếu một mã xuất hiện nhiều trong số 130 trường hợp `U`, cần kiểm bảng tham chiếu và phiên bản, không tự gọi tất cả là đạt hay không đạt.

### Bài 5 — Thực hành SQL/Java

1. Viết SQL báo `PASS/FAIL/INSUFFICIENT_DATA` cho `quantity > 0`, kiểm riêng `quantity IS NULL`; xem kết quả khi `quantity = 0`.
2. Viết SQL `NOT EXISTS` để tìm mã `currency_code` không thuộc bảng `ref_currency_codes` **đúng source, thời gian và version**; có guard rằng ref table đã đồng bộ đầy đủ.
3. Bổ sung `code_set_version` vào Java `CodeWindow` và lọc version. Viết ca test tại ngày bằng `valid_from`, đúng `valid_to` và một ngày sau.
4. Giả lập rule chạy khi bảng mã tham chiếu trống do lỗi sync: kiểm xem code có trả `INSUFFICIENT_DATA` thay vì `FAIL` tất cả không.
5. Tạo lô không có bản ghi: xác nhận dashboard hiển thị **không có dữ liệu/không xác định** và kiểm completeness cấp batch bằng manifest.

### Bài 6 — Đánh giá các phát biểu

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Giá trị đúng kiểu luôn hợp lệ.” | **Sai** | Miền nghiệp vụ có thể hẹp hơn kiểu dữ liệu. |
| “`BETWEEN 0 AND 100` gồm cả 0 và 100.” | **Đúng** | Cả hai cận được bao gồm. |
| “`NULL` trong `WHERE x NOT IN (...)` luôn được chọn.” | **Sai** | Điều kiện là `UNKNOWN`; `WHERE` bỏ dòng đó. |
| “Cùng một mã có thể hợp lệ ở nguồn này nhưng không hợp lệ ở nguồn khác.” | **Đúng** | Phải xét code set và mapping theo nguồn. |
| “Mã cũ bị ngừng hôm nay thì mọi giao dịch lịch sử mang mã đó đều sai.” | **Sai** | Phải xét thời gian có hiệu lực tại mốc nghiệp vụ. |
| “0 đồng luôn không hợp lệ với tổng tiền đơn.” | **Sai** | Có thể là khuyến mại hoặc điều chỉnh hợp lệ tùy chính sách. |
| “0 dòng vi phạm trong bảng trống chứng minh dữ liệu nguồn đạt validity 100%.” | **Sai** | Chưa có bằng chứng đủ dữ liệu để đánh giá. |
| “Java và SQL phải dùng cùng quy ước chuẩn hóa, đơn vị và version rule.” | **Đúng** | Nếu không sẽ tạo kết luận không nhất quán giữa các tầng. |

## 12. Ghi nhớ

- **Miền giá trị** là ràng buộc về những giá trị có thể chấp nhận; **khoảng giá trị** và **tập mã cho phép** là hai cách xác định miền theo ngữ nghĩa nghiệp vụ.
- Kiểm đúng **cận, kiểu, đơn vị, nguồn, phiên bản và thời điểm hiệu lực**. Một mã mới hoặc giá trị hiếm chưa đủ để khẳng định lỗi.
- **`NULL`/trống, mã ngoài tập, giá trị vượt cận và thiếu tham chiếu** là các tình huống khác nhau; lưu `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` đúng phạm vi từng rule và không che giấu lỗi thực thi.
- Chỉ số chất lượng cần **số lượng, mẫu số, độ bao phủ quyết định và độ bao phủ nguồn**; đừng tuyên bố 100% đạt trên batch thiếu hoặc bảng rỗng.
- Đưa quy tắc vào hệ thống bằng **data profiling, SQL/Java, bảng mã quản trị, kiểm thử biên, đối soát, xử lý bản ghi lỗi và giám sát pipeline**, kết hợp với các chiều đầy đủ, chính xác, nhất quán, duy nhất và kịp thời.
