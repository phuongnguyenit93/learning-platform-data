# Theo dõi mất dữ liệu và nhân bản khi trải phẳng cấu trúc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **grain** (đơn vị quan sát) của dữ liệu phân cấp trước và sau khi trải phẳng; không nhầm một đơn hàng, một dòng hàng, một khoản giảm giá và một lần giao hàng.
2. Nhận diện **mất phần tử, mất bản ghi cha, nhân bản do fan-out/join, tái phát sự kiện, ép kiểu sai, bỏ nhầm giá trị NULL** và những thay đổi âm thầm khi xử lý JSON/array/map.
3. Phân biệt **trường không tồn tại**, **JSON `null`**, **mảng rỗng `[]`**, **phần tử `null` trong mảng**, **mảng chứa đối tượng không hợp lệ** và **giá trị sai kiểu**, thay vì đánh đồng tất cả thành “0 dòng”.
4. Thiết kế **lineage theo đường dẫn phần tử và thứ tự mảng**, định danh nguồn cha–con và phiên bản bản ghi để truy vết mọi dòng sau trải phẳng về nguồn.
5. Xây dựng **đối soát cardinality và số đo chất lượng**: số cha được giữ, số vị trí mảng kỳ vọng, số vị trí được materialize, số phần tử hợp lệ/không hợp lệ, nhóm bị lặp và số lượng bị nhân bội.
6. Dùng **PostgreSQL JSONB, LATERAL, WITH ORDINALITY, các phép anti-join, phép gom trước khi join** để tách cha–con mà không tạo tích Descartes ngoài ý muốn.
7. Dùng **Java 17+** để trải phẳng cây đối tượng mẫu, giữ vị trí/path, bảo toàn các phần tử không hợp lệ như evidence và báo trạng thái **INCOMPLETE/REVIEW** khi không thể suy diễn đúng.
8. Giải thích tác động của mất/nhân bản đến sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, đồng thời phân biệt dữ liệu nguồn trùng với lỗi do phép chuyển đổi.
9. Thiết kế kiểm thử, giám sát pipeline, kiểm soát bản ghi lỗi, replay/backfill và chính sách phát hành dựa trên **snapshot–rule–run–artifact** có thể kiểm chứng.

**Bối cảnh:** Đây là một bài độc lập trong chương **Dữ liệu phân cấp** của module **DATA_QUALITY**. Chất lượng dữ liệu được đánh giá theo độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời — không chỉ xem JSON có parse được hay không. Người học thực hành profiling, xây dựng quy tắc và chỉ số, phát hiện bất thường, quản lý bản ghi lỗi, giám sát luồng/batch bằng **SQL và Java**. Trọng tâm của bài là **chứng minh phép trải phẳng không âm thầm làm mất hoặc nhân bản đơn vị dữ liệu**.

> **Nguyên tắc xuyên suốt:** Trải phẳng là **phép biến đổi cấu trúc**, không phải giấy phép sửa nghĩa dữ liệu. Mỗi dòng sau biến đổi phải có **nguồn gốc, grain, vị trí trong cấu trúc, phiên bản và bằng chứng**, và mọi phần tử không thể chuyển đổi phải được **ghi nhận thành lỗi hoặc trạng thái chưa đủ căn cứ**, không biến mất khỏi mẫu số.

## 1. Tình huống thực tế: một đơn hàng biến thành sáu dòng

Giả sử một nguồn gửi:

```json
{
  "order_id": "O-100",
  "currency": "VND",
  "items": [
    {
      "sku": "A",
      "quantity": 2,
      "unit_price_minor": 1000,
      "discounts": [
        {"code": "D10", "amount_minor": 100},
        {"code": "LOYALTY", "amount_minor": 50}
      ]
    },
    {
      "sku": "B",
      "quantity": 1,
      "unit_price_minor": 2000,
      "discounts": []
    }
  ],
  "shipments": [
    {"shipment_id": "S-1"},
    {"shipment_id": "S-2"}
  ]
}
```

**Đếm theo grain:**

| Grain | Số đơn vị đúng | Khóa nhận diện trong ví dụ |
| --- | ---: | --- |
| Đơn hàng | 1 | `order_id=O-100` + source version |
| Dòng hàng (item position) | 2 | `O-100/items/0`, `O-100/items/1` |
| Khoản giảm giá theo dòng hàng | 2 | `O-100/items/0/discounts/0` và `.../1` |
| Lần giao hàng | 2 | `O-100/shipments/0`, `O-100/shipments/1` |

Một người viết SQL để làm bảng duy nhất `orders_flat`, dùng **LEFT JOIN vào items**, tiếp tục **LEFT JOIN discounts** và **LEFT JOIN shipments** độc lập. Kết quả số dòng:

```text
Item A: 2 discounts × 2 shipments = 4 rows
Item B: 0 discounts -> one LEFT JOIN placeholder × 2 shipments = 2 rows
Total final joined rows = 6
```

Trong sáu dòng đó, **không có sáu dòng hàng thực**. Nếu lấy `SUM(quantity)` trên bảng đã fan-out:

```text
Correct quantity at item grain:
  item A 2 + item B 1 = 3

Naive quantity summed after nested + sibling joins:
  item A 2 repeated 4 times = 8
  item B 1 repeated 2 times = 2
  total naive = 10  (wrong)
```

Hai discounts của item A cũng bị **nhân đôi bởi hai shipments**: tổng giảm giá đúng là `100 + 50 = 150` đơn vị tiền nhỏ nhất; nếu cộng trên bảng đã join sẽ ra `(100+50)×2=300`.

Điều nguy hiểm là **truy vấn vẫn chạy thành công, mọi hàng nhìn có vẻ hợp lệ và không có parser error**. Nhưng số lượng, doanh thu, số giao dịch, chỉ số uniqueness/consistency đều có thể sai.

### 1.1. Mất dữ liệu là mặt còn lại của vấn đề

Một truy vấn dùng `CROSS JOIN jsonb_array_elements(items)` sẽ sinh **0 dòng item** đối với `items=[]`. Nếu bảng sau trải phẳng là nguồn duy nhất, **cả đơn hàng cha có thể biến mất**. Nếu `items` không tồn tại hoặc là JSON null mà ta âm thầm thay bằng `[]`, việc “không có item thật” bị trộn với **chưa biết item do lỗi nguồn**.

**Hai dạng sai đồng thời:** (1) **mất cha/thiếu phần tử** khi explode, filter, cast, inner join; (2) **nhân bản** khi join nhiều mảng anh em, retry/replay hoặc chọn khóa không đủ phân biệt các vị trí.

### 1.2. Ba câu hỏi phải trả lời trước khi viết `flatten`

1. **Đang muốn có bảng ở grain nào?** Bảng orders, order_items, item_discounts hay shipments?
2. **Đối với mỗi nguồn, số đơn vị kỳ vọng ở grain đó là bao nhiêu?** Lấy từ cấu trúc nguồn/snapshot đáng tin, không từ bảng output đã bị lỗi.
3. **Làm sao truy ngược mỗi dòng về đúng đường dẫn phần tử nguồn?** Ít nhất cần parent ID, version, array position/path và rule/run version.

## 2. Hiểu đúng grain, cardinality và quan hệ trong cây

### 2.1. Một cây có nhiều loại quan hệ

```mermaid
flowchart TD
    O["Order O-100 (1 parent)"] --> I0["items[0]: A"]
    O --> I1["items[1]: B"]
    O --> S0["shipments[0]: S-1"]
    O --> S1["shipments[1]: S-2"]
    I0 --> D0["discounts[0]: D10"]
    I0 --> D1["discounts[1]: LOYALTY"]
    I1 --> DE["discounts: empty []"]
```

Quan hệ:

- `order → items`: **1:n** (có thể 0).
- `item → discounts`: **1:m** (có thể 0) và nằm **bên trong đúng item đó**.
- `order → shipments`: **1:k**, là nhánh **anh em** của `items`, **không** phải con của từng item.

**Không tạo quan hệ giả giữa item và shipment chỉ vì chúng cùng thuộc một đơn**. Muốn gắn item với shipment phải có khóa/quantity allocation hoặc business mapping thật, không lấy phép nhân Descartes làm quan hệ nghiệp vụ.

### 2.2. Bảng chuẩn hóa theo grain

| Bảng đích | Grain | Định danh/khóa gợi ý | Phải giữ |
| --- | --- | --- | --- |
| `orders_parent` | Một source order version | `batch_id,source_order_id,source_version_id` | Source document ref, missing/empty/null states |
| `order_item_positions` | Một vị trí trong mảng `items` | Parent key + `item_pos_0` | Raw node ref, path, type/validation |
| `item_discount_positions` | Một vị trí `discounts` của item | Parent + item_pos + discount_pos | Dòng hàng cha, amount/reason |
| `order_shipment_positions` | Một vị trí `shipments` | Parent + shipment_pos | Shipment ref, business mapping nếu có |
| `dq_findings` | Một rule finding theo source path | Run + source version + rule + path | Reason code, severity, evidence |

**Vì sao lấy vị trí mảng thay vì `sku` làm khóa duy nhất?** Cùng một SKU có thể xuất hiện ở hai dòng hàng khác nhau vì promotion, price hoặc warehouse. Nếu `DISTINCT sku`, một dòng thật sẽ bị mất. Vị trí mảng chỉ ổn định **bên trong cùng phiên bản document**; khi source chèn phần tử vào đầu mảng trong version mới, mọi vị trí có thể đổi. Muốn ghép lịch sử giữa versions phải dùng **business line ID từ nguồn**, nếu có và được kiểm tin cậy, hoặc mapping/reconciliation riêng.

### 2.3. Công thức kỳ vọng theo các mảng hợp lệ

Cho nguồn có `N` bản ghi cha. Với cha `p`, `n_items(p)` là số vị trí trong mảng items **nếu trường items thực sự là array**:

\[
N_{\text{item positions}}
=\sum_{p \in P_{\text{valid-array}}} n_{\text{items}}(p).
\]

Nhưng **công thức này chưa giải quyết** cha có `items` **missing, null hoặc wrong-type**; chúng **không** nên đi vào tổng như 0 hợp lệ. Cần một bảng trạng thái riêng:

```text
parent with valid array      -> count known, including 0
parent with missing items    -> count unknown / policy-defined
parent with JSON null        -> count unknown or explicit N/A only if approved
parent with wrong type       -> invalid source structure
array with null element      -> position exists; item content invalid
```

Một kiểm soát dữ liệu nghiêm ngặt cần **hai lớp denominator**: (1) số cha expected từ source manifest; (2) số vị trí con kỳ vọng từ những mảng có cấu trúc đáng tin, cộng **số cha chưa xác định được cardinality**. Không dùng chỉ lớp (2) để báo 100% khi nhiều cha bị lỗi.

### 2.4. Parent–child keys và tính đầy đủ quan hệ

Với mỗi dòng item đã materialize:

```text
parent source version must exist;
item_pos_0 must be within actual source items array;
raw element at that position must match recorded version;
there must not be two materialized rows with same
  (run_id, parent_version, item_pos_0);
even invalid/null array element must have a tracked position.
```

Một **FOREIGN KEY** chỉ giúp chứng minh “item row có cha trong DB”. Nó **không chứng minh** rằng **mọi vị trí item của JSON nguồn** đều có row ở output. Cần đối soát `expected positions vs materialized positions` và coverage theo run.

## 3. Sáu trạng thái phải phân biệt trước khi trải phẳng

Giả sử hợp đồng yêu cầu `items` là mảng, có thể trống (`[]`) khi đơn thật sự không có dòng hàng. Tình huống:

| Payload | Trạng thái nguồn | Kỳ vọng đối với bảng item positions |
| --- | --- | --- |
| `{"items":[{"sku":"A"}]}` | Mảng có một object | Có một vị trí item |
| `{"items":[]}` | **Mảng rỗng hợp lệ** | Có **0 vị trí**, nhưng giữ **parent row** |
| `{"items":null}` | **JSON null rõ ràng** | **UNKNOWN/INVALID** nếu contract yêu cầu array; không thay bằng [] |
| `{}` | **Trường items không tồn tại** | **MISSING_ATTRIBUTE**, không suy là [] |
| `{"items":{"sku":"A"}}` | **Sai kiểu object thay vì array** | **WRONG_TYPE**, giữ source evidence |
| `{"items":[null,{"sku":"B"}]}` | Mảng có vị trí 0 là JSON null | **2 vị trí**, vị trí 0 invalid; không bỏ |
| `{"items":[42,{"sku":"B"}]}` | Mảng có vị trí 0 scalar | **2 vị trí**, vị trí 0 invalid |
| `{"items":[{},{"sku":"B"}]}` | Vị trí object nhưng thiếu sku | **2 vị trí**, rule validity FAIL ở vị trí 0 |

### 3.1. Trạng thái của mảng và trạng thái của từng phần tử

Đề xuất hai cấp kết quả:

```text
items_container_state:
  ARRAY_NONEMPTY | ARRAY_EMPTY | MISSING_ATTRIBUTE
  | EXPLICIT_JSON_NULL | WRONG_TYPE

item_position_state:
  VALID | INVALID_ELEMENT_TYPE | MISSING_REQUIRED_FIELD
  | INVALID_NUMERIC_FIELD | REFERENCE_NOT_READY | ...
```

Nếu container `items=[]`, không có item position để đánh FAIL trên item field; parent có thể vẫn bị **business rule** yêu cầu ít nhất một item. Nếu `items=null`, không biết zero-item hợp lệ hay nguồn bị thiếu cho đến khi xem **schema/contract**.

### 3.2. SQL NULL khác JSON null

Trong PostgreSQL JSONB:

```sql
SELECT
    ('{}'::jsonb ? 'items') AS missing_has_key,
    ('{}'::jsonb -> 'items') IS NULL AS missing_sql_null,
    ('{"items":null}'::jsonb ? 'items') AS json_null_has_key,
    jsonb_typeof('{"items":null}'::jsonb -> 'items')
        AS json_null_type;
```

**Kỳ vọng:** missing_has_key=false; missing_sql_null=true; json_null_has_key=true; json_null_type='null'. `->>` thường chuyển cả JSON null và missing về SQL NULL trong bối cảnh extract scalar, nên **không thể dùng duy nhất `payload->>'items' IS NULL`** để phân loại.

### 3.3. Không bỏ qua vị trí lỗi

Ví dụ `items:[null,{"sku":"B"}]`: nếu mapper dùng:

```java
// Sai về provenance nếu bỏ im các vị trí không hợp lệ.
// items.stream().filter(Objects::nonNull).toList();
```

Kết quả có một item B nhưng nếu đánh lại position 0 dựa trên thứ tự đã lọc, B bị **dịch vị trí** từ 1 thành 0. Khi cần sửa raw, chỉ dẫn `items[0]` sẽ trỏ sai phần tử. Phải đánh **array ordinal** trước khi kiểm và giữ **finding** cho vị trí null.

### 3.4. Quy tắc về thứ tự mảng

JSON arrays có thứ tự; nhiều nguồn business dùng thứ tự này để nhận dạng line item hoặc điều phối. Khi trải phẳng, phải ghi `item_pos_0` và **không giả định row order trong SQL là cố định** nếu không có `ORDER BY`. PostgreSQL `WITH ORDINALITY` bắt đầu từ **1**; để ghi đường dẫn JSON zero-based, dùng `ordinality-1`.

**JSON object key order** không phải identity của phần tử; JSONB có thể chuẩn hóa thứ tự object keys. Đừng dùng thứ tự object properties để xây source path hoặc checksum ứng dụng.

## 4. Bốn dạng mất và nhân bản thường bị bỏ sót

### 4.1. Fan-out do join các mảng anh em

Với `items` có hai phần tử và `shipments` có hai phần tử, join theo `parent_id` mà không có quan hệ item↔shipment làm số hàng **2×2=4**. Nếu join thêm discounts bằng LEFT JOIN, tổng có thể thành **6** như mục 1.

**Triệu chứng:** `COUNT(*)`, `SUM(quantity)`, `SUM(amount_minor)` tăng; `COUNT(DISTINCT order_id)` vẫn là 1 nên một bảng chỉ kiểm số orders sẽ **không phát hiện lỗi**.

### 4.2. Mất bản ghi cha do explode

`CROSS JOIN LATERAL jsonb_array_elements('[]')` trả **0 rows**, đúng ở **grain item**, nhưng nếu bỏ hẳn bảng cha thì không còn bằng chứng có đơn hàng không có item. Cần giữ một bảng parent độc lập, hoặc nếu trả báo cáo order-level thì dùng `LEFT JOIN LATERAL` và **phân biệt placeholder SQL NULL với JSON array element null**.

### 4.3. Mất phần tử do filter/cast

```sql
-- Anti-pattern: lọc trực tiếp sku không rỗng, làm biến mất
-- các vị trí null/sai kiểu/thiếu sku khỏi denominator.
WHERE item_elem ->> 'sku' IS NOT NULL
```

Nếu item thiếu `sku`, đó có thể là **validity failure** cần quarantine và evidence, không phải phần tử không tồn tại. Khi cast giá tiền `::numeric` gặp text lỗi, không được xử lý bằng cách nuốt exception rồi bỏ dòng. Một cấu trúc row-level DQ phải ghi `CAST_ERROR` gắn đúng source path.

### 4.4. Nhân bản do retry, replay và business keys không đủ

Một source event được retry ba lần sau timeout sink. Nếu sink không dùng idempotency key và không đối chiếu payload/version, có thể tạo ba bản flat item với cùng source path. Ngược lại, `SELECT DISTINCT sku` có thể xóa **hai dòng hàng thật** có cùng SKU.

**Phân biệt ba hiện tượng:**

| Hiện tượng | Bằng chứng | Cách xử lý |
| --- | --- | --- |
| **Duplicate in raw source** | Hai source positions/versions thật cùng business key | DQ uniqueness rule theo nghiệp vụ |
| **Duplicate introduced by flatten/join** | Cùng source version+path xuất hiện nhiều output rows | Lỗi transform fan-out/idempotency |
| **Duplicate delivery attempt** | Cùng source offset/version gửi lại, attempt IDs khác | Idempotent processing, giữ attempt history |

Không dùng một `DISTINCT` trên tất cả cột để “sửa sạch” cả ba loại: nó có thể che lỗi nhân bản, xóa dòng nguồn hợp lệ và phá thông tin về attempts.

## 5. Mô hình kiểm soát end-to-end

```mermaid
flowchart TD
    A["Authoritative raw source manifest / snapshot"] --> B["Parent envelopes with immutable versions"]
    B --> C["Classify containers: array/empty/missing/null/wrong type"]
    C --> D["Enumerate every array position with original ordinal"]
    D --> E["Validate each node and record findings"]
    D --> F["Flatten child tables at separate grains"]
    E --> G["Expected-vs-output cardinality reconciliation"]
    F --> G
    B --> G
    G --> H{"Missing or duplicated positions?"}
    H -->|"Có"| I["BLOCK / quarantine / diagnose source or transform"]
    H -->|"Không"| J{"Required fields / cross-table checks complete?"}
    J -->|"Không"| K["INDETERMINATE / REVIEW with evidence"]
    J -->|"Có"| L["Approve publish with run/lineage version"]
    I --> M["Correction/backfill -> new snapshot and run"]
    K --> M
    M --> C
```

### 5.1. Bằng chứng cần ghi theo từng tầng

| Tầng | Evidence tối thiểu |
| --- | --- |
| **Raw envelope** | Source namespace, parent ID/version, raw object ref, digest provenance, schema version, as-of |
| **Container classification** | JSON path (`$.items`), present flag, type, declared length nếu array, status |
| **Materialized position** | Parent version, path `$.items[0]`, 0-based ordinal, raw element type/ref |
| **Validation** | Rule ID/version, offending field path, reason code, outcome/attempt |
| **Relationship** | Parent↔child FK, sibling arrays tách biệt, business allocation nếu có |
| **Reconciliation** | Expected vs captured parent count, expected positions, materialized positions, duplicate positions |
| **Release** | Run ID, policy, blocking/unknown reasons, coverage/quality metrics, authorized release version |

### 5.2. Ba loại “không đủ”

1. **Expected parent missing:** Nguồn manifest nói có 100 order documents nhưng chỉ capture 99. Flatten đúng trên 99 vẫn **thiếu một cha**.
2. **Position missing:** Raw `items` có 3 positions nhưng output item table chỉ có 2. Đây là **lỗi transform** hoặc filter, trừ khi contract cho phép loại và có accounting riêng.
3. **Value invalid:** Có đủ 3 position rows nhưng một phần tử thiếu SKU. **Cardinality đủ** không có nghĩa **validity/accuracy đạt**; cần rule findings và quyết định xử lý.

### 5.3. Không tính metric trên tập đã lọc rồi báo đầy đủ

Giả sử raw có 100 vị trí item; 10 vị trí lỗi bị drop trước khi tính:

```text
incorrect validity rate = 90 valid / 90 surviving = 100%
correct source-position validity = 90 valid / 100 positions = 90%
lost-position count = 10 (if no evidence rows for dropped positions)
```

Nếu 10 lỗi đã được **materialize như invalid-position evidence** thì `output_valid_items=90` là đúng ở bảng valid-items, nhưng **pipeline vẫn phải biết 100 vị trí nguồn, 10 rejected**. Một data product có thể publish **90 valid items** theo policy; điều này khác việc tuyên **raw input 100% hợp lệ**.

## 6. Các phép đối soát cần thiết

### 6.1. Đếm số cha, con và invalid positions

Cho snapshot `S`, tập bản ghi cha expected là `P`:

\[
\mathrm{ParentCoverage}
=\frac{\#\mathrm{CapturedDistinctParentVersions}}
{\#\mathrm{ExpectedDistinctParentVersions}},
\]

\[
\mathrm{PositionCoverage}
=\frac{\#\mathrm{MaterializedDistinctSourcePositions}}
{\sum_{p:\mathrm{itemsArrayValid}}|\mathrm{items}(p)|},
\]

\[
\mathrm{PositionValidity}
=\frac{\#\mathrm{ValidItemPositions}}
{\#\mathrm{KnownItemPositions}}.
\]

**Điều kiện để giải thích:** PositionCoverage chỉ có ý nghĩa trên **những parent có items array xác nhận được**; phải trình bày thêm **`unknown_container_parent_n`** và **parent coverage**. Nếu parent thiếu, không tự báo 100% chỉ vì 4/4 positions của phần nguồn còn lại đã materialize.

### 6.2. Kiểm mỗi source position xuất hiện đúng một lần

Với `output_key=(run_id,source_parent_version,array_path,item_pos_0)`:

```text
expected_occurrences_per_position = 1
actual_occurrences_per_position   = 1
```

Nếu output có 2 rows cùng `source_position`, đó là **duplication do transform/retry/join** (trừ khi bảng đang ở grain khác, trong trường hợp đó phải đổi tên và metric). Cần kiểm:

- **Missing positions:** `expected_source_positions LEFT JOIN output_positions WHERE output IS NULL`.
- **Duplicate positions:** `GROUP BY source_position HAVING COUNT(*)>1`.
- **Unexpected positions:** output position không tồn tại trong nguồn/version.
- **Content drift:** cùng source position nhưng extracted fields khác source node/snapshot.

### 6.3. Conservation không dùng `SUM` sai grain

Không có một “`COUNT(*) phải bằng nhau`” cho mọi cặp bảng:

```text
Parent table:             1 row / order version
Item positions:           Σ item_array_length rows
Discount positions:       Σ discount_array_length over each valid item
Shipment positions:       Σ shipment_array_length / order version
Joined presentation:      may be larger due to fanout
```

Nếu nghiệp vụ cần `total_quantity`, hãy **tính tại item grain** rồi mới join tổng vào parent. Nếu cần `shipment_count`, hãy **aggregate riêng tại shipment grain**. Không tính tổng tiền hoặc số lượng từ một bảng joined presentation vốn lặp items.

### 6.4. Một số tỷ lệ phải tách

| Metric | Tử số | Mẫu số | Rủi ro nếu sai |
| --- | --- | --- | --- |
| `parent_capture_pct` | Parent versions captured | Expected manifest parent versions | Thiếu cả nguồn |
| `known_array_parent_pct` | Parents có items array | Captured parent versions | Missing/null/wrong-type |
| `item_position_materialization_pct` | Distinct materialized item positions | Positions từ arrays hợp lệ | Drop/fan-out |
| `valid_item_position_pct` | Vị trí item hợp lệ | Known item positions | Lọc lỗi trước denominator |
| `discount_position_materialization_pct` | Distinct discount positions | Các discount arrays hợp lệ | Mất nested children |
| `duplicate_source_position_n` | Positions có >1 output row | Không dùng tỷ lệ nếu chưa định nghĩa | Transform duplicate |
| `unexpected_output_position_n` | Output rows không tồn tại trong source | Tổng output positions/rows theo policy | Phantom/incorrect version |

**Với mẫu số 0:** Không tự đặt 100%. Nếu không có items vì tất cả parents có `items=[]` hợp lệ, `item_position_materialization_pct` là **N/A (zero expected positions)**; parent completeness/empty-array evidence vẫn phải có. Nếu expected positions **không biết** do missing/null/wrong-type, outcome phải **INDETERMINATE/INVALID_SOURCE**, không biến thành empty hợp lệ.

## 7. PostgreSQL: tạo dữ liệu nguồn và manifest kỳ vọng

Các SQL trong phần thực hành sử dụng **PostgreSQL JSONB**. Chúng là mô hình giáo dục, không phải hệ ingestion production đầy đủ. Đặc biệt:

- `raw_doc` ở đây là **giá trị JSONB đã parse**; nó có thể đã mất một số đặc điểm **byte-level** của JSON gốc (whitespace, thứ tự object keys hoặc duplicate object keys). Muốn kiểm raw-byte fidelity, lưu **immutable raw bytes/source ref** riêng, sử dụng parser có chính sách duplicate keys rõ ràng và digest của chính representation đã được chốt.
- `run_id` được tạo từ phiên đánh giá; khi source correction hoặc rule thay đổi phải dùng **run mới**. Không cập nhật history đã finalized.
- `source_order_id` là khóa **source envelope đáng tin**, không đồng nghĩa `raw_doc->>'order_id'` luôn hợp lệ. Cần kiểm chúng khớp; nếu không, báo mismatch, không tự thay ID.

### 7.1. Một phiên đánh giá và manifest cha độc lập

```sql
CREATE TABLE dq_hier_runs (
    run_id               TEXT PRIMARY KEY,
    batch_id             TEXT NOT NULL,
    source_manifest_ref  TEXT NOT NULL,
    source_manifest_state TEXT NOT NULL
        CHECK (source_manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    schema_version       TEXT NOT NULL,
    flatten_rule_version TEXT NOT NULL,
    evaluation_as_of     TIMESTAMPTZ NOT NULL,
    run_state            TEXT NOT NULL
        CHECK (run_state IN (
            'CREATED', 'RUNNING', 'FINALIZED',
            'FAILED', 'REVOKED'
        )),
    finalized_at         TIMESTAMPTZ
);

CREATE TABLE dq_hier_expected_parents (
    run_id               TEXT NOT NULL
        REFERENCES dq_hier_runs(run_id),
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    expected_ref         TEXT NOT NULL,
    PRIMARY KEY (
        run_id, source_order_id, source_version_id
    )
);

CREATE TABLE dq_hier_raw_documents (
    run_id               TEXT NOT NULL
        REFERENCES dq_hier_runs(run_id),
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    raw_doc              JSONB NOT NULL
        CHECK (jsonb_typeof(raw_doc) = 'object'),
    source_raw_ref       TEXT NOT NULL,
    ingested_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, source_order_id, source_version_id
    )
);
```

**Vì sao bảng raw không có FK bắt buộc tới `dq_hier_expected_parents`?** Ta còn cần phát hiện **unexpected source envelope** (raw có mà manifest không). Nếu dùng FK chặn mọi source ngoài danh sách, đó cũng có thể là thiết kế production hợp lệ nhưng phải ghi vào **quarantine/arrival ledger** để không che file hay parent ngoài manifest.

### 7.2. Fixture sáu đơn hàng với cả mảng hợp lệ và mảng sai

```sql
INSERT INTO dq_hier_runs (
    run_id, batch_id, source_manifest_ref,
    source_manifest_state, schema_version,
    flatten_rule_version, evaluation_as_of,
    run_state, finalized_at
) VALUES (
    'H1', 'orders-20261209',
    'restricted:manifest/orders-20261209-v1',
    'FINALIZED', 'orders-json-v2',
    'flatten-v3',
    TIMESTAMPTZ '2026-12-10 00:00:00+00',
    'FINALIZED',
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
);

INSERT INTO dq_hier_expected_parents (
    run_id, source_order_id,
    source_version_id, expected_ref
)
SELECT 'H1', source_order_id, 'V1',
       'restricted:manifest/H1/' || source_order_id
FROM (VALUES
    ('O-100'), ('O-101'), ('O-102'),
    ('O-103'), ('O-104'), ('O-105')
) AS expected(source_order_id);

INSERT INTO dq_hier_raw_documents (
    run_id, source_order_id, source_version_id,
    raw_doc, source_raw_ref, ingested_at
) VALUES
(
    'H1','O-100','V1',
    '{
      "order_id":"O-100",
      "currency":"VND",
      "items":[
        {
          "sku":"A","quantity":2,
          "unit_price_minor":1000,
          "discounts":[
            {"code":"D10","amount_minor":100},
            {"code":"LOYALTY","amount_minor":50}
          ]
        },
        {
          "sku":"B","quantity":1,
          "unit_price_minor":2000,
          "discounts":[]
        }
      ],
      "shipments":[
        {"shipment_id":"S-1"},
        {"shipment_id":"S-2"}
      ]
    }'::jsonb,
    'restricted:raw/H1/O-100/V1',
    TIMESTAMPTZ '2026-12-10 00:00:10+00'
),
(
    'H1','O-101','V1',
    '{
      "order_id":"O-101",
      "currency":"VND",
      "items":[],
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-101/V1',
    TIMESTAMPTZ '2026-12-10 00:00:11+00'
),
(
    'H1','O-102','V1',
    '{
      "order_id":"O-102",
      "currency":"VND",
      "items":null,
      "shipments":[{"shipment_id":"S-3"}]
    }'::jsonb,
    'restricted:raw/H1/O-102/V1',
    TIMESTAMPTZ '2026-12-10 00:00:12+00'
),
(
    'H1','O-103','V1',
    '{
      "order_id":"O-103",
      "currency":"VND",
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-103/V1',
    TIMESTAMPTZ '2026-12-10 00:00:13+00'
),
(
    'H1','O-104','V1',
    '{
      "order_id":"O-104",
      "currency":"VND",
      "items":[
        {
          "sku":"C","quantity":1,
          "unit_price_minor":3000,
          "discounts":null
        },
        null
      ],
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-104/V1',
    TIMESTAMPTZ '2026-12-10 00:00:14+00'
),
(
    'H1','O-105','V1',
    '{
      "order_id":"O-105",
      "currency":"VND",
      "items":{"sku":"D","quantity":1},
      "shipments":[]
    }'::jsonb,
    'restricted:raw/H1/O-105/V1',
    TIMESTAMPTZ '2026-12-10 00:00:15+00'
);
```

**Fixture có chủ đích các trường hợp:**

| Parent | `items` | Known item positions | `shipments` |
| --- | --- | ---: | --- |
| O-100 | Mảng 2 item hợp lệ | 2 | Mảng 2 shipment |
| O-101 | Mảng rỗng `[]` | 0 | Mảng rỗng |
| O-102 | JSON null | **Unknown**, không phải 0 | Mảng 1 shipment |
| O-103 | Trường bị thiếu | **Unknown** | Mảng rỗng |
| O-104 | Mảng 2 vị trí: C và JSON null | 2, trong đó 1 invalid element | Mảng rỗng |
| O-105 | Object thay vì mảng | **Unknown/wrong-type** | Mảng rỗng |

Ở **grain parent**, có **6 expected và 6 captured**. Với **những container items thực sự là mảng**, có tổng **4 expected item positions** (2+0+2), trong đó **3 object items hợp lệ** và **1 null array element không hợp lệ**. **Ba parent còn lại** (O-102/O-103/O-105) **không có cardinality items đáng tin**.

### 7.3. Kiểm parent expected không bị mất

```sql
SELECT
    e.source_order_id,
    e.source_version_id,
    e.expected_ref
FROM dq_hier_expected_parents AS e
LEFT JOIN dq_hier_raw_documents AS r
  ON r.run_id = e.run_id
 AND r.source_order_id = e.source_order_id
 AND r.source_version_id = e.source_version_id
WHERE e.run_id = 'H1'
  AND r.source_order_id IS NULL
ORDER BY e.source_order_id;
```

**Kỳ vọng:** không có hàng. Nếu bỏ một row raw (trong bản **fixture thử riêng**, không sửa run đã chốt), query phải tìm ra parent còn thiếu. **Bộ dữ liệu đã bắt được 6 parent không có nghĩa một manifest không chứa đủ expected parents là đúng**; cần xác thực manifest từ source registry/calendar/commitment có thẩm quyền.

### 7.4. Phát hiện parent có nhưng không được kỳ vọng

```sql
SELECT
    r.source_order_id, r.source_version_id,
    r.source_raw_ref
FROM dq_hier_raw_documents AS r
LEFT JOIN dq_hier_expected_parents AS e
  ON e.run_id = r.run_id
 AND e.source_order_id = r.source_order_id
 AND e.source_version_id = r.source_version_id
WHERE r.run_id = 'H1'
  AND e.source_order_id IS NULL
ORDER BY r.source_order_id;
```

**Kỳ vọng fixture:** 0 hàng. Không tự thêm những parent ngoài manifest vào kết quả chính và cập nhật số expected bằng actual; phải điều tra nguồn/kỳ/tenant hoặc manifest phiên bản sai.

## 8. PostgreSQL: profiling cấu trúc trước khi tách con

### 8.1. Phân loại container ngay trên raw

```sql
CREATE VIEW dq_hier_container_profile AS
SELECT
    r.run_id, r.source_order_id,
    r.source_version_id, r.source_raw_ref,
    CASE
        WHEN NOT (r.raw_doc ? 'items')
            THEN 'MISSING_ATTRIBUTE'
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'null'
            THEN 'EXPLICIT_JSON_NULL'
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
         AND jsonb_array_length(r.raw_doc -> 'items') = 0
            THEN 'ARRAY_EMPTY'
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
            THEN 'ARRAY_NONEMPTY'
        ELSE 'WRONG_TYPE'
    END AS items_state,
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
            THEN jsonb_array_length(r.raw_doc -> 'items')
        ELSE NULL
    END AS expected_item_positions,
    CASE
        WHEN NOT (r.raw_doc ? 'shipments')
            THEN 'MISSING_ATTRIBUTE'
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'null'
            THEN 'EXPLICIT_JSON_NULL'
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
         AND jsonb_array_length(r.raw_doc -> 'shipments') = 0
            THEN 'ARRAY_EMPTY'
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
            THEN 'ARRAY_NONEMPTY'
        ELSE 'WRONG_TYPE'
    END AS shipments_state,
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
            THEN jsonb_array_length(r.raw_doc -> 'shipments')
        ELSE NULL
    END AS expected_shipment_positions,
    CASE
        WHEN NULLIF(BTRIM(r.raw_doc ->> 'order_id'),'')
             IS NULL
            THEN 'MISSING_ORDER_ID'
        WHEN r.raw_doc ->> 'order_id' <> r.source_order_id
            THEN 'ORDER_ID_MISMATCH'
        ELSE 'ORDER_ID_MATCH'
    END AS parent_identity_state
FROM dq_hier_raw_documents AS r;
```

**Điểm cốt lõi:** `expected_item_positions=NULL` là **chưa có số kỳ vọng hợp lệ** (items missing/null/wrong-type); `expected_item_positions=0` là **mảng rỗng đã xác minh**. Không dùng `COALESCE(expected_item_positions,0)` rồi diễn giải rằng các parent thiếu đều hợp lệ.

### 8.2. Xem trạng thái và số phần tử kỳ vọng

```sql
SELECT
    source_order_id, items_state,
    expected_item_positions,
    shipments_state, expected_shipment_positions,
    parent_identity_state
FROM dq_hier_container_profile
WHERE run_id = 'H1'
ORDER BY source_order_id;
```

**Kỳ vọng:**

| Parent | items_state | Expected items | shipments_state | Expected shipments |
| --- | --- | ---: | --- | ---: |
| O-100 | ARRAY_NONEMPTY | 2 | ARRAY_NONEMPTY | 2 |
| O-101 | ARRAY_EMPTY | 0 | ARRAY_EMPTY | 0 |
| O-102 | EXPLICIT_JSON_NULL | NULL | ARRAY_NONEMPTY | 1 |
| O-103 | MISSING_ATTRIBUTE | NULL | ARRAY_EMPTY | 0 |
| O-104 | ARRAY_NONEMPTY | 2 | ARRAY_EMPTY | 0 |
| O-105 | WRONG_TYPE | NULL | ARRAY_EMPTY | 0 |

Tổng known item positions **4**, tổng known shipment positions **3**. Nhưng **6 parent** vẫn hiện đủ, và **3 parent** có items container không đúng contract. Đây là **lỗi cấu trúc hoặc thiếu dữ liệu nguồn**, **không phải** đơn hàng chứa 0 item.

### 8.3. Tổng hợp các kiểu container

```sql
SELECT
    items_state,
    COUNT(*) AS parent_n,
    SUM(expected_item_positions) AS known_item_positions
FROM dq_hier_container_profile
WHERE run_id = 'H1'
GROUP BY items_state
ORDER BY items_state;
```

**Kỳ vọng:** `ARRAY_NONEMPTY` 2 parent, 4 item positions; `ARRAY_EMPTY` 1 parent, 0 positions; `EXPLICIT_JSON_NULL` 1, `MISSING_ATTRIBUTE` 1, `WRONG_TYPE` 1, những nhóm sau có `known_item_positions=NULL` vì chưa biết.

### 8.4. Khi container chưa có số kỳ vọng

```sql
SELECT
    source_order_id, source_version_id,
    items_state, source_raw_ref
FROM dq_hier_container_profile
WHERE run_id = 'H1'
  AND items_state NOT IN (
      'ARRAY_NONEMPTY', 'ARRAY_EMPTY'
  )
ORDER BY source_order_id;
```

**Kỳ vọng:** O-102, O-103, O-105. Không sinh item records giả với `item_pos=0` để thay một mảng chưa biết. Một review/correction có thể quyết định một trường NULL là `NOT_APPLICABLE` với evidence theo schema cụ thể; đó phải là **chính sách được ghi rõ**, không phải mặc định.

## 9. PostgreSQL: tách đúng mọi vị trí item bằng LATERAL và ordinality

Đầu tiên tách **mọi phần tử mảng có kiểu array** mà không lọc theo field hợp lệ:

```sql
CREATE VIEW dq_hier_item_positions AS
SELECT
    r.run_id,
    r.source_order_id,
    r.source_version_id,
    r.source_raw_ref,
    (i.ordinal_1 - 1)::bigint AS item_pos_0,
    format('$.items[%s]', i.ordinal_1 - 1)
        AS source_json_path,
    i.item_node,
    jsonb_typeof(i.item_node) AS item_node_type
FROM dq_hier_raw_documents AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'items') = 'array'
            THEN r.raw_doc -> 'items'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS i(item_node, ordinal_1);
```

**Giải thích `CASE`:** Không gọi `jsonb_array_elements` trên JSON null, object hoặc SQL NULL, vì chức năng array expansion không áp dụng cho các giá trị đó. **Nhưng** thay non-array bằng mảng rỗng **chỉ là guard kỹ thuật trong view vị trí**, **không** có nghĩa biến missing/null/wrong-type thành mảng rỗng hợp lệ: view `dq_hier_container_profile` **phải được kiểm song song**.

### 9.1. Kiểm kết quả, bao gồm phần tử null

```sql
SELECT
    source_order_id,
    item_pos_0,
    source_json_path,
    item_node_type,
    item_node ->> 'sku' AS sku_candidate
FROM dq_hier_item_positions
WHERE run_id = 'H1'
ORDER BY source_order_id, item_pos_0;
```

**Kỳ vọng bốn dòng:**

| Parent | item_pos_0 | Path | Node type | SKU candidate |
| --- | ---: | --- | --- | --- |
| O-100 | 0 | `$.items[0]` | object | A |
| O-100 | 1 | `$.items[1]` | object | B |
| O-104 | 0 | `$.items[0]` | object | C |
| O-104 | 1 | `$.items[1]` | null | NULL |

Đây là **4 vị trí** của các mảng có kiểu hợp lệ; **không** phải 4 item business hợp lệ. Dòng cuối phải được giữ trong **vị trí nguồn và finding ledger**, dù không được đưa vào bảng business item hợp lệ.

### 9.2. Tránh ép kiểu làm query lỗi hoặc âm thầm bỏ dòng

Ví dụ extraction có điều kiện theo contract **integer minor units**, không tự ép các chuỗi `"12.5"` hay `"free"` thành số:

```sql
CREATE VIEW dq_hier_item_validated AS
WITH parsed AS (
    SELECT
        p.*,
        NULLIF(BTRIM(p.item_node ->> 'sku'),'')
            AS sku_value,
        CASE
            WHEN jsonb_typeof(p.item_node -> 'quantity') = 'number'
             AND (p.item_node ->> 'quantity')
                 ~ '^[0-9]{1,12}$'
            THEN (p.item_node ->> 'quantity')::bigint
            ELSE NULL
        END AS quantity_value,
        CASE
            WHEN jsonb_typeof(p.item_node -> 'unit_price_minor')
                 = 'number'
             AND (p.item_node ->> 'unit_price_minor')
                 ~ '^[0-9]{1,12}$'
            THEN (p.item_node ->> 'unit_price_minor')::bigint
            ELSE NULL
        END AS unit_price_minor_value
    FROM dq_hier_item_positions AS p
)
SELECT
    run_id, source_order_id, source_version_id,
    source_raw_ref, item_pos_0, source_json_path,
    item_node_type, item_node,
    sku_value, quantity_value, unit_price_minor_value,
    CASE
        WHEN item_node_type <> 'object'
            THEN 'INVALID_ELEMENT_TYPE'
        WHEN sku_value IS NULL
            THEN 'MISSING_OR_EMPTY_SKU'
        WHEN quantity_value IS NULL
          OR quantity_value <= 0
            THEN 'INVALID_QUANTITY'
        WHEN unit_price_minor_value IS NULL
            THEN 'INVALID_UNIT_PRICE_MINOR'
        ELSE 'VALID'
    END AS item_state
FROM parsed;
```

**Vì sao cast an toàn?** `CASE` chỉ thực hiện cast sang `bigint` cho chuỗi chữ số dài tối đa 12 ký tự; các giá trị text, negative, decimal hay object được xem **không đạt contract minh họa** và dẫn đến status lỗi. Hợp đồng tiền tệ khác có thể cho phép số âm, decimal scale hoặc zero price; phải viết rule version phù hợp. Không diễn giải các ngưỡng của bài tập là luật phổ quát.

### 9.3. Truy vấn valid/invalid mà vẫn giữ mẫu số

```sql
SELECT
    source_order_id, item_pos_0, source_json_path,
    sku_value, quantity_value, unit_price_minor_value,
    item_state
FROM dq_hier_item_validated
WHERE run_id = 'H1'
ORDER BY source_order_id, item_pos_0;
```

**Kỳ vọng:** A, B, C đều `VALID`; O-104/`items[1]` có `INVALID_ELEMENT_TYPE`. Nếu tạo bảng `valid_items` bằng `WHERE item_state='VALID'`, nó đúng là **3 dòng**, nhưng phải giữ **bảng positions và findings** có **4 dòng**. Tỷ lệ valid theo known source positions là **3/4=75%**, không phải **3/3=100%**.

### 9.4. Không dùng SKU để “xóa trùng” position

```sql
-- Phân tích key theo source position.
SELECT
    run_id, source_order_id,
    source_version_id, item_pos_0,
    COUNT(*) AS position_n
FROM dq_hier_item_validated
GROUP BY
    run_id, source_order_id,
    source_version_id, item_pos_0
HAVING COUNT(*) > 1;
```

**Kỳ vọng:** 0 hàng vì mỗi array element được phát một lần. Nhưng nếu một pipeline khác join thêm shipments rồi ghi staging, cùng position có thể xuất hiện nhiều dòng; khi đó cần kiểm ngay trên **staging/target** chứ không dùng view nguồn này để tự kết luận output đã đúng.

## 10. PostgreSQL: nested discounts và sibling shipments phải ở grain riêng

### 10.1. Trạng thái container discounts theo từng item

Một item object có thể có `discounts=[]`, `discounts=null`, thiếu field hoặc discounts sai kiểu. Không được đọc một đối tượng giảm giá có tên giống nhau ở item B như thuộc về item A; phải giữ **parent item position**.

```sql
CREATE VIEW dq_hier_discount_container_profile AS
SELECT
    i.run_id,
    i.source_order_id,
    i.source_version_id,
    i.item_pos_0,
    i.source_json_path AS item_source_path,
    CASE
        WHEN i.item_node_type <> 'object'
            THEN 'PARENT_ITEM_NOT_OBJECT'
        WHEN NOT (i.item_node ? 'discounts')
            THEN 'MISSING_ATTRIBUTE'
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'null'
            THEN 'EXPLICIT_JSON_NULL'
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'array'
         AND jsonb_array_length(i.item_node -> 'discounts') = 0
            THEN 'ARRAY_EMPTY'
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'array'
            THEN 'ARRAY_NONEMPTY'
        ELSE 'WRONG_TYPE'
    END AS discounts_state,
    CASE
        WHEN jsonb_typeof(i.item_node -> 'discounts') = 'array'
            THEN jsonb_array_length(i.item_node -> 'discounts')
        ELSE NULL
    END AS expected_discount_positions
FROM dq_hier_item_positions AS i;
```

**Kỳ vọng:**

| Parent/item path | discounts_state | Expected positions |
| --- | --- | ---: |
| O-100/`items[0]` | ARRAY_NONEMPTY | 2 |
| O-100/`items[1]` | ARRAY_EMPTY | 0 |
| O-104/`items[0]` | EXPLICIT_JSON_NULL | NULL |
| O-104/`items[1]` | PARENT_ITEM_NOT_OBJECT | NULL |

Một business policy có thể cho phép `discounts=null` mang nghĩa “không áp dụng giảm giá”. Nhưng đó là **quy tắc cần thẩm quyền và schema version**; nếu hiện tại contract yêu cầu array, hãy ghi **UNKNOWN/INVALID**, không thay thành 0 mà không có căn cứ.

### 10.2. Giữ đủ thứ tự của discounts

```sql
CREATE VIEW dq_hier_discount_positions AS
SELECT
    i.run_id,
    i.source_order_id,
    i.source_version_id,
    i.item_pos_0,
    (d.discount_ord_1 - 1)::bigint AS discount_pos_0,
    format(
        '$.items[%s].discounts[%s]',
        i.item_pos_0, d.discount_ord_1 - 1
    ) AS source_json_path,
    d.discount_node,
    jsonb_typeof(d.discount_node) AS discount_node_type,
    NULLIF(BTRIM(d.discount_node ->> 'code'),'')
        AS discount_code,
    CASE
        WHEN jsonb_typeof(
            d.discount_node -> 'amount_minor'
        ) = 'number'
         AND (d.discount_node ->> 'amount_minor')
             ~ '^[0-9]{1,12}$'
        THEN (d.discount_node ->> 'amount_minor')::bigint
        ELSE NULL
    END AS amount_minor
FROM dq_hier_item_positions AS i
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(
            i.item_node -> 'discounts'
        ) = 'array'
            THEN i.item_node -> 'discounts'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS d(discount_node, discount_ord_1);
```

**Kỳ vọng:** 2 rows, đều thuộc O-100/`items[0]`, có amount_minor lần lượt 100 và 50. Muốn xác nhận discount object hợp lệ, cần rule check `discount_node_type='object'`, code, currency unit và amount; view hiện **giữ mọi vị trí**, không bỏ bớt.

### 10.3. Shipments là nhánh độc lập của order

```sql
CREATE VIEW dq_hier_shipment_positions AS
SELECT
    r.run_id,
    r.source_order_id,
    r.source_version_id,
    (s.shipment_ord_1 - 1)::bigint AS shipment_pos_0,
    format('$.shipments[%s]', s.shipment_ord_1 - 1)
        AS source_json_path,
    s.shipment_node,
    jsonb_typeof(s.shipment_node) AS shipment_node_type,
    NULLIF(BTRIM(s.shipment_node ->> 'shipment_id'),'')
        AS shipment_id
FROM dq_hier_raw_documents AS r
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(r.raw_doc -> 'shipments') = 'array'
            THEN r.raw_doc -> 'shipments'
        ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS s(shipment_node, shipment_ord_1);
```

**Kỳ vọng:** ba rows: O-100 có S-1/S-2, O-102 có S-3. **Shipments hợp lệ không chứng minh items hợp lệ** ở O-102; đó là hai containers khác nhau.

### 10.4. SQL anti-pattern: join nhiều mảng rồi tổng hợp trực tiếp

Đối với O-100:

```sql
SELECT
    i.source_order_id,
    COUNT(*) AS joined_row_n,
    SUM(v.quantity_value) AS wrong_total_quantity,
    SUM(d.amount_minor) AS wrong_total_discount_minor
FROM dq_hier_item_positions AS i
JOIN dq_hier_item_validated AS v
  ON v.run_id = i.run_id
 AND v.source_order_id = i.source_order_id
 AND v.source_version_id = i.source_version_id
 AND v.item_pos_0 = i.item_pos_0
LEFT JOIN dq_hier_discount_positions AS d
  ON d.run_id = i.run_id
 AND d.source_order_id = i.source_order_id
 AND d.source_version_id = i.source_version_id
 AND d.item_pos_0 = i.item_pos_0
LEFT JOIN dq_hier_shipment_positions AS s
  ON s.run_id = i.run_id
 AND s.source_order_id = i.source_order_id
 AND s.source_version_id = i.source_version_id
WHERE i.run_id = 'H1'
  AND i.source_order_id = 'O-100'
GROUP BY i.source_order_id;
```

**Kỳ vọng:** `joined_row_n=6`, `wrong_total_quantity=10`, `wrong_total_discount_minor=300`, trong khi nguồn có **2 item positions**, **quantity=3**, **discount=150**. Một dòng item B không có discount trở thành **SQL NULL placeholder** trong LEFT JOIN; vì vậy `SUM(d.amount_minor)` trên dòng B không có giá trị cộng, nhưng item B **vẫn bị nhân hai bởi shipments**.

### 10.5. SQL đúng: aggregate mỗi nhánh ở đúng grain rồi join

```sql
WITH item_totals AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS item_position_n,
        COUNT(*) FILTER (
            WHERE item_state = 'VALID'
        ) AS valid_item_n,
        SUM(quantity_value) FILTER (
            WHERE item_state = 'VALID'
        ) AS valid_total_quantity
    FROM dq_hier_item_validated
    GROUP BY
        run_id, source_order_id, source_version_id
),
discount_totals AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS discount_position_n,
        SUM(amount_minor) AS known_discount_minor
    FROM dq_hier_discount_positions
    GROUP BY
        run_id, source_order_id, source_version_id
),
shipment_totals AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS shipment_position_n
    FROM dq_hier_shipment_positions
    GROUP BY
        run_id, source_order_id, source_version_id
)
SELECT
    p.source_order_id,
    p.items_state,
    p.expected_item_positions,
    COALESCE(i.item_position_n, 0)
        AS observed_item_position_n,
    COALESCE(i.valid_item_n, 0)
        AS valid_item_n,
    i.valid_total_quantity,
    COALESCE(d.discount_position_n, 0)
        AS known_discount_position_n,
    d.known_discount_minor,
    COALESCE(s.shipment_position_n, 0)
        AS observed_shipment_position_n
FROM dq_hier_container_profile AS p
LEFT JOIN item_totals AS i
  ON i.run_id = p.run_id
 AND i.source_order_id = p.source_order_id
 AND i.source_version_id = p.source_version_id
LEFT JOIN discount_totals AS d
  ON d.run_id = p.run_id
 AND d.source_order_id = p.source_order_id
 AND d.source_version_id = p.source_version_id
LEFT JOIN shipment_totals AS s
  ON s.run_id = p.run_id
 AND s.source_order_id = p.source_order_id
 AND s.source_version_id = p.source_version_id
WHERE p.run_id = 'H1'
ORDER BY p.source_order_id;
```

Đối với **O-100**, `item_position_n=2`, `valid_item_n=2`, `valid_total_quantity=3`, `known_discount_position_n=2`, `known_discount_minor=150`, `shipment_position_n=2` — không có nhân bội. Bảng trả **một dòng mỗi parent**.

**Chú ý ranh giới:** `COALESCE(i.item_position_n,0)` ở đây chỉ nghĩa **không có rows item positions từ view**, **không** nghĩa `items_state` hợp lệ. Cần hiển thị **`items_state` và `expected_item_positions`** ngay bên cạnh để O-102/O-103/O-105 không bị hiểu là 0 item hợp lệ. `known_discount_minor=NULL` cũng có thể nghĩa không có discount rows hoặc không có số đo, tùy contract; không dùng nó để kết luận mọi discounts đều 0 khi có parent/item containers chưa xác minh.

### 10.6. Nếu cần ghép item với shipment thực sự

Ví dụ business yêu cầu mỗi shipment có bảng phân bổ số lượng theo item:

```text
shipment_line_allocation:
  source_order_version
  shipment_position
  item_position
  allocated_quantity
```

Đây phải là **quan hệ business riêng**, có FK, checks và tổng phân bổ theo từng item. Không thể lấy `JOIN ON order_id` giữa items và shipments để thay một phân bổ không có trong nguồn.

## 11. PostgreSQL: phơi bày lỗi mất và nhân bản ngay cả khi tổng dòng khớp

Một lỗi thường vượt qua kiểm tra sơ sài là **mất một vị trí nhưng nhân đôi một vị trí khác**: tổng số rows vẫn bằng expected.

### 11.1. Bảng staging lưu các phát xạ theo attempts

```sql
CREATE TABLE dq_hier_item_emissions (
    emission_id          TEXT PRIMARY KEY,
    run_id               TEXT NOT NULL,
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    item_pos_0           BIGINT NOT NULL
        CHECK (item_pos_0 >= 0),
    source_json_path     TEXT NOT NULL,
    source_raw_ref       TEXT NOT NULL,
    item_state           TEXT NOT NULL,
    sku_value            TEXT,
    quantity_value       BIGINT,
    transform_attempt_id TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL
);
```

**Vì sao staging chưa có UNIQUE trên source position?** Để **quan sát và chứng minh lỗi duplicate emissions của nhiều attempts**. Bảng target cuối cùng nên có unique key `(run_id,source_order_id,source_version_id,item_pos_0)` kèm conflict detection; không được silently overwrite/drop. Nếu cần giữ nhiều attempts trong cùng staging, `emission_id/attempt_id` phải xác định rõ source event và rule version.

### 11.2. Tạo fixture lỗi một mất, một nhân đôi

```sql
INSERT INTO dq_hier_item_emissions (
    emission_id, run_id, source_order_id,
    source_version_id, item_pos_0,
    source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    transform_attempt_id, evidence_ref
)
SELECT
    'EM-' || source_order_id || '-' || item_pos_0::text,
    run_id, source_order_id, source_version_id,
    item_pos_0, source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    'attempt-A1',
    'restricted:emissions/H1/' ||
        source_order_id || '/' || item_pos_0::text
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND NOT (
      source_order_id = 'O-104'
      AND item_pos_0 = 1
  );

-- Cố ý phát lại vị trí O-100/items[0] trong attempt A2.
INSERT INTO dq_hier_item_emissions (
    emission_id, run_id, source_order_id,
    source_version_id, item_pos_0,
    source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    transform_attempt_id, evidence_ref
)
SELECT
    'EM-RETRY-O-100-0',
    run_id, source_order_id, source_version_id,
    item_pos_0, source_json_path, source_raw_ref,
    item_state, sku_value, quantity_value,
    'attempt-A2',
    'restricted:emissions/H1/O-100/0/retry-A2'
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND source_order_id = 'O-100'
  AND item_pos_0 = 0;
```

**Kỳ vọng staging:** 4 rows — 2 rows cho O-100/pos0, 1 row O-100/pos1, 1 row O-104/pos0 và **0 row O-104/pos1**. Số rows staging đúng bằng **4 known positions**, nhưng thực tế chỉ có **3 distinct positions**, **một vị trí missing và một duplicate**.

### 11.3. Đếm tổng không đủ để phát hiện

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_hier_item_positions
     WHERE run_id = 'H1') AS source_positions_n,
    (SELECT COUNT(*)
     FROM dq_hier_item_emissions
     WHERE run_id = 'H1') AS emission_rows_n,
    (SELECT COUNT(*)
     FROM (
         SELECT DISTINCT
             run_id, source_order_id,
             source_version_id, item_pos_0
         FROM dq_hier_item_emissions
         WHERE run_id = 'H1'
     ) AS distinct_positions
    ) AS distinct_emitted_positions_n;
```

**Kỳ vọng:** source positions=4, emission rows=4, **distinct emitted positions=3**. Vì vậy invariant `COUNT(source_positions)=COUNT(output_rows)` **đạt giả**.

### 11.4. Anti-join tìm mọi vị trí bị mất

```sql
SELECT
    s.run_id,
    s.source_order_id,
    s.source_version_id,
    s.item_pos_0,
    s.source_json_path,
    s.item_node_type
FROM dq_hier_item_positions AS s
LEFT JOIN dq_hier_item_emissions AS o
  ON o.run_id = s.run_id
 AND o.source_order_id = s.source_order_id
 AND o.source_version_id = s.source_version_id
 AND o.item_pos_0 = s.item_pos_0
WHERE s.run_id = 'H1'
  AND o.emission_id IS NULL
ORDER BY s.source_order_id, s.item_pos_0;
```

**Kỳ vọng:** O-104/`items[1]` — vị trí JSON null đã bị loại im lặng. Nó có thể không sinh business item hợp lệ, nhưng **vẫn phải có source-position evidence hoặc finding**.

### 11.5. Group-by tìm các vị trí bị phát lặp

```sql
SELECT
    run_id, source_order_id, source_version_id,
    item_pos_0, COUNT(*) AS output_rows_for_position,
    ARRAY_AGG(
        transform_attempt_id ORDER BY emission_id
    ) AS attempts
FROM dq_hier_item_emissions
WHERE run_id = 'H1'
GROUP BY
    run_id, source_order_id,
    source_version_id, item_pos_0
HAVING COUNT(*) > 1
ORDER BY source_order_id, item_pos_0;
```

**Kỳ vọng:** O-100/pos0 có 2 rows từ `attempt-A1` và `attempt-A2`. Điều này là **duplicate emission**, không có nghĩa source có hai item A cùng vị trí. Không tự xóa một row ở staging và gọi kiểm toán hoàn tất; cần giữ attempts/evidence và quyết định idempotent replay theo policy.

### 11.6. Phát hiện vị trí “ma” không có trong raw

```sql
SELECT
    o.emission_id,
    o.source_order_id,
    o.source_version_id,
    o.item_pos_0,
    o.source_json_path
FROM dq_hier_item_emissions AS o
LEFT JOIN dq_hier_item_positions AS s
  ON s.run_id = o.run_id
 AND s.source_order_id = o.source_order_id
 AND s.source_version_id = o.source_version_id
 AND s.item_pos_0 = o.item_pos_0
WHERE o.run_id = 'H1'
  AND s.item_pos_0 IS NULL
ORDER BY o.emission_id;
```

**Kỳ vọng:** 0 rows trong fixture. Nếu một worker tạo `O-100/items[9]` hoặc dùng version sai, query phát hiện **unexpected output position**. Production cần kiểm thêm raw content/value fingerprint: một row ở **đúng vị trí** nhưng nội dung extracted sai cũng là lỗi transform.

### 11.7. Sai lệch business aggregate vì duplication

```sql
SELECT
    (SELECT SUM(quantity_value)
     FROM dq_hier_item_validated
     WHERE run_id='H1'
       AND item_state='VALID')
       AS source_valid_quantity,
    (SELECT SUM(quantity_value)
     FROM dq_hier_item_emissions
     WHERE run_id='H1'
       AND item_state='VALID')
       AS staged_valid_quantity;
```

**Kỳ vọng:** `source_valid_quantity=4` (A=2, B=1, C=1); `staged_valid_quantity=6` (A bị lặp một lần). Trong khi đó source vị trí JSON null của O-104 bị mất. **Một lỗi mất và một lỗi nhân bản có thể đồng thời làm tổng số rows đúng, nhưng aggregate sai**.

## 12. PostgreSQL: đối soát từng cha, không chỉ tổng toàn batch

### 12.1. Kết hợp expected container với positions trong output

```sql
WITH output_by_parent AS (
    SELECT
        run_id, source_order_id, source_version_id,
        COUNT(*) AS emission_n,
        COUNT(DISTINCT item_pos_0)
            AS distinct_emission_pos_n
    FROM dq_hier_item_emissions
    WHERE run_id = 'H1'
    GROUP BY
        run_id, source_order_id, source_version_id
)
SELECT
    p.source_order_id,
    p.items_state,
    p.expected_item_positions,
    COALESCE(o.emission_n,0) AS emission_n,
    COALESCE(o.distinct_emission_pos_n,0)
        AS distinct_emission_pos_n,
    CASE
        WHEN p.expected_item_positions IS NULL
            THEN 'SOURCE_CARDINALITY_UNKNOWN'
        WHEN COALESCE(o.distinct_emission_pos_n,0)
             < p.expected_item_positions
            THEN 'MISSING_SOURCE_POSITIONS'
        WHEN COALESCE(o.distinct_emission_pos_n,0)
             > p.expected_item_positions
            THEN 'UNEXPECTED_OR_DUPLICATED_POSITIONS'
        WHEN COALESCE(o.emission_n,0)
             <> COALESCE(o.distinct_emission_pos_n,0)
            THEN 'DUPLICATED_SOURCE_POSITIONS'
        ELSE 'CARDINALITY_COUNTS_MATCH'
    END AS preliminary_state
FROM dq_hier_container_profile AS p
LEFT JOIN output_by_parent AS o
  ON o.run_id = p.run_id
 AND o.source_order_id = p.source_order_id
 AND o.source_version_id = p.source_version_id
WHERE p.run_id = 'H1'
ORDER BY p.source_order_id;
```

**Kỳ vọng:**

| Parent | Expected positions | Emission rows | Distinct positions | Preliminary state |
| --- | ---: | ---: | ---: | --- |
| O-100 | 2 | 3 | 2 | DUPLICATED_SOURCE_POSITIONS |
| O-101 | 0 | 0 | 0 | CARDINALITY_COUNTS_MATCH |
| O-102 | NULL | 0 | 0 | SOURCE_CARDINALITY_UNKNOWN |
| O-103 | NULL | 0 | 0 | SOURCE_CARDINALITY_UNKNOWN |
| O-104 | 2 | 1 | 1 | MISSING_SOURCE_POSITIONS |
| O-105 | NULL | 0 | 0 | SOURCE_CARDINALITY_UNKNOWN |

**Từ “preliminary” là quan trọng:** Đếm distinct ordinal có thể vẫn đúng khi output có **vị trí ma thay cho một vị trí thật**. Ví dụ expected positions 0 và 1, output positions 0 và 9: cùng đếm 2 nhưng sai. **Phải dùng anti-join hai chiều** như mục 11.4 và 11.6 để xác nhận **tập khóa thực sự khớp**.

### 12.2. Audit nhiều lớp không gộp thành một tỷ lệ

```sql
WITH parents AS (
    SELECT
        COUNT(*) AS captured_parent_n,
        COUNT(*) FILTER (
            WHERE expected_item_positions IS NOT NULL
        ) AS known_item_array_parent_n,
        COUNT(*) FILTER (
            WHERE expected_item_positions IS NULL
        ) AS unknown_item_array_parent_n,
        SUM(expected_item_positions)
            AS known_expected_item_positions
    FROM dq_hier_container_profile
    WHERE run_id = 'H1'
),
source_positions AS (
    SELECT
        COUNT(*) AS derived_source_position_n,
        COUNT(*) FILTER (
            WHERE item_node_type <> 'object'
        ) AS invalid_node_type_n
    FROM dq_hier_item_positions
    WHERE run_id = 'H1'
),
emissions AS (
    SELECT
        COUNT(*) AS emitted_row_n,
        COUNT(*) AS all_attempt_rows_n
    FROM dq_hier_item_emissions
    WHERE run_id = 'H1'
),
unique_emissions AS (
    SELECT COUNT(*) AS unique_position_n
    FROM (
        SELECT DISTINCT
            run_id, source_order_id,
            source_version_id, item_pos_0
        FROM dq_hier_item_emissions
        WHERE run_id = 'H1'
    ) AS x
)
SELECT *
FROM parents CROSS JOIN source_positions
             CROSS JOIN emissions
             CROSS JOIN unique_emissions;
```

**Kỳ vọng:** parent captured=6, parents with known items array=3, unknown=3, known expected positions=4, derived positions=4, invalid node type=1, emitted rows=4, distinct emitted positions=3. **Sáu con số này không được bù trừ cho nhau**. Nếu muốn thêm `expected_parent_n`, lấy riêng từ `dq_hier_expected_parents` (ở đây 6), không lấy `captured_parent_n` làm expected.

### 12.3. Chênh lệch theo từng source path

Có thể chuẩn hóa bảng findings với các reason codes:

| Lớp | Reason code | Source path |
| --- | --- | --- |
| Parent | `MISSING_ITEMS_ATTRIBUTE` | `$.items` |
| Parent | `EXPLICIT_NULL_ITEMS` | `$.items` |
| Parent | `ITEMS_WRONG_TYPE` | `$.items` |
| Item node | `ITEM_NOT_OBJECT` | `$.items[1]` |
| Transform | `MISSING_ITEM_POSITION_IN_OUTPUT` | `$.items[1]` |
| Transform | `DUPLICATE_SOURCE_POSITION_EMISSION` | `$.items[0]` |
| Nested | `DISCOUNTS_NULL_NOT_ALLOWED` | `$.items[0].discounts` |
| Nested | `MISSING_DISCOUNT_POSITION` | `$.items[0].discounts[1]` |
| Relationship | `INVALID_ITEM_SHIPMENT_MAPPING` | Có allocation ref riêng |

Một parent có thể có nhiều findings đồng thời. Ví dụ O-104 có **item node null** và transform **không materialize đúng position đó**; đây là **hai lỗi khác nhau**. Bỏ một trong hai findings sẽ che nguyên nhân.

## 13. PostgreSQL: lưu finding và evidence có thể kiểm toán

### 13.1. Schema finding tối thiểu

```sql
CREATE TABLE dq_hier_findings (
    run_id               TEXT NOT NULL
        REFERENCES dq_hier_runs(run_id),
    finding_id           TEXT NOT NULL,
    source_order_id      TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    source_json_path     TEXT NOT NULL,
    rule_id              TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    reason_code          TEXT NOT NULL,
    finding_scope        TEXT NOT NULL
        CHECK (finding_scope IN (
            'PARENT', 'ITEM_POSITION',
            'NESTED_POSITION', 'TRANSFORM', 'RELATIONSHIP'
        )),
    observed_state       TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL,
    detected_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, finding_id)
);
```

Trong production, một `finding_id` có thể là **deterministic hash** của `(run_id,source version,rule/version,source path,reason code,instance key)` với canonicalization rõ ràng; hash không thay thế **unique constraints và compare-on-conflict**. Nếu cùng logical finding key được ghi lại với payload khác, giữ conflict diagnostics, không tùy ý `DO NOTHING`.

### 13.2. Tạo findings cho các container thiếu/sai kiểu

```sql
INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    run_id,
    'F-CONTAINER-' || source_order_id,
    source_order_id,
    source_version_id,
    '$.items',
    'DQ.HIER.ITEMS_ARRAY_REQUIRED','1.0.0',
    CASE items_state
        WHEN 'MISSING_ATTRIBUTE'
            THEN 'MISSING_ITEMS_ATTRIBUTE'
        WHEN 'EXPLICIT_JSON_NULL'
            THEN 'EXPLICIT_NULL_ITEMS'
        ELSE 'ITEMS_WRONG_TYPE'
    END,
    'PARENT',
    items_state,
    source_raw_ref,
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_container_profile
WHERE run_id = 'H1'
  AND items_state NOT IN ('ARRAY_EMPTY','ARRAY_NONEMPTY');
```

**Kỳ vọng:** ba findings cho O-102, O-103, O-105; tất cả có source ref đúng parent version. Một parent `items=[]` không tạo finding cấu trúc ở rule **items phải là mảng**, dù rule business **ít nhất một item** có thể FAIL riêng.

### 13.3. Tạo finding phần tử item không hợp lệ

```sql
INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    run_id,
    'F-ITEM-' || source_order_id
       || '-' || item_pos_0::text,
    source_order_id,
    source_version_id,
    source_json_path,
    'DQ.HIER.ITEM_NODE_VALID','2.0.0',
    item_state,
    'ITEM_POSITION',
    item_node_type,
    source_raw_ref,
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND item_state <> 'VALID';
```

**Kỳ vọng:** một finding `F-ITEM-O-104-1` ở `$.items[1]` với code `INVALID_ELEMENT_TYPE`. **Không** ghi nguyên payload lỗi vào log hoặc message cảnh báo; `source_raw_ref` có quyền sẽ dẫn tới evidence khi điều tra.

### 13.4. Findings cho mất và nhân bản do transform

```sql
INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    s.run_id,
    'F-MISSING-' || s.source_order_id
      || '-' || s.item_pos_0::text,
    s.source_order_id,
    s.source_version_id,
    s.source_json_path,
    'DQ.HIER.POSITION_PRESERVED','1.0.0',
    'MISSING_ITEM_POSITION_IN_OUTPUT',
    'TRANSFORM','OUTPUT_ROW_ABSENT',
    s.source_raw_ref,
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_item_positions AS s
LEFT JOIN dq_hier_item_emissions AS o
  ON o.run_id = s.run_id
 AND o.source_order_id = s.source_order_id
 AND o.source_version_id = s.source_version_id
 AND o.item_pos_0 = s.item_pos_0
WHERE s.run_id = 'H1'
  AND o.emission_id IS NULL;

INSERT INTO dq_hier_findings (
    run_id, finding_id, source_order_id,
    source_version_id, source_json_path,
    rule_id, rule_version, reason_code,
    finding_scope, observed_state, evidence_ref, detected_at
)
SELECT
    run_id,
    'F-DUPLICATED-' || source_order_id
      || '-' || item_pos_0::text,
    source_order_id,
    source_version_id,
    MIN(source_json_path),
    'DQ.HIER.POSITION_UNIQUE','1.0.0',
    'DUPLICATE_SOURCE_POSITION_EMISSION',
    'TRANSFORM',
    'EMITTED_' || COUNT(*)::text || '_TIMES',
    MIN(source_raw_ref),
    TIMESTAMPTZ '2026-12-10 00:02:00+00'
FROM dq_hier_item_emissions
WHERE run_id = 'H1'
GROUP BY
    run_id, source_order_id,
    source_version_id, item_pos_0
HAVING COUNT(*) > 1;
```

**Kỳ vọng:** một finding missing O-104/pos1 và một finding duplicated O-100/pos0. Tổng bây giờ có **6 findings**: 3 container, 1 invalid element, 1 missing output, 1 duplicate output. **Không lấy 6 findings chia cho 6 parents rồi kết luận 100% order lỗi**: một parent có thể có nhiều findings, và mỗi finding có grain khác nhau.

### 13.5. Đếm affected parents khác số findings

```sql
SELECT
    COUNT(*) AS finding_n,
    COUNT(DISTINCT (
        source_order_id, source_version_id
    )) AS distinct_affected_parent_versions_n,
    COUNT(*) FILTER (
        WHERE finding_scope = 'TRANSFORM'
    ) AS transform_finding_n
FROM dq_hier_findings
WHERE run_id = 'H1';
```

**Kỳ vọng:** **6 findings**, **5 distinct affected parent versions** (O-100, O-102, O-103, O-104, O-105) và **2 transform findings**. O-104 có hai findings nhưng chỉ tính một parent trong `COUNT(DISTINCT ...)`. Một dashboard chỉ ghi “6 lỗi” mà không có grain sẽ dễ khiến người đọc nhầm đó là sáu đơn hàng bị lỗi; cần công bố rõ cả số findings và số cha bị ảnh hưởng.

### 13.6. Không tự coi evidence refs là bằng chứng bytes

Một source ref như `restricted:raw/H1/O-104/V1` phải trỏ đến object **immutable version** có metadata/digest và quyền. Cột TEXT alone không chứng minh raw còn truy hồi hoặc đúng version. Khi artifact hết retention hợp lệ, ghi `EVIDENCE_EXPIRED/REPLAY_LIMITED`; **không** tự lấy latest version hoặc phục hồi trái chính sách.

## 14. Quy tắc chất lượng theo sáu chiều sau trải phẳng

Trải phẳng có thể ảnh hưởng **tất cả** các chiều chứ không chỉ uniqueness.

| Chiều | Ví dụ lỗi liên quan flatten | Bằng chứng phải giữ |
| --- | --- | --- |
| **Completeness** | Parent biến mất, item position bị lọc bỏ, unknown array âm thầm coi [] | Manifest cha, container states, expected vs emitted positions |
| **Validity** | Item node là `null`/number, quantity kiểu sai, amount decimal ngoài contract | Node types, field paths, rule versions, sanitized evidence |
| **Accuracy** | Giá/quantity bị parse sai, nhầm đơn vị tiền, discount lấy từ item khác | Raw snapshot, numeric units, item↔discount lineage |
| **Consistency** | Tổng item ≠ header, allocated shipments không khớp items | Aggregates ở đúng grain, currency, business invariants |
| **Uniqueness** | Cùng item source path phát hai lần hoặc trùng business ID thật | Source position key, attempt IDs, business key namespace |
| **Timeliness** | Late-arriving child/correction chưa vào snapshot, join theo latest | Event/arrival/as-of times, source/release versions, window state |

### 14.1. Có thể phát hiện “đầy đủ count nhưng sai dữ liệu” bằng kiểm fingerprint

Khi tách một item, kết quả có thể vẫn giữ đúng `item_pos_0` nhưng nhầm SKU/quantity:

```text
raw $.items[0] = {sku:A, quantity:2}
flat $.items[0] = {sku:B, quantity:2}
position coverage = 100%
content fidelity   = FAIL
```

Cần **canonicalization contract** và fingerprint được tính trên **cùng representation của raw element** hoặc so chi tiết từng field theo schema version. JSONB không bảo toàn toàn bộ bytes JSON gốc; không lấy một hash của `raw_doc::text` rồi tuyên là SHA-256 của payload nguồn bytes nếu source bytes khác.

### 14.2. Chênh tổng tiền: đừng nhân bội sai grain

Cho O-100:

```text
gross item amount:
  A: 2 × 1000 = 2000 minor units
  B: 1 × 2000 = 2000 minor units
  gross = 4000 minor units

discounts:
  D10 = 100, LOYALTY = 50
  total_discount = 150 minor units

net (if contract applies discounts once):
  4000 - 150 = 3850 minor units
```

Nếu join fan-out rồi cộng gross, quantity và discounts, các giá trị đều có thể bị nhân. **Không dùng kết quả join sai để kiểm invariant với header** rồi kết luận raw order không nhất quán. Hãy tính tổng **riêng từng grain và đúng currency minor units**, sau đó so với header/source reference.

### 14.3. Đối chiếu parent header nếu hợp đồng có trường tổng

Nếu raw có `header_total_minor`, một query minh họa:

```sql
WITH item_amounts AS (
    SELECT
        run_id, source_order_id, source_version_id,
        SUM(
            quantity_value * unit_price_minor_value
        ) AS gross_minor
    FROM dq_hier_item_validated
    WHERE item_state = 'VALID'
    GROUP BY
        run_id, source_order_id, source_version_id
),
discount_amounts AS (
    SELECT
        run_id, source_order_id, source_version_id,
        SUM(amount_minor) AS discount_minor
    FROM dq_hier_discount_positions
    WHERE discount_node_type = 'object'
      AND amount_minor IS NOT NULL
    GROUP BY
        run_id, source_order_id, source_version_id
)
SELECT
    r.source_order_id,
    i.gross_minor,
    d.discount_minor,
    i.gross_minor - COALESCE(d.discount_minor,0)
        AS known_net_minor
FROM dq_hier_raw_documents AS r
LEFT JOIN item_amounts AS i
  ON i.run_id = r.run_id
 AND i.source_order_id = r.source_order_id
 AND i.source_version_id = r.source_version_id
LEFT JOIN discount_amounts AS d
  ON d.run_id = r.run_id
 AND d.source_order_id = r.source_order_id
 AND d.source_version_id = r.source_version_id
WHERE r.run_id = 'H1';
```

**Cảnh báo về `known_net_minor`:** Đây là **tổng từ dữ liệu đã parse hợp lệ**, **không tự là net total cuối cùng** khi có items null/wrong-type, discounts null hoặc source positions missing trong emission. Với O-100 (không có lỗi container), known net=3850. Với O-104, discounts container null và một item null: **không được kết luận net theo công thức này đã đầy đủ**. Cần gate **all_required_children_valid** trước khi dùng kết quả để quyết định accuracy/consistency.

### 14.4. Timeliness khi cấu trúc thay đổi theo thời gian

Một đơn hàng có thể xuất hiện lần đầu với một item rồi nhận correction thêm item thứ hai:

```text
event_at             = 2026-12-09 22:50+07
raw version V1       = items[0] only
correction V2        = adds items[1] at 2026-12-10 07:20+07
evaluation cutoff R1 = 2026-12-10 07:00+07
evaluation cutoff R2 = 2026-12-10 07:30+07
```

R1 và R2 có **source version/expected positions khác nhau**. Không dùng V2 của raw để tự viết lại bằng chứng R1 ở 07:00. Một correction đúng sau deadline có thể khiến **final completeness đạt**, nhưng **lateness/SLA failure lịch sử vẫn phải lưu**.

## 15. Java 17+: trải phẳng có giữ vị trí, loại dữ liệu và bằng chứng

Ví dụ Java dưới đây chạy với **Java 17+ và JDK thuần**, dùng **Map/List đã parse** để tập trung vào logic traversal, không giả vờ JDK 17 có sẵn JSON parser chuẩn. Trong hệ thật, dùng **JSON parser được duyệt, cấu hình duplicate-key/numeric handling rõ ràng** và giữ **raw immutable bytes/source ref**. Các `Map` trong demo không được sử dụng để chứng minh byte-level integrity.

Ví dụ:

1. **Giữ tất cả sáu parent envelopes**, kể cả parent có `items` thiếu/null/sai kiểu.
2. Phân loại container **MISSING, JSON_NULL, WRONG_TYPE, EMPTY_ARRAY, NONEMPTY_ARRAY**.
3. Đánh **zero-based ordinal** cho từng item/discount/shipment **trước khi validate**, giữ node sai kiểu (kể cả `null`) thành position record.
4. Không gộp sibling shipments vào bảng item; nested discounts gắn với **item position**.
5. Định nghĩa số integer minor units, không tự chuyển `Double` hoặc text money rồi mất chính xác.
6. Có **source path + source version** cho mọi finding, để một lỗi không bị “lọc cho sạch”.
7. Đối soát một tập emissions cố ý **mất vị trí O-104/1 và phát lặp O-100/0**, dù tổng output rows bằng số vị trí expected.

### 15.1. Mã Java hoàn chỉnh

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class HierarchicalFlattenAuditDemo {
    enum ContainerState {
        ARRAY_NONEMPTY,
        ARRAY_EMPTY,
        MISSING_ATTRIBUTE,
        EXPLICIT_JSON_NULL,
        WRONG_TYPE,
        PARENT_ITEM_NOT_OBJECT
    }

    enum NodeState {
        VALID,
        INVALID_ELEMENT_TYPE,
        MISSING_OR_EMPTY_SKU,
        INVALID_QUANTITY,
        INVALID_UNIT_PRICE_MINOR,
        MISSING_DISCOUNT_CODE,
        INVALID_DISCOUNT_AMOUNT,
        MISSING_SHIPMENT_ID
    }

    record SourceDoc(
        String orderId,
        String version,
        String sourceRawRef,
        Map<String, Object> root
    ) {}

    record Container(
        ContainerState state,
        List<?> positions,
        Integer knownPositionCount
    ) {}

    record ContainerEvidence(
        String orderId,
        String version,
        String path,
        ContainerState state,
        Integer knownPositions,
        String sourceRawRef
    ) {}

    record PositionKey(
        String runId,
        String orderId,
        String version,
        int itemPos0
    ) {}

    record ItemPosition(
        PositionKey key,
        String sourceJsonPath,
        String sourceRawRef,
        NodeState state,
        String sku,
        Long quantity,
        Long unitPriceMinor
    ) {}

    record DiscountPosition(
        PositionKey itemKey,
        int discountPos0,
        String sourceJsonPath,
        NodeState state,
        String code,
        Long amountMinor
    ) {}

    record ShipmentPosition(
        String runId,
        String orderId,
        String version,
        int shipmentPos0,
        String sourceJsonPath,
        NodeState state,
        String shipmentId
    ) {}

    record Finding(
        String orderId,
        String version,
        String sourceJsonPath,
        String reasonCode,
        String sourceRawRef
    ) {}

    record FlattenResult(
        List<SourceDoc> parents,
        List<ContainerEvidence> containers,
        List<ItemPosition> items,
        List<DiscountPosition> discounts,
        List<ShipmentPosition> shipments,
        List<Finding> findings
    ) {}

    record Emission(
        PositionKey sourcePosition,
        String transformAttemptId
    ) {}

    record Reconciliation(
        long expectedPositions,
        long outputRows,
        long distinctOutputPositions,
        long missingPositions,
        long duplicatedKeys,
        long extraDuplicateRows,
        long unexpectedPositions
    ) {}

    static Container inspect(
        Map<?, ?> node, String property
    ) {
        if (node == null) {
            return new Container(
                ContainerState.PARENT_ITEM_NOT_OBJECT,
                List.of(), null
            );
        }
        if (!node.containsKey(property)) {
            return new Container(
                ContainerState.MISSING_ATTRIBUTE,
                List.of(), null
            );
        }
        Object value = node.get(property);
        if (value == null) {
            return new Container(
                ContainerState.EXPLICIT_JSON_NULL,
                List.of(), null
            );
        }
        if (!(value instanceof List<?> list)) {
            return new Container(
                ContainerState.WRONG_TYPE,
                List.of(), null
            );
        }
        return new Container(
            list.isEmpty()
                ? ContainerState.ARRAY_EMPTY
                : ContainerState.ARRAY_NONEMPTY,
            list, list.size()
        );
    }

    static boolean hasKnownPositions(Container c) {
        return c.knownPositionCount() != null;
    }

    static String requiredText(
        Map<?, ?> node, String property
    ) {
        if (node == null) return null;
        Object value = node.get(property);
        if (!(value instanceof String s)) return null;
        String trimmed = s.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    static Long integerMinor(
        Map<?, ?> node, String property, long minValue
    ) {
        if (node == null) return null;
        Object value = node.get(property);
        BigDecimal numeric;
        if (value instanceof Integer n) {
            numeric = BigDecimal.valueOf(n.longValue());
        } else if (value instanceof Long n) {
            numeric = BigDecimal.valueOf(n);
        } else if (value instanceof BigDecimal n) {
            numeric = n;
        } else {
            // Không tự chuyển Double, String hoặc Boolean
            // thành tiền/số nguyên trong demo.
            return null;
        }
        try {
            long result = numeric.longValueExact();
            return result >= minValue ? result : null;
        } catch (ArithmeticException invalidNumeric) {
            return null;
        }
    }

    static void addContainerEvidence(
        List<ContainerEvidence> output,
        SourceDoc source,
        String path,
        Container c
    ) {
        output.add(new ContainerEvidence(
            source.orderId(), source.version(),
            path, c.state(), c.knownPositionCount(),
            source.sourceRawRef()
        ));
    }

    static void addFinding(
        List<Finding> output,
        SourceDoc source,
        String path,
        String reason
    ) {
        output.add(new Finding(
            source.orderId(), source.version(),
            path, reason, source.sourceRawRef()
        ));
    }

    static FlattenResult flatten(
        String runId, List<SourceDoc> input
    ) {
        Objects.requireNonNull(runId);
        Objects.requireNonNull(input);
        if (runId.isBlank()) {
            throw new IllegalArgumentException(
                "runId is required"
            );
        }

        List<SourceDoc> parents = new ArrayList<>();
        List<ContainerEvidence> containers = new ArrayList<>();
        List<ItemPosition> items = new ArrayList<>();
        List<DiscountPosition> discounts = new ArrayList<>();
        List<ShipmentPosition> shipments = new ArrayList<>();
        List<Finding> findings = new ArrayList<>();
        Set<List<String>> sourceVersions = new HashSet<>();

        for (SourceDoc source : input) {
            if (source == null
                    || source.root() == null
                    || source.orderId() == null
                    || source.version() == null
                    || source.sourceRawRef() == null) {
                throw new IllegalArgumentException(
                    "Source envelope is missing provenance"
                );
            }

            List<String> parentKey = List.of(
                source.orderId(), source.version()
            );
            if (!sourceVersions.add(parentKey)) {
                // Không im lặng dedupe hai source envelopes
                // khác payload cùng định danh/version.
                throw new IllegalStateException(
                    "DUPLICATE_SOURCE_VERSION"
                );
            }
            parents.add(source);

            String inDocumentId = requiredText(
                source.root(), "order_id"
            );
            if (!source.orderId().equals(inDocumentId)) {
                addFinding(
                    findings, source, "$.order_id",
                    "PARENT_IDENTITY_MISMATCH"
                );
            }

            Container itemContainer = inspect(
                source.root(), "items"
            );
            addContainerEvidence(
                containers, source, "$.items", itemContainer
            );
            if (!hasKnownPositions(itemContainer)) {
                addFinding(
                    findings, source, "$.items",
                    "ITEMS_" + itemContainer.state()
                );
            }

            // Mảng hợp lệ mới có positions; ngay cả node null
            // bên trong mảng vẫn tạo một ItemPosition.
            for (int i = 0; i <
                    itemContainer.positions().size(); i++) {
                Object itemNode =
                    itemContainer.positions().get(i);
                String path = "$.items[" + i + "]";
                PositionKey key = new PositionKey(
                    runId, source.orderId(),
                    source.version(), i
                );

                Map<?, ?> map = itemNode instanceof Map<?, ?> m
                    ? m : null;
                String sku = requiredText(map, "sku");
                Long quantity = integerMinor(
                    map, "quantity", 1
                );
                Long price = integerMinor(
                    map, "unit_price_minor", 0
                );

                NodeState state;
                if (map == null) {
                    state = NodeState.INVALID_ELEMENT_TYPE;
                } else if (sku == null) {
                    state = NodeState.MISSING_OR_EMPTY_SKU;
                } else if (quantity == null) {
                    state = NodeState.INVALID_QUANTITY;
                } else if (price == null) {
                    state = NodeState.INVALID_UNIT_PRICE_MINOR;
                } else {
                    state = NodeState.VALID;
                }

                items.add(new ItemPosition(
                    key, path, source.sourceRawRef(),
                    state, sku, quantity, price
                ));
                if (state != NodeState.VALID) {
                    addFinding(
                        findings, source, path, state.name()
                    );
                }

                // Nested container thuộc đúng item position.
                Container discountContainer = inspect(
                    map, "discounts"
                );
                String discountPath = path + ".discounts";
                addContainerEvidence(
                    containers, source,
                    discountPath, discountContainer
                );
                if (!hasKnownPositions(discountContainer)) {
                    addFinding(
                        findings, source, discountPath,
                        "DISCOUNTS_" + discountContainer.state()
                    );
                }

                for (int d = 0; d <
                        discountContainer.positions().size(); d++) {
                    Object discountNode =
                        discountContainer.positions().get(d);
                    Map<?, ?> discountMap =
                        discountNode instanceof Map<?, ?> m
                            ? m : null;
                    String discountCode = requiredText(
                        discountMap, "code"
                    );
                    Long amount = integerMinor(
                        discountMap, "amount_minor", 0
                    );
                    NodeState discountState;
                    if (discountMap == null) {
                        discountState =
                            NodeState.INVALID_ELEMENT_TYPE;
                    } else if (discountCode == null) {
                        discountState =
                            NodeState.MISSING_DISCOUNT_CODE;
                    } else if (amount == null) {
                        discountState =
                            NodeState.INVALID_DISCOUNT_AMOUNT;
                    } else {
                        discountState = NodeState.VALID;
                    }
                    String childPath =
                        discountPath + "[" + d + "]";
                    discounts.add(new DiscountPosition(
                        key, d, childPath, discountState,
                        discountCode, amount
                    ));
                    if (discountState != NodeState.VALID) {
                        addFinding(
                            findings, source, childPath,
                            discountState.name()
                        );
                    }
                }
            }

            // Shipments là sibling array của items:
            // không join/nhân chúng trong vòng lặp item.
            Container shipmentContainer = inspect(
                source.root(), "shipments"
            );
            addContainerEvidence(
                containers, source,
                "$.shipments", shipmentContainer
            );
            if (!hasKnownPositions(shipmentContainer)) {
                addFinding(
                    findings, source, "$.shipments",
                    "SHIPMENTS_" + shipmentContainer.state()
                );
            }
            for (int s = 0; s <
                    shipmentContainer.positions().size(); s++) {
                Object shipmentNode =
                    shipmentContainer.positions().get(s);
                Map<?, ?> shipmentMap =
                    shipmentNode instanceof Map<?, ?> m
                        ? m : null;
                String shipmentId = requiredText(
                    shipmentMap, "shipment_id"
                );
                NodeState state;
                if (shipmentMap == null) {
                    state = NodeState.INVALID_ELEMENT_TYPE;
                } else if (shipmentId == null) {
                    state = NodeState.MISSING_SHIPMENT_ID;
                } else {
                    state = NodeState.VALID;
                }
                String shipmentPath =
                    "$.shipments[" + s + "]";
                shipments.add(new ShipmentPosition(
                    runId, source.orderId(), source.version(),
                    s, shipmentPath, state, shipmentId
                ));
                if (state != NodeState.VALID) {
                    addFinding(
                        findings, source, shipmentPath,
                        state.name()
                    );
                }
            }
        }
        return new FlattenResult(
            List.copyOf(parents),
            List.copyOf(containers),
            List.copyOf(items),
            List.copyOf(discounts),
            List.copyOf(shipments),
            List.copyOf(findings)
        );
    }

    static Reconciliation reconcile(
        List<ItemPosition> sourcePositions,
        List<Emission> emissions
    ) {
        Set<PositionKey> expected = new HashSet<>();
        for (ItemPosition item : sourcePositions) {
            if (!expected.add(item.key())) {
                throw new IllegalStateException(
                    "SOURCE_POSITION_REPEATED"
                );
            }
        }
        Map<PositionKey, Long> occurrences = new HashMap<>();
        for (Emission e : emissions) {
            occurrences.merge(
                e.sourcePosition(), 1L, Long::sum
            );
        }

        long missing = expected.stream()
            .filter(k -> !occurrences.containsKey(k))
            .count();
        long unexpected = occurrences.keySet().stream()
            .filter(k -> !expected.contains(k))
            .count();
        long duplicateKeys = occurrences.values().stream()
            .filter(n -> n > 1)
            .count();
        long excessRows = occurrences.values().stream()
            .mapToLong(n -> Math.max(0, n - 1))
            .sum();

        return new Reconciliation(
            expected.size(), emissions.size(),
            occurrences.size(), missing,
            duplicateKeys, excessRows, unexpected
        );
    }

    static SourceDoc source(
        String orderId, Map<String, Object> root
    ) {
        return new SourceDoc(
            orderId, "V1",
            "restricted:raw/H1/" + orderId + "/V1",
            root
        );
    }

    static Map<String, Object> order(
        String id, boolean includeItems, Object items,
        Object shipments
    ) {
        Map<String, Object> result =
            new LinkedHashMap<>();
        result.put("order_id", id);
        if (includeItems) result.put("items", items);
        result.put("shipments", shipments);
        return result;
    }

    public static void main(String[] args) {
        Map<String, Object> itemA = Map.of(
            "sku", "A",
            "quantity", 2,
            "unit_price_minor", 1000,
            "discounts", List.of(
                Map.of("code", "D10", "amount_minor", 100),
                Map.of(
                    "code", "LOYALTY", "amount_minor", 50
                )
            )
        );
        Map<String, Object> itemB = Map.of(
            "sku", "B",
            "quantity", 1,
            "unit_price_minor", 2000,
            "discounts", List.of()
        );
        Map<String, Object> itemC = new LinkedHashMap<>();
        itemC.put("sku", "C");
        itemC.put("quantity", 1);
        itemC.put("unit_price_minor", 3000);
        itemC.put("discounts", null);

        // ArrayList cho phép một phần tử null cố ý.
        // List.of(...) thì không cho phép null.
        List<Object> items104 = new ArrayList<>();
        items104.add(itemC);
        items104.add(null);

        List<SourceDoc> documents = List.of(
            source("O-100", order(
                "O-100", true,
                List.of(itemA, itemB),
                List.of(
                    Map.of("shipment_id", "S-1"),
                    Map.of("shipment_id", "S-2")
                )
            )),
            source("O-101", order(
                "O-101", true, List.of(), List.of()
            )),
            source("O-102", order(
                "O-102", true, null,
                List.of(Map.of("shipment_id", "S-3"))
            )),
            source("O-103", order(
                "O-103", false, null, List.of()
            )),
            source("O-104", order(
                "O-104", true, items104, List.of()
            )),
            source("O-105", order(
                "O-105", true,
                Map.of("sku","D","quantity",1),
                List.of()
            ))
        );

        FlattenResult flat = flatten("H1", documents);
        long validItems = flat.items().stream()
            .filter(i -> i.state() == NodeState.VALID)
            .count();
        long unknownItemsContainers =
            flat.containers().stream()
                .filter(c -> "$.items".equals(c.path()))
                .filter(c -> c.knownPositions() == null)
                .count();

        System.out.println(
            "parents=" + flat.parents().size()
        ); // parents=6
        System.out.println(
            "known_item_positions=" + flat.items().size()
        ); // known_item_positions=4
        System.out.println(
            "valid_items=" + validItems
        ); // valid_items=3
        System.out.println(
            "unknown_item_containers=" +
                unknownItemsContainers
        ); // unknown_item_containers=3
        System.out.println(
            "discount_positions=" + flat.discounts().size()
        ); // discount_positions=2
        System.out.println(
            "shipment_positions=" + flat.shipments().size()
        ); // shipment_positions=3

        List<Emission> faultyOutput = new ArrayList<>();
        for (ItemPosition i : flat.items()) {
            if (i.key().orderId().equals("O-104")
                    && i.key().itemPos0() == 1) {
                continue; // Cố ý giả lập transform DROP.
            }
            faultyOutput.add(
                new Emission(i.key(), "attempt-A1")
            );
        }
        faultyOutput.add(new Emission(
            new PositionKey("H1","O-100","V1",0),
            "attempt-A2" // Cố ý giả lập phát lặp.
        ));
        Reconciliation check = reconcile(
            flat.items(), faultyOutput
        );
        System.out.println(check);
        // expectedPositions=4, outputRows=4,
        // distinctOutputPositions=3, missingPositions=1,
        // duplicatedKeys=1, extraDuplicateRows=1,
        // unexpectedPositions=0.
    }
}
```

### 15.2. Ý nghĩa của các trạng thái Java

| Trường hợp | Điều chương trình giữ lại | Không được suy |
| --- | --- | --- |
| O-101 `items=[]` | Parent + ContainerEvidence ARRAY_EMPTY, known 0 | “Đơn hợp lệ nghiệp vụ” nếu business yêu cầu ≥1 item |
| O-102 `items=null` | Parent + EXPLICIT_JSON_NULL + finding | Mảng có 0 item hợp lệ |
| O-103 items missing | Parent + MISSING_ATTRIBUTE + finding | Có field với giá trị null |
| O-105 items object | Parent + WRONG_TYPE + finding | Một item ở vị trí 0 |
| O-104 items[1]=null | ItemPosition ở pos1 + INVALID_ELEMENT_TYPE | Bỏ vị trí đó và đánh lại C là pos1 |
| O-104 items[0].discounts=null | ContainerEvidence + DISCOUNTS_EXPLICIT_JSON_NULL | 0 discount theo source contract chưa được kiểm |
| O-100 có hai shipments | Hai ShipmentPosition ở bảng riêng | Nhân đôi items để ghép shipments |
| Output staging có một missing + một duplicate | Reconciliation nêu từng loại | `COUNT(output)=COUNT(source)` nghĩa đã đúng |

### 15.3. Những giới hạn của ví dụ và phần cần bổ sung

- **Không có JSON parser tích hợp:** `Map/List` giả định đã được deserialize theo schema; hệ thật cần xử lý raw UTF-8, duplicate object keys, parser limits, schema version, JSON number semantics. Nếu parser tự bỏ malformed elements trước khi vào `Map`, Java flattener này **không thể phát hiện sự mất mát đã xảy ra trước đó**.
- **Không có nguồn manifest độc lập trong code:** `parents=6` chỉ là số source envelopes trong danh sách; không chứng minh producer expected đúng 6. Production dùng approved source manifest đối soát parent IDs/versions trước khi đánh giá child coverage.
- **Không có immutable raw bytes:** `sourceRawRef` chỉ là chuỗi minh họa; không có SHA-256 hay versioned object-store verification trong demo. Không dùng `Map.toString()` làm canonical digest.
- **Vị trí trong array không là business identity xuyên versions:** Khi nguồn reorders, vị trí có thể đổi. Cần business line ID hoặc mapping/correction lineage nếu muốn đối chiếu V1 với V2.
- **Không có transaction/idempotent sink:** `Emission` ở đây là đối tượng trong RAM; production có staging attempt ledger, unique final output keys, compare-on-conflict, immutable run snapshots và checkpoint/outbox.
- **Money/unit contract hẹp:** Chỉ nhận `Integer,Long,BigDecimal` ở phạm vi `long` không âm cho minor units. Cần ghi currency, scale/rounding và loại trừ overflow ở phép nhân quantity×price trong nghiệp vụ thực.
- **Một invalid item có thể có nhiều lỗi:** Code minh họa chọn một `NodeState` ưu tiên; validator production nên ghi **nhiều rule findings** cho cùng position nếu có, không dùng một status để xóa thông tin.
- **Container unknown chưa đồng nghĩa source corruption:** `discounts=null` có thể hợp lệ theo contract khác. Trạng thái phải được đánh giá dựa trên **schema/version và policy** trước khi kết luận BLOCKED.
- **Không có fan-out giữa siblings:** Java xây hai lists riêng nên tránh nhân bản do cross join; khi downstream join các lists, vẫn phải **kiểm grain/keys và không SUM trên quan hệ 1:n×1:m**.

### 15.4. Quy tắc đưa dữ liệu sang bảng business

Một pipeline có thể chọn:

```text
source position ledger: ALL positions including invalid/null nodes
valid business items:   ONLY positions that satisfy required checks
quarantine/findings:    invalid positions and reasons
parent/array evidence:  retained for empty/missing/null/wrong-type
release decision:       based on expected source + positions + gates
```

Khi có 100 source positions và 10 invalid, bảng valid-items 90 dòng **không phải 10 positions bị mất** nếu **quarantine ledger có đủ 10 và bằng chứng đầy đủ**. Nếu 10 vị trí bị biến mất **không dấu vết** trước khi accounting, đó là **transform data loss**. Cần tách **selective publishing có lý do** với **unaccounted loss**.

## 16. Các dạng cấu trúc khó: object maps, deeply nested và JSON Pointer

### 16.1. JSON array và object map có định danh khác nhau

Hai cấu trúc có thể cùng diễn tả danh sách phần tử:

```json
{
  "items": [
    {"sku":"A"},
    {"sku":"B"}
  ],
  "item_by_id": {
    "line/a": {"sku":"A"},
    "line~b": {"sku":"B"}
  }
}
```

- Với **array**, identity trong snapshot thường gồm **vị trí số nguyên**; có thể có hai elements với cùng field values và đều hợp lệ.
- Với **object map**, member identity thường gồm **key gốc**; thứ tự các members không nên được dùng làm danh tính. Khi biểu diễn sang JSONB, thứ tự key không có ý nghĩa bảo toàn.
- Nếu map có **duplicate object keys** trong raw JSON text, nhiều parser và JSONB có thể giữ một giá trị và loại giá trị khác. Vì vậy phải **kiểm duplicate keys từ raw tokens hoặc parser có chế độ reject trước khi chuyển JSONB**, nếu hợp đồng cấm việc đó.

**Không dùng một flatten function cho mảng và object rồi quên kiểm grain.** Ví dụ object map `item_by_id` có keys `line/a` và `line~b` không phải array positions 0/1.

### 16.2. Dùng JSON Pointer để lưu đường dẫn không mơ hồ

Với trường có ký tự `/` hoặc `~`, JSON Pointer theo RFC 6901 escape:

```text
original key:  line/a  -> pointer token: line~1a
original key:  line~b  -> pointer token: line~0b

path to item_by_id["line/a"]:
  /item_by_id/line~1a

path to array items[0]:
  /items/0
```

Các `$.items[0]` trong bài là **đường dẫn minh họa với field names cố định**. Với JSON keys động, nên chuẩn hóa theo **JSON Pointer hoặc JSONPath có escape đúng** và lưu `path_format_version`. Nếu không, một object key chứa dấu chấm, dấu ngoặc, ký tự Unicode hoặc chuỗi `/` có thể bị đọc nhầm thành nhiều cấp.

### 16.3. Array reordering và việc nối qua phiên bản

```text
Version V1:
  items[0] = line_id L-A
  items[1] = line_id L-B

Version V2 (producer reorders):
  items[0] = line_id L-B
  items[1] = line_id L-A
```

Nếu so `(order_id,item_pos_0)` xuyên V1/V2, hệ thống sẽ tưởng cả hai items thay nội dung. **Position chỉ nhận diện một vị trí trong một source version.** Muốn đối chiếu các versions, dùng `line_id` **nếu producer cam kết tính duy nhất và ổn định** hoặc một bước entity/line matching có kiểm chứng. Đừng tự lấy `sku` làm định danh vì cùng SKU có thể lặp.

### 16.4. Mảng lồng nhiều tầng

Ví dụ:

```json
{
  "departments": [
    {
      "department_id": "D1",
      "teams": [
        {
          "team_id": "T1",
          "members": [
            {"member_id":"M1"},
            {"member_id":"M2"}
          ]
        }
      ]
    }
  ]
}
```

Grain của member cần đủ **path tổ tiên**:

```text
(source_version, department_pos, team_pos, member_pos)
```

Nếu chỉ lưu `member_pos=0` mà không lưu department/team position, nhiều members ở các nhánh khác nhau sẽ **va khóa** và bị overwrite/dedup sai. Trong hệ phân cấp nhiều tầng, khóa nên gồm **toàn bộ ancestry path** (có thể dùng JSON Pointer đã escape), không chỉ index ở cấp cuối.

### 16.5. Công thức fan-out ở nhiều cấp

Với một nhánh nested thật:

\[
\mathrm{LeafPositions}
=\sum_{\mathrm{department}}
   \sum_{\mathrm{team\ in\ department}}
   \#\mathrm{members(team)}.
\]

Đây là **tổng theo quan hệ con thực**, không phải phép nhân số departments × tổng teams × tổng members một cách tùy tiện.

Khi join hai **nhánh anh em độc lập** trong một bản ghi, số hàng có thể tiến đến:

\[
\mathrm{RowsPerParent}
=\prod_{b\in \mathrm{SiblingArrays}}
\max(1,n_b)
\]

với **LEFT JOIN expansions** và giả định các nhánh array hợp lệ cùng join theo parent. Hệ số `max(1,n_b)` là **placeholder của LEFT JOIN**, không phải một child thật khi `n_b=0`. Công thức chỉ cho thấy khả năng **fan-out ở bảng join**, không phải expected number of business entities.

### 16.6. Resource limits của dữ liệu phân cấp

Một document có 500.000 phần tử trong mảng và mỗi phần tử có 20.000 children có thể phát **hàng tỷ output positions**. Cần:

- Giới hạn **raw bytes, depth, array length, total node count, string length** và thời gian parse.
- Tránh materialize toàn bộ cây trong RAM khi input lớn; cân nhắc **streaming parser** với stack ancestry/path có giới hạn.
- Không để một parent chiếm hết DB connection, memory hoặc thời gian lock của batch.
- Kiểm fan-out **trước** khi chạy join; pre-aggregate các nhánh ở đúng grain.
- Khi vượt giới hạn bảo vệ, ghi `RESOURCE_LIMIT_EXCEEDED / EVALUATION_ERROR` và giữ source ref để xử lý an toàn; **không** báo dữ liệu không hợp lệ nghiệp vụ nếu chỉ evaluator thiếu capacity.

## 17. JSON Schema evolution, partial updates và dữ liệu đến muộn

### 17.1. Schema version thay đổi nghĩa của trường thiếu

Ví dụ:

| Schema | Quy tắc với `discounts` | Hệ quả nếu thấy null |
| --- | --- | --- |
| V1 | `discounts` optional; thiếu nghĩa là không gửi ưu đãi | Có thể NOT_APPLICABLE nếu có contract |
| V2 | `discounts` bắt buộc là array, cho phép `[]` | Null không hợp lệ |
| V3 | `discounts` là object keyed by ID | Không được dùng parser array V2 |

**Đừng trộn nhiều schema versions trong một metric mà không phân đoạn.** Một bước normalize có thể đổi V1→canonical V3, nhưng phải giữ `source_schema_version`, `canonical_schema_version`, rule/mapping version và lineage của từng field. Không coi những khác biệt trước/sau migration là producer defects nếu chúng được thay đổi đúng hợp đồng.

### 17.2. Partial update khác snapshot đầy đủ

Một CDC/event stream có thể gửi:

```json
{
  "order_id": "O-200",
  "operation": "PATCH",
  "patch": {
    "items": [
      {"line_id":"L2","quantity":3}
    ]
  }
}
```

Đây có thể là **thay cả mảng items**, **chỉ cập nhật item L2**, hoặc **append item**, tùy schema PATCH. Không được mặc định patch fragment là **toàn bộ snapshot** rồi kết luận “những items không có trong patch đã bị xóa”.

Yêu cầu:

1. Biết `operation_type` (UPSERT/REPLACE/PATCH/DELETE), `base_version`, `new_version`, ordering/sequence và idempotency key.
2. Dùng **merging semantics được duyệt**, không tự suy từ field names.
3. Chỉ áp kiểm tra **snapshot completeness** sau khi đã dựng một bản parent version đủ theo contract.
4. Giữ **source event lineage** của từng trường/child và danh sách mutations.
5. Với tombstone/delete, đóng/retract output positions cũ theo policy, không để orphan children.

### 17.3. Out-of-order và sửa chính sách

Nếu V2 đến trước V1:

```text
source sequence=102 (V2) received first
source sequence=101 (V1) arrives later
```

Nếu hệ chỉ dựa vào `received_at` để chọn latest, bản dữ liệu có thể **lùi về nội dung cũ**, phát thiếu children hoặc đếm trùng. Cần source version ordering, monotonic sequence/transaction semantics, dedup và cách xử lý late/reordering đã thiết kế.

**Sự kiện đến muộn không đồng nghĩa nguồn sai**, nhưng nó ảnh hưởng **timeliness, completeness tại as-of và trạng thái công bố**. Một retraction sau window finalized phải tạo revision/change history theo data product contract.

### 17.4. Phân loại mất dữ liệu theo ranh giới

```text
producer emits fewer children than business expected
    -> SOURCE_COMPLETENESS / ACCURACY incident

raw bytes contain child but JSON parser drops it
    -> PARSER/STRUCTURE/TRANSFORM loss

parser preserves child but mapping filters it without evidence
    -> FLATTEN_MATERIALIZATION_LOSS

mapping produces duplicate path in output
    -> TRANSFORM_DUPLICATE_EMISSION

replay writes same version twice
    -> IDEMPOTENCY / CHECKPOINT failure

correction adds child in new source version after deadline
    -> TIMELINESS + VERSIONED RE-EVALUATION
```

Root cause phải được xác minh bằng **raw→parser→transform→target→publication evidence**, không suy đoán chỉ từ kết quả `COUNT(*)`.

## 18. Idempotency, checkpoint và quyền sở hữu output

### 18.1. Một khóa dedup không thể sửa mọi loại trùng

Khóa gợi ý theo grain:

```text
source envelope:
  (source_namespace,batch_id,parent_id,source_version_id)

source item position:
  (source_envelope,item_array_path,item_pos_0)

source discount position:
  (source_item_position,discount_pos_0)

transform attempt:
  (run_id,worker_id,attempt_id)

settled output:
  (run_id,source_position,flatten_rule_version)
```

**Retry cùng logical position + đúng fingerprint** có thể xác nhận idempotent replay. **Cùng key + khác output content** là **CONFLICTING_TRANSFORM_RESULT**, không được nuốt bằng `ON CONFLICT DO NOTHING`. Để phân biệt version correction, luôn có source version và run/rule version trong keys.

### 18.2. Nguy cơ checkpoint trước khi output bền vững

```text
1. Read raw source version and enumerate expected positions.
2. Persist container states and source-position ledger.
3. Materialize flat rows and invalid-position findings.
4. Persist reconciliation result + evidence refs.
5. Finalize run/partition release decision via transaction/outbox.
6. Advance durable input checkpoint or ack per handoff contract.
```

Nếu commit source checkpoint ở bước 2, rồi mất điện trước bước 3–4, có thể **không có đường replay những positions chưa ghi**. Nếu raw đã được capture bền vững và handoff có ledger riêng, có thể commit source sớm theo **contract khác**, nhưng DQ checkpoint vẫn phải phản ánh phần chưa kiểm. Không tự tuyên bố “exactly once” khi chỉ có một offset commit và một DB transaction ở hai hệ thống.

### 18.3. Multi-sink reconciliation

Một pipeline có thể ghi:

```text
valid_item_output  -> 3 business items
invalid_item_store -> 1 invalid item position
parent_evidence    -> 6 parent envelopes
container_findings -> 3 invalid/missing item containers
transform_findings -> 2 loss/duplicate findings
```

Đây là các **tập khác grain**, không cộng `3+1+6+3+2` thành “15 records” rồi so với số nguồn. Với item positions, invariant phù hợp:

\[
\mathrm{KnownSourceItemPositions}
=\mathrm{ValidPositionDispositions}
 +\mathrm{InvalidPositionDispositions}
 +\mathrm{PendingPositionDispositions}
\]

**chỉ nếu ba disposition buckets là rời nhau**, đếm trên **distinct source position IDs** và không có lỗ hổng. Một position có thể có nhiều findings nhưng chỉ nằm trong **một** final disposition tại cutoff.

### 18.4. Release gating theo phạm vi

Một quyết định đủ tin cần xác nhận:

- Source manifest/parents **FINALIZED** theo đúng as-of.
- Container types/array cardinalities **đã đo hoặc có lý do N/A**.
- Mỗi source position có **đúng một disposition** và không có unexpected/duplicate output.
- Required field/relationship/business invariants có evidence (không chỉ tổng count).
- Các child arrays nested đã có coverage; unknown containers **không bị thay bằng 0**.
- Mọi dữ liệu bị quarantine/deferred có **source ref, reason, owner và phương án xử lý**.
- Không có blocking critical rule FAIL; nếu còn unknown, phải **INDETERMINATE** hoặc **PROVISIONAL có policy riêng**, không FINAL PASS.
- Publication là bước **riêng** với approval và downstream lineage; run finalized không đồng nghĩa publish.

**Với fixture H1:** Có container errors, invalid item, một vị trí bị mất và một vị trí phát lặp; **final release phải BLOCKED** theo policy yêu cầu đầy đủ/duy nhất/đúng kiểu. `ParentCoverage=6/6` hoặc `COUNT(output)=COUNT(source positions)=4` **không đủ** để được công bố.

## 19. Evidence envelope, monitoring và cảnh báo

### 19.1. Bằng chứng cho một phiên flatten

```json
{
  "run_id": "H1",
  "data_product": "daily_order_items",
  "batch_id": "orders-20261209",
  "source_manifest_ref": "restricted:manifest/orders-20261209-v1",
  "source_manifest_state": "FINALIZED",
  "source_snapshot": "orders-raw-H1",
  "flatten_rule_version": "flatten-v3",
  "source_schema_version": "orders-json-v2",
  "evaluation_as_of": "2026-12-10T00:00:00Z",
  "parent_expected": 6,
  "parent_captured": 6,
  "known_items_array_parent_count": 3,
  "unknown_items_container_parent_count": 3,
  "known_expected_item_positions": 4,
  "output_emission_rows": 4,
  "distinct_output_item_positions": 3,
  "missing_output_positions": 1,
  "duplicated_source_position_keys": 1,
  "extra_duplicate_rows": 1,
  "unexpected_output_positions": 0,
  "invalid_item_source_positions": 1,
  "confirmed_transform_loss": true,
  "confirmed_transform_duplication": true,
  "release_decision": "BLOCKED_MANDATORY",
  "blocking_reasons": [
    "MISSING_ITEM_POSITION_IN_OUTPUT",
    "DUPLICATE_SOURCE_POSITION_EMISSION",
    "INVALID_ITEM_NODE",
    "UNKNOWN_ITEMS_CONTAINER"
  ],
  "lineage_artifact_ref": "restricted:evidence/H1/item-position-audit-v1",
  "decision_artifact_ref": "restricted:evidence/H1/decision-v1"
}
```

**Mọi số ở JSON là fixture minh họa**, không phải một attestation thực. `output_emission_rows=4` nhưng `distinct_output_item_positions=3`; đếm số output rows sẽ che cả missing và duplicate. `known_expected_item_positions=4` chỉ áp cho những container đã xác minh kiểu array, trong khi 3 parent còn unknown. Nếu artifact thực dùng SHA-256, phải ghi **raw object version, expected digest có thẩm quyền, representation/algorithm, artifact digest, quyền và thời hạn giữ**; không chỉ có tên `lineage_artifact_ref`.

### 19.2. Các metric nên hiển thị song song

| Metric | Grain/đơn vị | Ý nghĩa |
| --- | --- | --- |
| `expected_parent_version_n` | Parent versions | Nguồn kỳ vọng độc lập |
| `captured_parent_version_n` | Parent versions | Số cha thực sự nhận |
| `missing_parent_version_n` | Parent versions | Thiếu trước bước parse/flatten |
| `array_container_valid_pct` | Parents/containers | Tỷ lệ containers có type đúng |
| `array_container_missing_n` | Containers | Field không tồn tại |
| `array_container_explicit_null_n` | Containers | Có field nhưng JSON null |
| `wrong_container_type_n` | Containers | Object/scalar thay vì array |
| `known_expected_child_position_n` | Source positions | Tổng lengths của arrays có type hợp lệ |
| `materialized_distinct_child_position_n` | Source positions | Bao nhiêu source positions có output đúng grain |
| `missing_child_position_n` | Source positions | Source position chưa materialize/không có disposition |
| `duplicate_emission_source_position_n` | Source-position keys | Những keys xuất hiện >1 lần |
| `extra_duplicate_emission_row_n` | Output rows | Tổng `count-1` trên các duplicate keys |
| `unexpected_child_position_n` | Output keys | Vị trí output không tồn tại trong source snapshot |
| `invalid_child_node_n` | Positions | Node null/scalar/sai schema |
| `valid_business_child_n` | Positions | Qua required business validity rules |
| `child_lineage_coverage_pct` | Output rows | Có source path/version/raw ref được xác minh |
| `parent_to_child_reconstruction_n` | Parents | Parent có thể tái dựng chính xác dưới retention |
| `aggregate_delta_by_currency` | Currency minor units | Chênh quantity/amount đúng grain, không fan-out |
| `fanout_factor_by_transform` | Output rows per source position | Phát hiện join nhân bội |
| `schema_version_distribution` | Source documents | Tránh trộn V1/V2/V3 cùng semantics |
| `late_source_version_n` | Corrected versions | Tính kịp thời và revision risk |
| `flatten_evaluation_error_n` | Attempts/runs | Hạ tầng/parser resource errors, không đồng nghĩa data invalid |
| `quarantined_child_position_n` | Positions | Có disposition lỗi và evidence |
| `unaccounted_source_position_n` | Positions | Rủi ro mất mát không dấu vết |
| `release_without_required_reconciliation_n` | Releases | Sự cố chất lượng nghiêm trọng |

### 19.3. Phân biệt số tìm thấy và denominator

```text
Known items array parents:         3 / 6 parents
Source positions from known arrays: 4
Valid item source positions:        3 / 4
Distinct output positions:          3 / 4
Output emission rows:               4
Missing positions:                  1
Duplicated source position keys:    1
Parents with unknown items count:   3 / 6
```

Các tỷ lệ trong ví dụ:

- **Parent capture coverage:** `6/6=100%`, nếu manifest nguồn đúng.
- **Container type-known coverage:** `3/6=50%`.
- **Validity trên known item positions:** `3/4=75%`.
- **Position materialization coverage:** `3/4=75%` **trên known positions**.
- **Naive emission count coverage:** `4/4=100%` — **sai phương pháp nếu dùng để kết luận**.

**Không suy rằng “toàn bộ dữ liệu đạt 75% chất lượng”.** Đây là các chiều/phạm vi đo khác nhau. Chỉ số 75% validity trên known positions **không bao gồm** những parent mà mảng không thể kiểm, và phép tính đó không nói accuracy hoặc timeliness.

### 19.4. Alert theo mức độ rủi ro

| Tín hiệu | Hành động và owner |
| --- | --- |
| Source manifest parent missing | Upstream producer/ingest owner; kiểm source ledger |
| `items_state` chuyển từ ARRAY sang WRONG_TYPE sau deploy | Schema owner; chặn phiên bản chưa duyệt |
| Tỷ lệ `MISSING_ATTRIBUTE` tăng | Producer mapping/contract review |
| `expected_positions=4, distinct_emissions=3` | Flatten engine owner; điều tra filter/drop |
| Một source path có hai output rows | Transform/idempotency incident |
| Staged SUM(quantity) tăng nhưng source valid qty không đổi | Fan-out/join grain alert |
| Source `discounts` null nhưng metric discount báo 0 | Contract/null semantics incident |
| Parser drop malformed JSON before raw ledger | Ingestion audit failure |
| Nested branch có độ dài đột ngột 100.000 | Resource/shape anomaly review, bounded processing |
| Source order version đổi nhưng run_id giữ nguyên | Snapshot/version governance incident |
| Parent capture 100% nhưng invalid item positions cao | Source data validity; không bù bằng capture coverage |
| DQ view PASS nhưng missing-source anti-join có rows | Release gate/audit consistency incident |
| Một transform dùng `SELECT DISTINCT sku` để sửa duplicate | Data loss risk; review implementation |
| Audit artifact/lineage không truy hồi | Evidence service/retention owner |

Nhóm alert theo `run_id,batch_id,source_system,rule_id,reason_code,source_schema_version`. Một alert chung “10.000 bad items” không thay thế danh sách **source version + path + evidence refs** khi cần sửa.

## 20. Runbook: điều tra khi số item giảm hoặc tăng sau flatten

### Bước 1 — Xác định scope và grain

Ghi `run_id, source manifest, cutoff, schema, rule version, parent IDs và target table grain`. Xác định con số bị chênh là:

- Parent documents?
- Item **array positions**?
- Valid business item rows?
- Discount positions?
- Shipments?
- Joined presentation rows?
- Distinct business SKUs?
- Processing attempts?

Nếu hai hệ so **số SKU duy nhất** với **số item positions**, chênh lệch có thể hợp lệ về ngữ nghĩa chứ không phải mất dữ liệu. Ngược lại, một phép `COUNT(DISTINCT order_id)` không thể phát hiện duplication ở item grain.

### Bước 2 — Đối soát nguồn trước

1. Confirm finalized source manifest có authority/version.
2. Anti-join expected parent IDs/versions với raw captured.
3. Kiểm duplicate source envelope/retries và raw object versions.
4. So raw bytes/parser result nếu có bằng chứng parser có thể drop malformed records.
5. Kiểm file/partition/day/tenant bất thường: mất cả nguồn sẽ không có child path để phát hiện nếu chỉ xem bảng output.

Nếu thiếu parent ngay trước flatten, **không đổ lỗi cho item expansion** khi chưa điều tra producer/ingestion.

### Bước 3 — Đọc cấu trúc gốc, không tự sửa null

```text
items array nonempty / empty / missing / JSON null / wrong type
discounts for each item
shipments at parent level
scalar validity / parse failures
raw schema version and path format version
```

Các parent O-102, O-103, O-105 cần các reason khác nhau. Không chỉ đưa tất cả vào một nhóm `"items=0"`.

### Bước 4 — Reconcile source positions

Chạy:

1. Expected parent vs captured parent anti-join.
2. Container profile/expected positions.
3. Expected position vs output anti-join.
4. Output duplicate source position `HAVING COUNT(*)>1`.
5. Output unexpected position anti-join.
6. Field extraction validity và content fidelity so raw node/version.
7. Nested discount and sibling shipment cardinality riêng.
8. Business aggregate **trước** cross-grain joins.

Với H1, cần thấy **O-104/items[1] missing trong staging** và **O-100/items[0] phát hai lần**. Đừng chỉ chạy `COUNT(*)` rồi đóng incident vì `4=4`.

### Bước 5 — Phân biệt nguyên nhân gốc

```text
Finding: MISSING_ITEM_POSITION_IN_OUTPUT
Hypothesis A: filter WHERE sku IS NOT NULL
Hypothesis B: malformed element silently skipped
Hypothesis C: transaction failed on one child row

Finding: DUPLICATE_SOURCE_POSITION_EMISSION
Hypothesis A: retry after ack lost
Hypothesis B: item × shipment join fan-out
Hypothesis C: sink idempotency key missing version
```

Lấy **SQL plan/transform build, source path, attempts/checkpoints, staging rows và logs đã sanitize** để xác nhận. **Reason code phát hiện không tự là root cause**.

### Bước 6 — Sửa có kiểm soát và đối soát lại

- Nếu lỗi raw, producer gửi correction/version mới hoặc signed manifest correction.
- Nếu lỗi transform, sửa mapping/SQL/Java **với rule version mới**, tạo run mới trên **raw snapshot cố định** để đo khác biệt.
- Nếu lỗi retry, sửa idempotency/commit ordering và ghi conflict/replay evidence.
- Nếu lỗi nested join, tách bảng theo grain hoặc pre-aggregate, thêm tests regression.
- Nếu dữ liệu business invalid, giữ source position + quarantine disposition và policy publish rõ.
- Đối soát lại parent/positions/nested children, numeric totals, uniqueness, schema, timeliness và downstream impacted datasets.

Không tự overwrite run H1 đang FINALIZED. Tạo H2/R2 có `supersedes_run_id` và so **cùng source + rule** hoặc làm rõ cái gì đã thay đổi; thông báo consumers nếu previous release cần correction/retraction.

### Bước 7 — Hậu kiểm

Ghi **tác động chính xác theo grain**: số parent mất, vị trí con bị thiếu, số output rows nhân thừa, tổng quantity/amount bị sai, business users bị ảnh hưởng và thời điểm bắt đầu/kết thúc. Đặt regression test cho shape gây lỗi, không chỉ cho trường hợp `items` luôn nonempty.

## 21. Bảo mật, provenance và khả năng tái hiện

### 21.1. Nguồn chưa kiểm có thể chứa PII

Không log nguyên cây JSON hoặc một serialized row lỗi vào alert:

```java
// Anti-pattern:
// log.error("Invalid nested JSON: " + completeRawPayload);
// metrics.tag("customer_email", rawEmail);
```

Thay bằng:

```json
{
  "run_id": "H1",
  "source_order_ref": "restricted:raw/H1/O-104/V1",
  "source_json_path": "$.items[1]",
  "rule_id": "DQ.HIER.ITEM_NODE_VALID",
  "reason_code": "INVALID_ELEMENT_TYPE",
  "affected_source_position_n": 1,
  "evidence_ref": "restricted:findings/H1/F-ITEM-O-104-1"
}
```

Path có thể tự chứa **tên key nhạy cảm** trong dữ liệu tùy hệ; source ref và record ID cũng có thể mang định danh nội bộ. Dashboard rộng chỉ cần counts/reason codes và refs đã được cấp quyền; truy raw phải qua **RBAC/ABAC, audit logs và retention**.

### 21.2. Bằng chứng integrity đúng representation

```text
source raw bytes + immutable object version
    -> raw SHA-256 from authorized manifest
    -> parser build and JSON tokenization policy
    -> normalized JSON tree + canonicalization version
    -> source-position ledger with path
    -> flattened outputs + evidence fingerprints
    -> expected-vs-output reconciliation
    -> release decision
```

**Một SHA-256 tự tính không chứng minh nội dung đúng nghiệp vụ hoặc người tạo hợp pháp.** Digest phải được gắn với **source authority, snapshot, representation và signature/attestation nếu cần**. Parser từ raw JSON tới JSONB có thể canonicalize/làm mất những đặc điểm byte-level; đối chiếu hai hash chỉ hợp lệ khi **hai bên hash cùng representation**.

### 21.3. Điều kiện tái hiện

Muốn chạy lại H1 phải có:

```text
source manifest and expected parent identities
immutable raw files/versions and allowed access
parser/normalizer build + schema versions
flatten SQL/Java build and rule versions
reference tables and applicable policies as-of
array position/path semantics
run ID, cutoff and source ledger
output staging/final dispositions + findings/artifacts
```

Khi raw đã hết retention hợp lệ, chỉ có thể giải thích một phần bằng evidence aggregate còn lại. Phải ghi **`REPLAY_LIMITED/EVIDENCE_EXPIRED`**, không hứa chạy lại chính xác hoặc khôi phục dữ liệu phải xóa trái chính sách.

### 21.4. Tách quyền sửa rule khỏi quyền phát hành

Nếu operator có thể bật `filter_invalid_items=true`, sửa denominator và publish ngay mà không có policy review, dashboard dễ tăng lên “100% hợp lệ” một cách giả tạo. Cần phân quyền:

- **Source producer:** có quyền phát hành/correct raw theo phiên bản.
- **Data engineer:** triển khai transform có CI/tests, không sửa ngầm rule đã phê duyệt.
- **Data steward:** xem findings và đề xuất xử lý.
- **Policy owner:** duyệt grain/null semantics/mandatory gates.
- **Release approver:** xác nhận data product đạt conditions hoặc provisional scope.
- **Auditor:** truy lịch sử theo quyền và mục đích, không có quyền sửa evidence.

## 22. PostgreSQL: tổng hợp quyết định chất lượng theo bằng chứng

Một bảng metric có `parent_coverage=100%` và `emission_count=expected_position_count` có thể rất đẹp, nhưng nếu container sai kiểu hoặc một source position bị nhân đôi thì **không đủ điều kiện**. Ta cần so **các bằng chứng độc lập** và đưa ra kết quả chặn rõ ràng.

### 22.1. Quyết định cấp run với các hard gates về cấu trúc

```sql
WITH parent_capture AS (
    SELECT
        COUNT(*) AS expected_parent_n,
        COUNT(*) FILTER (
            WHERE r.source_order_id IS NULL
        ) AS missing_parent_n
    FROM dq_hier_expected_parents AS e
    LEFT JOIN dq_hier_raw_documents AS r
      ON r.run_id = e.run_id
     AND r.source_order_id = e.source_order_id
     AND r.source_version_id = e.source_version_id
    WHERE e.run_id = 'H1'
),
container_quality AS (
    SELECT
        COUNT(*) FILTER (
            WHERE expected_item_positions IS NULL
        ) AS unknown_item_container_parent_n
    FROM dq_hier_container_profile
    WHERE run_id = 'H1'
),
item_quality AS (
    SELECT
        COUNT(*) AS known_item_position_n,
        COUNT(*) FILTER (
            WHERE item_state <> 'VALID'
        ) AS invalid_item_position_n
    FROM dq_hier_item_validated
    WHERE run_id = 'H1'
),
missing_positions AS (
    SELECT COUNT(*) AS missing_item_position_n
    FROM dq_hier_item_positions AS s
    LEFT JOIN dq_hier_item_emissions AS o
      ON o.run_id = s.run_id
     AND o.source_order_id = s.source_order_id
     AND o.source_version_id = s.source_version_id
     AND o.item_pos_0 = s.item_pos_0
    WHERE s.run_id = 'H1'
      AND o.emission_id IS NULL
),
duplicate_positions AS (
    SELECT COUNT(*) AS duplicate_source_position_n
    FROM (
        SELECT
            run_id, source_order_id,
            source_version_id, item_pos_0
        FROM dq_hier_item_emissions
        WHERE run_id = 'H1'
        GROUP BY
            run_id, source_order_id,
            source_version_id, item_pos_0
        HAVING COUNT(*) > 1
    ) AS d
),
unexpected_positions AS (
    SELECT COUNT(*) AS unexpected_item_position_n
    FROM dq_hier_item_emissions AS o
    LEFT JOIN dq_hier_item_positions AS s
      ON s.run_id = o.run_id
     AND s.source_order_id = o.source_order_id
     AND s.source_version_id = o.source_version_id
     AND s.item_pos_0 = o.item_pos_0
    WHERE o.run_id = 'H1'
      AND s.item_pos_0 IS NULL
)
SELECT
    r.run_id,
    p.expected_parent_n, p.missing_parent_n,
    c.unknown_item_container_parent_n,
    i.known_item_position_n,
    i.invalid_item_position_n,
    m.missing_item_position_n,
    d.duplicate_source_position_n,
    u.unexpected_item_position_n,
    CASE
        WHEN p.missing_parent_n > 0
          OR c.unknown_item_container_parent_n > 0
          OR i.invalid_item_position_n > 0
          OR m.missing_item_position_n > 0
          OR d.duplicate_source_position_n > 0
          OR u.unexpected_item_position_n > 0
            THEN 'BLOCKED_MANDATORY'
        WHEN p.expected_parent_n = 0
          OR r.source_manifest_state <> 'FINALIZED'
          OR r.run_state <> 'FINALIZED'
            THEN 'INDETERMINATE_CONTEXT_NOT_READY'
        ELSE 'STRUCTURE_GATES_PASSED_PENDING_OTHER_DQ'
    END AS structure_decision
FROM dq_hier_runs AS r
CROSS JOIN parent_capture AS p
CROSS JOIN container_quality AS c
CROSS JOIN item_quality AS i
CROSS JOIN missing_positions AS m
CROSS JOIN duplicate_positions AS d
CROSS JOIN unexpected_positions AS u
WHERE r.run_id = 'H1';
```

**Kỳ vọng fixture:** `expected_parent_n=6`, `missing_parent_n=0`, `unknown_item_container_parent_n=3`, `known_item_position_n=4`, `invalid_item_position_n=1`, `missing_item_position_n=1`, `duplicate_source_position_n=1`, `unexpected_item_position_n=0`; kết luận **`BLOCKED_MANDATORY`**.

**Giới hạn quan trọng:** Query đang dùng **policy giả định**: mọi parent phải có `items` array hợp lệ, mọi vị trí item phải là object business hợp lệ, và phải được materialize đúng một lần. Một tổ chức có thể cho phép invalid items bị quarantine nhưng vẫn công bố phần hợp lệ có nhãn/scope; khi đó policy và metrics phải định nghĩa riêng **dispositions vs published valid-items**. Không dùng query này làm quyết định final chung vì còn thiếu hard gates về **discount/shipments, schema/field fidelity, identity/currency/timeliness, artifact verification, quyền và approval**. Nhánh không có lỗi cố ý trả **`STRUCTURE_GATES_PASSED_PENDING_OTHER_DQ`**.

### 22.2. Một phép đối soát tốt phải không thể “tự đạt”

Sai:

```sql
SELECT
    COUNT(*) AS expected_items,
    COUNT(*) AS actual_items
FROM already_flattened_items;
```

Hai cột lấy **cùng bảng output** nên luôn bằng nhau. Đúng:

```text
Expected parents <- signed source manifest/source ledger
Expected child positions <- raw immutable snapshot (array lengths)
Actual emitted positions <- transform staging/target and attempts
Actual values <- parsed/materialized rows and raw field provenance
Final disposition <- policy + expected rule evidence coverage
```

Đây là **đối soát độc lập theo nguồn có thẩm quyền**, không phải tự lấy output làm chuẩn.

### 22.3. Một release decision cần lưu cả các lý do chưa biết

Giả sử một run có:

```text
confirmed duplicate position = 1
confirmed missing position = 1
unknown parent array cardinality = 3
confirmed invalid element = 1
```

Hệ thống có thể trả `BLOCKED_MANDATORY` do hai lỗi transform đã xác minh, đồng thời **vẫn giữ ba unknown parents** và invalid node. Không xóa các reason codes khác chỉ vì đã có một hard gate FAIL. Nếu run chỉ có unknown và chưa có FAIL, kết luận phù hợp là **INDETERMINATE**, không PASS hoặc tự coi `unknown=0`.

## 23. Áp dụng với XML, Avro, Protobuf và nested Parquet

**Vấn đề cốt lõi không riêng JSON.** Nhiều định dạng có cây, repeated fields, maps, nullability và evolution rules. Cần giữ đúng cardinality/grain/lineage theo **ngữ nghĩa định dạng nguồn**, không copy máy móc syntax `jsonb_array_elements`.

| Định dạng | Vị trí có thể bị mất/nhân bản | Control thích hợp |
| --- | --- | --- |
| **XML** | Repeated elements, namespace, attributes vs element text, empty element, mixed content | Namespace-aware parser, XPath/source position, exact element count, raw refs |
| **Avro** | Arrays/maps/unions, nullable union branches, schema writer–reader evolution | Writer/reader schema IDs, array ordinals, union branch, compatibility evidence |
| **Protobuf** | Repeated fields, `oneof`, proto presence semantics, map fields | Descriptor/version, field presence policy, repeated index/key, unknown-field handling |
| **Parquet nested** | LIST/MAP groups, definition/repetition levels, row-group filtering, null vs empty arrays | Physical schema/version, row/element counts, full/partial scan evidence |
| **Document databases** | Embedded documents, arrays, change streams, upserts | Document revision, source key, positional lineage, CDC operation semantics |
| **Graph/tree exports** | Nodes có nhiều cha, cycles hoặc shared references | Graph identity, explicit edge list, cycle policy; không giả định cây đơn |

### 23.1. XML: một element rỗng không đồng nghĩa element vắng mặt

```xml
<order id="O-300">
  <items/>
</order>
```

Đây là **element `items` hiện diện nhưng rỗng**; khác với không có `<items>`. Tuy nhiên, một XML schema có thể quy định `<items/>` nghĩa **container có 0 children**, hoặc một XML mapper lại coi là empty string. Phải lưu **schema/namespace/version và parser policy** để tránh mất khác biệt khi convert sang JSON rồi flatten.

### 23.2. Avro/Protobuf: presence và giá trị mặc định

Một trường không xuất hiện có thể được reader trả **default value** theo schema. Nếu mapper chỉ thấy `0` hoặc `[]` sau deserialize, nó có thể không biết trường đó **thật sự được gửi** hay **được điền mặc định**. Cần hiểu **presence semantics**, union/oneof branches và schema versions; không tự đánh giá field completeness chỉ từ object đã default.

### 23.3. Parquet nested: đếm rows không đếm elements

Một Parquet file có 100 **parent rows** nhưng mỗi row có arrays dài khác nhau. `row_count=100` từ metadata **không chứng minh 100 item positions**. Với LIST/MAP, cần xác minh definition/repetition levels, null/empty handling và đúng **physical/logical schema**. Kiểm footer thành công không chắc mọi pages/row groups đều đọc được; nên đánh rõ mức **full parse vs sampled/metadata-only**.

### 23.4. Không phải mọi cấu trúc lồng là cây thực

Một đồ thị có shared nodes:

```text
Parent A -> Node X
Parent B -> Node X
```

Nếu trải mỗi path thành một row, Node X xuất hiện **hai lần theo edge/path grain**, nhưng chỉ là **một entity theo node identity**. Cả hai cách đếm có thể đúng nếu định nghĩa grain; sai lầm là tuyên “X bị nhân bản” mà không biết đang đếm **edges** hay **distinct nodes**. Với cycles cần guard depth/visited set theo hợp đồng; không expand vô hạn.

## 24. Bộ kiểm thử để bắt mất dữ liệu và nhân bản khi flatten

Các kiểm thử nên chạy ở **raw capture/parser**, **flatten staging**, **final target**, **reconciliation** và **release policy**. Không chỉ kiểm một truy vấn `COUNT(*)` trên bảng cuối.

| ID | Tình huống | Kết quả/tiêu chí kỳ vọng |
| --- | --- | --- |
| T01 | Manifest có 6 parent, capture đủ 6 | Parent coverage=6/6, nhưng chưa kết luận child quality |
| T02 | Manifest có 6 parent, raw chỉ capture 5 | Expected-parent anti-join phát hiện source version bị thiếu |
| T03 | Raw có parent ngoài manifest | Unexpected source parent được cảnh báo, không sửa mẫu số tự động |
| T04 | Parent có `items=[]` | Giữ parent; known item positions=0 |
| T05 | Parent có `items=null` | EXPLICIT_JSON_NULL, không ghi “0 item hợp lệ” |
| T06 | Parent thiếu `items` | MISSING_ATTRIBUTE, khác JSON null |
| T07 | Parent có `items={}` | WRONG_TYPE, không coi là một item hoặc mảng rỗng |
| T08 | Parent có `items:[null]` | Một source position, node INVALID_ELEMENT_TYPE |
| T09 | Parent có `items:[42]` | Một source position, node invalid, không tự lọc |
| T10 | Parent có `items:[{}]` | Một position, các field required thiếu có findings |
| T11 | Mảng có item A ở pos0, B ở pos1 | Position ids 0/1; SQL WITH ORDINALITY trừ 1 |
| T12 | Source có hai item cùng SKU | Hai source positions hợp lệ, không `DISTINCT sku` |
| T13 | Field `quantity="2"` khi contract chỉ cho JSON number | INVALID_QUANTITY, không silently cast text |
| T14 | Quantity=2.5 hoặc -1, contract positive integer | INVALID_QUANTITY |
| T15 | Minor-unit amount quá range của kiểu integer | Parse/check không overflow; finding hoặc resource-safe error |
| T16 | Item có discount array rỗng | Expected discount positions=0, giữ item |
| T17 | Item `discounts=null` | Distinct state; N/A chỉ khi contract cho phép |
| T18 | Item không phải object nhưng có array position | Giữ item position; nested discount container không tự thành [] |
| T19 | Mảng discounts có JSON null element | Giữ discount position và invalid finding |
| T20 | Discounts có 2 positions thuộc item A | Hai discount rows gắn đúng item_pos A |
| T21 | Hai sibling arrays items=2, shipments=2 | Nếu join parent-only có thể fan-out 4 rows, không là 4 items |
| T22 | Item A có 2 discounts, B có 0, shipments=2 | LEFT JOIN ba nhánh tạo 6 rows, cảnh báo fan-out |
| T23 | Sum quantity O-100 trên source item grain | 3, không phải 10 |
| T24 | Sum discounts O-100 trên discount grain | 150, không phải 300 |
| T25 | Gross/discount/net O-100 | 4000/150/3850 minor units theo contract giả định |
| T26 | Join aggregate riêng items/discounts/shipments | Một row per order, không nhân bội |
| T27 | Staging mất O-104/items[1] | Anti-join expected→output trả đúng path |
| T28 | Staging phát lặp O-100/items[0] | `HAVING COUNT(*)>1` phát hiện 2 attempts |
| T29 | Một missing+duplicate làm rows output=expected=4 | Totals-only test không đủ; set-based reconciliation FAIL |
| T30 | Output có source pos9 khi source chỉ có pos0..1 | Anti-join output→expected báo unexpected |
| T31 | Output có pos0 đúng nhưng SKU trích sai | Content fidelity check FAIL, position coverage vẫn có thể PASS |
| T32 | Source pos0 được tạo hai output rows khác quantity | Conflict và comparison; không silent dedup |
| T33 | Retry cùng run/source pos với identical content | Idempotent replay; không nhân findings/final rows |
| T34 | Retry cùng key nhưng SHA256/fingerprint khác | CONFLICTING_TRANSFORM_RESULT |
| T35 | `DISTINCT sku` xóa hai item thật giống SKU | Test xác nhận mất source positions |
| T36 | Parent missing nhưng tất cả remaining items đã materialize | Parent capture FAIL, không báo end-to-end 100% |
| T37 | Có 3 parents item-container unknown và 4 known positions | Tách unknown parent count; không ép 3 parents thành zero positions |
| T38 | `expected_positions=0` từ array rỗng hợp lệ | Position coverage N/A theo policy, không tự 100% |
| T39 | `expected_positions=NULL` do items missing | INDETERMINATE/INVALID, khác valid empty |
| T40 | Một item có hai findings cùng source path | Count findings khác count distinct affected positions |
| T41 | Cùng source event version đến 3 attempts | Source record count không nhân ba |
| T42 | Raw JSON có duplicate object keys | Parser/raw policy phát hiện trước JSONB canonicalization |
| T43 | JSON object map có key `line/a` | JSON Pointer escape `line~1a` |
| T44 | JSON object map có key `line~b` | JSON Pointer escape `line~0b` |
| T45 | Array reorder V1→V2, business line IDs ổn định | Không so ordinal xuyên versions như stable business ID |
| T46 | Nested departments→teams→members nhiều nhánh | Khóa leaf gồm toàn ancestry, không chỉ member_pos |
| T47 | Một document có mảng cực lớn | Resource limits + evidence/controlled abort, không OOM |
| T48 | JSON payload hợp lệ nhưng schema V3 đổi items sang map | Version-aware mapping, không chạy rule array V2 |
| T49 | CDC event PATCH chỉ cập nhật item L2 | Không coi patch là full snapshot thiếu items khác |
| T50 | Late correction thêm item sau cutoff | Run/source snapshot mới, giữ original timeliness evidence |
| T51 | CDC tombstone xóa parent | Retract/close children theo versioned policy |
| T52 | V2 đến trước V1 | Source sequence/ordering ngăn latest lùi sai |
| T53 | XML `<items/>` so với element vắng mặt | Parser/schema phân biệt presence/empty |
| T54 | Protobuf default 0 khi field không present | Presence semantics đúng descriptor/version |
| T55 | Parquet parent rows=100, nested arrays có nhiều positions | Không dùng 100 như số child rows |
| T56 | Một graph node X có hai edges từ hai parents | Distinct node vs edge/path grain đo đúng |
| T57 | Output artifact không truy hồi hoặc hết retention | INCOMPLETE_EVIDENCE/REPLAY_LIMITED, không PASS giả |
| T58 | Raw contains PII trong invalid nested node | Alerts sanitize, raw refs có ACL/retention |
| T59 | Run FINALIZED rồi xuất hiện correction | Run mới có supersession; không overwrite lịch sử |
| T60 | All structure gates PASS nhưng business accuracy chưa chạy | `STRUCTURE_GATES_PASSED_PENDING_OTHER_DQ`, chưa publish final |

### 24.1. Kiểm thử SQL và Java trên cùng fixture

Để bảo đảm hai cách triển khai tương ứng, dùng cùng **approved source document versions** và quy tắc:

1. Cùng `run_id=H1`, sáu parent envelopes, schema `orders-json-v2` và cutoff.
2. Cùng phân loại container `items`: **2 NONEMPTY, 1 EMPTY, 1 MISSING, 1 JSON_NULL, 1 WRONG_TYPE**.
3. Cùng 4 item source positions: O-100/0, O-100/1, O-104/0, O-104/1.
4. Cùng 3 valid item business nodes, 1 null invalid node.
5. Cùng 2 discount positions, 3 shipment positions, hai nhánh tách biệt.
6. Cùng extraction contract: SKU string nonblank; quantity positive integer; price minor units integer nonnegative.
7. Cùng lỗi staging: 4 emission rows, 3 distinct source positions, 1 missing, 1 duplicate key, 1 extra duplicate row, 0 unexpected.
8. Cùng cách đếm valid quantity trên **source item grain** thay vì fan-out presentation.
9. Cùng rule versions, source path format và provenance; khác biệt xử lý JSON number/Unicode/NULL phải được báo, không chọn engine báo ít lỗi hơn.
10. Nếu SQL view và Java flattener không khớp, tạo `PARSER_OR_FLATTEN_PARITY_MISMATCH` với paths/versions/evidence trước khi publish.

**Giới hạn thực hành:** Java demo dùng Map/List được xây tay, còn SQL fixture là JSONB. Chúng minh họa logic tương đương **sau parse**, không chứng minh hai parser tiêu thụ raw JSON bytes tương đương. Muốn test byte-level parser parity, cần raw fixture và parser/decoder chuyên dụng được kiểm thử theo chính sách source format.

### 24.2. Property-based và mutation tests

Một bộ test mạnh có thể sinh tự động:

- Random mảng có độ dài 0…N, null entries, wrong types và field omissions.
- Nhiều tầng và sibling arrays với cardinality độc lập.
- Reorder elements nhưng giữ raw version; thay business IDs giữa versions.
- Duplicate delivery attempts và conflict payload theo cùng key.
- Output được cố tình **drop một position**, **duplicate một position**, **swap hai values**, **add phantom position**.
- Source correction làm đổi array length và element order giữa hai runs.

Các **properties** cần giữ:

```text
For each source array with valid type:
  number of enumerated source positions
  == array length (including null/invalid entries).

For each settled position output:
  source parent version/path exists,
  and exactly one final disposition is recorded.

For each invalid/unparsed position:
  source identity and reason evidence survive.

For separate sibling arrays:
  per-grain totals do not change merely because
  another sibling array gets more elements.

For retry of same source position:
  logical outcome is idempotent or conflict is raised;
  no silent extra business rows.
```

Một mutation test quan trọng: **thêm một shipment mới vào O-100, giữ items không đổi**. `item_position_n`, `SUM(item.quantity)` và `SUM(discount.amount)` **phải giữ nguyên**. Nếu thay đổi, downstream đang tính aggregates ở **sai grain** hoặc join nhân bội.

## 25. Bài tập thực hành

### 25.1. Bài toán A — đọc đúng source và denominator

Với fixture PostgreSQL `H1` (O-100…O-105) và policy `items` bắt buộc là array:

1. Có bao nhiêu parent versions kỳ vọng và đã capture? Parent capture coverage bằng bao nhiêu?
2. Những parent nào có `items` là ARRAY_NONEMPTY, ARRAY_EMPTY, EXPLICIT_JSON_NULL, MISSING_ATTRIBUTE, WRONG_TYPE?
3. Tổng số **known item positions** là bao nhiêu? Vì sao không phải số parent?
4. Có bao nhiêu item positions hợp lệ ở grain business item? Còn vị trí nào invalid, với source path nào?
5. Tính **known-container parent coverage**, **valid item position percentage** và **unknown-container parent count**.
6. Nếu O-101 có `items=[]`, đó có nghĩa đơn hàng được phép không có item hay chỉ có nghĩa schema của `items` đúng?
7. Tại sao O-102 `items=null` và O-103 không có field `items` phải được tách thành hai states, dù `->>` có thể trả SQL NULL cho cả hai?
8. Với O-105 `items` là object, có thể “tự sửa” bằng cách gói object thành mảng một phần tử không? Khi nào một conversion như vậy được phép?

### 25.2. Bài toán B — chống fan-out bằng SQL

Với O-100 có 2 items (A quantity2, B quantity1), A có 2 discounts (100,50) và order có 2 shipments:

9. Nếu LEFT JOIN items→discounts và shipments theo parent, vì sao có 6 rows?
10. `SUM(quantity)` trên bảng join đó bằng bao nhiêu và giá trị đúng ở item grain là bao nhiêu?
11. `SUM(discount.amount_minor)` trên bảng join đó bằng bao nhiêu và tổng discount đúng là bao nhiêu?
12. Gross item amount và net theo hợp đồng giảm giá chỉ áp một lần bằng bao nhiêu minor units?
13. Viết SQL tính quantity đúng ở item grain, không join shipments/discounts vào trước.
14. Viết SQL tách shipments thành bảng/CTE tổng hợp riêng theo parent rồi join số lượng vào item aggregates.
15. Nếu thêm shipment S-3 vào O-100, quantity và total discount đúng có thay đổi không? Nếu report đổi, nguyên nhân có thể là gì?
16. Nếu SKU A xuất hiện ở hai item positions khác nhau, có được dùng `SELECT DISTINCT sku` để sửa vấn đề nhân bản không?

### 25.3. Bài toán C — staging mất một, nhân đôi một

Bảng `dq_hier_item_emissions` cố ý có bốn rows nhưng chỉ ba distinct source positions:

17. Nêu các source positions có trong raw và các positions có trong staging.
18. Vì sao `COUNT(*)` ở source và staging đều bằng 4 mà vẫn có lỗi?
19. Vị trí nguồn nào bị mất? Viết query expected positions LEFT JOIN staging để lấy nó.
20. Vị trí nào bị phát lặp? Viết query `GROUP BY ... HAVING COUNT(*)>1`.
21. Có bao nhiêu emitted rows dư do duplicate, distinct output positions và unexpected positions?
22. Viết query output LEFT JOIN source để phát hiện vị trí “ma”.
23. Nếu output giữ đủ bốn keys nhưng quantity của O-100/pos0 bị đổi từ 2 thành 20, cardinality check có bắt lỗi không? Cần bằng chứng gì khác?
24. Nếu output chỉ giữ những item `item_state='VALID'`, làm sao chứng minh một item invalid không bị mất vô dấu?

### 25.4. Bài toán D — lineage, phiên bản và lifecycle

25. Từ `dq_hier_findings` fixture, có bao nhiêu findings, affected parent versions và transform findings? Vì sao các số khác nhau?
26. Một source item có hai field errors thì có thể tạo hai findings nhưng tính bao nhiêu distinct affected item positions?
27. Xác định khóa nên dùng cho một item source position và một discount source position. Vì sao SKU không đủ làm khóa?
28. Nếu một producer reorder items ở V2, có nên so `item_pos_0` của V1 với V2 như stable entity ID không?
29. Khi JSON object map có key `line/a` và `line~b`, JSON Pointer escape mỗi key thế nào?
30. Nếu raw JSON text có duplicate object keys trước khi cast sang JSONB, hệ thống kiểm soát nên xử lý ở đâu?
31. Nếu một consumer retry cùng source position với cùng content, xử lý như thế nào? Nếu content khác thì sao?
32. Khi source correction làm đổi nội dung cùng đơn hàng sau deadline, bằng chứng run ở deadline cũ có được ghi đè không?

### 25.5. Bài toán E — thiết kế hệ thống chất lượng

33. Một batch có 100 source item positions: 90 valid, 10 invalid đã được quarantine và truy vết đầy đủ. Valid-item output có 90 rows; đây có phải mất dữ liệu không?
34. Một transform có 100 expected positions, 100 output rows, 95 distinct output positions, trong đó 5 positions mất và 5 vị trí khác bị nhân đôi. Những metric nào cho biết đúng sự cố?
35. Một tập parent có toàn `items=[]` đã được xác minh. Bạn hiển thị `PositionCoverage` thế nào khi denominator=0?
36. So sánh `MISSING_ATTRIBUTE`, `EXPLICIT_JSON_NULL` và `ARRAY_EMPTY` về khả năng kết luận “0 item”, có xét hợp đồng/schema.
37. Một CDC event `PATCH` chỉ chứa một item. Vì sao không được suy rằng các items khác bị xóa khỏi full snapshot?
38. Một Protobuf field nhận giá trị mặc định `0` hoặc một XML element rỗng có thể làm nhầm dữ liệu nào? Cần giữ những evidence nào?
39. Một Parquet file có 100 parent rows và repeated field của mỗi parent có độ dài khác nhau. Tại sao `row_count=100` không thể thay `item_position_count`?
40. Thiết kế một evidence JSON tối thiểu cho run flatten H1, gồm parent/position coverage, missing/duplicate findings, nguồn, rule versions, cutoff và quyết định phát hành.

## 26. Đáp án định hướng và giải thích

### 26.1. Bài toán A — câu 1–8

1. Manifest có **6 parent versions kỳ vọng**, raw capture đúng **6**: `parent_capture=6/6=100%`. Con số này chỉ đo **nguồn cha**, không chứng minh cấu trúc items đúng.
2. `ARRAY_NONEMPTY`: O-100 và O-104. `ARRAY_EMPTY`: O-101. `EXPLICIT_JSON_NULL`: O-102. `MISSING_ATTRIBUTE`: O-103. `WRONG_TYPE`: O-105. Phân loại dựa trên `?` và `jsonb_typeof`.
3. **4 known item positions**: O-100 có 2, O-101 có 0, O-104 có 2. Số item positions là tổng số phần tử trong các **mảng hợp lệ**, không phải số đơn hàng.
4. **3 valid item positions**: O-100/pos0 (A), O-100/pos1 (B), O-104/pos0 (C). **1 invalid position**: O-104/`$.items[1]` là JSON null. Không xóa vị trí đó.
5. Known-container parent coverage `3/6=50%`; valid item positions `3/4=75%`; unknown/invalid item-container parents **3**. Các metric phản ánh **phạm vi khác nhau**; không cộng hay gọi chung “quality=75%”.
6. `items=[]` chỉ nói **field có kiểu array và có 0 positions**. Nếu rule business yêu cầu ít nhất một item, đơn vẫn FAIL business rule; schema validity có thể PASS.
7. O-102 có key `items` với giá trị JSON null; O-103 **không có key**. Sự khác biệt quan trọng cho phép cập nhật, defaulting và trách nhiệm producer; dùng `raw_doc ? 'items'` kết hợp `jsonb_typeof`.
8. Không tự gói object thành array trong khi contract yêu cầu array. Chỉ được normalize như vậy nếu có **schema evolution/mapping rule đã phê duyệt**, source version, transformation provenance và cách tính expected positions mới rõ; giữ raw evidence.

### 26.2. Bài toán B — câu 9–16

9. Item A có 2 discounts × 2 shipments = 4 joined rows; B có 0 discounts, LEFT JOIN sinh một placeholder × 2 shipments = 2; tổng **6**. Đây là kết quả của join **khác grain**, không phải 6 items.
10. Tổng sai là `A quantity 2×4+B quantity 1×2=10`. Tổng đúng item grain là `2+1=3`.
11. Hai discounts 100 và 50 bị nhân hai lần vì shipments, tổng joined=**300**, trong khi đúng=**150**.
12. Gross `2×1000+1×2000=4000` minor units. Theo giả định discounts chỉ trừ một lần, net `4000−150=3850` minor units.
13. Chỉ aggregate từ item grain:

```sql
SELECT
    source_order_id,
    SUM(quantity_value) AS total_quantity
FROM dq_hier_item_validated
WHERE run_id = 'H1'
  AND source_order_id = 'O-100'
  AND item_state = 'VALID'
GROUP BY source_order_id;
```

Kỳ vọng `total_quantity=3`.

14. Aggregate shipment riêng trước khi join:

```sql
WITH items AS (
    SELECT run_id, source_order_id, source_version_id,
           SUM(quantity_value) AS total_quantity
    FROM dq_hier_item_validated
    WHERE item_state = 'VALID'
    GROUP BY run_id, source_order_id, source_version_id
),
shipments AS (
    SELECT run_id, source_order_id, source_version_id,
           COUNT(*) AS shipment_count
    FROM dq_hier_shipment_positions
    GROUP BY run_id, source_order_id, source_version_id
)
SELECT
    i.source_order_id,
    i.total_quantity,
    COALESCE(s.shipment_count,0) AS shipment_count
FROM items AS i
LEFT JOIN shipments AS s
  ON s.run_id = i.run_id
 AND s.source_order_id = i.source_order_id
 AND s.source_version_id = i.source_version_id
WHERE i.run_id='H1' AND i.source_order_id='O-100';
```

Kỳ vọng **quantity=3** và **shipment_count=2**; không có fan-out.

15. Nếu thêm S-3 nhưng items và discounts không đổi, **quantity vẫn 3 và discount vẫn 150**. Nếu report thay đổi thì nghi join các mảng anh em hoặc tính `SUM` sau join.
16. Không. Hai item positions có cùng SKU vẫn có thể là **hai dòng hàng thật**. `DISTINCT sku` sẽ làm mất source position; phải dùng parent version + ordinal hoặc business line ID được source chứng minh.

### 26.3. Bài toán C — câu 17–24

17. Raw positions: `O-100/0`, `O-100/1`, `O-104/0`, `O-104/1`. Staging: `O-100/0` **hai lần**, `O-100/1` một lần, `O-104/0` một lần, **không có O-104/1**.
18. Một **duplicate** bù số dòng của một **missing**: số rows vẫn 4. Kiểm cần đối chiếu **tập source-position IDs**, không chỉ tổng dòng.
19. Anti-join:

```sql
SELECT
    s.source_order_id,
    s.item_pos_0,
    s.source_json_path
FROM dq_hier_item_positions AS s
LEFT JOIN dq_hier_item_emissions AS o
  ON o.run_id = s.run_id
 AND o.source_order_id = s.source_order_id
 AND o.source_version_id = s.source_version_id
 AND o.item_pos_0 = s.item_pos_0
WHERE s.run_id='H1'
  AND o.emission_id IS NULL;
```

Kỳ vọng O-104/pos1.

20. Group-by:

```sql
SELECT
    source_order_id, source_version_id,
    item_pos_0, COUNT(*) AS emission_n
FROM dq_hier_item_emissions
WHERE run_id='H1'
GROUP BY source_order_id, source_version_id, item_pos_0
HAVING COUNT(*) > 1;
```

Kỳ vọng O-100/pos0 với `emission_n=2`.

21. **1 extra duplicate row**, **3 distinct output positions**, **0 unexpected positions**. Có **1 duplicated position key**, không nhầm với 2 rows thuộc key đó.
22. Anti-join chiều ngược:

```sql
SELECT
    o.emission_id, o.source_order_id,
    o.source_version_id, o.item_pos_0
FROM dq_hier_item_emissions AS o
LEFT JOIN dq_hier_item_positions AS s
  ON s.run_id = o.run_id
 AND s.source_order_id = o.source_order_id
 AND s.source_version_id = o.source_version_id
 AND s.item_pos_0 = o.item_pos_0
WHERE o.run_id='H1'
  AND s.item_pos_0 IS NULL;
```

Kỳ vọng **0 hàng** trong fixture.

23. Không. Cardinality/set matching vẫn có thể PASS dù values sai. Cần **source-element fidelity**: so quantity/SKU với đúng raw node/path và schema version, hoặc fingerprint trên canonical representation được thẩm quyền kiểm, cộng rule-level findings.
24. Giữ **source positions ledger** cho cả valid/invalid và **quarantine findings** cho invalid positions. Bảng business valid-items có thể chỉ 3 dòng, nhưng ledger cho biết vẫn có 4 source positions và một disposition invalid ở O-104/pos1.

### 26.4. Bài toán D — câu 25–32

25. **6 findings**, **5 affected parent versions** (O-100, O-102, O-103, O-104, O-105), **2 transform findings** (missing O-104/pos1 và duplicate O-100/pos0). O-104 có hơn một finding, nên finding count khác affected parent count.
26. Một source item position bị hai field errors vẫn là **1 distinct affected position**, có thể tạo **2 findings**. Metric phải xác định grain.
27. Item key: `(run_id,parent_source_version,items_array_path,item_pos_0)`. Discount key: item key + `discount_pos_0`. SKU không đủ vì cùng SKU có thể xuất hiện ở nhiều vị trí khác nhau.
28. Không. Ordinal chỉ ổn định trong **cùng source version**; V2 có thể reorder. Dùng line/business ID đã xác thực hoặc mapping có provenance để nối qua versions.
29. `line/a` thành `line~1a`, `line~b` thành `line~0b`. Ví dụ đường dẫn lần lượt `/item_by_id/line~1a`, `/item_by_id/line~0b`.
30. Cần phát hiện và áp chính sách **trước khi parser/JSONB canonicalization làm mất duplicate object keys**. Ghi raw bytes/digest, parser version và reason code; thường reject hoặc review theo contract.
31. Cùng logical key và **identical source/output content fingerprints** có thể là idempotent retry. **Khác payload/outcome/fingerprint** là conflict cần điều tra, không âm thầm `ON CONFLICT DO NOTHING` hoặc overwrite.
32. Không. Giữ run tại deadline cũ với source version/as-of và kết quả, tạo **run/snapshot mới** có liên kết supersession; timeliness SLA lịch sử vẫn tồn tại.

### 26.5. Bài toán E — câu 33–40

33. Không nhất thiết là transform loss nếu **100 distinct source positions đều được accounted**, 90 disposition valid và 10 disposition invalid/quarantined có evidence và policy cho phép chỉ publish valid. Nhưng **100% raw validity** là sai; raw validity=90/100.
34. Cần ít nhất `expected_position_n=100`, `output_row_n=100`, `distinct_output_position_n=95`, `missing_source_position_n=5`, `duplicated_source_position_key_n=5`, `extra_duplicate_emission_rows=5` và `unexpected_position_n`. Nếu chỉ có 100=100 thì bỏ sót.
35. `PositionCoverage=N/A` khi **expected known positions=0 hợp lệ**. Giữ evidence các parents có empty array; không tự hiển thị 100% hoặc FAIL vì chia 0.
36. `MISSING_ATTRIBUTE`: key vắng mặt; `EXPLICIT_JSON_NULL`: key hiện diện với null; `ARRAY_EMPTY`: một mảng có độ dài 0 đã xác minh. Chỉ `ARRAY_EMPTY` chứng minh **0 positions trong array theo source**; hai trạng thái đầu muốn diễn giải N/A/0 phải dựa schema/policy có authority.
37. PATCH là **một thay đổi**, không nhất thiết là snapshot đầy đủ. Cần operation semantics/`base_version`/sequence để hợp nhất đúng hoặc đóng version cũ; không xóa những items vắng mặt trong fragment nếu contract chỉ update một item.
38. **Protobuf:** default 0 có thể được sinh từ absence theo field presence semantics; cần descriptor/version/presence evidence. **XML:** `<items/>` có element hiện diện rỗng, khác element không tồn tại; cần namespace/schema/parser policy và source path.
39. Parquet row count chỉ đếm parent rows; nested LIST có **0,1,n positions mỗi parent** và null/empty levels. Cần definition/repetition semantics, full/partial parse evidence và expected element counts.
40. Một evidence envelope tối thiểu (thay refs giả bằng refs có thẩm quyền khi triển khai):

```json
{
  "run_id": "H1",
  "batch_id": "orders-20261209",
  "source_manifest_ref": "restricted:manifest/orders-20261209-v1",
  "source_manifest_state": "FINALIZED",
  "source_snapshot_ref": "restricted:raw-snapshot/H1",
  "source_schema_version": "orders-json-v2",
  "flatten_rule_version": "flatten-v3",
  "evaluation_as_of": "2026-12-10T00:00:00Z",
  "expected_parents": 6,
  "captured_parents": 6,
  "known_item_array_parents": 3,
  "unknown_item_array_parents": 3,
  "known_expected_item_positions": 4,
  "output_emission_rows": 4,
  "distinct_output_source_positions": 3,
  "missing_output_positions": 1,
  "duplicated_source_position_keys": 1,
  "invalid_source_item_positions": 1,
  "unexpected_output_positions": 0,
  "decision": "BLOCKED_MANDATORY",
  "blocking_reasons": [
    "ITEMS_CONTAINER_NOT_ARRAY",
    "INVALID_ITEM_ELEMENT",
    "MISSING_OUTPUT_SOURCE_POSITION",
    "DUPLICATE_OUTPUT_SOURCE_POSITION"
  ],
  "finding_refs": [
    "restricted:findings/H1/missing-O104-pos1",
    "restricted:findings/H1/duplicate-O100-pos0"
  ],
  "evaluation_evidence_ref": "restricted:reconciliation/H1",
  "publication_allowed": false
}
```

**Lưu ý:** JSON này chứa **metadata mô phỏng**. Trong sản phẩm thật, lưu rõ `source object versions/digests`, parser/normalizer build, rule set expected checks, incident owner, artifact integrity/permissions/retention và decision actor/approval. Chỉ nhìn JSON hoặc một hash tự tạo không đủ chứng minh mọi phần tử nguồn đã được kiểm.

## 27. Checklist triển khai kiểm soát mất/nhân bản khi trải phẳng

- [ ] Xác định **business source, batch/snapshot, parent grain và child grain** trước khi viết transform.
- [ ] Có **authoritative source manifest** và expected parent versions độc lập với raw captured/output.
- [ ] Raw bytes/immutable object version có source ref, schema version, parser contract và as-of.
- [ ] Không lấy JSONB canonical text làm digest raw bytes nếu representation không giống.
- [ ] Phát hiện duplicate JSON object keys theo parser/raw policy **trước khi chúng bị normalize mất**.
- [ ] Ghi đầy đủ `run_id,rule_version,source_version,raw_ref,cutoff` trong bằng chứng.
- [ ] Phân biệt **missing attribute, explicit JSON null, empty array, wrong type, nonempty array**.
- [ ] Không dùng `COALESCE(NULL,0)` để ngầm biến cardinality unknown thành 0 hợp lệ.
- [ ] Với mảng có kiểu hợp lệ, đếm **mọi array positions**, bao gồm phần tử null/sai kiểu.
- [ ] Giữ **0-based ordinal/path trước khi filter/validate**; SQL `WITH ORDINALITY` là 1-based.
- [ ] Không dựa vào thứ tự rows SQL nếu không có `ORDER BY`.
- [ ] Với dynamic keys, escape JSON Pointer/JSONPath đúng và lưu path format/version.
- [ ] Định danh một child bằng **parent source version + full ancestry path/ordinal**, không chỉ SKU.
- [ ] Nếu cần business ID xuyên revisions, xác minh namespace/uniqueness/stability của ID trước.
- [ ] Lưu một **parent evidence row** ngay cả khi child array rỗng hoặc sai cấu trúc.
- [ ] Không dùng inner explode rồi biến mất những parents `items=[]` khỏi báo cáo parent-level.
- [ ] Dùng `CROSS JOIN LATERAL` ở child-grain view và parent-profile riêng; nếu `LEFT JOIN LATERAL`, nhận biết placeholder.
- [ ] Giữ các bảng **items, nested discounts, sibling shipments** ở grain riêng.
- [ ] Không SUM quantity/amount trực tiếp trên join 1:n×1:m nếu thiếu allocation business thật.
- [ ] Aggregate từng nhánh trước khi join về parent hoặc sử dụng relationship table có thẩm quyền.
- [ ] Xác định currency, minor units, numeric scale và cast/overflow policy có version.
- [ ] Không im lặng bỏ node sai kiểu, thiếu SKU hoặc parse failure; giữ source-position disposition/finding.
- [ ] Đo **parent capture coverage** riêng với **known-array coverage** và **position coverage**.
- [ ] Đo **distinct source positions**, không chỉ `COUNT(output rows)`.
- [ ] Anti-join **expected→output** để tìm lost positions.
- [ ] Anti-join **output→expected** để tìm phantom positions.
- [ ] `GROUP BY source_position HAVING COUNT(*)>1` để phát hiện duplicate emissions.
- [ ] So field fidelity/raw-node fingerprint khi counts/keys đúng nhưng values có thể sai.
- [ ] Giữ `invalid_position_n` và `unknown_container_parent_n` riêng; không tự hiển thị 100% validity.
- [ ] Với denominator=0 hợp lệ, hiển thị `N/A` theo policy; với denominator unknown, hiển thị `INDETERMINATE`.
- [ ] Phân biệt **source duplicate business entities**, **transform fan-out** và **retry duplicate**.
- [ ] Không dùng `DISTINCT sku` hoặc `DISTINCT all columns` để che một lỗi cardinality.
- [ ] Staging có attempt IDs và evidence để giải thích duplicate; final sink có unique source-position key/compare-on-conflict.
- [ ] Khi cùng logical key nhưng content khác, tạo conflict incident thay vì `DO NOTHING`.
- [ ] Ghi mọi rule findings với source parent version, full path, reason code, scope/grain và evidence ref.
- [ ] Đếm **distinct affected parents/positions** tách khỏi số findings và số attempts.
- [ ] Kiểm các container nested theo đúng parent position; không hợp nhất discounts của những item khác.
- [ ] Khi source dùng object maps, preserve member key, không suy thứ tự map key là identity.
- [ ] Khi source là PATCH/CDC, áp operation semantics và version ordering trước khi kiểm full snapshot.
- [ ] Tombstone/delete/retraction phải cập nhật child lineage và versioned downstream outputs theo policy.
- [ ] Late source correction tạo new snapshot/new run, không sửa history đã FINALIZED.
- [ ] Kiểm source/transform schema evolution; không chạy mapping V2 trên source V3 mà không có migration.
- [ ] Với XML/Avro/Protobuf/Parquet, hiểu field presence, repeated/list/map semantics và parser limitations.
- [ ] Có giới hạn raw bytes, nested depth, total nodes, array length, memory và parser timeout.
- [ ] Không nhầm evaluator resource error với business-validity FAIL.
- [ ] Checkpoint chỉ tiến theo handoff contract sau khi raw/output/findings/reconciliation durable hoặc có durable DQ ledger riêng.
- [ ] Có retry/backfill idempotent và transaction/outbox để không bỏ positions hoặc nhân output khi crash.
- [ ] Release policy yêu cầu source/position/relationship/field gates hoàn tất trước final publication.
- [ ] Đối với partial valid-only output, lưu **quarantine dispositions** và scope/quality caveats, không công bố raw 100% hợp lệ.
- [ ] Dashboard theo source/tenant/schema version hiển thị parent coverage, known positions, invalid, missing, duplicates, fan-out, numeric deltas.
- [ ] Alert có `run_id,rule_id,source path,reason_code,evidence_ref` đã sanitize, không chứa PII raw.
- [ ] Evidence storage có versioning, ACL/RBAC, access audit và retention phù hợp.
- [ ] Khi hết hạn raw/evidence hợp lệ, báo `REPLAY_LIMITED` thay vì tuyên có thể chạy lại đầy đủ.
- [ ] Bổ sung regression tests cho empty/missing/null, sibling arrays, nested discounts, repeated SKUs, retry, reordered arrays và partial updates.
- [ ] Test **một mất + một nhân đôi** mà tổng row count vẫn bằng expected để chống kiểm soát giả.
- [ ] Test SQL–Java parity theo **cùng source snapshot và schema/rule versions**; không so chỉ tổng score.
- [ ] Giữ một quyết định có evidence và approval riêng trước khi publish hoặc republish corrections.

## 28. Ghi nhớ

**Trải phẳng một cấu trúc phân cấp không có một phép bảo toàn duy nhất theo `COUNT(*)`.** Đối với mỗi nguồn cần xác định **grain**: một parent, một vị trí item, một vị trí discount, một vị trí shipment hay một edge trong graph. Chỉ khi biết **số phần tử kỳ vọng, đường dẫn đầy đủ, phiên bản và quy tắc quan hệ**, ta mới phân biệt được **mất dữ liệu thực, lọc có bằng chứng, nhân bản do join, retry trùng và trùng nghiệp vụ từ nguồn**.

Trong module **DATA_QUALITY**, hãy giữ **raw/manifest có thẩm quyền → trạng thái từng container → mọi vị trí mảng → kết quả hợp lệ/lỗi → output theo đúng grain → hai chiều đối soát nguồn–đích → bằng chứng và quyết định phát hành**. PostgreSQL `LATERAL + WITH ORDINALITY` giúp liệt kê vị trí và anti-join xác định mất/nhân bản; Java 17 cho phép traversal có source path, trạng thái node và reconciliation; còn lineage, idempotency, bảo mật và quản trị phiên bản quyết định khả năng kiểm toán. **Một phép trải phẳng tốt không chỉ tạo bảng dễ truy vấn mà còn chứng minh được không có phần tử nào biến mất hoặc xuất hiện thêm mà không có lý do và bằng chứng.**











