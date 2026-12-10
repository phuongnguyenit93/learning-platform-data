# Xác định trường bắt buộc theo điều kiện nghiệp vụ

> **Chương:** Tính đầy đủ  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Xác định khi nào một trường dữ liệu phải có giá trị dựa trên **loại đối tượng, trạng thái, kênh xử lý, thời điểm và chính sách nghiệp vụ**; thiết kế quy tắc completeness có điều kiện, tính tỷ lệ đúng mẫu số, xử lý bản ghi lỗi và triển khai bằng SQL/Java.

## 1. Vì sao `NOT NULL` chưa đủ?

Giả sử bảng đơn hàng có `customer_id`:

- Đơn của khách đã đăng ký **phải có** `customer_id`.
- Đơn của khách mua không cần tài khoản (**khách vãng lai**) có thể **không có** `customer_id`.
- Đơn chưa được phân loại loại khách cần chờ nguồn làm giàu trước khi xác định liệu `customer_id` có bắt buộc hay không.

Nếu áp dụng `customer_id IS NOT NULL` cho toàn bộ bảng, những đơn khách vãng lai hợp lệ bị đánh dấu sai. Nếu cho phép `customer_id` rỗng ở mọi đơn, lỗi của khách đã đăng ký bị bỏ sót.

Vấn đề ở đây là **tính đầy đủ theo điều kiện nghiệp vụ (*conditional completeness*)**. Một trường không bắt buộc **trong mọi tình huống**, nhưng có thể bắt buộc **khi một điều kiện được thỏa**.

| Bản ghi | `customer_type` | `customer_id` | Kết luận của quy tắc mã khách |
| --- | --- | --- | --- |
| O101 | `REGISTERED` | `C001` | **Đạt:** trường bắt buộc có giá trị. |
| O102 | `REGISTERED` | `NULL` | **Không đạt:** thiếu trường bắt buộc. |
| O103 | `GUEST` | `NULL` | **Không áp dụng:** chính sách cho phép thiếu mã. |
| O104 | `NULL` | `NULL` | **Chưa đủ dữ liệu đánh giá:** chưa biết loại khách. |

Nhận định cần nhớ: **thiếu giá trị là một quan sát; vi phạm tính đầy đủ là kết luận dựa trên quy tắc và ngữ cảnh**.

## 2. Các loại yêu cầu về tính đầy đủ

| Loại yêu cầu | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Bắt buộc vô điều kiện** (*unconditional required*) | Phải có giá trị ở mọi bản ghi thuộc bảng/phạm vi đã xác định. | `order_id` bắt buộc ở mọi đơn hàng đã xuất bản. |
| **Bắt buộc theo điều kiện** (*conditionally required*) | Chỉ bắt buộc khi vị từ điều kiện nghiệp vụ đúng. | `customer_id` bắt buộc nếu `customer_type = 'REGISTERED'`. |
| **Bắt buộc theo trạng thái** | Chỉ bắt buộc sau khi quy trình đi đến trạng thái cụ thể. | `shipped_at` bắt buộc khi `order_status = 'SHIPPED'`. |
| **Bắt buộc theo kênh/loại giao dịch** | Tùy phương thức thực hiện. | `gateway_transaction_id` bắt buộc cho thanh toán qua cổng sau khi đã thu tiền và hoàn tất đồng bộ. |
| **Bắt buộc theo quyền hạn/đơn vị/hiệu lực** | Áp dụng theo nhóm đối tượng, khu vực hoặc phiên bản chính sách. | `tax_id` có thể bắt buộc với một nhóm khách doanh nghiệp theo chính sách đã chốt. |
| **Bắt buộc ít nhất một trong nhiều trường** (*at least one*) | Một nhóm trường phải có tối thiểu một giá trị. | Với kênh liên hệ cho phép, có `email` **hoặc** `phone`. |
| **Bắt buộc cùng nhau** (*all-or-none / co-required*) | Nếu có một thành phần thì phải có các thành phần còn lại, theo hợp đồng. | Khi khai báo địa chỉ giao hàng, `country_code` và `postal_code` có thể phải đi cùng nhau nếu chính sách khu vực yêu cầu. |
| **Bắt buộc đúng thời điểm** (*time-bound required*) | Có thể thiếu tạm thời trong khoảng làm giàu, nhưng phải có trước hạn cam kết. | Mã xác nhận thanh toán có thể đến chậm; hết SLA mới được kết luận lỗi đối với quy tắc tương ứng. |

Các kiểu bắt buộc này có thể kết hợp. Ví dụ `tracking_number` chỉ bắt buộc khi `delivery_method = 'SHIPPING'`, `order_status = 'SHIPPED'` **và** nhà vận chuyển được hợp đồng yêu cầu mã theo dõi.

**Không nên lấy tên cột để suy ra bắt buộc.** Tên `customer_id`, `transaction_id`, `completed_at` chỉ gợi ý nghiệp vụ; cần người sở hữu xác nhận định nghĩa, trạng thái và các ngoại lệ.

### 2.1. Sự khác nhau giữa `NULL`, chuỗi rỗng và giá trị nghiệp vụ

Trong SQL, `NULL` nghĩa là không có giá trị được lưu. Với cột text, các giá trị `''` và `'   '` thường cũng phải được coi là **thiếu** khi đánh giá mã định danh. Nhưng:

- `0` là **một giá trị đã có**, không tự động là thiếu. Ví dụ số tiền 0 có thể hợp lệ theo chính sách khuyến mại.
- `false` của cột boolean là **một giá trị xác định**, khác `NULL`.
- Chuỗi `'UNKNOWN'`, `'N/A'` hoặc `'-'` có thể là **mã thay thế thiếu dữ liệu** ở một nguồn, nhưng chỉ nên coi là thiếu sau khi thống nhất từ điển giá trị và quy tắc chuẩn hóa.
- Một mã có đủ ký tự vẫn có thể **không hợp lệ** hoặc **không chính xác**. Completeness `PASS` không chứng minh validity hoặc accuracy.

Cần lưu cả **giá trị gốc** và kết quả chuẩn hóa có thể truy vết; tránh tùy ý điền mã giả để làm tỷ lệ thiếu thấp đi.

## 3. Mô hình hóa quy tắc theo ngữ cảnh

Một quy tắc đầy đủ có điều kiện có thể diễn đạt:

```text
Nếu điều kiện áp dụng C(record, context) = TRUE
thì trường F(record) phải PRESENT.
```

Ở dạng logic:

\[
C(r) \Rightarrow \operatorname{present}(F(r))
\]

Tuy nhiên, trong dữ liệu thực tế, `C(r)` đôi khi **chưa xác định** vì thiếu thông tin. Khi đó, không thể coi `C = UNKNOWN` là `FALSE` để tự động miễn trừ.

Một đặc tả rule nên có:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `rule_id`, `rule_version` | Định danh và phiên bản để tái lập kết quả | `REGISTERED_CUSTOMER_ID`, `1.0` |
| `dataset`, `grain`, `scope` | Dữ liệu nào và một bản ghi đại diện cho điều gì | Một dòng cho trạng thái hiện tại của mỗi đơn |
| `applicability_condition` | Điều kiện trường phải có giá trị | `customer_type = 'REGISTERED'` |
| `required_field` | Trường phải có giá trị | `customer_id` |
| `presence_policy` | Thế nào được tính là đã có giá trị | Không `NULL`, không rỗng sau `TRIM` |
| `effective_from` và `exceptions` | Thời gian và ngoại lệ chính sách | Khách vãng lai ngoài phạm vi |
| `required_evidence` | Cần nguồn nào để quyết định áp dụng | `customer_type` từ hệ thống khách hàng |
| `grace_period`, `watermark` | Khi nào dữ liệu được xem là sẵn sàng để kết luận | Chờ hoàn tất làm giàu trong SLA đã thống nhất |
| `owner`, `severity`, `action` | Ai chịu trách nhiệm, phản ứng khi lỗi | Nhóm dữ liệu khách hàng; cách ly hoặc cảnh báo |

### 3.1. Không trộn quy tắc có điều kiện với quy tắc tiền đề

Giả sử `customer_type` rỗng:

- Rule **`CUSTOMER_TYPE_REQUIRED`** có thể `FAIL` khi loại khách là thông tin bắt buộc tại thời điểm xuất bản.
- Rule **`REGISTERED_CUSTOMER_ID`** là `INSUFFICIENT_DATA`, vì chưa biết nó có áp dụng cho đơn này không.

Một bản ghi có thể **đồng thời** mang kết quả `FAIL` ở rule tiền đề và `INSUFFICIENT_DATA` ở rule phụ thuộc. Đây không phải mâu thuẫn: chúng trả lời hai câu hỏi khác nhau.

Nếu việc làm giàu `customer_type` có SLA, trạng thái tiền đề có thể **chưa đủ dữ liệu** khi vẫn trong hạn và **không đạt SLA** sau khi hết hạn. Việc quá hạn không tự cho biết đơn thuộc loại khách nào.

### 3.2. Chốt phạm vi trước khi viết `CASE`

Ví dụ `tax_id` chỉ bắt buộc với khách doanh nghiệp **trong thị trường mà chính sách hiện hành yêu cầu**. Điều kiện `customer_kind = 'COMPANY'` một mình có thể quá rộng. Phải xác nhận thêm thị trường, loại hợp đồng, ngày hiệu lực và ngoại lệ.

Đừng tự suy đoán luật từ một tên trường; yêu cầu cụ thể phải do bộ phận nghiệp vụ/pháp chế hoặc hợp đồng dữ liệu cung cấp, có phiên bản và nguồn tra cứu. Nếu chưa chốt điều kiện, hãy ghi trạng thái **chưa xác định**, không biến suy đoán thành rule chặn dữ liệu.

## 4. Trường hợp thực tế: những điều kiện bắt buộc thường gặp

Giả sử hệ thống `orders_snapshot` giữ trạng thái mới nhất của đơn hàng; một `order_id` ứng với một đơn trong nguồn đã chốt.

| Rule minh họa | Điều kiện áp dụng | Trường bắt buộc | Ngoại lệ/phần chưa xác định |
| --- | --- | --- | --- |
| `ORDER_ID_REQUIRED` | Mọi đơn đã nhận | `order_id` | Không có miễn trừ khi đơn thuộc phạm vi. |
| `REGISTERED_CUSTOMER_ID` | `customer_type = 'REGISTERED'` | `customer_id` | `GUEST`: ngoài phạm vi; `customer_type` chưa biết: chờ. |
| `PAID_CARD_TRANSACTION_ID` | `payment_method = 'CARD'` và `payment_status = 'PAID'`, nguồn cổng đã đủ đồng bộ | `gateway_transaction_id` | Tiền mặt/chuyển khoản: ngoài phạm vi; thiếu watermark: chờ. |
| `SHIPPED_AT_REQUIRED` | `order_status = 'SHIPPED'` | `shipped_at` | Chưa giao cho hãng vận chuyển: chưa đến giai đoạn bắt buộc. |
| `TRACKING_REQUIRED` | `delivery_method = 'SHIPPING'`, `order_status = 'SHIPPED'`, `carrier_tracking_required = true` | `tracking_number` | Nhận tại cửa hàng: ngoài phạm vi; chưa rõ cờ hãng vận chuyển: chờ. |
| `CONTACT_CHANNEL_PRESENT` | Khách đã chọn kênh liên hệ trực tiếp theo chính sách | Ít nhất một trong `email`, `phone` | Có thể có kênh liên hệ khác được hợp đồng cho phép. |

**Các rule trong bảng là giả định cho bài học**, không phải tiêu chuẩn bắt buộc cho mọi doanh nghiệp. Đặc biệt, trường `PAID` phải có nghĩa rõ ràng (đã *capture* hay chỉ *authorize*); không thể kết luận thiếu mã giao dịch khi bảng tham chiếu chưa hoàn tất đồng bộ.

### 4.1. Nhánh điều kiện `AND` và `OR`

Với `TRACKING_REQUIRED`, điều kiện bắt buộc là **hội** (`AND`) của ba điều kiện. Nếu một nhánh chắc chắn sai (ví dụ `delivery_method = 'PICKUP'`), rule có thể không áp dụng. Nếu chưa biết một nhánh cần thiết để quyết định phạm vi, kết quả là chưa xác định, trừ khi đã có nhánh khác đủ chứng minh rule không áp dụng.

Với `CONTACT_CHANNEL_PRESENT`, điều kiện **đủ trường** là **tuyển** (`OR`):

```text
has_email OR has_phone
```

Đó là quy tắc “ít nhất một”, **không** phải “bắt buộc cả hai”. Nếu quy định phải có **chính xác một** kênh, cần rule khác (exclusive-or) và phải ghi rõ vì sao hai kênh cùng tồn tại lại bị cấm.

### 4.2. Các trạng thái của một phép đánh giá

| Kết quả | Khi nào ghi nhận? | Hành động thường gặp |
| --- | --- | --- |
| **`PASS`** | Đã xác định rule áp dụng và trường bắt buộc đã có giá trị theo presence policy. | Ghi kết quả và bằng chứng. |
| **`FAIL`** | Đã xác định rule áp dụng, hết các điều kiện chờ nếu có, nhưng trường vẫn thiếu. | Ghi bản ghi lỗi, phân loại mức độ, sửa nguồn/cách ly/xử lý lại. |
| **`NOT_APPLICABLE`** | Đủ bằng chứng xác nhận rule không áp dụng. | Loại khỏi mẫu số của rule, vẫn kiểm các rule độc lập. |
| **`INSUFFICIENT_DATA`** | Thiếu thông tin để biết rule có áp dụng hoặc để kết luận tại thời điểm hiện tại. | Ghi lý do, nguồn còn thiếu, người phụ trách, hạn đánh giá lại. |

Kết quả kỹ thuật `RULE_EXECUTION_ERROR` (SQL timeout hoặc mất kết nối) nên lưu ở **`execution_status` riêng**; không coi đó là `FAIL` chất lượng dữ liệu. Khi rule chưa thể chạy, kết luận chất lượng tương ứng thường chưa đủ bằng chứng.

## 5. Quy trình quyết định có điều kiện

```mermaid
flowchart TD
    A["Đọc rule + bản ghi + ngữ cảnh"] --> B{"Có đủ căn cứ xác định phạm vi?"}
    B -->|Không| C["INSUFFICIENT_DATA: yêu cầu thêm bằng chứng"]
    B -->|Có| D{"Rule có áp dụng không?"}
    D -->|Không| E["NOT_APPLICABLE"]
    D -->|Có| F{"Trường bắt buộc đã có giá trị?"}
    F -->|Có| G["PASS"]
    F -->|Không| H{"Đã hết thời hạn chờ theo chính sách?"}
    H -->|Chưa| C
    H -->|Đã hết hoặc không có grace| I["FAIL: ghi vi phạm và nguyên nhân"]
    C --> J["Theo dõi watermark / recheck / SLA"]
```

Tổ chức đánh giá theo các bước:

1. **Xác nhận định nghĩa:** trường nào, grain nào, phiên bản chính sách nào, nguồn nào là nguồn chuẩn?
2. **Xác định phạm vi áp dụng:** biết chắc bản ghi thuộc loại phải có trường hay biết chắc được miễn? Nếu không, ghi **chưa đủ dữ liệu**.
3. **Kiểm presence của trường:** chuẩn hóa `NULL`, chuỗi rỗng, dấu cách và mã placeholder theo hợp đồng.
4. **Xem thời gian/sự kiện làm giàu:** trường bắt buộc ngay lúc ingest hay chỉ khi đơn đi đến trạng thái/hết SLA?
5. **Kết luận theo từng rule:** lưu `PASS/FAIL/NOT_APPLICABLE/INSUFFICIENT_DATA` cùng `reason_code` và dấu vết dữ liệu.
6. **Theo dõi trường hợp chưa xác định:** kiểm lại khi nguồn bổ sung, có watermark mới hoặc quá thời hạn cam kết; không để dữ liệu chờ vô hạn.

Một nhánh áp dụng được chứng minh sai chắc chắn có thể loại trừ rule dù nhánh khác thiếu. Ví dụ `delivery_method = 'PICKUP'` làm rule tracking vận chuyển không áp dụng dù `carrier_tracking_required` còn `NULL`, miễn là chính sách khẳng định không phải vận chuyển.

## 6. SQL PostgreSQL: kiểm trường bắt buộc theo loại khách

Giả định bảng `stg_orders` có `order_id text`, `customer_type text`, `customer_id text`, `batch_id text`. Dữ liệu là snapshot staging chưa loại bỏ dòng lỗi. `customer_type` theo hợp đồng chỉ nhận `REGISTERED` hoặc `GUEST`; giá trị khác/thiếu cần rule miền giá trị riêng.

### 6.1. Phân loại từng bản ghi

```sql
SELECT
    batch_id,
    order_id,
    customer_type,
    customer_id,
    CASE
        WHEN customer_type = 'GUEST' THEN 'NOT_APPLICABLE'
        WHEN customer_type = 'REGISTERED'
             AND NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'FAIL'
        WHEN customer_type = 'REGISTERED' THEN 'PASS'
        ELSE 'INSUFFICIENT_DATA'
    END AS assessment,
    CASE
        WHEN customer_type = 'GUEST' THEN 'GUEST_EXEMPT'
        WHEN customer_type = 'REGISTERED'
             AND NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'REGISTERED_CUSTOMER_ID_MISSING'
        WHEN customer_type = 'REGISTERED'
            THEN 'REGISTERED_CUSTOMER_ID_PRESENT'
        ELSE 'CUSTOMER_TYPE_UNRESOLVED'
    END AS reason_code
FROM stg_orders
WHERE batch_id = :batch_id;
```

Các tham số `:batch_id` do driver hoặc công cụ truy vấn cung cấp, **không phải biến PostgreSQL tự sinh**. Khi chạy trực tiếp có thể dùng binding của ứng dụng hoặc thay bằng giá trị được truyền tham số đúng cách.

Vì `NULL = 'REGISTERED'` cho SQL `UNKNOWN`, `CASE` đi đến nhánh `ELSE`. Nhờ vậy bản ghi thiếu `customer_type` không bị coi là khách vãng lai. Nếu nguồn trả `'OTHER'`, rule này chưa thể xác định điều kiện áp dụng; **rule miền giá trị `CUSTOMER_TYPE_ALLOWED` riêng** phải ghi `FAIL` cho mã không được hỗ trợ.

`BTRIM` xử lý khoảng trắng ở đầu/cuối, nhưng không tự nhận biết mọi khoảng trắng Unicode hoặc placeholder `'N/A'`. Các quy tắc chuẩn hóa khác cần được xác nhận, có version và áp dụng nhất quán giữa SQL/Java.

### 6.2. Đo kết quả có mẫu số rõ ràng

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN customer_type = 'GUEST' THEN 'NOT_APPLICABLE'
        WHEN customer_type = 'REGISTERED'
             AND NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'FAIL'
        WHEN customer_type = 'REGISTERED' THEN 'PASS'
        ELSE 'INSUFFICIENT_DATA'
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
    pass_rows + fail_rows AS decided_rows,
    pass_rows + fail_rows + insufficient_rows AS candidate_rows,
    ROUND(
        pass_rows::numeric /
        NULLIF(pass_rows + fail_rows, 0), 4
    ) AS completeness_among_decided,
    ROUND(
        fail_rows::numeric /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS confirmed_missing_share_on_candidates,
    ROUND(
        (pass_rows + fail_rows)::numeric /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 4
    ) AS decision_coverage,
    CASE
        WHEN total_rows = 0 THEN 'INSUFFICIENT_DATA'
        WHEN pass_rows + fail_rows + insufficient_rows = 0
            THEN 'NOT_APPLICABLE'
        WHEN fail_rows > 0 THEN 'FAIL'
        WHEN insufficient_rows > 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS zero_tolerance_rule_status
FROM counts;
```

Quy tắc tổng hợp ở trên sử dụng chính sách **không dung sai**: chỉ cần một vi phạm đã xác nhận thì kết quả rule của batch là `FAIL`; nếu chưa có vi phạm nhưng còn trường hợp chờ thì `INSUFFICIENT_DATA`. Một hệ thống có ngưỡng tỷ lệ lỗi cho phép cần một chính sách quyết định khác, được công bố rõ.

**Mẫu số cần phân biệt:** 

- `total_rows = P + F + U + A`: tất cả dòng đã nhận; `A` là dòng không áp dụng.
- `decided_rows = P + F`: đã biết rule áp dụng và có kết luận.
- `candidate_rows = P + F + U`: số dòng chưa xác nhận ngoài phạm vi, có thể vẫn chứa bản ghi sau này trở thành `NOT_APPLICABLE`.
- `completeness_among_decided = P/(P+F)`: tỷ lệ đủ trường **trên các dòng đã kết luận áp dụng**, không được gọi là completeness của toàn bộ nguồn.
- `decision_coverage = (P+F)/(P+F+U)`: mức có thể kết luận trên tập ứng viên; không thay thế **bao phủ tiếp nhận** từ nguồn.

Nếu `total_rows = 0` nhưng manifest dự kiến có đơn hàng, đây là vấn đề **completeness cấp batch**; không được gọi là 100% dữ liệu đủ chỉ vì không có dòng nào vi phạm.

### 6.3. Kiểm độc lập điều kiện tiên quyết

```sql
SELECT
    COUNT(*) AS rows_in_batch,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE customer_type IS NULL
           OR customer_type NOT IN ('REGISTERED', 'GUEST')
    ) AS invalid_customer_type,
    COUNT(*) FILTER (
        WHERE customer_type = 'REGISTERED'
          AND NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS missing_registered_customer_id
FROM stg_orders
WHERE batch_id = :batch_id;
```

Nhờ tách `invalid_customer_type`, ta biết bao nhiêu bản ghi chưa thể áp rule mã khách vì **điều kiện bị thiếu hoặc sai miền**. Trong một pipeline có dữ liệu lịch sử, giá trị `customer_type` và chính sách có thể thay đổi theo thời gian, nên chỉ áp dụng miền giá trị tương ứng phiên bản nguồn.

### 6.4. Phân biệt “bắt buộc ít nhất một” với “bắt buộc từng trường”

Giả sử đơn thuộc diện cần phương thức liên hệ và `email` hoặc `phone` đều được chấp nhận. Khi đó:

```sql
SELECT
    order_id,
    CASE
        WHEN NULLIF(BTRIM(email), '') IS NOT NULL
          OR NULLIF(BTRIM(phone), '') IS NOT NULL
            THEN 'PASS'
        ELSE 'FAIL'
    END AS contact_completeness
FROM stg_orders
WHERE contact_required IS TRUE;
```

Đây chỉ là kiểm **có ít nhất một giá trị**; chưa xác nhận email/phone đúng định dạng, được phép liên lạc hay còn hoạt động. Những yêu cầu đó thuộc validity/accuracy và chính sách sử dụng dữ liệu. Phần `contact_required IS NULL` phải được đưa vào một kết quả `INSUFFICIENT_DATA` hoặc rule tiền đề riêng, thay vì biến thành “không áp dụng” chỉ vì `WHERE` bỏ dòng đó.

## 7. Rule có điều kiện nhiều lớp và độ trễ làm giàu

Ví dụ: mã giao dịch cổng thanh toán phải có khi:

1. `payment_method = 'CARD'`.
2. `payment_status = 'PAID'`, với ngữ nghĩa `PAID` đã được chốt là đã thu tiền.
3. Hệ thống tham chiếu đã có đủ dữ liệu để kiểm mã giao dịch đến **hạn đối soát** của giao dịch.

Nếu `gateway_transaction_id` còn thiếu trong khoảng đồng bộ được phép, có thể ghi **`INSUFFICIENT_DATA`** tạm thời. Sau khi nguồn cổng đã đủ bằng chứng mà vẫn thiếu, kết luận **`FAIL`** theo rule.

### 7.1. Bảng ra quyết định

| `payment_method` | `payment_status` | Mã giao dịch | Watermark nguồn đã đủ? | Kết luận |
| --- | --- | --- | --- | --- |
| `BANK_TRANSFER` | `PAID` | Rỗng | Bất kỳ | `NOT_APPLICABLE` nếu phương thức chuyển khoản nằm ngoài rule cổng thẻ. |
| `CARD` | `PENDING` | Rỗng | Bất kỳ | `NOT_APPLICABLE` cho rule “đã thu tiền”. |
| `CARD` | `PAID` | Có mã | Có đủ căn cứ mã đúng nguồn | `PASS` về presence. |
| `CARD` | `PAID` | Rỗng | Chưa | `INSUFFICIENT_DATA`, cần theo dõi đối soát. |
| `CARD` | `PAID` | Rỗng | Đã | `FAIL` thiếu mã sau khi nguồn đồng bộ đầy đủ. |
| Không xác định | `PAID` | Rỗng | Chưa rõ | `INSUFFICIENT_DATA` về phạm vi áp dụng. |

**Watermark** phải đại diện cho mốc dữ liệu thực sự đã được nguồn đối soát cung cấp/đóng sổ, không phải chỉ thời gian job chạy gần nhất. Một job thành công nhưng không đọc được sự kiện mới chưa bảo đảm nguồn đã đủ dữ liệu.

### 7.2. SQL PostgreSQL có mốc đánh giá cố định

Giả sử bảng `order_payment_check` đã được chuẩn hóa một dòng cho mỗi đơn thanh toán; có `payment_method`, `payment_status`, `gateway_transaction_id`, `paid_at timestamptz`. Bảng `dq_run_context` có đúng một dòng cho mỗi `run_id`, gồm `evaluated_at` và `gateway_watermark`.

```sql
SELECT
    o.order_id,
    CASE
        WHEN o.payment_method IS NOT NULL
         AND o.payment_method <> 'CARD'
            THEN 'NOT_APPLICABLE'
        WHEN o.payment_status IS NOT NULL
         AND o.payment_status <> 'PAID'
            THEN 'NOT_APPLICABLE'
        WHEN o.payment_method IS NULL
          OR o.payment_status IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(o.gateway_transaction_id), '') IS NOT NULL
            THEN 'PASS'
        WHEN o.paid_at IS NULL
          OR c.gateway_watermark IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN c.gateway_watermark <
             o.paid_at + INTERVAL '10 minutes'
            THEN 'INSUFFICIENT_DATA'
        ELSE 'FAIL'
    END AS result_code
FROM order_payment_check AS o
CROSS JOIN dq_run_context AS c
WHERE c.run_id = :run_id
  AND o.batch_id = :batch_id;
```

**Các giả định quan trọng:** thời hạn 10 phút chỉ là ví dụ, `PAID` được hiểu là *đã thu tiền*, và `gateway_watermark` có khả năng xác nhận nguồn giao dịch đã đủ đến mốc đó. `evaluated_at` nên được ghi cùng run để tái lập kết quả; còn việc chờ dựa trên watermark nguồn. Nếu **không có một dòng** `dq_run_context` do hệ thống lỗi, `CROSS JOIN` khiến truy vấn không trả bản ghi nào: tầng điều phối phải ghi `RULE_EXECUTION_ERROR/INSUFFICIENT_DATA` cho cả run, **không** coi là tất cả đạt.

Trường hợp `paid_at` thiếu có thể là **`FAIL` của một rule timestamp bắt buộc độc lập**; kết quả `INSUFFICIENT_DATA` ở rule giao dịch vẫn cần được lưu. Mốc kiểm phải dùng cùng timezone và cùng nghĩa giữa các nguồn.

## 8. Java 17: thực thi và lưu kết quả theo từng quy tắc

Ví dụ Java 17 biểu diễn hai rule: bắt buộc mã khách cho đơn đã đăng ký và mã giao dịch thẻ khi đủ bằng chứng. Không hardcode các ngoại lệ không được nghiệp vụ chấp thuận.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ConditionalCompleteness {
    enum Outcome { PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE }

    record Evaluation(String ruleId, Outcome outcome, String reasonCode) {}

    record Order(
        String orderId,
        String customerType,
        String customerId,
        String paymentMethod,
        String paymentStatus,
        String gatewayTransactionId,
        Instant paidAt
    ) {}

    static Evaluation checkCustomerId(Order order) {
        Objects.requireNonNull(order, "order");
        if ("GUEST".equals(order.customerType())) {
            return new Evaluation(
                "REGISTERED_CUSTOMER_ID", Outcome.NOT_APPLICABLE,
                "GUEST_EXEMPT");
        }
        if (!"REGISTERED".equals(order.customerType())) {
            return new Evaluation(
                "REGISTERED_CUSTOMER_ID", Outcome.INSUFFICIENT_DATA,
                "CUSTOMER_TYPE_UNRESOLVED");
        }
        if (isBlank(order.customerId())) {
            return new Evaluation(
                "REGISTERED_CUSTOMER_ID", Outcome.FAIL,
                "REGISTERED_CUSTOMER_ID_MISSING");
        }
        return new Evaluation(
            "REGISTERED_CUSTOMER_ID", Outcome.PASS,
            "REGISTERED_CUSTOMER_ID_PRESENT");
    }

    static Evaluation checkCardTransactionId(
        Order order, Instant gatewayWatermark
    ) {
        Objects.requireNonNull(order, "order");
        String method = order.paymentMethod();
        String status = order.paymentStatus();

        if (method != null && !"CARD".equals(method)
                || status != null && !"PAID".equals(status)) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.NOT_APPLICABLE,
                "OUT_OF_CARD_PAID_SCOPE");
        }
        if (method == null || status == null) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.INSUFFICIENT_DATA,
                "PAYMENT_SCOPE_UNRESOLVED");
        }
        if (!isBlank(order.gatewayTransactionId())) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.PASS,
                "GATEWAY_ID_PRESENT");
        }
        if (order.paidAt() == null || gatewayWatermark == null) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.INSUFFICIENT_DATA,
                "PAYMENT_REFERENCE_NOT_READY");
        }
        Instant due = order.paidAt().plus(Duration.ofMinutes(10));
        if (gatewayWatermark.isBefore(due)) {
            return new Evaluation(
                "PAID_CARD_TRANSACTION_ID", Outcome.INSUFFICIENT_DATA,
                "WAITING_FOR_GATEWAY_WATERMARK");
        }
        return new Evaluation(
            "PAID_CARD_TRANSACTION_ID", Outcome.FAIL,
            "GATEWAY_TRANSACTION_ID_MISSING_AFTER_SLA");
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

Để sử dụng thực tế, cần đưa `rule_version`, `run_id`, `dataset_version`, `evaluation_time`, `scope`, `evidence_version` và `recheck_at` vào mô hình kết quả. Kiểm miền `customer_type` và `payment_method` nên có các rule validity riêng; nếu giá trị là `'OTHER'` ngoài hợp đồng, nó không tự trở thành ngoại lệ hợp lệ.

Đoạn Java không kiểm được **mất cả batch**, khóa trùng xuyên batch hoặc độ trễ pipeline tổng thể; cần SQL tập dữ liệu, manifest và giám sát ingest. Hàm `isBlank` xử lý khoảng trắng Unicode theo Java, có thể khác `BTRIM` của PostgreSQL: phải có **bộ dữ liệu kiểm thử thống nhất** và quy tắc chuẩn hóa chung nếu cần kết quả khớp tuyệt đối.

## 9. Thiết lập ngưỡng, tỷ lệ và bảng giám sát

Giả sử một batch đã có 8 dòng của rule mã khách, với kết quả:

| Trạng thái | Số bản ghi |
| --- | ---: |
| `PASS` | 2 |
| `FAIL` | 2 |
| `INSUFFICIENT_DATA` | 2 |
| `NOT_APPLICABLE` | 2 |

Tổng là 8 nhưng số **đã kết luận rule áp dụng** chỉ là `2 + 2 = 4`. Do đó:

```text
completeness_among_decided = 2 / 4 = 50%
decision_coverage          = 4 / 6 ≈ 66.67%
confirmed_missing_share    = 2 / 6 ≈ 33.33%
not_applicable_share       = 2 / 8 = 25%
```

Không được tuyên bố “50% đơn hàng toàn nguồn đã đủ dữ liệu mã khách”: phép đo chỉ nói **50% trong số các bản ghi đã được kết luận thuộc phạm vi của rule**. Hai bản ghi chưa xác định có thể trở thành khách đăng ký hoặc khách vãng lai; thiếu cả batch cũng chưa nằm trong mẫu số.

### 9.1. Cận dưới và cận trên của tỷ lệ thiếu

Trên tập ứng viên `N = P + F + U`, có thể trình bày biên bảo thủ:

```text
lower_confirmed_failure_bound = F / N
upper_possible_failure_bound  = (F + U) / N
```

Với ví dụ `P=2, F=2, U=2`: khoảng là `33,33%–66,67%`. Đây là **khoảng kịch bản của kết quả chưa biết**, không phải khoảng tin cậy thống kê. Nếu một số `U` sau này thành `NOT_APPLICABLE`, mẫu số áp dụng cuối cùng phải tính lại.

### 9.2. Chọn ngưỡng theo mục đích sử dụng

| Rule | Ngưỡng minh họa | Cách xử lý khi vi phạm |
| --- | --- | --- |
| `ORDER_ID_REQUIRED` | Không dung sai thiếu khóa | Chặn nạp đích/cách ly dòng theo chính sách. |
| `REGISTERED_CUSTOMER_ID` | Tỷ lệ thiếu tối đa do nghiệp vụ phê duyệt; luôn báo số `U` | Ghi ticket nguồn, làm giàu lại; chặn nếu mức độ ảnh hưởng vượt ngưỡng. |
| `PAID_CARD_TRANSACTION_ID` | Thời hạn có bằng chứng từ cổng được thống nhất | Chờ watermark, sau hạn lỗi đã xác nhận phải được xử lý. |
| `CONTACT_CHANNEL_PRESENT` | Có thể khác theo loại đơn, thị trường và kênh phục vụ | Thẩm định nghiệp vụ trước khi chặn bản ghi. |

Các ngưỡng trong bảng là **ví dụ định hướng**, không có ngưỡng chung cho mọi hệ thống. Một tỷ lệ lỗi thấp vẫn có thể không chấp nhận được khi ảnh hưởng đến định danh khóa, tuân thủ hoặc số tiền. Cần báo **số lỗi tuyệt đối**, **mẫu số**, **nhóm chưa đánh giá** và **mức nghiêm trọng**, không chỉ một phần trăm.

### 9.3. Tách completeness cấp trường, bản ghi và tập dữ liệu

| Cấp đo | Ví dụ | Rủi ro nếu chỉ nhìn một cấp |
| --- | --- | --- |
| **Trường theo điều kiện** | Trong khách đăng ký, `customer_id` không rỗng | Không phát hiện thiếu cả đơn chưa ingest. |
| **Bản ghi** | Mọi field đang bắt buộc trên đơn đã đủ | Gộp nhiều rule dễ che số rule chưa xác định. |
| **Tập dữ liệu** | Có đủ khóa đơn theo manifest nguồn | Cùng số dòng vẫn có thể thiếu ID nếu một ID bị nạp trùng. |
| **Pipeline theo thời gian** | Số đơn/đợt đến đúng lịch, watermark tiến lên | Dữ liệu cũ có đủ trường nhưng không kịp thời. |

Để đo completeness của tập nguồn, cần kỳ vọng độc lập: manifest theo khóa, sự kiện gửi, số liệu upstream hoặc watermark có ngữ nghĩa rõ. Nếu không có mẫu số, kết quả là **chưa đủ bằng chứng để khẳng định đầy đủ toàn tập**, dù các trường của dòng đã nhận đều `PASS`.

## 10. Xử lý bản ghi thiếu có điều kiện trong pipeline

```mermaid
flowchart LR
    A["Nguồn nghiệp vụ và data contract"] --> B["Ingest, kiểm kiểu và trường vô điều kiện"]
    B --> C["Làm giàu loại khách / trạng thái / watermark"]
    C --> D["Đánh giá rule có điều kiện SQL / Java"]
    D --> E{"Kết quả"}
    E -->|PASS / N/A| F["Tiếp tục các rule khác"]
    E -->|INSUFFICIENT| G["Ghi lý do, recheck và owner"]
    E -->|FAIL| H["Cách ly / sửa nguồn / xử lý lại"]
    G --> C
    H --> D
    F --> I["Tổng hợp completeness và giám sát"]
```

**Với `FAIL`**: giữ `record_key`, `rule_id`, phiên bản, bản ghi/giá trị gốc, lý do vi phạm và mốc dữ liệu. Chọn chặn, cách ly, sửa nguồn hoặc chạy lại dựa trên mức ảnh hưởng. Khi sửa, cần bảo đảm **idempotent** để không tạo khóa trùng do replay.

**Với `INSUFFICIENT_DATA`**: ghi rõ nguồn chưa có, `recheck_at` và hạn tối đa; chạy lại khi dữ liệu tham chiếu cập nhật. Hết hạn không biến điều kiện chưa biết thành `false`; chỉ đủ cơ sở kết luận **vi phạm SLA làm giàu** ở rule khác.

**Với `NOT_APPLICABLE`**: lưu lý do loại khỏi phạm vi; một đơn vãng lai được miễn mã khách **không** được miễn quy tắc khóa đơn, số tiền, trạng thái hoặc độ mới.

**Không tự chữa bằng dữ liệu giả.** Điền `customer_id = 'UNKNOWN'`, lấy đại một `gateway_transaction_id` hoặc tạo `tracking_number` giả chỉ che mất lỗi và có thể làm dữ liệu mất chính xác. Nếu nghiệp vụ có cách thay thế hợp lệ, phải ghi rõ chính sách và nguồn bằng chứng trước khi triển khai.

### 10.1. Mẫu bản ghi kết quả

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.orders_snapshot"
record_key: "O104"
rule_id: "REGISTERED_CUSTOMER_ID"
rule_version: "1.0"
outcome: "INSUFFICIENT_DATA"
reason_code: "CUSTOMER_TYPE_UNRESOLVED"
evidence:
  customer_type: null
  customer_id: null
source_watermark: "2026-12-10T09:55:00+07:00"
evaluated_at: "2026-12-10T10:00:00+07:00"
recheck_at: "2026-12-10T10:15:00+07:00"
owner: "customer-data-pipeline"
```

Đây là **định dạng minh họa**. Trong hệ thống vận hành nên tách metadata run, thông tin rule và dữ liệu cá nhân; chỉ lưu bằng chứng tối thiểu cần truy vết, có quyền truy cập phù hợp. Cần có trạng thái `execution_status` để biết rule chạy thành công hay không, thay vì hiểu mọi bản ghi không có kết quả là `PASS`.

### 10.2. Cách giảm báo sai và bỏ sót

| Vấn đề | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| **Báo sai:** khách vãng lai thiếu mã bị đánh `FAIL` | Rule vô điều kiện quá rộng | Thêm điều kiện loại khách đã được xác nhận. |
| **Báo sai:** thiếu `transaction_id` khi nguồn chưa kịp về | Không xét độ trễ/watermark | Bổ sung trạng thái `INSUFFICIENT_DATA` và SLA đối soát. |
| **Bỏ sót:** khách đăng ký thiếu mã nhưng vẫn được xuất bản | Rule cho phép rỗng toàn cột | Kiểm theo nhánh `REGISTERED`. |
| **Bỏ sót:** cả batch thiếu nhưng tỷ lệ trường rỗng = 0 | Chỉ kiểm dữ liệu đã tới | Đối soát manifest, watermark, danh sách khóa kỳ vọng. |
| **Bỏ sót:** placeholder `'UNKNOWN'` được tính là đủ | Presence policy không thống nhất | Chuẩn hóa theo từ điển giá trị đã phê duyệt. |
| **Đánh giá không tái lập** | Dùng thời gian hiện tại/nguồn động không lưu | Cố định `run_id`, phiên bản dữ liệu, mốc và watermark. |

## 11. Bài thực hành

### Bài 1 — Phân loại theo điều kiện

Giả sử quy tắc là “khách đã đăng ký phải có `customer_id`”; `GUEST` được phép không có mã. Hãy phân loại:

| Bản ghi | `customer_type` | `customer_id` | Kết luận |
| --- | --- | --- | --- |
| A | `REGISTERED` | `C09` | `PASS` |
| B | `REGISTERED` | `'   '` | `FAIL` |
| C | `GUEST` | `NULL` | `NOT_APPLICABLE` |
| D | `NULL` | `NULL` | `INSUFFICIENT_DATA` |
| E | `NULL` | `C10` | `INSUFFICIENT_DATA` về **phạm vi**, dù đã có mã |
| F | `GUEST` | `C11` | `NOT_APPLICABLE` với rule này, nhưng cần xem ngữ nghĩa dữ liệu khách |

**Câu hỏi:** Dữ liệu của E có thể đạt một rule vô điều kiện “`customer_id` hiện diện” không? **Có**, nhưng không thể dùng kết quả đó để tự xác nhận E là khách đã đăng ký; hai rule có phạm vi khác nhau.

### Bài 2 — Tính mẫu số

Trong một batch có 500 đơn, rule mã khách trả `PASS=300`, `FAIL=20`, `INSUFFICIENT_DATA=30`, `NOT_APPLICABLE=150`. Tính:

- Số bản ghi đã quyết định và số ứng viên.
- Completeness trên phần đã quyết định.
- Tỷ lệ thiếu đã xác nhận trên tập ứng viên.
- Decision coverage và tỷ lệ không áp dụng.

**Đáp án:**

```text
decided_rows       = 300 + 20 = 320
candidate_rows     = 300 + 20 + 30 = 350
completeness_among_decided = 300 / 320 = 93.75%
confirmed_missing_share    = 20 / 350 ≈ 5.71%
decision_coverage           = 320 / 350 ≈ 91.43%
not_applicable_share        = 150 / 500 = 30%
```

Không được báo tỷ lệ thiếu bằng `20/500 = 4%` rồi gọi đó là “tỷ lệ thiếu mã của khách đăng ký” vì 150 khách vãng lai không phải đối tượng rule và 30 trường hợp chưa xác định. Nếu rule có ngưỡng, cần xét đầy đủ nhóm chưa biết trước khi kết luận đạt.

### Bài 3 — Phân biệt điều kiện và thời điểm

Đơn X thanh toán thẻ `CARD`, trạng thái `PAID`, `gateway_transaction_id = NULL`. Hãy xét hai bối cảnh:

1. Watermark nguồn mới bao phủ đến trước `paid_at + 10 phút`.
2. Watermark nguồn đã vượt `paid_at + 10 phút` và hệ thống đã đối soát đầy đủ, mã giao dịch vẫn không có.

**Đáp án:** (1) `INSUFFICIENT_DATA`, giữ lý do chờ nguồn đối soát. (2) `FAIL` về trường bắt buộc theo điều kiện sau hạn. Nếu `paid_at` còn thiếu, phải có rule completeness riêng cho timestamp, không tự kết luận khách chưa thanh toán.

### Bài 4 — Viết SQL/Java

Với bảng `stg_orders`, hãy:

1. Bổ sung rule `SHIPPED_AT_REQUIRED` khi `order_status = 'SHIPPED'`.
2. Viết rule `TRACKING_REQUIRED` chỉ áp dụng khi `delivery_method='SHIPPING'` và `carrier_tracking_required = true`; xét `order_status='SHIPPED'`.
3. Kiểm `contact_required`: nếu `true`, tối thiểu một trong `email` hoặc `phone` phải có. Nếu `NULL`, ghi `INSUFFICIENT_DATA`.
4. Viết các ca kiểm thử cho `NULL`, `''`, chuỗi chỉ có khoảng trắng, `false`, `0` và giá trị placeholder theo chính sách.
5. Tổng hợp `PASS/FAIL/U/N/A` theo `run_id`; chạy với batch rỗng và giải thích tại sao không thể tự báo 100% completeness.

### Bài 5 — Đánh giá phát biểu

| Phát biểu | Đúng/Sai | Lý do |
| --- | --- | --- |
| “`customer_id` là khóa ngoại nên phải `NOT NULL` với mọi đơn.” | **Sai** | Có thể có đơn khách vãng lai theo nghiệp vụ; khóa ngoại và bắt buộc là hai khái niệm khác nhau. |
| “Trường `NULL` luôn là lỗi completeness.” | **Sai** | Phải xác định rule có áp dụng hay không, và có đang chờ nguồn làm giàu không. |
| “`customer_type = NULL` có thể coi là `GUEST` để bỏ kiểm tra.” | **Sai** | Chưa đủ bằng chứng để quyết định nhánh miễn trừ. |
| “Có mã `customer_id` thì đã chứng minh chính xác khách hàng.” | **Sai** | Đầy đủ chỉ xác nhận presence; accuracy cần đối soát đúng người. |
| “Cần lưu `NOT_APPLICABLE` và `INSUFFICIENT_DATA` ngoài `PASS/FAIL`.” | **Đúng** | Giữ đúng mẫu số và khả năng kiểm lại. |
| “Một batch rỗng có 0 dòng thiếu nên completeness của toàn nguồn là 100%.” | **Sai** | Cần số lượng hoặc tập khóa kỳ vọng từ nguồn; 0/0 không chứng minh đã đủ. |
| “Một bản ghi có thể `FAIL` rule tiền đề nhưng `INSUFFICIENT_DATA` ở rule phụ thuộc.” | **Đúng** | Hai rule đánh giá hai yêu cầu khác nhau. |

## 12. Ghi nhớ

- **Trường bắt buộc phải gắn với điều kiện nghiệp vụ**: loại khách, trạng thái, kênh xử lý, thời điểm, phiên bản và ngoại lệ có bằng chứng.
- **`NULL`/trống là dấu hiệu**, còn `FAIL` phụ thuộc phạm vi và thời điểm áp dụng. Đừng coi `UNKNOWN` trong điều kiện là `FALSE` để tự động bỏ kiểm tra.
- **`PASS`, `FAIL`, `NOT_APPLICABLE`, `INSUFFICIENT_DATA`** phải được ghi riêng theo từng rule; kết quả chạy job được theo dõi riêng.
- **Tỷ lệ đầy đủ** phải có **mẫu số đúng**, số chưa kết luận và độ bao phủ nguồn. Không được bỏ qua cả batch chưa đến, chuỗi rỗng hoặc mã placeholder không hợp lệ.
- Đưa rule vào vận hành bằng **SQL/Java, profiling, ngưỡng, bằng chứng, xử lý bản ghi lỗi, đối soát và giám sát pipeline**; chỉ đánh dấu đã hoàn thành chất lượng khi dữ liệu và ngữ nghĩa đều đủ cơ sở.
