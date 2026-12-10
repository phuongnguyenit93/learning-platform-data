# Phát hiện bản ghi mồ côi và liên kết bị thiếu

> **Chương:** Toàn vẹn liên kết  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Xác định và phát hiện **bản ghi mồ côi (*orphan record*)** và **liên kết bắt buộc bị thiếu (*missing required relationship*)**, thiết kế khóa ghép/điều kiện thời gian, phân biệt lỗi chắc chắn với dữ liệu tham chiếu đến muộn, đo các chỉ số đúng mẫu số và xử lý trong pipeline bằng PostgreSQL/Java.

## 1. Một khóa hợp lệ chưa chắc dẫn tới thực thể tồn tại

Giả sử nền tảng bán hàng có các tập dữ liệu:

- `orders_current`: một dòng cho mỗi **đơn hàng** đã chốt, khóa `(tenant_id, source_system, order_id)`.
- `order_lines`: mỗi dòng là một **mặt hàng** của đơn; chứa khóa tham chiếu tới đơn.
- `payments`: các giao dịch thanh toán của đơn. Một đơn có thể có **nhiều** giao dịch.

Ta quan sát dữ liệu:

| Bảng | Khóa bản ghi | Khóa tham chiếu | Ghi chú |
| --- | --- | --- | --- |
| `orders_current` | `O100` | — | Đơn hàng tồn tại. |
| `order_lines` | `L001` | `order_id=O100` | Có đơn cha tương ứng. |
| `order_lines` | `L002` | `order_id=O999` | Chưa tìm thấy đơn cha. |
| `orders_current` | `O200` | — | Đơn đã xác nhận, nhưng chưa thấy dòng hàng. |
| `payments` | `P010` | `order_id=O100` | Thanh toán tham chiếu đơn hợp lệ. |
| `payments` | `P011` | `order_id=O888` | Chưa thấy đơn được thanh toán. |

Hai câu hỏi khác nhau xuất hiện:

1. **Từ con lên cha:** `L002` tham chiếu `O999`; **đơn O999 có tồn tại trong nguồn cha đáng tin không?** Nếu không, `L002` có thể là **bản ghi mồ côi**.
2. **Từ cha xuống quan hệ bắt buộc:** `O200` có phải có **ít nhất một dòng hàng** ở giai đoạn này không? Nếu có và nguồn dòng hàng đã đủ dữ liệu, `O200` bị **thiếu liên kết bắt buộc**.

Chỉ nhìn một giá trị `order_id` đúng định dạng không trả lời được hai câu hỏi này. Sự tồn tại của một **quan hệ có ngữ nghĩa** phải được kiểm bằng khóa, phạm vi, thời điểm và bằng chứng nguồn.

## 2. Toàn vẹn liên kết là gì?

**Toàn vẹn liên kết (*referential integrity*)** là yêu cầu những quan hệ giữa các bản ghi/thực thể được duy trì theo hợp đồng dữ liệu: khóa tham chiếu phải trỏ tới đối tượng được phép, và những quan hệ mà nghiệp vụ yêu cầu phải thực sự có mặt.

Về mặt quan hệ:

- **Bảng cha (*parent/reference*)** chứa thực thể được tham chiếu, ví dụ đơn hàng.
- **Bảng con (*child/dependent*)** chứa khóa ngoại hoặc liên kết đến thực thể cha, ví dụ dòng hàng có `order_id`.
- **Khóa tham chiếu (*foreign/business reference key*)** có thể gồm nhiều cột, không chỉ một `id`.
- **Quan hệ có điều kiện** có thể chỉ bắt buộc khi một trạng thái đã được xác nhận; ví dụ đơn `PAID` thanh toán thẻ có thể phải có bằng chứng giao dịch `CAPTURED` theo chính sách đã chốt.

Định nghĩa rule cần trả lời được:

| Câu hỏi | Ví dụ |
| --- | --- |
| **Grain** của mỗi bảng là gì? | Một đơn hiện tại, một dòng hàng, hay một sự kiện trạng thái? |
| Liên kết thuộc **phạm vi** nào? | Theo tenant và nguồn, hay toàn bộ tổ chức? |
| Khóa nào định danh cha? | `(tenant_id, source_system, order_id)`. |
| Quan hệ là **bắt buộc hay tùy chọn**? | Dòng hàng bắt buộc có đơn; mã coupon có thể để trống. |
| Dữ liệu cha và con phải được đối chiếu tại **thời điểm nào**? | Cùng snapshot/kỳ chốt hoặc cùng thời điểm hiệu lực. |
| Khi nào coi nguồn tham chiếu **đã đủ dữ liệu**? | Manifest, watermark, snapshot version hoặc cơ chế đóng sổ. |
| Nếu không tìm thấy cha/con, hậu quả gì? | Chờ, cảnh báo, cách ly hoặc chặn publish. |

Một khóa ngoại được khai báo trong database là một công cụ hữu ích, nhưng không thay thế toàn bộ kiểm soát chất lượng dữ liệu **liên hệ thống, theo thời gian, theo trạng thái và theo nguồn đến muộn**.

## 3. Ba lỗi dễ nhầm: khóa thiếu, mồ côi và thiếu quan hệ

### 3.1. Khóa tham chiếu bị thiếu

Một dòng hàng có `order_id = NULL`, `''` hoặc chuỗi chỉ gồm khoảng trắng. Nếu `order_id` bắt buộc, đây là **lỗi completeness của khóa tham chiếu**.

Khi thiếu khóa, phép kiểm “có đơn cha không?” chưa có khóa đáng tin để tra cứu. Có thể ghi:

- `ORDER_LINE_ORDER_ID_REQUIRED = FAIL`.
- `ORDER_LINE_PARENT_EXISTS = INSUFFICIENT_DATA`.

Không nên tự coi `NULL` là một mã đơn cha không tồn tại rồi cộng chung với các mồ côi có khóa hợp lệ.

### 3.2. Bản ghi mồ côi (*orphan*)

Một dòng hàng có `order_id = 'O999'` **đã biết và thuộc phạm vi rule**, nhưng không tồn tại đơn có cùng khóa ghép trong tập cha **đã được xác minh đầy đủ ở mốc đối chiếu**.

Khi đó `ORDER_LINE_PARENT_EXISTS = FAIL` và lý do có thể là `PARENT_NOT_FOUND_AFTER_REFERENCE_READY`.

Nếu bảng cha **đang tải dở**, chưa biết O999 có ở nguồn hay chưa, kết quả phù hợp hơn là `INSUFFICIENT_DATA`. **Không tìm thấy trong bản sao đang nạp** không đồng nghĩa đã chứng minh mồ côi thực sự.

### 3.3. Thiếu liên kết bắt buộc từ phía cha

Một đơn `O200` có thể có **0, 1 hoặc nhiều** dòng hàng tùy vòng đời. Nếu hợp đồng nói đơn `CONFIRMED` phải có ít nhất một dòng hàng, ta cần rule khác:

```text
IF order_status = CONFIRMED
THEN EXISTS at least one order_line belonging to this order
```

Đây **không phải** phép kiểm mọi dòng hàng có đơn cha; nó là ràng buộc **số lượng quan hệ tối thiểu** từ phía đơn.

| Dữ liệu/điều kiện | Kết luận |
| --- | --- |
| Dòng hàng có mã đơn, cha tồn tại đúng phạm vi và kỳ | `PASS` cho rule con → cha. |
| Dòng hàng có mã đơn, cha chắc chắn không tồn tại sau chốt nguồn | `FAIL` mồ côi. |
| Dòng hàng thiếu mã đơn bắt buộc | `FAIL` completeness; rule tồn tại cha chưa đủ dữ liệu. |
| Đơn được xác nhận phải có dòng hàng; nguồn dòng hàng đã chốt mà không có | `FAIL` thiếu liên kết bắt buộc cha → con. |
| Đơn vẫn `DRAFT` và policy không yêu cầu dòng hàng | `NOT_APPLICABLE` cho rule “confirmed phải có line”. |
| Đơn cần có dòng hàng nhưng nguồn line chưa đồng bộ | `INSUFFICIENT_DATA`, theo dõi đến hạn. |

Không gộp tất cả thành một cột `is_orphan`: tên gọi và nguyên nhân khác nhau dẫn đến cách xử lý khác nhau.

## 4. Khóa tham chiếu đúng phải phản ánh ngữ cảnh

### 4.1. Khóa ghép và tenant/source

Giả sử cả WEB_A và POS_B đều có đơn `O100`. Nếu dòng hàng thuộc POS_B nhưng truy vấn chỉ nối bằng `order_id`, một đơn WEB_A có thể được nhận nhầm là cha hợp lệ.

**Sai về phạm vi:**

```sql
-- Sai nếu order_id không duy nhất toàn hệ thống.
SELECT l.line_id, p.order_id
FROM order_lines AS l
LEFT JOIN orders_current AS p
  ON p.order_id = l.order_id;
```

**Đúng theo hợp đồng minh họa:**

```sql
SELECT l.line_id, p.order_id
FROM order_lines AS l
LEFT JOIN orders_current AS p
  ON p.tenant_id = l.tenant_id
 AND p.source_system = l.source_system
 AND p.order_id = l.order_id;
```

Nếu parent có nhiều dòng cho cùng khóa ghép do **lỗi uniqueness**, phép `JOIN` còn có thể nhân bản dòng con. Phải kiểm uniqueness bảng cha độc lập, không dùng `DISTINCT` để che quan hệ sai.

### 4.2. Chuẩn hóa khóa không được thay đổi ý nghĩa

Một vài lỗi liên kết là do khác encoding hoặc format:

- `'O001'` và `'001'` có thể biểu diễn hai hệ mã khác nhau.
- `'C001 '` có khoảng trắng cuối; việc `TRIM` có hợp lệ không phải do SQL tự quyết.
- Mã `'000123'` là định danh text; ép sang integer `123` có thể làm mất số 0 có nghĩa.
- Chữ hoa/thường và collation có thể ảnh hưởng so sánh.
- Khóa từ nhiều tenant có thể trùng tên nhưng chỉ cùng thực thể khi đã có mapping được phê duyệt.

Chỉ dùng quy tắc chuẩn hóa theo **data contract có phiên bản**, lưu giá trị raw khi cần truy vết. Một phép `COALESCE(id, 'UNKNOWN')` để lấp khóa thiếu có thể làm nhiều bản ghi khác nhau nối vào một cha giả.

### 4.3. Tồn tại đúng phiên bản/thời điểm

Ở một bảng danh mục lịch sử `customer_versions` hoặc `product_prices`, cùng mã có nhiều phiên bản hiệu lực. Khách của đơn ngày 01/06 phải được nối theo **phiên bản tồn tại vào ngày 01/06**, không nhất thiết phiên bản hiện tại.

Ví dụ:

```text
customer_id = C10
version 1: [2026-01-01, 2026-07-01)
version 2: [2026-07-01, infinity)
```

Một đơn ngày 15/06 cần phiên bản 1; đơn ngày 15/07 cần phiên bản 2. Nếu chỉ tra `current_flag = true`, các liên kết lịch sử đúng có thể bị báo mồ côi giả.

Khoảng hiệu lực thường dùng cận **`valid_from <= timestamp < valid_to`**, `valid_to = NULL` có thể biểu diễn không có ngày kết thúc. Phải kiểm **độ duy nhất của phiên bản active và khoảng chồng lấn**; tìm thấy hai cha cùng hiệu lực là lỗi khác, không thể gọi mọi phép `EXISTS` là quan hệ đã đúng hoàn toàn.

### 4.4. Xóa mềm và vòng đời thực thể

Cha có thể còn bản ghi nhưng bị đánh dấu `deleted_at` hoặc `is_active=false`. Quy tắc cần nói rõ:

- Liên kết lịch sử có được trỏ đến cha đã xóa mềm không?
- Một giao dịch hiện hành có được trỏ đến khách không còn active không?
- Cha “đã xóa” có thật sự biến mất khỏi bản snapshot, hay được giữ để audit?

**Tồn tại vật lý** khác với **tồn tại hợp lệ theo vòng đời**. `EXISTS(parent)` chỉ kiểm tồn tại khóa; muốn kiểm cha còn được phép tham chiếu cần thêm điều kiện trạng thái, hiệu lực và chính sách.

## 5. Không tìm thấy tham chiếu: lỗi thật hay dữ liệu đến muộn?

Trong pipeline bất đồng bộ, child có thể đến **trước parent**:

```text
09:00:00  Nguồn tạo đơn O999.
09:00:02  Dòng hàng L002 đến stream order_lines.
09:00:05  Rule lookup trong orders_current chưa thấy O999.
09:00:20  Bản ghi cha O999 mới đến pipeline.
```

Tại 09:00:05, quy tắc SQL chỉ tra bảng đang có sẽ gắn cờ O999 “không tồn tại”, nhưng thực chất đây là **độ trễ đồng bộ khác nhau**, chưa đủ để kết luận orphan.

### 5.1. Một rule đối soát đáng tin cần thời hạn và bằng chứng

Thiết kế tối thiểu:

1. Ghi **mốc nghiệp vụ** của child (`event_time` hoặc `effective_at`).
2. Xác định **kỳ/snapshot của parent** mà rule phải đối chiếu.
3. Kiểm **source watermark/manifest** xác nhận parent đã đủ đến kỳ đó.
4. Có **deadline/grace period** theo hợp đồng; trước hạn có thể chờ.
5. Sau hạn, nếu nguồn cha đã đầy đủ và không tồn tại khóa, kết luận `FAIL`.
6. Nếu quá hạn nhưng không có bằng chứng nguồn cha đã đủ, cần lưu `INSUFFICIENT_DATA` cho rule tồn tại cha và **`FAIL` của rule SLA/telemetry riêng** theo chính sách.

Không tự cho mọi dòng chưa thấy cha là hợp lệ: cần retry, chủ sở hữu, `recheck_at`, số lượng chờ và giới hạn tuổi chờ.

### 5.2. Vì sao chỉ dựa vào `MAX(updated_at)` không đủ?

Một bản ghi cha mới lúc 09:10 có thể làm `MAX(updated_at)` tăng dù O999 vẫn chưa tới. Watermark muốn dùng cho đối soát phải có **ngữ nghĩa bao phủ nguồn**: dữ liệu đến đúng phạm vi và kỳ; nếu nguồn có lỗ hổng sequence/partition thì timestamp lớn nhất không đủ chứng nhận completeness.

Nếu cả batch parent không tới, phép anti-join có thể gắn gần **mọi child thành orphan**. Phải đo **reference readiness** trước khi bật rule chặn dữ liệu.

## 6. Quy trình phân loại kết quả

```mermaid
flowchart TD
    A["Bản ghi con + khóa tham chiếu + policy"] --> B{"Quan hệ có bắt buộc ở trạng thái này?"}
    B -->|Không, và không có liên kết được khai báo| C["NOT_APPLICABLE"]
    B -->|Không rõ| D["INSUFFICIENT_DATA: xác minh scope"]
    B -->|Có hoặc khóa optional đã được cung cấp| E{"Khóa tham chiếu đầy đủ?"}
    E -->|Không| F["FAIL rule khóa bắt buộc hoặc U rule parent lookup"]
    E -->|Có| G{"Tham chiếu có trong snapshot/phiên bản phù hợp?"}
    G -->|Có| H["PASS quan hệ; kiểm thêm uniqueness, lifecycle"]
    G -->|Không| I{"Tham chiếu đã đủ dữ liệu ở kỳ cần kiểm?"}
    I -->|Không| D
    I -->|Có| J["FAIL: ORPHAN_CONFIRMED"]
    D --> K["Ghi reason, owner, recheck_at"]
```

Đây là logic tổng quát. Có thể có thêm nhánh **`INVALID_REFERENCE_KEY`** cho khóa sai định dạng hoặc mapping sai tenant; trạng thái schema/validity có thể là `FAIL` riêng, còn quan hệ theo khóa đã chuyển đổi được đánh giá sau.

### 6.1. Phân biệt kết quả rule và trạng thái thực thi

| Loại kết quả | Ý nghĩa | Không được nhầm với |
| --- | --- | --- |
| `PASS` | Liên kết theo **rule, phạm vi và thời điểm** đã được xác nhận. | Không chứng minh cha chính xác về mọi thuộc tính. |
| `FAIL` | Thiếu cha/quan hệ bắt buộc đã được xác nhận, hoặc vi phạm policy rõ. | Không phải bất kỳ lookup trống nào khi nguồn chưa đủ. |
| `INSUFFICIENT_DATA` | Khóa, trạng thái áp dụng, nguồn tham chiếu hoặc watermark chưa đủ để kết luận. | Không phải `PASS` hay `FAIL` ngầm. |
| `NOT_APPLICABLE` | Bản ghi có bằng chứng ngoài phạm vi rule quan hệ cụ thể. | Không miễn các rule khác. |
| `execution_status` | `SUCCEEDED/TIMED_OUT/FAILED_TO_READ` của job. | Không phải nhãn chất lượng dữ liệu. |

Một record có thể **`FAIL` completeness** vì khóa con thiếu, đồng thời **`INSUFFICIENT_DATA`** ở rule tồn tại cha. Giữ các kết quả độc lập giúp owner chọn cách sửa đúng.

## 7. PostgreSQL: phát hiện bản ghi mồ côi bằng anti-join

Giả sử có:

```text
orders_current(
    tenant_id text,
    source_system text,
    order_id text,
    order_status text
)

order_lines(
    batch_id text,
    tenant_id text,
    source_system text,
    line_id text,
    order_id text,
    line_amount_minor bigint
)
```

Đối với **snapshot đã chốt** và khóa cha hợp lệ, yêu cầu mỗi dòng hàng có một đơn với cùng `tenant_id + source_system + order_id`. Các placeholder `:batch_id`, `:run_id` là tham số của ứng dụng/driver, không phải biến SQL tự động của PostgreSQL.

### 7.1. Cách nhìn nhanh bằng `LEFT JOIN`

```sql
SELECT
    l.batch_id,
    l.tenant_id,
    l.source_system,
    l.line_id,
    l.order_id
FROM order_lines AS l
LEFT JOIN orders_current AS p
  ON p.tenant_id = l.tenant_id
 AND p.source_system = l.source_system
 AND p.order_id = l.order_id
WHERE l.batch_id = :batch_id
  AND p.order_id IS NULL;
```

Đây là **danh sách không ghép được** trong snapshot được tra, **chưa đủ để khẳng định orphan**:

- Dòng `l.order_id IS NULL` cũng xuất hiện dù lỗi chính là thiếu khóa.
- Nếu parent chưa đồng bộ đủ, kết quả tạo **báo sai**.
- Nếu key ghép thiếu tenant hoặc scope, có thể **bỏ sót** orphan.
- Nếu bảng parent có khóa trùng, các dòng **ghép được** có thể bị nhân khi lấy chi tiết.

Hãy coi truy vấn này là **khảo sát ban đầu**. Để phân loại từng record, dùng kết quả tồn tại và cờ readiness rõ ràng.

### 7.2. Dùng `NOT EXISTS` với guard cho khóa

```sql
SELECT
    l.batch_id,
    l.tenant_id,
    l.source_system,
    l.line_id,
    l.order_id
FROM order_lines AS l
WHERE l.batch_id = :batch_id
  AND l.tenant_id IS NOT NULL
  AND NULLIF(BTRIM(l.tenant_id), '') IS NOT NULL
  AND l.source_system IS NOT NULL
  AND NULLIF(BTRIM(l.source_system), '') IS NOT NULL
  AND l.order_id IS NOT NULL
  AND NULLIF(BTRIM(l.order_id), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders_current AS p
      WHERE p.tenant_id = l.tenant_id
        AND p.source_system = l.source_system
        AND p.order_id = l.order_id
  );
```

`NOT EXISTS` giúp tránh nhân dòng con khi parent có khóa lặp, và xử lý rõ điều kiện “không có cha nào”. Nhưng nó **không xác minh độ đầy đủ của parent**. Chỉ gọi dòng kết quả là orphan thật nếu snapshot cha đã đáng tin tại mốc phải đối chiếu.

Đừng dùng `NOT IN (SELECT order_id FROM orders_current)` một cách tùy tiện: subquery chứa `NULL` có thể làm kết quả logic ba giá trị không như mong đợi; đồng thời `order_id` một cột chưa chắc duy nhất toàn hệ thống.

### 7.3. Phân loại P/F/U khi biết reference readiness

Giả sử một bảng `dq_reference_readiness` có **duy nhất một dòng** cho `(run_id, tenant_id, source_system, reference_dataset)`, với `is_complete` do manifest/watermark đã xác minh. Ví dụ:

```text
dq_reference_readiness(
    run_id text,
    tenant_id text,
    source_system text,
    reference_dataset text,
    is_complete boolean
)
```

Đối với rule **mọi dòng hàng phải có đơn cha**, kết quả:

```sql
WITH assessed AS (
    SELECT
        l.batch_id,
        l.tenant_id,
        l.source_system,
        l.line_id,
        l.order_id,
        CASE
            WHEN l.tenant_id IS NULL
              OR NULLIF(BTRIM(l.tenant_id), '') IS NULL
              OR l.source_system IS NULL
              OR NULLIF(BTRIM(l.source_system), '') IS NULL
              OR l.order_id IS NULL
              OR NULLIF(BTRIM(l.order_id), '') IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN r.is_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1
                FROM orders_current AS p
                WHERE p.tenant_id = l.tenant_id
                  AND p.source_system = l.source_system
                  AND p.order_id = l.order_id
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome
    FROM order_lines AS l
    LEFT JOIN dq_reference_readiness AS r
      ON r.run_id = :run_id
     AND r.tenant_id = l.tenant_id
     AND r.source_system = l.source_system
     AND r.reference_dataset = 'orders_current'
    WHERE l.batch_id = :batch_id
)
SELECT *
FROM assessed
ORDER BY tenant_id, source_system, line_id;
```

**Giải thích thiết kế:** khi bảng cha chưa được chứng thực đầy đủ, rule trả `INSUFFICIENT_DATA` kể cả có lookup trùng khóa; đây là lựa chọn **bảo thủ** để không tuyên bố một bản snapshot chưa chắc đúng. Có thể chọn policy cho phép `PASS` trên một parent riêng đã xác minh, nhưng khi đó cần bằng chứng membership và hiệu lực cấp bản ghi rõ ràng.

Khi `is_complete = true` và không tìm được cha, `FAIL` cho quan hệ con → cha. Tuy nhiên, cờ `is_complete` phải áp dụng **đúng kỳ thời gian của child**; nếu readiness ở cấp nguồn là chung cho toàn hệ thống nhưng chưa bao phủ từng tenant/partition thì không được suy ra đủ.

Lưu rule **khóa bắt buộc** riêng: dòng thiếu `order_id` có thể vừa `FAIL` completeness vừa `INSUFFICIENT_DATA` referential lookup.

### 7.4. Đếm theo nhóm và tính mẫu số

```sql
WITH assessed AS (
    SELECT
        l.tenant_id,
        l.source_system,
        CASE
            WHEN l.tenant_id IS NULL OR BTRIM(l.tenant_id) = ''
              OR l.source_system IS NULL OR BTRIM(l.source_system) = ''
              OR l.order_id IS NULL OR BTRIM(l.order_id) = ''
                THEN 'INSUFFICIENT_DATA'
            WHEN r.is_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1 FROM orders_current AS p
                WHERE p.tenant_id = l.tenant_id
                  AND p.source_system = l.source_system
                  AND p.order_id = l.order_id
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome
    FROM order_lines AS l
    LEFT JOIN dq_reference_readiness AS r
      ON r.run_id = :run_id
     AND r.tenant_id = l.tenant_id
     AND r.source_system = l.source_system
     AND r.reference_dataset = 'orders_current'
    WHERE l.batch_id = :batch_id
),
counts AS (
    SELECT
        tenant_id,
        source_system,
        COUNT(*) AS observed_line_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS orphan_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS unresolved_rows
    FROM assessed
    GROUP BY tenant_id, source_system
)
SELECT
    *,
    pass_rows + orphan_rows AS decided_rows,
    ROUND(
        pass_rows::numeric /
        NULLIF(pass_rows + orphan_rows, 0), 4
    ) AS referential_pass_share_among_decided,
    ROUND(
        (pass_rows + orphan_rows)::numeric /
        NULLIF(observed_line_rows, 0), 4
    ) AS decision_coverage,
    ROUND(
        orphan_rows::numeric /
        NULLIF(observed_line_rows, 0), 4
    ) AS confirmed_orphan_share_observed
FROM counts
ORDER BY tenant_id, source_system;
```

Vì rule này áp dụng cho **mọi line**, không có `NOT_APPLICABLE`. Một rule quan hệ **tùy chọn** hoặc **có điều kiện** phải sinh `NOT_APPLICABLE` riêng. Phép tính trên chỉ đo **những dòng hàng đã nhận**; không phát hiện thiếu cả batch line, nên cần đối soát manifest upstream.

**Quan trọng:** nếu `dq_reference_readiness` trùng khóa, `LEFT JOIN` sẽ nhân các dòng kết quả và làm sai mọi tỷ lệ. Phải kiểm uniqueness/constraint cho bảng chứng cứ. Các dòng line có `tenant_id` hoặc `source_system` trống sẽ được phân nhóm riêng; không coi nhóm `NULL` là tenant hợp lệ.

## 8. PostgreSQL: phát hiện thiếu liên kết bắt buộc từ cha

Ví dụ: đơn được xác nhận ở trạng thái `CONFIRMED` phải có **ít nhất một** dòng hàng sau khi nguồn dòng hàng chốt đủ. Đơn `DRAFT` chưa bị ràng buộc theo rule này.

Một kiểm tra sơ bộ:

```sql
SELECT
    p.tenant_id,
    p.source_system,
    p.order_id
FROM orders_current AS p
WHERE p.order_status = 'CONFIRMED'
  AND NOT EXISTS (
      SELECT 1
      FROM order_lines AS l
      WHERE l.tenant_id = p.tenant_id
        AND l.source_system = p.source_system
        AND l.order_id = p.order_id
  );
```

Đây là **danh sách đơn CONFIRMED chưa có dòng hàng quan sát được**, không phải tự động các lỗi đã xác nhận. Nếu `order_lines` đang nạp dở hoặc chỉ đọc một batch không cùng scope với `orders_current`, danh sách có thể báo sai.

### 8.1. Rule có điều kiện và readiness của bảng con

Giả sử bảng `dq_reference_readiness` cũng có hàng `reference_dataset='order_lines'`, xác nhận tập line cho kỳ kiểm đã đầy đủ.

```sql
SELECT
    p.tenant_id,
    p.source_system,
    p.order_id,
    p.order_status,
    CASE
        WHEN p.order_status = 'DRAFT'
            THEN 'NOT_APPLICABLE'
        WHEN p.order_status IS NULL
          OR p.order_status NOT IN ('DRAFT', 'CONFIRMED')
            THEN 'INSUFFICIENT_DATA'
        WHEN r.is_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM order_lines AS l
            WHERE l.tenant_id = p.tenant_id
              AND l.source_system = p.source_system
              AND l.order_id = p.order_id
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS required_line_relationship_outcome
FROM orders_current AS p
LEFT JOIN dq_reference_readiness AS r
  ON r.run_id = :run_id
 AND r.tenant_id = p.tenant_id
 AND r.source_system = p.source_system
 AND r.reference_dataset = 'order_lines';
```

**Mô hình minh họa chỉ có `DRAFT` và `CONFIRMED`**. Những trạng thái khác được đưa vào `INSUFFICIENT_DATA` vì chưa có đặc tả áp dụng, không phải vì chúng luôn ngoại lệ. Nếu nghiệp vụ yêu cầu `PAID`/ `SHIPPED` cũng có line, phải bổ sung đúng trạng thái và phiên bản policy.

Đây là kiểm **có ít nhất một dòng line**, không chứng minh tổng tiền dòng hàng khớp tổng đơn, số lượng đúng hay line không trùng. Đó là các rule accuracy/consistency/uniqueness độc lập.

### 8.2. Quan hệ thanh toán: một-nhiều, không phải đúng một

Với thanh toán thẻ, giả sử hợp đồng xác nhận đơn `PAID` phải có **ít nhất một** giao dịch `CAPTURED` được đối soát. Một đơn có thể có nhiều lần thu tiền theo chính sách, nên không dùng `COUNT(payments)=1` như điều kiện chung.

```sql
SELECT
    o.tenant_id, o.source_system, o.order_id,
    CASE
        WHEN o.payment_method = 'CASH'
          OR o.order_status IN ('DRAFT', 'CANCELLED')
            THEN 'NOT_APPLICABLE'
        WHEN o.payment_method IS NULL
          OR o.order_status IS NULL
          OR o.payment_method <> 'CARD'
          OR o.order_status <> 'PAID'
            THEN 'INSUFFICIENT_DATA'
        WHEN pr.is_complete IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM payments AS t
            WHERE t.tenant_id = o.tenant_id
              AND t.source_system = o.source_system
              AND t.order_id = o.order_id
              AND t.payment_status = 'CAPTURED'
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS required_payment_link_result
FROM orders_current AS o
LEFT JOIN dq_reference_readiness AS pr
  ON pr.run_id = :run_id
 AND pr.tenant_id = o.tenant_id
 AND pr.source_system = o.source_system
 AND pr.reference_dataset = 'payments';
```

**Các giả định phải được chốt:** `PAID` nghĩa là đã thu tiền thực tế, `CAPTURED` là bằng chứng hợp lệ, `payment_method` chỉ dùng các giá trị đã thống nhất; nguồn payments cùng tenant và thời điểm đã đủ. Các phương thức `BANK_TRANSFER`, `WALLET` hoặc trạng thái `REFUNDED` phải được xử lý theo policy riêng. Ví dụ trả `INSUFFICIENT_DATA` cho những nhánh chưa xác định thay vì tự miễn trừ.

Đặc biệt, có giao dịch `CAPTURED` **chưa chứng minh số tiền khớp**. Rule này chỉ kiểm **tồn tại liên kết**; số tiền, tổng nhiều giao dịch và hoàn tiền phải được đối soát trong rule accuracy/consistency riêng.

## 9. Kiểm quan hệ theo phiên bản và thời gian hiệu lực

Một bảng danh mục có lịch sử `customer_versions(tenant_id, source_system, customer_id, valid_from, valid_to)`. Một sự kiện đơn `order_events` có `customer_id` và `occurred_at`.

Nếu rule yêu cầu khách tồn tại **tại thời điểm đơn phát sinh**, kiểm:

```sql
SELECT
    e.tenant_id,
    e.source_system,
    e.order_id,
    e.customer_id,
    e.occurred_at,
    CASE
        WHEN e.customer_id IS NULL
          OR NULLIF(BTRIM(e.customer_id), '') IS NULL
          OR e.occurred_at IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM customer_versions AS c
            WHERE c.tenant_id = e.tenant_id
              AND c.source_system = e.source_system
              AND c.customer_id = e.customer_id
              AND e.occurred_at >= c.valid_from
              AND (c.valid_to IS NULL OR e.occurred_at < c.valid_to)
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS temporal_reference_candidate
FROM order_events AS e
WHERE e.batch_id = :batch_id;
```

**Đây vẫn chỉ là ứng viên `FAIL`**, vì ví dụ chưa có guard rằng **bảng `customer_versions` đã đồng bộ đầy đủ** tới thời điểm sự kiện. Khi đưa vào production, cần thêm cờ readiness theo nguồn/tenant/khoảng thời gian như mục 7.3 trước khi kết luận `FAIL`.

Với quan hệ tùy chọn, `customer_id IS NULL` có thể được miễn (`NOT_APPLICABLE`), nhưng **giá trị customer_id có mặt** vẫn phải được kiểm nếu hợp đồng quy định tham chiếu tùy chọn phải hợp lệ khi sử dụng.

Ngoài việc cha có tồn tại, cần kiểm **không có hai phiên bản hiệu lực chồng lấn** cho cùng customer, và `valid_from < valid_to` khi `valid_to` khác `NULL`. Nếu hai phiên bản cùng thỏa, `EXISTS` vẫn trả `PASS` về tồn tại nhưng hệ thống có **lỗi tính duy nhất/hiệu lực** độc lập.

## 10. Database constraints: phòng ngừa nhưng không thay thế giám sát

### 10.1. Khóa ngoại và khóa chính ở cùng cơ sở dữ liệu

Đối với các bảng giao dịch nằm trong **cùng PostgreSQL** và có thể enforce trực tiếp:

```sql
CREATE TABLE parent_orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    order_id text NOT NULL,
    order_status text NOT NULL,
    PRIMARY KEY (tenant_id, source_system, order_id)
);

CREATE TABLE order_lines_fk_example (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    line_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (tenant_id, source_system, line_id),
    CONSTRAINT fk_line_order
        FOREIGN KEY (tenant_id, source_system, order_id)
        REFERENCES parent_orders (tenant_id, source_system, order_id)
);
```

**Tác dụng:** database từ chối chèn/đổi một dòng con trỏ tới khóa cha không tồn tại theo ràng buộc đang có hiệu lực. Khóa ghép phải khớp ngữ nghĩa tenant/nguồn; không được ép mọi hệ thống dùng `order_id` duy nhất toàn cầu.

**Giới hạn:**

- PostgreSQL FK mặc định dùng cơ chế tương đương `MATCH SIMPLE`: nếu **một thành phần khóa con `NULL`**, ràng buộc tham chiếu có thể không được kiểm theo cách người thiết kế mong đợi. Ví dụ đặt `NOT NULL` trên tất cả thành phần bắt buộc để kiểm completeness riêng.
- FK đảm bảo sự tồn tại khóa cha trong **database hiện hành**; không tự chứng minh cha đúng ngữ nghĩa, còn active tại event time hay đủ dữ liệu ở nguồn khác.
- FK **không đảm bảo cha có ít nhất một con**; đó là rule chiều ngược, cần kiểm nghiệp vụ/transaction hoặc cơ chế riêng.
- Trong ingest bất đồng bộ, parent đến sau child có thể làm insert child lỗi dù quan hệ cuối kỳ hợp lệ; cần quy trình staging, order load, retry hoặc kiểm sau chốt.
- Các chính sách `ON DELETE RESTRICT`, `CASCADE`, `SET NULL` có tác động rất khác. Không tự chọn `CASCADE` để “dọn orphan” vì có thể làm mất lịch sử cần kiểm toán.

### 10.2. Batch staging và ràng buộc trì hoãn

PostgreSQL hỗ trợ FK `DEFERRABLE` trong những trường hợp muốn kiểm vào cuối transaction. Tuy nhiên, trì hoãn ràng buộc **trong một transaction** không giải quyết được việc parent sẽ đến sau **vài giờ hoặc ở transaction khác**.

Với pipeline phân tán:

1. Nạp raw/staging, giữ cả dòng chưa đối soát cùng khóa và nguồn.
2. Đợi hoặc xác minh **readiness của dữ liệu cha** cho kỳ cần kiểm.
3. Chạy kiểm referential integrity ngoài bảng đích, phân loại `P/F/U/N/A`.
4. Chỉ publish/copy những dòng đáp ứng quy tắc tầng đích; xử lý lỗi hoặc chờ theo SLA.
5. Kiểm lại sau retry/backfill, không tự ghi đè kết quả cũ mất dấu vết.

Một bảng staging có thể tạm có orphan nghi vấn, nhưng bảng curated đã công bố “referentially complete” phải có tiêu chí và bằng chứng rõ.

### 10.3. Cross-system reference

Khi đơn nằm trong kho dữ liệu và khách hàng nằm tại một dịch vụ khác, FK vật lý không thể tự đảm bảo giữa hai hệ thống nếu không có kiến trúc phối hợp. Cần snapshot/bản sao tham chiếu có version, CDC, manifest, watermark và cơ chế đối soát.

Đừng gọi API kiểm khách hàng một lần rồi xem kết quả là chân lý vĩnh viễn: tại thời điểm khác, khách có thể được hợp nhất, thay ID, đóng tài khoản hoặc xóa mềm; rule cần **as-of semantics**.

## 11. Đo tỷ lệ mồ côi, tỷ lệ liên kết thiếu và độ bao phủ

### 11.1. Mẫu số đúng

Giả sử trên **500 liên kết ứng viên từ child**, một rule có:

| Outcome | Số dòng |
| --- | ---: |
| `PASS` | 450 |
| `FAIL` (orphan đã xác nhận) | 20 |
| `INSUFFICIENT_DATA` | 20 |
| `NOT_APPLICABLE` (liên kết tùy chọn không được cung cấp) | 10 |
| **Tổng** | **500** |

Lưu ý ví dụ này là **rule hỗn hợp có điều kiện**. Nếu quan hệ bắt buộc cho mọi child, `NOT_APPLICABLE` không có lý do xuất hiện trừ khi phạm vi rule thực sự loại một số bản ghi.

```text
candidate_links = PASS + FAIL + INSUFFICIENT_DATA = 490
decided_links = PASS + FAIL = 470

referential_pass_share_among_decided = 450 / 470 ≈ 95.74%
confirmed_orphan_share_on_candidates = 20 / 490 ≈ 4.08%
decision_coverage = 470 / 490 ≈ 95.92%

lower_possible_orphan_share = 20 / 490 ≈ 4.08%
upper_possible_orphan_share = (20 + 20) / 490 ≈ 8.16%
```

Cận dưới/cận trên này là **biên kịch bản của phần chưa xác định**, **không phải khoảng tin cậy thống kê**. Nếu một số `INSUFFICIENT_DATA` sau đó thành `NOT_APPLICABLE`, mẫu số thực tế của liên kết bắt buộc phải được tính lại.

### 11.2. Đếm theo dòng, khóa và quan hệ

Một đơn có 10 dòng hàng đều tham chiếu `O999` không tồn tại:

- **Orphan child rows**: 10 dòng.
- **Missing parent business keys**: 1 khóa `O999` (theo tenant/source).
- **Affected orders**: có thể là một đơn chưa xuất hiện trong bảng cha; chưa chắc nó là **một đơn có thật** nếu khóa sai.

Ba chỉ số khác nhau. Để biết mức tác động, nên báo **số dòng**, **số khóa tham chiếu khác nhau bị ảnh hưởng**, **nguồn/tenant** và **giá trị nghiệp vụ** liên quan. Không dùng `COUNT(DISTINCT order_id)` để đếm mọi trường hợp thiếu khóa vì `NULL` bị bỏ qua.

### 11.3. Phân biệt tỷ lệ lỗi trên dữ liệu đã nhận và toàn nguồn

Nếu upstream kỳ vọng 2.000 dòng hàng theo manifest nhưng hệ thống mới nhận 1.800 dòng, thì 0 orphan trên 1.800 dòng **không chứng minh** cả 2.000 dòng có liên kết đúng.

```text
arrival_coverage = observed_distinct_expected_line_ids
                   / expected_line_ids

referential_decision_coverage = (P + F) / (P + F + U)
```

Hai tỷ lệ đo hai vấn đề khác nhau: **nguồn đã đến bao nhiêu** và **trong phần cần kiểm đã kết luận được bao nhiêu**. Nếu không có manifest hoặc nguồn expected độc lập, không được tự tuyên bố 100% referential integrity của toàn nguồn.

## 12. Java 17: kiểm tồn tại cha với bằng chứng readiness

Ví dụ sau dùng một tập khóa cha đã được chuẩn hóa. Khi `referenceComplete = false`, không kết luận `FAIL` chỉ vì lookup không tìm thấy.

```java
import java.util.Objects;
import java.util.Set;

public final class ReferentialIntegrityEvaluator {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record ParentKey(
        String tenantId,
        String sourceSystem,
        String orderId
    ) {}

    public record ChildLine(
        String lineId,
        String tenantId,
        String sourceSystem,
        String orderId,
        boolean relationshipRequired
    ) {}

    public record ReferenceSnapshot(
        String snapshotId,
        boolean referenceComplete,
        Set<ParentKey> validParentKeys
    ) {}

    public record Evaluation(
        Outcome outcome,
        String reasonCode,
        ParentKey referenceKey
    ) {}

    public static Evaluation evaluate(
        ChildLine child,
        ReferenceSnapshot reference
    ) {
        Objects.requireNonNull(child, "child");
        Objects.requireNonNull(reference, "reference");

        // Với quan hệ tùy chọn, không cung cấp khóa -> không áp dụng.
        if (!child.relationshipRequired() && blank(child.orderId())) {
            return new Evaluation(
                Outcome.NOT_APPLICABLE,
                "OPTIONAL_REFERENCE_NOT_PROVIDED", null
            );
        }

        if (blank(child.tenantId())
                || blank(child.sourceSystem())
                || blank(child.orderId())) {
            return new Evaluation(
                Outcome.INSUFFICIENT_DATA,
                "REFERENCE_KEY_MISSING_OR_UNRESOLVED", null
            );
        }

        ParentKey key = new ParentKey(
            child.tenantId(), child.sourceSystem(), child.orderId()
        );

        // Không có bản tham chiếu sẵn sàng: không tuyên bố orphan.
        if (!reference.referenceComplete()
                || reference.validParentKeys() == null) {
            return new Evaluation(
                Outcome.INSUFFICIENT_DATA,
                "PARENT_SNAPSHOT_NOT_READY", key
            );
        }
        if (reference.validParentKeys().contains(key)) {
            return new Evaluation(
                Outcome.PASS, "PARENT_FOUND_IN_VERIFIED_SCOPE", key
            );
        }
        return new Evaluation(
            Outcome.FAIL, "PARENT_NOT_FOUND_AFTER_REFERENCE_READY", key
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 12.1. Giới hạn và yêu cầu đưa vào production

- `ReferenceSnapshot` chỉ đáng tin nếu metadata xác nhận đúng **tenant, nguồn, as-of time, code/mapping version và completeness**. Ví dụ gọn này chưa đưa các trường đó vào `ReferenceSnapshot`; hệ thống thực phải kiểm trước khi gọi `evaluate`.
- `Set<ParentKey>` chỉ kiểm **sự tồn tại khóa**. Với cha xóa mềm, hết hiệu lực hoặc không được phép tham chiếu, phải dựng tập `validParentKeys` theo chính sách as-of đã chốt và kiểm uniqueness/overlap.
- `referenceComplete=true` phải được xác minh bằng manifest, watermark hoặc hợp đồng chốt sổ; không tự đặt `true` chỉ vì Set không rỗng.
- Với `relationshipRequired=true` nhưng `orderId` thiếu, ví dụ trả `INSUFFICIENT_DATA` cho **rule lookup**; rule **`ORDER_ID_REQUIRED`** độc lập phải trả `FAIL`.
- `String.isBlank()` trong Java và `BTRIM()` trong PostgreSQL có thể khác nhau ở Unicode whitespace. Cần hợp đồng chuẩn hóa và bộ test chung nếu yêu cầu kết quả tuyệt đối nhất quán.
- Tập dữ liệu lớn không nên nạp tất cả parent ID vào `HashSet` trong mỗi worker. Dùng lookup có index, hash join, bloom filter **chỉ để sàng lọc** hoặc partitioned state; kết luận `FAIL` vẫn phải dựa trên phép kiểm có chứng cứ xác định.
- Code không tự giám sát thiếu **cả batch child**, khóa trùng của parent/child, hoặc độ kịp thời. Cần các rule set-level và pipeline khác.

### 12.2. Ma trận kiểm thử

| Child | Parent reference | Kết quả mong đợi |
| --- | --- | --- |
| Required, khóa đầy đủ, parent đúng tenant/source tồn tại, snapshot ready | Có | `PASS` |
| Required, khóa đầy đủ, parent không tồn tại, snapshot ready | Không | `FAIL` orphan |
| Required, khóa đầy đủ, parent không thấy, snapshot chưa ready | Chưa biết | `INSUFFICIENT_DATA` |
| Required, `orderId = NULL` | Bất kỳ | `INSUFFICIENT_DATA` lookup; rule completeness riêng `FAIL` |
| Optional, `orderId = NULL` | Bất kỳ | `NOT_APPLICABLE` |
| Optional, khóa đã cung cấp, parent thiếu trong snapshot ready | Không | `FAIL` vì khóa được cung cấp nhưng không có cha |
| Đơn `O100` của tenant A, child cùng ID thuộc tenant B | Cha chỉ có ở tenant A | `FAIL` nếu snapshot tenant B đã ready |
| Cha hết hiệu lực trước thời điểm event | Có dòng cha lịch sử | Cần rule temporal; không được dùng Set current để tự `PASS` |

## 13. Chẩn đoán báo sai và bỏ sót

| Tình huống | Sai lệch có thể gây ra | Cách phòng tránh |
| --- | --- | --- |
| Tra parent trước khi batch cha đến | **FP** mồ côi | Dùng reference watermark, grace period và recheck. |
| Chỉ JOIN bằng `order_id` dù ID lặp giữa tenant | **FN** mồ côi | Ghép đầy đủ `tenant_id + source_system + order_id`. |
| Chỉ xét cha hiện hành, không xét phiên bản lịch sử | **FP** mồ côi lịch sử | Temporal join theo `occurred_at` và `[valid_from, valid_to)`. |
| Bảng cha trùng khóa | Nhân dòng, chỉ số sai, có thể che lỗi khác | Kiểm uniqueness cha trước hoặc cùng lúc. |
| Dòng con thiếu khóa bị `NOT EXISTS` coi như mồ côi | Phân loại sai nguyên nhân | Kiểm completeness của FK trước, giữ `INSUFFICIENT_DATA` lookup. |
| Optional FK rỗng bị coi là vi phạm | **FP** | Xác định phạm vi và `NOT_APPLICABLE`. |
| Soft-deleted parent vẫn được `EXISTS` cho qua | **FN** theo quy tắc cha active | Kiểm lifecycle as-of và trạng thái được phép tham chiếu. |
| Chỉ kiểm child → parent | **FN** thiếu quan hệ cha → con | Bổ sung rule “at least one” theo điều kiện nghiệp vụ. |
| Dùng `COUNT(*)` sau JOIN 1-n làm số cha | KPI lỗi, nhân bản kết quả | So grain trước khi join, dùng `EXISTS` và kiểm key uniqueness. |
| Mất một nguồn child nhưng tất cả dòng còn lại có cha | Bỏ sót mất liên kết/thực thể | Manifest expected child keys và pipeline coverage. |
| Tự thay parent ID thiếu bằng ID gần giống | Che lỗi, có nguy cơ sai khách/đơn | Không auto-correct liên kết nếu không có quyết định nghiệp vụ. |

### 13.1. Báo sai và bỏ sót của rule

Nếu có tập nhãn chuẩn được kiểm độc lập:

```text
TP: Rule cảnh báo liên kết lỗi, thực tế liên kết lỗi.
FP: Rule cảnh báo, nhưng liên kết hợp lệ.
FN: Rule không cảnh báo, nhưng liên kết lỗi.
TN: Rule không cảnh báo và liên kết hợp lệ.

precision = TP / (TP + FP)
recall = TP / (TP + FN)
```

Đơn vị đánh giá phải thống nhất: một **dòng con**, một **khóa tham chiếu** hay một **quan hệ cha bắt buộc**. Không lấy số parent bị thiếu làm mẫu số của dự đoán được gán trên child row.

Nếu chỉ xác minh những dòng anti-join báo lỗi, **không biết FN trong phần không cảnh báo**. Phải kiểm cả những liên kết được rule cho qua hoặc lấy mẫu đúng phương pháp. Nhóm `INSUFFICIENT_DATA` chưa có nhãn thực tế không được ép vào TP/FP/FN/TN.

## 14. Xử lý sự cố và giám sát pipeline

```mermaid
flowchart LR
    A["Nguồn cha + nguồn con + manifest"] --> B["Ingest raw, giữ khóa và version"]
    B --> C["Profiling khóa, NULL, trùng và phạm vi"]
    C --> D["Reference readiness / watermark"]
    D --> E["SQL/Java kiểm con-cha và cha-con"]
    E --> F{"Kết quả"}
    F -->|PASS| G["Tiếp tục validity/accuracy/consistency"]
    F -->|FAIL| H["Quarantine / ticket / sửa nguồn"]
    F -->|INSUFFICIENT| I["Owner + recheck + SLA telemetry"]
    F -->|N/A| J["Lưu lý do miễn trừ"]
    H --> K["Replay idempotent, đối soát lại"]
    I --> K
    K --> E
    G --> L["Metrics, coverage, xu hướng orphan"]
    J --> L
```

**Với orphan đã xác nhận:** giữ cả khóa gốc, sự kiện, nguồn và phiên bản; kiểm có phải parent bị mất do ingest, bị đổi ID, xóa mềm hay lỗi JOIN. Tùy mức trọng yếu, cách ly child khỏi curated, sửa ở producer hoặc chạy lại từ nguồn đã được phê duyệt.

**Với quan hệ cha → con thiếu:** kiểm manifest của child, thời hạn làm giàu và điều kiện áp dụng. Có thể cần reprocess một partition của bảng con, không nhất thiết sửa dòng cha.

**Với thiếu bằng chứng:** ghi rõ lý do và `recheck_at`. Quá SLA chưa có watermark có thể là **lỗi giám sát/thời gian** riêng, không tự biến khóa con thành orphan đã chứng minh.

**Không xóa dữ liệu gốc tùy tiện:** một dòng con mồ côi có thể chứa giao dịch quan trọng; xóa sẽ làm sai tính đầy đủ và mất khả năng điều tra. Giữ raw và xử lý lại theo cách idempotent để tránh tạo bản ghi trùng.

### 14.1. Mẫu bản ghi kết quả

```yaml
run_id: "dq-20261210-1400"
dataset: "sales.order_lines"
dataset_version: "snapshot-20261210-1355"
tenant_id: "T001"
source_system: "WEB_A"
record_key: "L002"
referenced_parent_key: "O999"
rule_id: "ORDER_LINE_PARENT_EXISTS"
rule_version: "1.0"
reference_dataset: "sales.orders_current"
reference_version: "orders-20261210-1355"
reference_watermark: "2026-12-10T13:55:00+07:00"
reference_complete: true
outcome: "FAIL"
reason_code: "PARENT_NOT_FOUND_AFTER_REFERENCE_READY"
evaluated_at: "2026-12-10T14:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "sales-order-ingestion"
recheck_at: "2026-12-10T14:15:00+07:00"
```

Đây chỉ là **schema minh họa**. Giá trị `reference_complete=true` phải có chứng cứ kiểm được; đừng tự chọn true để tạo báo cáo đẹp. Trong hệ thống thực tế nên tách metadata run, reference snapshot và kết quả từng record, lưu PII tối thiểu theo quyền truy cập.

### 14.2. Những chỉ số nên theo dõi

| Metric | Ý nghĩa | Lưu ý mẫu số |
| --- | --- | --- |
| `orphan_child_rows` | Bao nhiêu dòng con có cha được xác nhận không tồn tại. | Trên các dòng con thuộc phạm vi đã nhận. |
| `missing_parent_keys` | Bao nhiêu khóa cha duy nhất đang bị thiếu. | Khóa ghép, không chỉ `order_id`. |
| `parents_without_required_children` | Bao nhiêu cha thiếu quan hệ bắt buộc đã chốt. | Chỉ cha **đã đến giai đoạn áp dụng**. |
| `missing_fk_rows` | Bao nhiêu child thiếu khóa tham chiếu. | Completeness của key, không đồng nhất orphan. |
| `decision_coverage` | Bao nhiêu trường hợp đã kết luận. | `(P+F)/(P+F+U)`. |
| `reference_readiness` | Nguồn/bảng tham chiếu có đầy đủ tới kỳ cần đối soát? | Theo source, tenant, partition và version. |
| `age_of_unresolved` | Các liên kết chờ bao lâu rồi? | SLA, watermark và `recheck_at`. |
| `arrival_coverage` | Bao nhiêu dòng/khóa child kỳ vọng đã đến? | Manifest độc lập, không lấy số đã nhận làm expected. |
| `recheck_resolution_rate` | Bao nhiêu ca U trở thành P/F sau bổ sung chứng cứ? | Theo cohort run và mốc thời gian. |
| `false_positive / false_negative` | Bộ phát hiện mồ côi có báo sai/bỏ sót không? | Nhãn đối chứng đúng grain, cả nhóm cảnh báo và không cảnh báo. |

Nhóm dashboard theo **dataset → source/tenant → partition → rule → record key** để tìm chính xác nơi liên kết bị đứt. Không dùng tỷ lệ toàn bảng để che nhóm nhỏ nhưng quan trọng.

## 15. Bài thực hành

### Bài 1 — Phân loại đúng nguyên nhân

Giả định đơn hàng `orders_current` đã được xác minh đầy đủ đến 10:00:

| Child | `order_id` | Tình huống | Kết luận phù hợp |
| --- | --- | --- | --- |
| L1 | O100 | O100 tồn tại cùng tenant/source | `PASS` |
| L2 | O999 | O999 không tồn tại | `FAIL` orphan |
| L3 | `NULL` | Khóa đơn bắt buộc bị thiếu | `FAIL` completeness; `INSUFFICIENT_DATA` lookup |
| L4 | O888 | O888 tồn tại ở **tenant khác** | `FAIL` orphan trong tenant hiện tại |
| L5 | O777 | Parent chưa đồng bộ đủ đến kỳ của L5 | `INSUFFICIENT_DATA` |

**Câu hỏi:** L4 có thể `PASS` nếu nối chỉ bằng `order_id` không? **Có thể bị cho qua sai**, do khóa ghép thiếu tenant. Đó là **bỏ sót lỗi** do sai phạm vi JOIN.

### Bài 2 — Anti-join an toàn

Viết SQL PostgreSQL tìm tất cả dòng hàng có `tenant_id/source_system/order_id` đầy đủ, nhưng không có cha trong `orders_current`:

```sql
SELECT l.*
FROM order_lines AS l
WHERE l.tenant_id IS NOT NULL
  AND l.source_system IS NOT NULL
  AND l.order_id IS NOT NULL
  AND BTRIM(l.order_id) <> ''
  AND NOT EXISTS (
      SELECT 1 FROM orders_current AS p
      WHERE p.tenant_id = l.tenant_id
        AND p.source_system = l.source_system
        AND p.order_id = l.order_id
  );
```

**Kiểm thêm:** Nếu parent chưa sẵn sàng thì đầu ra phải được gọi là **candidate unmatched**, chưa được gán `FAIL`; cần guard readiness theo đúng source, tenant và kỳ. Nếu bảng parent có khóa trùng, `NOT EXISTS` không nhân dòng con nhưng cần một rule uniqueness riêng.

### Bài 3 — Tính chỉ số

Trên 600 liên kết ứng viên, một rule trả `P=540`, `F=30`, `U=30`, không có N/A.

```text
decided = 540 + 30 = 570
decision_coverage = 570 / 600 = 95%
pass_share_among_decided = 540 / 570 ≈ 94.74%
confirmed_orphan_share_on_candidates = 30 / 600 = 5%
upper_possible_orphan_share = (30 + 30) / 600 = 10%
```

**Hỏi:** Có thể báo “95% toàn bộ dữ liệu nguồn có liên kết đầy đủ” không? **Chưa thể**, vì còn 30 ứng viên chưa kết luận và có thể còn child chưa tới nguồn đích. Cần manifest và chỉ số arrival coverage.

### Bài 4 — Quan hệ cha có ít nhất một con

Với `orders_current` gồm:

- O1: `DRAFT`, chưa có line.
- O2: `CONFIRMED`, có hai line.
- O3: `CONFIRMED`, chưa có line; nguồn line đã đủ.
- O4: `CONFIRMED`, chưa có line; nguồn line chưa sẵn sàng.

**Đáp án theo rule mục 8:** O1 `NOT_APPLICABLE`, O2 `PASS`, O3 `FAIL` thiếu liên kết bắt buộc, O4 `INSUFFICIENT_DATA`. Không được đánh O2 là “trùng” chỉ vì có hai line; grain của `order_lines` là **một dòng hàng**.

### Bài 5 — Quan hệ lịch sử

Một khách có phiên bản:

```text
C10: [2026-01-01, 2026-06-01)
C10: [2026-06-01, 2027-01-01)
```

Kiểm hai đơn tham chiếu C10 ngày 15/05 và 15/08/2026:

**Đáp án:** Cả hai **có thể `PASS`** quan hệ theo thời điểm nếu cùng tenant/source, reference đủ và mỗi khoảng hợp lệ; đơn tháng 5 nối phiên bản 1, đơn tháng 8 nối phiên bản 2. Không nên chỉ nối bản current rồi gọi đơn cũ là orphan.

### Bài 6 — Java và race condition

Hai consumer cùng nhận một payment event của đơn O100 và cùng chuẩn bị ghi dữ liệu tham chiếu.

**Yêu cầu:** Có thể chỉ gọi `exists(parent)` từ hai worker rồi coi quan hệ chắc chắn nhất quán không? Cần làm gì?

**Gợi ý:** Không. Cần thiết kế các thao tác ghi cha/con trong transaction/constraint tương ứng khi cùng database; với nguồn bất đồng bộ, dùng staging, idempotency key, reference version và recheck. Kiểm `EXISTS` chỉ là một quan sát, không tự tránh trạng thái thay đổi đồng thời hoặc các hiệu ứng nghiệp vụ lặp.

### Bài 7 — Đánh giá nhận định

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “`order_id` đúng định dạng chứng minh đơn cha tồn tại.” | **Sai** | Validity định dạng khác referential existence. |
| “Không thấy parent ngay khi child đến luôn là orphan thật.” | **Sai** | Parent có thể đến muộn, cần watermark/manifest. |
| “Một order có nhiều payment là lỗi tham chiếu.” | **Sai** | Quan hệ một-nhiều có thể hợp lệ; kiểm ý định thanh toán riêng. |
| “FK ở database đảm bảo mọi parent có ít nhất một child.” | **Sai** | FK kiểm child → parent, không tự kiểm chiều cha → con. |
| “Thiếu `order_id` bắt buộc và cha không tồn tại là cùng một nguyên nhân.” | **Sai** | Một lỗi completeness, một lỗi referential lookup. |
| “Nối chỉ bằng `order_id` có thể sai khi nhiều tenant trùng mã.” | **Đúng** | Khóa phải có đúng các chiều phạm vi. |
| “Dữ liệu cha xóa mềm vẫn có thể cần giữ cho liên kết lịch sử.” | **Đúng** | Phụ thuộc lifecycle/as-of contract. |
| “`NOT EXISTS` đủ chứng minh orphan ngay cả khi reference rỗng do sync hỏng.” | **Sai** | Cần reference readiness độc lập. |
| “Dòng đã có cha không chứng minh cha đúng tiền hoặc trạng thái.” | **Đúng** | Accuracy/validity/consistency được kiểm riêng. |
| “Nhóm chưa kết luận không được tính thành `PASS`.” | **Đúng** | Giữ U và decision coverage riêng. |

## 16. Ghi nhớ

- **Bản ghi mồ côi** là child có khóa tham chiếu đã biết nhưng **không có cha hợp lệ** trong nguồn đã được chứng thực đủ theo phạm vi và thời điểm. **Khóa thiếu** là lỗi completeness khác; **cha thiếu con bắt buộc** là rule ở chiều ngược.
- Xác định đúng **grain, khóa ghép (tenant/source), lifecycle, phiên bản và thời điểm hiệu lực**. Một `JOIN` sai phạm vi có thể cho kết luận `PASS` giả, còn dữ liệu cha đến muộn có thể tạo `FAIL` giả.
- Dùng **`NOT EXISTS`, anti-join, foreign keys và kiểm uniqueness** để tìm ứng viên lỗi; chỉ khẳng định `FAIL` khi có **reference readiness/manifest/watermark** đáng tin. Không dùng `NOT IN` thiếu kiểm `NULL` hoặc `SELECT DISTINCT` để che dữ liệu sai.
- Theo dõi `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, mẫu số và bao phủ nguồn. Luôn giữ **khóa gốc, lý do, owner, version, recheck_at**, xử lý quarantine/replay idempotent thay vì tự xóa dữ liệu.
- Kiểm soát liên kết là một phần của **DATA_QUALITY**: tiếp tục đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng profiling, SQL/Java và giám sát pipeline, không chỉ nhìn định dạng hay sự tồn tại vật lý của khóa.
