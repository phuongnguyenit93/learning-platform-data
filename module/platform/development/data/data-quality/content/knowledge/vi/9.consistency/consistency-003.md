# Nhất quán giữa các bảng, hệ thống và bản sao dữ liệu

**Chương:** Tính nhất quán  
**Module:** `DATA_QUALITY`

Hãy hình dung hệ thống bán hàng ghi nhận đơn `O-1001` đã thanh toán ở bảng `orders`. Bảng `payment_captures` vẫn không có khoản thu tương ứng, kho dữ liệu phân tích hiển thị trạng thái `PENDING`, còn bản sao tìm kiếm lưu `PAID` nhưng tổng tiền lại khác. Chúng ta đang nhìn thấy **lỗi dữ liệu thực sự**, **độ trễ đồng bộ được phép**, hay **những bản chụp ở các thời điểm khác nhau**?

Một phép so sánh `orders.status = order_replica.status` không đủ để trả lời. Để đo **tính nhất quán (consistency)**, phải xác định **cặp dữ liệu nào cần đồng ý với nhau**, theo **quy tắc nghiệp vụ nào**, ở **cùng grain, đơn vị, trạng thái và mốc thời gian nào**. Với bản sao bất đồng bộ, còn phải phân biệt bản sao **chưa bắt kịp phiên bản nguồn** với bản sao **đã bắt kịp nhưng chứa giá trị mâu thuẫn**.

Bài này thuộc module `DATA_QUALITY`, kết hợp data profiling, thiết kế quy tắc và chỉ số, SQL/Java, nhận diện bất thường, giám sát pipeline và xử lý bản ghi lỗi. Tính nhất quán liên quan chặt chẽ đến **đầy đủ, hợp lệ, chính xác, duy nhất và kịp thời**, nhưng không được dùng thay cho các chiều đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nhất quán nội bảng, liên bảng, liên hệ thống và giữa bản sao dữ liệu**.
2. Thiết kế phép so khớp theo **khóa nghiệp vụ, grain, hợp đồng ánh xạ, phiên bản và snapshot/as-of**.
3. Phân biệt **mâu thuẫn ngữ nghĩa**, **thiếu bản ghi**, **bản sao lỗi thời**, **đang trong cửa sổ đồng bộ** và **không kiểm tra được**.
4. Viết SQL phát hiện bản ghi liên bảng không khớp, sai trạng thái/số tiền và sự cố đối chiếu bản sao.
5. Viết Java đánh giá trạng thái đồng bộ bằng **source revision**, thời điểm thay đổi và cửa sổ trễ được duyệt.
6. Thiết lập chỉ số, mức nghiêm trọng, hành động xử lý và quy trình phục hồi mà không làm đẹp tỷ lệ chất lượng bằng cách bỏ dữ liệu chưa đồng bộ.

## 1. Tính nhất quán là gì?

**Tính nhất quán** trong chất lượng dữ liệu là mức độ mà **những biểu diễn hoặc thuộc tính có liên quan tuân thủ các ràng buộc chung và không mâu thuẫn nhau** theo hợp đồng nghiệp vụ, trạng thái xử lý và thời điểm đã xác định.

Không phải mọi cặp giá trị khác nhau đều sai. Ví dụ một cột lưu **tổng tiền trước thuế**, cột khác lưu **tổng tiền đã gồm thuế**: hai số không cần bằng nhau. Chúng phải thỏa **công thức ánh xạ đúng**. Tương tự, `PENDING` và `PAID` có thể cùng xuất hiện tạm thời nếu bảng đích được cập nhật qua CDC và còn trong giới hạn chờ đồng bộ đã thống nhất.

| Phạm vi | Câu hỏi nhất quán | Ví dụ ràng buộc |
| --- | --- | --- |
| **Trong một bản ghi** | Các trường có mô tả một trạng thái nghiệp vụ có thể xảy ra không? | `paid_at` chỉ có mặt khi trạng thái và quy trình đã ghi nhận thanh toán phù hợp. |
| **Trong một bảng** | Các dòng cùng đối tượng có tuân thủ quan hệ phiên bản và trạng thái không? | Mỗi tenant + order ID có một phiên bản hiện hành ở bảng snapshot. |
| **Giữa các bảng** | Thuộc tính và trạng thái ở các thực thể liên quan có khớp quy tắc không? | Đơn `PAID` có tổng capture hợp lệ bằng số tiền phải thanh toán. |
| **Giữa hệ thống** | Hai hệ thống có biểu diễn đúng cùng một sự kiện/thực thể sau ánh xạ không? | Trạng thái CRM, OMS và billing cùng phản ánh một đơn theo hợp đồng. |
| **Giữa bản sao** | Bản sao có theo kịp thay đổi nguồn và phản ánh đúng nội dung của phiên bản đã áp dụng không? | Replica đạt `source_revision = 12` thì giá trị canonical của phiên bản 12 phải khớp. |

### Phân biệt với các chiều chất lượng khác

| Chiều | Câu hỏi | Một trường hợp dễ nhầm |
| --- | --- | --- |
| **Đầy đủ** | Có đủ trường và bản ghi dự kiến không? | Đích thiếu hẳn đơn O-1001 → lỗi coverage; chưa đủ cơ sở gọi là xung đột giá trị. |
| **Hợp lệ** | Giá trị có đúng kiểu, miền, định dạng không? | `order_status = "PADI"` là sai miền, trước cả khi so với nguồn. |
| **Chính xác** | Giá trị có phản ánh đúng nguồn sự thật không? | Hai bảng khác nhau chứng minh có bất đồng; muốn xác định bảng nào sai cần nguồn có thẩm quyền. |
| **Nhất quán** | Các bản ghi/biểu diễn liên quan có thỏa ràng buộc chung không? | Đơn `PAID` nhưng ledger xác nhận chưa capture sau thời hạn đồng bộ. |
| **Duy nhất** | Một đối tượng logic có bị lặp không? | Một sự kiện CDC nhận lại có thể gây hai dòng; việc đối chiếu số lượng phải khử lặp đúng. |
| **Kịp thời** | Dữ liệu có sẵn và đúng mức độ mới cần thiết không? | Replica có thể nhất quán với phiên bản cũ nhưng không đạt yêu cầu cập nhật trong 5 phút. |

**Hai hệ thống cùng sai vẫn có thể nhất quán với nhau.** Vì vậy độ nhất quán cao không chứng minh accuracy cao. Ngược lại, hai hệ thống đúng về **hai mốc thời gian khác nhau** có thể khác giá trị mà không phải lỗi consistency khi so ở đúng as-of.

## 2. Bốn nền tảng trước khi so sánh

### 2.1. Chốt grain và khóa nghiệp vụ

Ví dụ hệ thống đơn hàng sử dụng khóa `(tenant_id, order_id)`. Nhưng bảng payment có thể có **nhiều khoản capture cho một đơn**, bảng order lines có nhiều sản phẩm, còn bảng CDC raw có nhiều **phiên bản** của cùng đơn.

| Dataset | Grain | Cách đối chiếu đúng |
| --- | --- | --- |
| `orders_current` | Một dòng cho một đơn hiện hành. | So theo `(tenant_id, order_id)`. |
| `payment_captures` | Một dòng cho mỗi khoản capture logic. | **Tổng hợp theo đơn trước** khi đối chiếu tổng tiền; kiểm tra ID capture trùng riêng. |
| `order_lines` | Một dòng cho mỗi dòng hàng. | Tổng hợp số lượng/giá trị theo đơn theo quy tắc thuế/phí/giảm giá. |
| `orders_cdc_raw` | Một dòng cho mỗi event/change/retry được nhận. | Chọn trạng thái hiện hành theo **version/sequence đáng tin cậy**, không dùng mọi raw row làm một đơn. |
| `orders_search_replica` | Một dòng cho mỗi đơn đã lập chỉ mục. | So với cùng khóa, **phiên bản nguồn đã áp dụng** và cửa sổ đồng bộ. |

**Không JOIN một-một khi quan hệ thực là một-nhiều.** Ví dụ JOIN thẳng `orders` với ba khoản capture rồi cộng `orders.total_amount` sẽ nhân ba tổng tiền đơn. Đây là lỗi truy vấn đo lường, không tự động là lỗi chất lượng của nguồn.

### 2.2. Chốt quy tắc ánh xạ và trạng thái

Các hệ thống có thể dùng danh mục khác nhau:

- OMS: `PENDING`, `PAID`, `CANCELLED`.
- Billing: `AUTHORIZED`, `CAPTURED`, `REFUNDED`.
- Search: `awaiting_payment`, `completed`, `cancelled`.

Không thể so trực tiếp `PAID = completed` bằng chuỗi. Phải có **mapping đã được chủ sở hữu nghiệp vụ duyệt**, ví dụ `OMS.PAID ↔ Search.completed` sau khi xử lý thành công capture theo đúng định nghĩa.

Ngoài ra, mapping có thể không hoàn toàn một-một: hoàn tiền một phần, hủy sau thanh toán, capture nhiều lần hoặc giao dịch bị chargeback đòi **mô hình trạng thái riêng**. Nếu một trạng thái chưa có mapping, trả **UNKNOWN_MAPPING** hoặc trạng thái kiểm soát thích hợp, không tự xem là khớp.

### 2.3. Chốt thời điểm so sánh

Một cặp số liệu so ở hai thời điểm không tương ứng dễ báo lỗi giả. Các mốc quan trọng:

- **Event time:** khi sự kiện nghiệp vụ xảy ra.
- **Commit time/sequence:** khi giao dịch được ghi vào hệ thống nguồn.
- **Ingest time:** khi pipeline nhận thay đổi.
- **Applied time:** khi bản sao áp dụng thay đổi thành công.
- **As-of/snapshot:** trạng thái dữ liệu cần được tái hiện tại một mốc kiểm tra.
- **Watermark/checkpoint:** dấu mốc thay đổi nguồn hoặc cửa sổ sự kiện đã được pipeline xử lý.

Ví dụ: nguồn cập nhật O-1001 lên phiên bản **12** lúc 10:00, replica mới ở phiên bản **11** lúc 10:02. Nếu chính sách cho phép trễ **tối đa 5 phút**, đây là **đang chờ đồng bộ**, chưa phải bằng chứng replica đã xử lý sai phiên bản 12. Nếu 10:10 vẫn ở 11, đó là **bản sao lỗi thời quá ngưỡng**.

### 2.4. Chốt nguồn có thẩm quyền

Trong tranh chấp giữa OMS, billing và data warehouse, phải biết hệ thống nào **có quyền xác nhận từng thuộc tính**. OMS có thể là nguồn cho trạng thái đơn, billing cho số tiền thực thu, CRM cho địa chỉ liên hệ.

Tính nhất quán giữa hai nguồn là **điều kiện đối chiếu**, không tự chứng minh hệ thống nào đúng. Khi xác định sai khác, quy trình cần hướng tới **nguồn tham chiếu có thẩm quyền của trường đang kiểm tra** và giữ audit trail về quyết định sửa.

## 3. Nhất quán giữa các bảng: ví dụ đơn hàng và capture

Giả sử một cửa hàng có hai bảng trong cùng snapshot đã chốt:

- `order_snapshot`: mỗi `(tenant_id, order_id)` **đúng một dòng**, chứa `order_status`, `order_total` và `currency`.
- `payment_capture_snapshot`: mỗi `(tenant_id, payment_id)` **đúng một khoản capture logic** với `order_id`, `capture_status`, `captured_amount` và `currency`.

**Hợp đồng học tập:** chỉ xét đơn `PAID` và `PENDING`; không có refund/chargeback; một đơn có thể được capture nhiều lần, mỗi capture có ID khác nhau; tổng các capture `CAPTURED` cho đơn `PAID` phải đúng bằng `order_total` và cùng currency. Đơn `PENDING` chưa được phép có capture thành công **sau khi đã hết khoảng trễ phản ánh trạng thái**. Trong sản xuất, phải mô tả riêng authorized, partial capture, fee, tax, refund, void và thời gian settlement.

### 3.1. Vì sao phải kiểm tra cả mối quan hệ và giá trị?

| Đơn | Trạng thái đơn | Tổng tiền đơn | Capture thành công | Nhận định sau khi hết thời gian đồng bộ |
| --- | --- | ---: | --- | --- |
| O1 | `PAID` | 1.000 VND | 1.000 VND | **MATCH** |
| O2 | `PAID` | 1.500 VND | 1.000 VND | **AMOUNT_MISMATCH** |
| O3 | `PAID` | 2.000 VND | Không có | **MISSING_CAPTURE** |
| O4 | `PENDING` | 600 VND | 600 VND | **STATUS_CONFLICT**, nếu đã chốt và quá giới hạn đồng bộ |
| O5 | `PAID` | 500 VND | 500 USD | **CURRENCY_MISMATCH** |
| O6 | `PAID` | 700 VND | 400 + 300 VND | **MATCH**, nhiều capture hợp lệ |

Không phải sai khác nào cũng có thể sửa bằng phép `UPDATE status='PAID'`:

- Với O2, phải tìm nguyên nhân thiếu capture, sai amount, duplicate hoặc nghiệp vụ partial payment.
- Với O3, nếu nguồn capture bị chậm thì đây có thể là lỗi **completeness/timeliness**; chưa thể nói payment thực tế không xảy ra.
- Với O4, cần kiểm tra event version và thời gian đồng bộ trước khi xác định **mâu thuẫn tồn tại**.
- Với O5, hai giá trị số học giống nhau nhưng **khác đơn vị**, không được coi là khớp.
- Với O6, JOIN trực tiếp một đơn với hai capture rồi so từng capture với 700 sẽ báo lỗi giả; phải tổng hợp cùng grain.

### 3.2. SQL PostgreSQL: so chéo đơn và khoản capture

**Giả định** hai bảng có cột `snapshot_at TIMESTAMPTZ` và được chụp trong một lần đối soát nhất quán tại `2026-11-02 06:00:00+07`. Nếu snapshot không nguyên tử hoặc dữ liệu capture đến trễ, phải thêm cửa sổ hoàn tất và watermark trước khi công bố lỗi cuối cùng.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
scoped_orders AS (
    SELECT o.*
    FROM order_snapshot AS o
    JOIN params AS p ON o.snapshot_at = p.as_of
    WHERE o.order_status IN ('PAID', 'PENDING')
),
capture_rollup AS (
    SELECT
        c.tenant_id, c.order_id,
        COUNT(*) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS captured_count,
        COUNT(*) FILTER (
            WHERE c.capture_status = 'CAPTURED'
              AND c.captured_amount IS NULL
        ) AS capture_missing_amount,
        COUNT(*) FILTER (
            WHERE c.capture_status = 'CAPTURED'
              AND (c.currency IS NULL OR BTRIM(c.currency) = '')
        ) AS capture_missing_currency,
        SUM(c.captured_amount) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS captured_total,
        MIN(c.currency) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS min_currency,
        MAX(c.currency) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS max_currency
    FROM payment_capture_snapshot AS c
    JOIN params AS p ON c.snapshot_at = p.as_of
    GROUP BY c.tenant_id, c.order_id
),
evaluated AS (
    SELECT
        o.tenant_id, o.order_id, o.order_status,
        o.order_total, o.currency,
        COALESCE(c.captured_count, 0) AS captured_count,
        c.captured_total,
        CASE
            WHEN o.tenant_id IS NULL OR BTRIM(o.tenant_id) = ''
              OR o.order_id IS NULL OR BTRIM(o.order_id) = ''
              OR o.order_total IS NULL
              OR o.currency IS NULL OR BTRIM(o.currency) = ''
                THEN 'INVALID_ORDER_CONTEXT'
            WHEN COALESCE(c.capture_missing_amount, 0) > 0
              OR COALESCE(c.capture_missing_currency, 0) > 0
                THEN 'INVALID_CAPTURE_FIELDS'
            WHEN COALESCE(c.captured_count, 0) > 0
             AND (c.min_currency IS DISTINCT FROM o.currency
                  OR c.max_currency IS DISTINCT FROM o.currency)
                THEN 'CURRENCY_MISMATCH'
            WHEN o.order_status = 'PAID'
             AND COALESCE(c.captured_count, 0) = 0
                THEN 'MISSING_CAPTURE'
            WHEN o.order_status = 'PAID'
             AND c.captured_total IS DISTINCT FROM o.order_total
                THEN 'AMOUNT_MISMATCH'
            WHEN o.order_status = 'PENDING'
             AND COALESCE(c.captured_count, 0) > 0
                THEN 'STATUS_CONFLICT'
            ELSE 'MATCH'
        END AS consistency_result
    FROM scoped_orders AS o
    LEFT JOIN capture_rollup AS c
      ON c.tenant_id = o.tenant_id
     AND c.order_id = o.order_id
)
SELECT
    consistency_result,
    COUNT(*) AS orders,
    SUM(CASE WHEN consistency_result = 'AMOUNT_MISMATCH'
             THEN ABS(order_total - captured_total)
             ELSE 0::numeric END) AS absolute_amount_gap_vnd
FROM evaluated
GROUP BY consistency_result
ORDER BY consistency_result;
~~~

**Giải thích:**

1. CTE `capture_rollup` chuyển grain từ **mỗi khoản capture** sang **mỗi đơn**, rồi mới JOIN với `scoped_orders`.
2. `COUNT(*) FILTER` đếm các capture thành công, còn `SUM` tính tổng tiền; phải kiểm tra amount và currency thiếu trước khi tin tổng.
3. `IS DISTINCT FROM` cho so sánh có tính đến NULL. Tuy nhiên các nhánh **INVALID_...** được xét trước để không coi hai giá trị cùng NULL là khớp.
4. `MISSING_CAPTURE` khác `AMOUNT_MISMATCH`. Một đơn PAID không tìm thấy capture cần điều tra nguồn/độ trễ; không tự điền capture bằng 0.
5. Các giá trị currency ngoài VND nếu có phải nhóm và đo riêng; cột `absolute_amount_gap_vnd` chỉ có tên đúng khi đã xác nhận **mọi đơn trong tập báo cáo đều là VND**. Với nhiều currency, thêm `currency` vào `GROUP BY` hoặc chuẩn hóa theo chính sách trước khi cộng.
6. Truy vấn chỉ xem các đơn PAID/PENDING trong `order_snapshot`. Nó **không** tự phát hiện capture mồ côi không có đơn, capture ID trùng, đơn thiếu từ nguồn, hoặc trạng thái refund/chargeback; cần quy tắc bổ sung.
7. `MATCH` ở đây có nghĩa **phù hợp một quy tắc liên bảng đã định**, không có nghĩa giá trị được xác nhận đúng tuyệt đối về accuracy.

### 3.3. SQL: tìm capture mồ côi

Giữ cùng snapshot để phát hiện `payment_capture_snapshot` tham chiếu một đơn **không có trong `order_snapshot`**:

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
)
SELECT
    c.tenant_id, c.order_id, COUNT(*) AS capture_rows
FROM payment_capture_snapshot AS c
JOIN params AS p ON c.snapshot_at = p.as_of
WHERE NOT EXISTS (
    SELECT 1
    FROM order_snapshot AS o
    WHERE o.snapshot_at = p.as_of
      AND o.tenant_id = c.tenant_id
      AND o.order_id = c.order_id
)
GROUP BY c.tenant_id, c.order_id
ORDER BY capture_rows DESC;
~~~

Đây là **anti-join** của khóa capture sang khóa đơn. Kết quả cần được phân biệt:

- **Đơn thực sự thiếu** khỏi snapshot đích → vấn đề đầy đủ hoặc referential integrity.
- **Capture sai order_id/tenant** → có thể là dữ liệu ánh xạ sai hoặc khóa không hợp lệ.
- **Đơn và capture ở hai snapshot chưa hoàn tất** → cần đợi watermark hoặc truy vấn tại mốc đồng bộ.

Nếu khóa `tenant_id` hoặc `order_id` của capture là NULL, `NOT EXISTS` cũng có thể trả ra dòng này; phải ghi lỗi khóa riêng, không coi đó là bằng chứng chắc chắn đơn bị xóa.

## 4. Nhất quán liên hệ thống: so theo ngữ nghĩa, không chỉ theo chuỗi

Đối chiếu giữa OMS, CRM, billing, ERP và kho phân tích khó hơn JOIN hai bảng cùng DB vì khác **schema, ID, thời điểm cập nhật và quy trình nghiệp vụ**.

### 4.1. Tạo hợp đồng ánh xạ giữa các hệ thống

| Thành phần | Cần chốt | Lỗi nếu bỏ qua |
| --- | --- | --- |
| **Định danh** | Tenant, source, order_id gốc, mã ánh xạ cross-system, quy tắc merge/split. | Ghép nhầm hai đơn của hai tenant có cùng ID. |
| **Ý nghĩa trường** | `gross_amount` hay `net_amount`, có gồm phí/thuế không? | So hai số khác ý nghĩa và báo mismatch giả. |
| **Miền trạng thái** | Bản đồ chuyển `OMS.PAID` ↔ `Search.completed` ↔ ledger captured. | So chuỗi khác nhau dù ý nghĩa tương đương. |
| **Chu kỳ trạng thái** | Đơn được phép hoàn, hủy, chargeback sau thanh toán không? | Gắn nhãn sai khi trạng thái đang chuyển hợp lệ. |
| **Mốc đối soát** | Snapshot, source commit sequence, watermark và ngưỡng trễ. | Kết luận sai khi một bên chưa cập nhật. |
| **Đơn vị** | Currency, time zone, đơn vị nhỏ nhất, precision và rounding. | “Cùng giá trị” nhưng khác đơn vị hoặc cách làm tròn. |
| **Sở hữu thuộc tính** | Hệ thống nào có thẩm quyền về từng trường? | Sửa sai nguồn hoặc ghi đè dữ liệu đúng. |

**Chuẩn hóa có kiểm soát** rất quan trọng: nếu Search lưu `completed` còn OMS lưu `PAID`, hãy ánh xạ cả hai thành trạng thái canonical `PAID` rồi so. Lưu **raw value, normalized value và mapping_version** để phân biệt sai dữ liệu nguồn với sai transform.

### 4.2. Hai hệ thống có thể nhất quán ở thời điểm khác nhau

Ví dụ 10:00 đơn chuyển sang PAID trong OMS, đến 10:03 mới được Search cập nhật, hệ thống phân tích nhận lúc 10:04. Một phép kiểm tra lúc 10:01 giữa OMS và Search sẽ ghi **mismatch theo trạng thái hiện tại**, nhưng kết luận chất lượng cuối cùng phải xét **hợp đồng về propagation delay**.

Không nên xử lý bằng cách bỏ tất cả bản ghi cập nhật trong 24 giờ mà không có căn cứ, vì có thể che lỗi thật. Nên dùng **cửa sổ trễ có giới hạn** (ví dụ 5 phút do nghiệp vụ duyệt), lưu số lượng `PENDING_GRACE` và sau thời hạn phải đo lại.

## 5. Nhất quán giữa các bản sao: strong, eventual và độ trễ

Hệ thống có thể dùng replication đồng bộ, bất đồng bộ, event-driven hoặc Change Data Capture (CDC). Cần hiểu mô hình cam kết trước khi thiết kế rule.

| Mô hình / cơ chế | Điều có thể kỳ vọng | Rủi ro khi đo |
| --- | --- | --- |
| **Đồng bộ với cam kết nhất quán mạnh ở điểm đọc được chỉ định** | Có cơ chế cung cấp giá trị mới nhất theo bảo đảm của hệ thống. | Không được suy ra mọi replica/đường đọc đều có cùng cam kết; xem tài liệu kiến trúc. |
| **Bất đồng bộ / eventual consistency** | Replica có thể trễ, nhưng khi hết cập nhật và hệ thống hoạt động bình thường thì kỳ vọng hội tụ theo mô hình. | Không có giới hạn thời gian tự động chỉ từ chữ “eventual”; SLA 5 phút là **chính sách riêng**. |
| **CDC theo log/sequence** | Có thể đối chiếu thay đổi nguồn theo commit position, revision hoặc version. | Out-of-order, duplicate, gap và replay nếu consumer xử lý không đúng. |
| **Materialized view/batch ETL** | Chỉ phản ánh trạng thái tại watermark hoặc snapshot batch đã hoàn tất. | So trạng thái batch ngày trước với OLTP mới nhất sẽ báo lỗi giả. |

**Eventual consistency không có nghĩa được phép trễ vô hạn về vận hành.** Nếu sản phẩm cam kết dữ liệu cập nhật trong 5 phút, bản sao sau 5 phút vẫn ở phiên bản cũ là vi phạm **freshness/propagation SLA**, ngay cả khi sẽ hội tụ vào lúc khác.

### 5.1. Phân loại trạng thái bản sao thay vì chỉ PASS/FAIL

Giả sử nguồn và replica lưu **source revision tăng đơn điệu trên mỗi đơn**; revision ở replica là **revision nguồn đã áp dụng**, không phải version nội bộ không thể so.

| Trường hợp | Diễn giải | Trạng thái |
| --- | --- | --- |
| Cùng revision, tất cả trường canonical khớp | Replica đã áp dụng đúng bản được so. | `MATCH` |
| Cùng revision nhưng `status`/`amount`/`currency` khác | Dữ liệu mâu thuẫn **khi hai phía được tuyên bố cùng phiên bản**. | `FIELD_CONFLICT` |
| Replica thấp revision hơn nguồn, còn trong thời hạn cho phép | Chưa đồng bộ xong nhưng chưa vượt SLA. | `PENDING_GRACE` |
| Replica thấp revision hơn nguồn, quá hạn cho phép | Bản sao không theo kịp nguồn. | `STALE_REPLICA` |
| Không có khóa replica, còn trong hạn tiếp nhận đầu tiên | Bản ghi đích chưa xuất hiện, còn cửa sổ hợp lệ. | `PENDING_GRACE` |
| Không có khóa replica, quá hạn đầu tiên | Thiếu bản ghi kỳ vọng ở replica. | `MISSING_REPLICA` |
| Revision replica lớn hơn snapshot nguồn | Snapshot/định nghĩa revision không tương ứng hoặc có sự cố thứ tự. | `SNAPSHOT_VERSION_CONFLICT` |
| Thiếu revision, khóa hoặc trường canonical cần thiết | Không có đủ bằng chứng so. | `UNKNOWN_CONTEXT` / `INVALID_FIELDS` |
| Không thể lấy snapshot, truy vấn timeout | Phép kiểm tra không được thực hiện. | `CHECK_ERROR` |

**Lưu ý:** `STALE_REPLICA` là lỗi độ mới; `FIELD_CONFLICT` là lỗi nhất quán của phiên bản đã căn chỉnh. Không gộp chúng thành một “mismatch” mà không lưu nguyên nhân.

### 5.2. Hai mốc trễ khác nhau cho bản ghi thiếu và bản ghi cũ

- Với **replica chưa từng có bản ghi**, thời hạn chờ nên tính từ **first_expected_at** — thời điểm bản ghi được nguồn công bố lần đầu. Nếu dùng **source_changed_at** mới nhất, mỗi lần cập nhật đơn có thể vô tình **đặt lại đồng hồ** và che một bản ghi thiếu đã lâu.
- Với **replica có bản ghi nhưng còn phiên bản cũ**, thời hạn có thể tính từ **source_changed_at của revision nguồn mới nhất**. Khi cần SLA theo từng revision hoặc ngăn “reset” liên tục, lưu thêm **thời điểm revision đầu tiên bị bỏ lỡ** trong log/change stream.

Ở production, cần định nghĩa timestamp từ **đồng hồ/commit log tin cậy** và đo thêm queue age, offset lag, replay lag để tránh lệch giờ giữa hệ thống.

## 6. SQL: đối soát snapshot nguồn với bản sao theo source revision

Giả sử PostgreSQL đã nhận hai **snapshot bất biến cùng as-of**. Cả hai được chuẩn hóa về **cùng ý nghĩa** và **đơn vị tiền**, mỗi snapshot có **một dòng cho mỗi `(tenant_id, source_system, order_id)`**. Nếu điều kiện duy nhất không thỏa, phải kiểm tra và cách ly xung đột trước khi JOIN.

~~~text
order_source_snapshots(
    snapshot_at TIMESTAMPTZ,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    source_revision BIGINT,
    first_expected_at TIMESTAMPTZ,
    source_changed_at TIMESTAMPTZ,
    canonical_status TEXT,
    total_amount NUMERIC(18,2),
    currency TEXT
)

order_replica_snapshots(
    snapshot_at TIMESTAMPTZ,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    applied_source_revision BIGINT,
    canonical_status TEXT,
    total_amount NUMERIC(18,2),
    currency TEXT
)
~~~

**Giả định hợp đồng:** `source_revision` là phiên bản tăng đơn điệu theo mỗi khóa; `applied_source_revision` chỉ mang phiên bản nguồn **đã áp dụng**, không phải offset của một topic khác. `first_expected_at` và `source_changed_at` là timestamp từ nguồn đáng tin cậy, không muộn hơn snapshot. Quy định cho phép chờ **5 phút** là ví dụ. Snapshot chốt `2026-11-02 06:00:00+07`. Trường canonical đã qua mapping có version kiểm soát.

### 6.1. SQL phân loại bản sao thiếu, stale và conflict

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of,
        INTERVAL '5 minutes' AS grace
),
source_asof AS (
    SELECT s.*
    FROM order_source_snapshots AS s
    JOIN params AS p ON s.snapshot_at = p.as_of
),
replica_asof AS (
    SELECT r.*
    FROM order_replica_snapshots AS r
    JOIN params AS p ON r.snapshot_at = p.as_of
),
evaluated AS (
    SELECT
        s.tenant_id, s.source_system, s.order_id,
        s.source_revision,
        r.applied_source_revision,
        CASE
            WHEN s.tenant_id IS NULL OR BTRIM(s.tenant_id) = ''
              OR s.source_system IS NULL
              OR BTRIM(s.source_system) = ''
              OR s.order_id IS NULL OR BTRIM(s.order_id) = ''
              OR s.source_revision IS NULL
              OR s.first_expected_at IS NULL
              OR s.source_changed_at IS NULL
              OR s.first_expected_at > p.as_of
              OR s.source_changed_at > p.as_of
                THEN 'UNKNOWN_SOURCE_CONTEXT'
            WHEN r.order_id IS NULL
             AND p.as_of < s.first_expected_at + p.grace
                THEN 'PENDING_GRACE'
            WHEN r.order_id IS NULL
                THEN 'MISSING_REPLICA'
            WHEN r.applied_source_revision IS NULL
                THEN 'UNKNOWN_REPLICA_VERSION'
            WHEN r.applied_source_revision < s.source_revision
             AND p.as_of < s.source_changed_at + p.grace
                THEN 'PENDING_GRACE'
            WHEN r.applied_source_revision < s.source_revision
                THEN 'STALE_REPLICA'
            WHEN r.applied_source_revision > s.source_revision
                THEN 'SNAPSHOT_VERSION_CONFLICT'
            WHEN s.canonical_status IS NULL
              OR r.canonical_status IS NULL
              OR s.total_amount IS NULL OR r.total_amount IS NULL
              OR s.currency IS NULL OR BTRIM(s.currency) = ''
              OR r.currency IS NULL OR BTRIM(r.currency) = ''
                THEN 'INVALID_COMPARABLE_FIELDS'
            WHEN s.canonical_status IS DISTINCT FROM r.canonical_status
              OR s.total_amount IS DISTINCT FROM r.total_amount
              OR s.currency IS DISTINCT FROM r.currency
                THEN 'FIELD_CONFLICT'
            ELSE 'MATCH'
        END AS compare_result
    FROM source_asof AS s
    CROSS JOIN params AS p
    LEFT JOIN replica_asof AS r
      ON r.tenant_id = s.tenant_id
     AND r.source_system = s.source_system
     AND r.order_id = s.order_id
)
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    compare_result,
    COUNT(*) AS source_orders
FROM evaluated
GROUP BY
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__'),
    compare_result
ORDER BY source_group, compare_result;
~~~

**Vì sao thứ tự `CASE` quan trọng?**

1. Trước hết xác nhận nguồn có **khóa, revision và mốc thời gian**; thiếu ngữ cảnh không được tự coi là replica mất bản ghi.
2. Nếu replica chưa có dòng, dùng `first_expected_at` để phân biệt còn trong grace hay đã thiếu quá hạn.
3. Nếu replica có dòng nhưng revision thấp, dùng `source_changed_at` để phân biệt đang đồng bộ với stale quá hạn.
4. **Chỉ sau khi revision hai phía bằng nhau** mới so giá trị canonical. Như vậy không báo `FIELD_CONFLICT` chỉ vì đang so bản cũ với bản mới.
5. `IS DISTINCT FROM` cho phép phát hiện khác biệt có NULL, nhưng trường thiếu được phân loại `INVALID_COMPARABLE_FIELDS` trước, để không gọi hai trường cùng NULL là “nhất quán”.

**Giới hạn:** ví dụ giả định snapshot và revision đáng tin cậy. Một hệ thống không có revision trực tiếp có thể dùng log sequence/LSN hoặc checkpoint có ý nghĩa tương đương, nhưng **không** được so Kafka offset từ hai topic khác nhau như thể cùng một trục thứ tự. Nếu nguồn thay đổi nhiều lần trong 5 phút, để xác nhận SLA trên **từng thay đổi**, cần lịch sử change event và thời điểm apply, không chỉ so revision mới nhất ở hai snapshot.

### 6.2. SQL tính chỉ số không che nhóm chưa đồng bộ

Giữ các CTE `params`, `source_asof`, `replica_asof`, `evaluated` ở trên, thay `SELECT` cuối bằng:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS expected_source_orders,
    COUNT(*) FILTER (
        WHERE compare_result = 'MATCH'
    ) AS matched_orders,
    COUNT(*) FILTER (
        WHERE compare_result = 'FIELD_CONFLICT'
    ) AS field_conflicts,
    COUNT(*) FILTER (
        WHERE compare_result = 'PENDING_GRACE'
    ) AS pending_grace,
    COUNT(*) FILTER (
        WHERE compare_result = 'STALE_REPLICA'
    ) AS stale_replicas,
    COUNT(*) FILTER (
        WHERE compare_result = 'MISSING_REPLICA'
    ) AS missing_replicas,
    COUNT(*) FILTER (
        WHERE compare_result NOT IN ('MATCH', 'FIELD_CONFLICT',
                                    'PENDING_GRACE', 'STALE_REPLICA',
                                    'MISSING_REPLICA')
    ) AS unknown_or_invalid,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE compare_result = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE compare_result IN ('MATCH', 'FIELD_CONFLICT')
            ), 0
        ), 2
    ) AS aligned_content_match_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE compare_result = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE compare_result <> 'PENDING_GRACE'
            ), 0
        ), 2
    ) AS mature_end_to_end_match_pct
FROM evaluated
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY expected_source_orders DESC;
~~~

**Hai tỷ lệ trả lời hai câu hỏi khác nhau:**

- `aligned_content_match_pct`: trong cặp đã có **cùng revision và đủ trường để kết luận MATCH/FIELD_CONFLICT**, bao nhiêu cặp khớp? Nó **không** đánh giá replica có đến kịp hay đủ bản ghi.
- `mature_end_to_end_match_pct`: trong những đơn **không còn ở grace**, bao nhiêu đơn hoàn toàn khớp? Chỉ số này **gộp các trạng thái chưa xác minh** trong mẫu số để nhìn khả năng sẵn sàng đầu cuối; phải công bố số `unknown_or_invalid` và đặt tên đúng, không gọi đơn giản là “tỷ lệ nhất quán về nội dung”.

Nếu `aligned_content_match_pct` có mẫu số bằng 0, trả `NULL`, **không phải 100%**. Một bản sao không nhận được dữ liệu có thể có **0 FIELD_CONFLICT** nhưng vẫn thất bại hoàn toàn về **đầy đủ và độ mới**.

### 6.3. Đừng quên bản ghi thừa ở replica

Truy vấn chính lấy **source làm tập kỳ vọng**, nên chưa thấy những khóa **chỉ tồn tại ở replica**. Có thể dùng anti-join bổ sung tại cùng snapshot:

~~~sql
SELECT r.tenant_id, r.source_system, r.order_id
FROM order_replica_snapshots AS r
WHERE r.snapshot_at = TIMESTAMPTZ '2026-11-02 06:00:00+07'
  AND NOT EXISTS (
      SELECT 1
      FROM order_source_snapshots AS s
      WHERE s.snapshot_at = r.snapshot_at
        AND s.tenant_id = r.tenant_id
        AND s.source_system = r.source_system
        AND s.order_id = r.order_id
  );
~~~

Khóa chỉ có ở replica có thể là **bản ghi chưa được xóa sau tombstone**, dữ liệu nguồn ngoài phạm vi snapshot, lỗi mapping tenant hoặc snapshot nguồn chưa đầy đủ. Không tự xóa ngay: phải xác định **retention, chính sách soft-delete và tombstone propagation** trước khi đánh giá hoặc sửa.

## 7. Ví dụ số liệu và cách diễn giải đúng

Giả sử tại một `as_of` đã chốt có **10.000 đơn nguồn kỳ vọng** trong phạm vi, snapshot không trùng khóa, revision có thể so. Kết quả:

| Trạng thái | Số đơn | Ý nghĩa |
| --- | ---: | --- |
| `MATCH` | 9.800 | Cùng revision, canonical fields khớp. |
| `FIELD_CONFLICT` | 20 | Cùng revision nhưng nội dung khác. |
| `STALE_REPLICA` | 60 | Có replica nhưng revision cũ, quá hạn 5 phút. |
| `MISSING_REPLICA` | 40 | Chưa có replica, quá hạn kể từ khi nguồn kỳ vọng. |
| `PENDING_GRACE` | 80 | Đang trong thời hạn đồng bộ, chưa chốt lỗi. |
| **Tổng** | **10.000** | Không có nhóm unknown trong ví dụ. |

\[
\text{Tỷ lệ nội dung khớp trên cặp cùng phiên bản}
=\frac{9.800}{9.800+20}\times100\%
\approx99{,}80\%.
\]

\[
\text{Tỷ lệ khớp đầu cuối trên tập hết grace}
=\frac{9.800}{10.000-80}\times100\%
\approx98{,}79\%.
\]

Hai kết quả không mâu thuẫn. Cặp cùng revision khớp rất cao, nhưng **100 đơn đã quá hạn vẫn thiếu hoặc lỗi thời**, và **80 đơn đang chờ** không thể tự ghi là PASS.

**Tổng lỗi đã quá hạn** trong ví dụ là \(20+60+40=120\) đơn, nhưng nguồn gây lỗi có thể khác nhau. Không nên gộp cả 120 vào “xung đột giá trị”: chỉ có 20 là `FIELD_CONFLICT`, 60 là lỗi **freshness/propagation**, 40 là lỗi **completeness/replication**.

### Nhất quán theo nhóm có thể khác hoàn toàn tỷ lệ toàn hệ thống

Nếu 15 trong 20 `FIELD_CONFLICT` tập trung ở một connector POS chỉ có 200 đơn, đó là **7,5%** của nhóm POS, dù tổng hệ thống chỉ có **0,2%** conflict trên 10.000 đơn. Luôn hiển thị **số lượng và tỷ lệ theo nguồn, tenant, schema version, loại giao dịch và cửa sổ thời gian**.

Không dùng số lỗi tổng sau khi JOIN với các bảng một-nhiều để chia cho 10.000. Mẫu số trong ví dụ là **10.000 khóa đơn nguồn phân biệt đã xác minh**, không phải tổng số dòng change event hoặc tổng số khoản capture.

## 8. Java 17+: phân biệt stale với conflict bằng revision

Trong Java, nên trả một **trạng thái có ngữ nghĩa** thay vì Boolean `isConsistent`. Ví dụ sau mô phỏng cùng chính sách **5 phút** và giả định các trường ở hai phía đã được ánh xạ về một mô hình canonical:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;

enum CompareState {
    MATCH,
    FIELD_CONFLICT,
    PENDING_GRACE,
    STALE_REPLICA,
    MISSING_REPLICA,
    SNAPSHOT_VERSION_CONFLICT,
    UNKNOWN_SOURCE_CONTEXT,
    UNKNOWN_REPLICA_VERSION,
    INVALID_COMPARABLE_FIELDS
}

record SourceOrder(
        String tenantId,
        String sourceSystem,
        String orderId,
        Long sourceRevision,
        Instant firstExpectedAt,
        Instant sourceChangedAt,
        String canonicalStatus,
        BigDecimal totalAmount,
        String currency) {}

record ReplicaOrder(
        Long appliedSourceRevision,
        String canonicalStatus,
        BigDecimal totalAmount,
        String currency) {}

record CompareResult(CompareState state, String reasonCode) {}

final class ReplicaConsistencyRule {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static CompareResult compare(
            SourceOrder source,
            ReplicaOrder replica,
            Instant asOf,
            Duration allowedLag) {

        if (asOf == null || allowedLag == null
                || allowedLag.isNegative()) {
            throw new IllegalArgumentException(
                    "Missing or invalid measurement configuration");
        }
        if (source == null
                || blank(source.tenantId())
                || blank(source.sourceSystem())
                || blank(source.orderId())
                || source.sourceRevision() == null
                || source.firstExpectedAt() == null
                || source.sourceChangedAt() == null
                || source.firstExpectedAt().isAfter(asOf)
                || source.sourceChangedAt().isAfter(asOf)) {
            return new CompareResult(
                    CompareState.UNKNOWN_SOURCE_CONTEXT,
                    "SOURCE_CONTEXT_INCOMPLETE");
        }

        if (replica == null) {
            if (asOf.isBefore(
                    source.firstExpectedAt().plus(allowedLag))) {
                return new CompareResult(
                        CompareState.PENDING_GRACE,
                        "FIRST_COPY_STILL_ALLOWED");
            }
            return new CompareResult(
                    CompareState.MISSING_REPLICA,
                    "FIRST_COPY_OVERDUE");
        }
        if (replica.appliedSourceRevision() == null) {
            return new CompareResult(
                    CompareState.UNKNOWN_REPLICA_VERSION,
                    "APPLIED_REVISION_MISSING");
        }

        long sourceRev = source.sourceRevision();
        long appliedRev = replica.appliedSourceRevision();
        if (appliedRev < sourceRev) {
            if (asOf.isBefore(
                    source.sourceChangedAt().plus(allowedLag))) {
                return new CompareResult(
                        CompareState.PENDING_GRACE,
                        "NEW_REVISION_STILL_ALLOWED");
            }
            return new CompareResult(
                    CompareState.STALE_REPLICA,
                    "REVISION_BEHIND_SLA");
        }
        if (appliedRev > sourceRev) {
            return new CompareResult(
                    CompareState.SNAPSHOT_VERSION_CONFLICT,
                    "REPLICA_AHEAD_OF_SOURCE_SNAPSHOT");
        }

        if (blank(source.canonicalStatus())
                || blank(replica.canonicalStatus())
                || source.totalAmount() == null
                || replica.totalAmount() == null
                || blank(source.currency())
                || blank(replica.currency())) {
            return new CompareResult(
                    CompareState.INVALID_COMPARABLE_FIELDS,
                    "CANONICAL_FIELDS_INCOMPLETE");
        }

        boolean sameStatus = source.canonicalStatus()
                .equals(replica.canonicalStatus());
        boolean sameCurrency = source.currency()
                .equals(replica.currency());
        boolean sameAmount = source.totalAmount()
                .compareTo(replica.totalAmount()) == 0;

        if (!sameStatus || !sameCurrency || !sameAmount) {
            return new CompareResult(
                    CompareState.FIELD_CONFLICT,
                    "SAME_REVISION_DIFFERENT_VALUES");
        }
        return new CompareResult(CompareState.MATCH, "ALIGNED_MATCH");
    }
}
~~~

**Các chủ ý quan trọng:**

- `sourceRevision` và `appliedSourceRevision` phải có **cùng hệ quy chiếu theo khóa**; không thể so version number của hai service độc lập.
- `BigDecimal.compareTo` so giá trị số, không để `1.0` và `1.00` bị coi là lệch chỉ vì thang thập phân khác. Đơn vị/currency phải giống nhau **trước đó**.
- Nếu replica chưa có dòng, dùng `firstExpectedAt`, không dùng lần cập nhật gần nhất để tránh reset thời hạn bản ghi thiếu.
- Không so nội dung khi revision khác nhau. Tuy nhiên bản sao `STALE_REPLICA` vẫn là lỗi kiểm soát sau SLA và phải cảnh báo.
- Mã **không truy cập DB**, không xác thực quyền sở hữu metadata và không chứng minh snapshot cùng as-of. Hệ thống thật phải xây các bảo đảm đó ở tầng tạo snapshot/CDC.
- Nếu không tải được snapshot hoặc rule registry, trạng thái phải là **CHECK_ERROR** ở tầng tích hợp, không gọi `compare` rồi mặc định MATCH.

### Ca kiểm thử cần có

| Ca | Source / Replica | Kết quả |
| --- | --- | --- |
| T01 | Cùng revision, status/amount/currency giống nhau | `MATCH` |
| T02 | Cùng revision, status khác | `FIELD_CONFLICT` |
| T03 | Cùng revision, amount khác 0,01 theo cùng đơn vị | `FIELD_CONFLICT` nếu hợp đồng đòi khớp tuyệt đối |
| T04 | Replica revision thấp, nguồn mới đổi 2 phút | `PENDING_GRACE` với grace 5 phút |
| T05 | Replica revision thấp, nguồn đổi 10 phút | `STALE_REPLICA` |
| T06 | Replica thiếu, lần đầu kỳ vọng 2 phút trước | `PENDING_GRACE` |
| T07 | Replica thiếu, lần đầu kỳ vọng 10 phút trước | `MISSING_REPLICA` |
| T08 | Replica revision lớn hơn snapshot nguồn | `SNAPSHOT_VERSION_CONFLICT` |
| T09 | Thiếu source revision hoặc khóa | `UNKNOWN_SOURCE_CONTEXT` |
| T10 | Revision bằng nhau nhưng thiếu currency | `INVALID_COMPARABLE_FIELDS` |
| T11 | Hai amount là 1.0 và 1.00, cùng currency | `MATCH` về giá trị số |
| T12 | Dữ liệu đổi đúng thời điểm **5 phút** | Theo quy tắc `asOf < deadline`, đã **hết grace** tại điểm bằng nhau |

Một số bài kiểm thử chỉ có ý nghĩa khi **mốc thời gian nguồn là tin cậy**. Nếu đồng hồ nguồn lệch, phải dùng commit sequence/timestamp do hạ tầng xác nhận và kiểm tra clock skew; không tăng grace tùy ý để che lỗi.

## 9. CDC, out-of-order, replay và soft delete

So sánh bản sao sẽ không đáng tin nếu cơ chế tạo bản sao làm mất thứ tự hoặc nhân đôi sự kiện. Một số tình huống:

### 9.1. Sự kiện đến không theo thứ tự

Nguồn phát revision 10 rồi 11, nhưng consumer nhận revision 11 trước revision 10. Nếu áp dụng bằng cách “last arrival wins”, replica có thể **quay ngược** về trạng thái cũ dù pipeline đã nhận thay đổi mới.

Nguyên tắc kiểm soát:

1. Giữ `source_revision` hoặc sequence đáng tin, tăng đơn điệu **trong phạm vi khóa đã xác định**.
2. Áp dụng cập nhật mới khi revision hợp lệ cao hơn revision đã áp dụng, hoặc xử lý nghiệp vụ tái phát/rollback theo giao thức rõ ràng.
3. Ghi nhận event đến trễ, event trùng, revision bị thiếu và payload xung đột.
4. Nếu có một giao dịch thay đổi **nhiều thực thể**, không mặc định revision theo từng khóa bảo đảm **atomic consistency** liên bảng; cần checkpoint/transaction boundary phù hợp.

### 9.2. Duplicate và retry

CDC hoặc message broker có thể giao lại một message. Nếu cứ cộng `captured_amount` cho mỗi lần nhận, một giao dịch 500.000 VND có thể thành 1.000.000 VND dù hai message mang cùng payment ID.

Phải thiết kế **idempotency theo event/change ID**, xác định khi nào payload giống nhau là retry vô hại và khi nào cùng ID nhưng payload khác là dữ liệu xung đột. Không xóa mọi dòng cùng ID mà không lưu dấu vết bản ghi gốc.

### 9.3. Xóa và tombstone

Khi nguồn xóa đơn, replica còn bản ghi sẽ xuất hiện như **extra key**. Cần kiểm tra thông điệp tombstone, soft-delete, thời gian retention và việc áp dụng delete. Không phải mọi bản ghi có trong replica mà không còn ở nguồn đều phải xóa: bản sao có thể có mục tiêu lưu **lịch sử** theo hợp đồng.

### 9.4. Độ trễ khác với sai nội dung

Theo dõi tách biệt:

- **Replication lag:** thời gian/sequence cần để bắt kịp nguồn.
- **Update integrity:** nội dung có khớp sau khi áp dụng cùng revision không?
- **Coverage:** có đủ khóa nguồn trong bản sao không?
- **Order/event correctness:** có bỏ qua revision, áp dụng trùng hoặc sai thứ tự không?
- **Staleness tại điểm sử dụng:** dữ liệu đã sẵn sàng cho truy vấn/ra quyết định đúng hạn chưa?

Một replica có thể có **100% match trên những khóa đã bắt kịp**, nhưng vẫn thiếu 20% khóa chưa sao chép hoặc đang trễ rất lâu. Không báo “consistency 100%” rồi để người dùng hiểu là “dữ liệu replica đầy đủ và sẵn sàng”.

## 10. Quy tắc đo, mức độ nghiêm trọng và hành động

Một rule nên ghi đủ:

| Thành phần | Ví dụ | Lý do |
| --- | --- | --- |
| `rule_id / version` | `CON-REPLICA-ORDER-01 / v1.0` | Kết quả theo kỳ tái lập được. |
| `scope / grain / key` | tenant A, WEB, một đơn logic; `(tenant_id, source_system, order_id)` | Tránh so nhầm đối tượng hoặc nhân bản dòng. |
| `source_of_truth` | OMS cho trạng thái, billing cho capture. | Xác định ý nghĩa và quyền sửa từng trường. |
| `mapping_version` | `OMS_TO_CANONICAL-v3` | So cùng ngữ nghĩa giữa hệ thống. |
| `snapshot_as_of / watermark` | 06:00 ngày 02/11, UTC+07; checkpoint đã chốt. | Không đối chiếu các thời điểm không cùng phạm vi. |
| `grace / SLA` | 5 phút cho copy/propagation theo hợp đồng. | Phân biệt pending với stale/missing. |
| `success_condition` | Cùng source revision và canonical fields khớp. | Định nghĩa nhất quán có thể đo. |
| `result_states` | MATCH, FIELD_CONFLICT, STALE, MISSING, PENDING, UNKNOWN. | Ngăn lỗi bị gộp vào một Boolean. |
| `severity / action` | Theo rủi ro dữ liệu tại điểm phục vụ. | Không dừng toàn pipeline cho mọi bất đồng. |
| `evidence / owner` | Run ID, keys, revisions, hash/field diff, timestamps, ticket. | Có thể điều tra, sửa và kiểm toán. |

### 10.1. Hành động theo trạng thái

| Trạng thái | Cách xử lý phù hợp |
| --- | --- |
| `MATCH` | Ghi pass cho phép so cụ thể; tiếp tục các kiểm soát accuracy/validity khác. |
| `PENDING_GRACE` | Báo số lượng đang chờ; theo dõi lại khi hết hạn, không coi là PASS hoặc lỗi cuối cùng. |
| `STALE_REPLICA` | Cảnh báo độ trễ, kiểm tra CDC/queue/consumer, backfill những revision còn thiếu. |
| `MISSING_REPLICA` | Đối soát manifest/khóa nguồn; kiểm tra initial load, tombstone và dead-letter. |
| `FIELD_CONFLICT` | So raw payload, mapping/version, transform và event order; cách ly hoặc chặn công bố phần ảnh hưởng nếu rủi ro cao. |
| `SNAPSHOT_VERSION_CONFLICT` | Kiểm tra tính nhất quán của snapshot và hệ quy chiếu revision; không tùy chọn một phía là đúng. |
| `UNKNOWN_CONTEXT` / `INVALID_FIELDS` | Kiểm tra completeness, validity, khóa và metadata; không che khỏi dashboard. |
| `CHECK_ERROR` | Thử lại có giới hạn hoặc giữ trạng thái chưa kiểm chứng; không gán PASS. |

Ví dụ bộ tìm kiếm có thể cho kết quả cũ trong vài phút nhưng **sổ cái thanh toán không được tạo giao dịch tiền sai do dữ liệu chưa đối soát**. Action phải theo hậu quả sử dụng: cảnh báo, gắn cờ stale, giữ một phân vùng, cách ly bản ghi hoặc chặn xuất bản ở ranh giới quan trọng. Mức nghiêm trọng không tự động đồng nghĩa chặn toàn hệ thống.

## 11. Giám sát và điều tra lỗi nhất quán trong pipeline

### 11.1. Chỉ số dashboard cần công bố

| Chỉ số | Cách tính/đơn vị | Cảnh báo |
| --- | --- | --- |
| `aligned_content_match_pct` | MATCH / (MATCH + FIELD_CONFLICT) ở cùng revision, đủ trường. | Một phiên bản đã áp dụng nhưng nội dung khác nguồn. |
| `mature_end_to_end_match_pct` | MATCH / tập đã hết grace theo chính sách. | Thấp vì thiếu/stale/conflict hoặc chưa xác minh; phải phân tích thành phần. |
| `replica_missing_count` | Số khóa nguồn không có ở replica sau grace. | Initial load/CDC bị mất dữ liệu. |
| `stale_replica_count` | Số khóa nguồn có revision đích thấp sau grace. | Consumer bị kẹt, gap sequence hoặc backlog. |
| `field_conflict_count` | Số cặp cùng revision nhưng dữ liệu canonical mâu thuẫn. | Mapping sai, transform lỗi, corruption hoặc source contract đổi. |
| `pending_grace_count` | Số khóa còn trong cửa sổ cho phép. | Tăng kéo dài có thể báo backlog sắp gây lỗi SLA. |
| `extra_replica_keys` | Khóa replica không thuộc tập nguồn so sánh. | Tombstone chưa áp dụng hoặc mismatch phạm vi. |
| `replication_lag_p95` | Phân vị 95% thời gian từ commit nguồn đến apply; chỉ trên tập có apply timestamp hợp lệ. | Độ trễ kéo dài trước khi thành stale. |
| `no_data / comparison_check_error` | Nguồn đáng lẽ có dữ liệu nhưng không có hoặc phép đối chiếu không chạy được. | Chỉ số đẹp giả do không có đối tượng để kiểm. |

**Không tính p95 của các timestamp NULL như thời gian bằng 0.** Bản ghi chưa được áp dụng phải có nhóm pending/missing riêng. Nếu cần p95 lag cho toàn bộ quần thể, cần quy ước censored observations hoặc chỉ số backlog phù hợp, không tự gộp vào lag đã quan sát.

### 11.2. Điều tra theo một trình tự có thể tái lập

~~~mermaid
flowchart TD
    A[Chốt scope, grain, khóa và as-of] --> B[Kiểm tra snapshot/watermark và mapping]
    B --> C{Hai phía đủ ngữ cảnh, có cùng revision?}
    C -->|Không - thiếu| D[Đối soát ID nguồn/replica]
    C -->|Không - version cũ| E[Kiểm tra grace, lag, CDC và queue]
    C -->|Có| F[So canonical status, amount, currency]
    F -->|Khớp| G[MATCH: tiếp tục giám sát]
    F -->|Khác| H[FIELD_CONFLICT: giữ payload và field diff]
    D --> I[Phân biệt pending, missing, extra key/tombstone]
    E --> J[Phân biệt pending và stale quá SLA]
    H --> K[Tra owner thuộc tính, mapping và log transform]
    I --> L[Sửa nguồn/consumer, nạp lại idempotent]
    J --> L
    K --> L
    L --> M[So lại đúng revision và đối soát coverage]
    M --> N[Đóng sự cố sau xác nhận owner]
~~~

Các bước vận hành:

1. **Giữ bằng chứng gốc:** `run_id`, rule version, nguồn, tenant, ID, source revision, applied revision, event/commit/applied time, snapshot/as-of, giá trị raw và canonical hoặc tham chiếu bảo mật.
2. **Xác định loại sai lệch trước khi sửa:** thiếu dòng, stale, mâu thuẫn canonical, sai mapping, duplicate, lỗi snapshot hay chưa có quyền truy vấn nguồn.
3. **Tìm nguyên nhân:** CDC out-of-order, consumer restart, dead-letter, schema evolution, join sai grain, metadata thiếu, thời điểm cập nhật khác nhau hoặc nghiệp vụ chuyển trạng thái hợp lệ.
4. **Sửa ở đúng chỗ:** mapping nếu sai phép biến đổi, hệ thống nguồn nếu dữ liệu gốc sai, CDC/consumer nếu bỏ lỡ revision; không sửa đè replica mà không khắc phục nguồn sinh lỗi.
5. **Nạp lại có idempotency:** xác minh khóa, revision và tombstone; tránh xử lý capture trùng hoặc ghi đè bản mới bằng bản cũ.
6. **Đối soát lại và đóng có điều kiện:** kiểm tra số lượng, version, giá trị canonical, hành vi downstream và sự đồng ý của chủ sở hữu.

### 11.3. Không “đạt 100%” bằng cách lọc dữ liệu khó

Các thao tác sau làm chỉ số tăng nhưng không cải thiện thực chất:

- Chỉ JOIN dạng `INNER JOIN` hai bảng và **bỏ những ID thiếu ở một phía** mà không báo coverage.
- Bỏ nhóm stale trước khi tính rồi báo tỷ lệ match tổng.
- Chỉ đo trên dữ liệu có đủ `source_revision` và cho phần thiếu revision biến mất.
- Đếm số event CDC thay vì **khóa logic**, để retry làm tăng mẫu số.
- Nới grace từ 5 phút lên 1 giờ mà không có căn cứ, rồi gọi lỗi giảm.
- Gộp `PENDING_GRACE`, `NOT_APPLICABLE` hoặc miễn trừ có phê duyệt vào PASS.

Mỗi chỉ số cần công bố **tử số, mẫu số, các trạng thái bị loại trừ, điểm chốt dữ liệu và mức tin cậy của nguồn tham chiếu**.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| So raw status của hai hệ thống bằng `=`. | Báo lỗi giả khi hai từ có cùng ý nghĩa. | Mapping về trạng thái canonical có version. |
| JOIN trực tiếp đơn với nhiều capture. | Nhân số dòng, tổng tiền sai. | Tổng hợp về grain đơn, kiểm tra payment ID riêng. |
| So snapshot OLTP hiện tại với warehouse batch hôm qua. | Mismatch do chênh thời điểm. | Chốt as-of và watermark đồng nhất. |
| Dùng timestamp hiện tại để quyết định mọi bản sao đúng/sai. | Bỏ qua latency SLA và thứ tự revision. | So source revision, applied revision và cửa sổ trễ được duyệt. |
| Dùng last update của nguồn để reset grace của một bản ghi chưa bao giờ có ở đích. | Che thiếu dữ liệu lâu ngày. | Với missing, tính từ `first_expected_at` hoặc manifest first-seen. |
| Coi revision thấp là nội dung sai. | Trộn stale với semantic conflict. | Chỉ so giá trị khi đã căn chỉnh version; stale báo riêng. |
| So version giữa hai hệ thống độc lập. | Kết luận “ahead/behind” vô căn cứ. | Dùng một trục source revision/LSN có thẩm quyền. |
| Chọn MAX trạng thái/amount khi source có bản ghi trùng. | Che xung đột reference và làm sai giá trị. | Kiểm tra uniqueness và version trước khi JOIN. |
| Sử dụng `COALESCE(amount, 0)` khi thiếu giá trị. | Biến thiếu dữ liệu thành số 0 và tạo khớp giả. | Trạng thái INVALID_FIELDS/MISSING riêng. |
| Không kiểm tra tombstone và soft-delete. | Báo extra key sai hoặc để dữ liệu đã xóa tồn tại. | Hợp đồng retention/delete và đối soát tombstone. |
| Gộp toàn bộ lỗi nguồn vào một tỷ lệ consistency. | Không biết thiếu, stale, conflict hay lỗi kiểm tra. | Nhãn trạng thái rõ, bảng theo nhóm và nhiều chỉ số. |
| Xem hai nguồn cùng giá trị là accuracy đạt. | Hai phía có thể cùng sai. | Đối chiếu nguồn sự thật của từng thuộc tính. |

## 13. Bài tập thực hành

Một hệ thống thương mại điện tử có **10.000 khóa đơn nguồn** trong snapshot `as_of` đã chốt, bản sao search cập nhật bất đồng bộ, cam kết vận hành tối đa **5 phút** sau thay đổi nguồn. Đã kiểm tra uniqueness khóa và revision nguồn.

Tập kết quả:

- **9.800** khóa có cùng revision và trạng thái/số tiền/currency khớp.
- **20** khóa có cùng revision nhưng ít nhất một giá trị canonical khác.
- **60** khóa có replica thấp revision hơn nguồn và quá hạn 5 phút.
- **40** khóa chưa có ở replica và đã quá hạn kể từ lần đầu được kỳ vọng.
- **80** khóa còn trong cửa sổ đồng bộ hợp lệ.
- Trong 20 `FIELD_CONFLICT` có **15** khóa thuộc nguồn POS, vốn chỉ có **200 đơn**.
- Một thay đổi CDC cho O-77 có revision **12** và trạng thái `PAID`, nhưng sau khi nhận event revision **11** trễ, consumer ghi đè thành `PENDING`.
- Một bản ghi nguồn có `order_total = 700 VND` và hai khoản capture `400 VND` cùng `300 VND`; các capture đều duy nhất và thành công.

**Câu hỏi**

1. Tính `aligned_content_match_pct` và `mature_end_to_end_match_pct` theo định nghĩa bài học. Hai tỷ lệ này có thể dùng thay nhau không?
2. Có bao nhiêu **trường hợp FIELD_CONFLICT thực sự** trên các cặp cùng revision? Bao nhiêu trường hợp **stale hoặc missing quá SLA**?
3. Tính tỷ lệ `FIELD_CONFLICT` của nhóm POS trên toàn bộ 200 đơn POS theo dữ kiện. Vì sao phải xem nhóm này thay vì chỉ nhìn 20/10.000?
4. O-77 bị sai do đâu? Nêu một kiểm soát Java/consumer để ngăn event revision thấp ghi đè revision cao.
5. Đơn 700 VND có hai capture 400 và 300 VND có nhất quán theo hợp đồng minh họa không? Vì sao JOIN trực tiếp từng capture có thể kết luận sai?
6. Nếu một đơn **mới được tạo 2 phút trước** chưa có ở replica, có được gọi `MISSING_REPLICA` quá hạn không? Còn nếu **được tạo 30 phút trước nhưng vừa cập nhật 1 phút trước**?
7. Nếu hai nguồn khác nhau cùng báo `PAID`, có thể kết luận đơn đã thanh toán chính xác không? Cần thêm kiểm tra nào?
8. Đề xuất ít nhất **ba chỉ số dashboard** và **hai điều kiện trước khi mở chặn công bố** sau một đợt lỗi replication.

### Gợi ý đáp án

1. Nội dung khớp trong các cặp có cùng revision = \(9.800/(9.800+20)\approx\mathbf{99{,}80\%}\). Khớp đầu cuối trên tập hết grace = \(9.800/(10.000-80)\approx\mathbf{98{,}79\%}\). Một chỉ số đo nội dung đã căn chỉnh, chỉ số kia còn phản ánh thiếu/trễ quá hạn; **không thay thế nhau**.
2. Có **20 FIELD_CONFLICT** trên phiên bản đã căn chỉnh; **60 STALE_REPLICA + 40 MISSING_REPLICA = 100** trường hợp chưa đạt SLA về độ mới/bao phủ. **80 PENDING_GRACE** phải theo dõi chứ chưa tự cho PASS.
3. \(15/200=\mathbf{7{,}5\%}\) số đơn POS có conflict, trong khi 20/10.000 là **0,2%** toàn hệ thống. Nguồn POS có vấn đề cục bộ nghiêm trọng dễ bị tỷ lệ tổng che khuất.
4. Consumer áp dụng event **11 sau 12** theo thời điểm nhận (*last arrival wins*), làm dữ liệu quay về `PENDING`. Cần so `source_revision` và từ chối/ghi nhận event cũ hoặc dùng xử lý lại có kiểm soát; không ghi đè trạng thái mới bằng revision thấp.
5. **Có**, nếu hợp đồng cho phép nhiều capture thành công cho cùng đơn và tổng \(400+300=700\) VND, currency cùng VND, không có refund/chargeback. Cần `GROUP BY tenant_id, order_id` trước khi JOIN; so từng capture 400 hoặc 300 với 700 tạo mismatch giả.
6. Đơn lần đầu kỳ vọng 2 phút trước còn trong **PENDING_GRACE**. Đơn đã phải xuất hiện 30 phút trước nhưng vẫn thiếu **đã quá hạn**, dù nguồn chỉ vừa cập nhật 1 phút; với missing phải tính grace từ **first_expected_at**.
7. **Không chắc.** Hai biểu diễn cùng ghi `PAID` mới nói chúng nhất quán về trạng thái. Muốn xác nhận sự thật cần ledger/billing có thẩm quyền, số tiền capture, khóa, currency và đối soát phiên bản/thời gian.
8. Ví dụ: `FIELD_CONFLICT` theo nguồn, `STALE_REPLICA` và lag p95, `MISSING_REPLICA`/coverage, `PENDING_GRACE`, `CHECK_ERROR` và extra keys. Mở chặn khi **replica đã bắt kịp watermark/revision cần thiết** và **kiểm tra lại nội dung, coverage, tombstones cùng điểm sử dụng downstream** đạt ngưỡng do owner phê duyệt; giữ bằng chứng và tiếp tục giám sát tái phát.

## Ghi nhớ

- **Nhất quán** là sự tuân thủ ràng buộc giữa **các trường, bảng, hệ thống và bản sao**, không nhất thiết là phép so chuỗi bằng nhau.
- Muốn so đúng phải chốt **grain, khóa, mapping, đơn vị, trạng thái, source of truth, snapshot/as-of và watermark**.
- **FIELD_CONFLICT**, **STALE_REPLICA**, **MISSING_REPLICA**, **PENDING_GRACE**, **UNKNOWN_CONTEXT** và **CHECK_ERROR** là các trạng thái khác nhau; không gộp để tạo một tỷ lệ đẹp giả.
- Với bản sao CDC, nên theo dõi **source revision, applied revision, thời điểm first expected, độ trễ, thứ tự, retry và tombstone**; chỉ so giá trị khi hai bên thực sự cùng phiên bản.
- Đối chiếu liên bảng phải xử lý **quan hệ một-nhiều và khóa duy nhất** trước khi tính số tiền hoặc trạng thái; dữ liệu khớp ở một bảng không chứng minh đầy đủ và chính xác toàn bộ quy trình.
- Trong `DATA_QUALITY`, SQL/Java giúp kiểm tra ràng buộc, phát hiện bất thường và giám sát pipeline; quy trình xử lý cần bảo toàn bản gốc, điều tra đúng nguồn, nạp lại idempotent và xác minh trước khi công bố dữ liệu.
