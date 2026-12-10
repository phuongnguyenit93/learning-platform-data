# Ghi vị trí lỗi theo đường dẫn trường và phần tử

## 1. Vì sao vị trí lỗi là một phần của chất lượng dữ liệu?

Một hệ thống **DATA_QUALITY** nhận đơn hàng dạng JSON, gồm thông tin khách hàng, địa chỉ giao hàng, danh sách sản phẩm và nhiều trường lồng nhau. Khi một đơn có lỗi, thông báo `order-002: INVALID_DATA` chỉ cho biết **bản ghi nào sai**, nhưng không cho biết **trường nào, phần tử thứ mấy, vì sao không đạt và nguồn nào cần sửa**.

Thay vào đó, hệ thống cần một kết quả có thể hành động được:

```json
{
  "documentId": "order-002",
  "ruleId": "DQ-ITEM-QUANTITY",
  "ruleVersion": "v1",
  "outcome": "FAIL",
  "reasonCode": "NON_POSITIVE_QUANTITY",
  "instanceLocation": "/items/1/quantity",
  "parentLocation": "/items/1",
  "arrayIndex": 1,
  "message": "Số lượng phải là số nguyên lớn hơn 0",
  "evidenceRef": "dq-evidence://restricted/case-42"
}
```

Đường dẫn `/items/1/quantity` chỉ đúng **trường quantity ở phần tử mảng thứ hai** (index bắt đầu từ 0). Nó là tọa độ trong **một phiên bản tài liệu đã xác định**, không phải định danh bền vững của sản phẩm hay chứng minh tổng thể tài liệu đạt/sai tất cả quy tắc.

Trong chương **Dữ liệu phân cấp**, bài này hướng dẫn ghi vị trí lỗi trong JSON/object/array, duy trì ý nghĩa đường dẫn qua parsing/transform, và dùng evidence đó để profiling, SQL/Java validation, xử lý bản ghi lỗi và giám sát pipeline. Một hệ thống chất lượng dữ liệu đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** chứ không chỉ xem JSON có đúng dấu ngoặc hay không.

### Mục tiêu học tập

Người học có thể:

1. Phân biệt **vị trí instance**, **vị trí rule/schema**, **tọa độ nguồn vật lý** và **định danh bản ghi**.
2. Tạo và đọc **JSON Pointer (RFC 6901)**, thoát tên trường chứa dấu `~`/`/` và sử dụng **mảng đánh số từ 0**.
3. Ghi lỗi cho trường bị thiếu, giá trị JSON null, object cha sai kiểu và phần tử mảng mà không phát sinh lỗi con giả.
4. Thiết kế error ledger có **rule/version/outcome/reason/instance snapshot/provenance**, không lộ PII.
5. Viết truy vấn PostgreSQL `jsonb` và Java 17 để xuất error location cùng bằng chứng, với một golden dataset có kết quả tính được.
6. Tách **document failure rate**, **số lỗi theo trường/phần tử**, **evaluation coverage** và **downstream disposition**.
7. Đối phó array reorder, CDC revision, duplicate keys, path migration và correction/replay có kiểm toán.

## 2. Bốn loại tọa độ không được đánh đồng

| Loại | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| **Instance location** | `/items/1/quantity` | Node nào trong **một instance JSON** đang được kiểm tra? |
| **Parent location** | `/items/1` | Object cha nào có thể quan sát khi một field bị thiếu? |
| **Rule/schema location** | `/$defs/item/properties/quantity/minimum` | Rule được định nghĩa ở vị trí nào trong schema phiên bản cụ thể? |
| **Source location** | `topic=orders,partition=2,offset=5087` | Bản JSON đến từ receipt/file/event nào? |

Một số parser còn lưu **line/column/byte span** trong raw payload để hiển thị nguồn gốc chính xác. Tuy nhiên:

- Một **trường bị thiếu** không có byte span vì không tồn tại trong raw.
- JSON whitespace, Unicode escapes, UTF-8, key order và pretty-print làm offset/line thay đổi.
- PostgreSQL `jsonb` không giữ nguyên thứ tự object keys, duplicate keys hoặc trình bày raw như trước parse.
- Sau một transformation/normalization, đường dẫn trong instance đầu ra có thể **khác** đường dẫn nguồn.

Vì vậy JSON Pointer là **vị trí logic trong tree**, còn byte offset và source ref là **tọa độ vật lý/provenance**, cần quản lý riêng. Không suy raw byte offset bằng cách đếm ký tự từ một JSON được serialize lại.

### 2.1. Location luôn cần phạm vi bản ghi

`/items/1/quantity` có thể xuất hiện ở hàng triệu đơn hàng. Một error location có ý nghĩa khi đi kèm:

```text
(source_system, tenant_id, source_document_id,
 source_document_version / event_version,
 instance_snapshot_ref, coordinate_space,
 instance_location)
```

Để định danh **kết quả rule**, bổ sung `evaluation_run_id, rule_id, rule_version, outcome, reason_code`. Một receipt nhận lại sau broker retry không tự tạo logical error mới. Một correction/revision thay đổi `items` có thể làm index1 chỉ tới **một sản phẩm khác**.

### 2.2. Root, object và array khác nhau

Từ JSON:

```json
{
  "customer": {"id": "C-10"},
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 0}
  ]
}
```

Ta có:

| JSON Pointer | Ý nghĩa |
|---|---|
| `""` (chuỗi rỗng) | Toàn bộ root value. |
| `/customer` | Object customer. |
| `/customer/id` | ID của customer. |
| `/items` | Mảng items. |
| `/items/0` | Phần tử đầu tiên. |
| `/items/1/quantity` | Quantity của phần tử thứ hai. |

**Root Pointer là `""`, không phải `"/"`**. `"/"` có nghĩa là thuộc tính có **tên rỗng** trên root object. Nếu root là một string nhưng contract yêu cầu object, report lỗi tại root `""` thay vì bịa ra hàng chục lỗi con không thể đánh giá.

## 3. JSON Pointer RFC 6901: cách viết vị trí chính xác

### 3.1. Các token của pointer

JSON Pointer là một chuỗi gồm các reference tokens, phân tách bằng dấu `/`:

```text
""                         root
"/customer"                property customer
"/items/0/sku"             sku của phần tử đầu tiên
"/items/1/quantity"        quantity của phần tử thứ hai
```

Khi parent là **object**, token là **tên property chính xác**, kể cả tên số, tên rỗng hay tên Unicode. Khi parent là **array**, token là **chỉ số 0-based** ở dạng thập phân canonical (`0` hoặc số không bắt đầu bằng 0). Token `01` là **không hợp lệ khi giải tham chiếu chỉ số mảng**, nhưng có thể là property tên `"01"` của một object.

**Không suy một token `0` luôn là array index** nếu chưa kiểm tra kiểu node cha. Ví dụ `/attributes/0` có thể là key `"0"` của một object.

### 3.2. Thoát tên trường có `~` và `/`

Mỗi tên thuộc tính (token) cần mã hóa:

| Ký tự gốc trong token | Thay bằng |
|---|---|
| Dấu ngã `~` | `~0` |
| Dấu gạch chéo `/` | `~1` |

Ví dụ:

```json
{
  "metadata": {
    "shelf/row": {
      "~label": [
        {"id": ""}
      ]
    }
  }
}
```

Pointer đến `id` là `/metadata/shelf~1row/~0label/0/id`.

Nếu tên field là `"a~/b"`, token phải là `a~0~1b`. Khi **encode**, thay `~` → `~0` **trước**, sau đó `/` → `~1`. Khi **decode**, xử lý `~1` → `/` **trước**, rồi `~0` → `~`. Nếu không tôn trọng thứ tự, chuỗi như `~01` có thể bị giải sai.

### 3.3. URI fragment và JSON Pointer string khác nhau

```text
Pointer string:    /metadata/shelf~1row/~0label/0/id
Fragment form:     #/metadata/shelf~1row/~0label/0/id
Pointer key a b:   /a b
Fragment form:     #/a%20b
```

Dạng URI fragment thêm `#` và áp dụng URI percent-encoding phù hợp. Nếu error schema định nghĩa `instanceLocation` là **pointer string**, không tự chèn `#` hay percent-encode nội dung theo URL. Khi cần link URL, encode fragment theo chuẩn URI. Tránh **double escaping**.

### 3.4. Các trường hợp đặc biệt

| Biểu thức | Ý nghĩa |
|---|---|
| `""` | Root instance. |
| `"/"` | Property có tên rỗng ở root. |
| `"/items/0"` | Phần tử đầu tiên nếu `items` là array. |
| `"/items/01"` | Sai cú pháp chỉ số array canonical; có thể là object key `"01"`. |
| `"/items/-"` | Token `-` có ngữ nghĩa thêm phần tử trong JSON Patch, **không phải node sẵn có** khi đọc bằng JSON Pointer. |
| `"/a~1b"` | Property tên `a/b`. |
| `"/a~0b"` | Property tên `a~b`. |
| `"/a~2b"` | Escape `~2` không hợp lệ. |
| `"$['items'][1]['sku']"` | Ví dụ JSONPath, **không phải JSON Pointer**. |

### 3.5. JSONPath, dot notation và pointer không thay thế hoàn toàn cho nhau

```text
JSON Pointer:       /items/1/quantity
JSONPath minh họa:  $.items[1].quantity
Dot notation:       items[1].quantity
```

Các biểu thức trên có thể dẫn đến cùng node trong ví dụ đơn giản. Nhưng **JSONPath có nhiều dialect**, biểu thức wildcard/filter có thể trả nhiều nodes, và dot notation không có quy tắc escape chung cho tên field chứa dấu chấm, ngoặc hay slash. JSON Pointer giúp lưu **một vị trí cụ thể trong một instance cụ thể**.

Nếu query dùng JSONPath `$.items[*].quantity` để tìm nhiều giá trị, mỗi lỗi nên được xuất ra **concrete instance location** như `/items/0/quantity`, `/items/5/quantity`. Không lưu nguyên wildcard path và gọi đó là vị trí của một lỗi đơn.

Đối với tên trường do user cung cấp, tránh ghép chuỗi SQL/JSONPath không escape đúng. Dùng parameter binding hoặc array of path segments và hàm encode đã kiểm soát.

### 3.6. Chỉ số mảng chỉ ổn định trong cùng snapshot

Giả sử version 1:

```text
items[0] = item A
items[1] = item B  (error /items/1/quantity)
```

Sau khi chèn item X vào đầu mảng ở version 2:

```text
items[0] = item X
items[1] = item A
items[2] = item B  (cùng lỗi nhưng path mới /items/2/quantity)
```

Vì vậy **array index là tọa độ snapshot, không phải business identity**. Cần giữ `document_version, snapshot_ref, array_index` và `item_id/sku` phù hợp để liên kết lỗi qua correction. Nếu một danh sách không đảm bảo ID ổn định, chỉ có thể nói lỗi tại vị trí trên **bản cũ**, không tự chuyển nó sang node ở bản mới.

## 4. Ghi path cho field thiếu, JSON null và container sai kiểu

### 4.1. Field tồn tại nhưng sai giá trị

```json
{"customer": {"id": ""}}
```

Kết quả:

```text
instanceLocation: /customer/id
locationKind: EXISTING_VALUE
reasonCode: BLANK_CUSTOMER_ID
parentLocation: /customer
```

Node `id` tồn tại. Có thể chỉ hiển thị kiểu dữ liệu, length, hash hoặc giá trị đã mask trong evidence nếu thuộc tính nhạy cảm; không cần gửi raw customer ID trong log công cộng.

### 4.2. Field không tồn tại

```json
{"customer": {}}
```

Kết quả theo convention của bài:

```text
instanceLocation: /customer/id
locationKind: EXPECTED_MISSING_PROPERTY
parentLocation: /customer
missingProperty: id
reasonCode: MISSING_CUSTOMER_ID
```

Đường dẫn `/customer/id` ở đây là **đường dẫn kỳ vọng**, **không resolve được giá trị trong instance**. Một số bộ JSON Schema validator ghi lỗi keyword `required` tại **object cha `/customer`** và đặt tên field thiếu trong `params`. Hai biểu diễn đều có thể hữu ích; **cần công bố convention** thay vì chuyển đổi ngầm khiến UI trỏ sai.

### 4.3. Giá trị JSON null khác với thiếu field

```json
{"items": [{"sku": "A", "quantity": null}]}
```

`quantity` **tồn tại**, nhưng không đúng kiểu positive integer. Ghi `locationKind=EXISTING_VALUE` và reason `INVALID_QUANTITY_TYPE` hoặc `NULL_NOT_ALLOWED`. Trong:

```json
{"items": [{"sku": "A"}]}
```

`quantity` **vắng**, ghi `MISSING_QUANTITY` ở **expected pointer** `/items/0/quantity`. Không gộp cả hai vào một reason nếu mục tiêu profiling cần tách completeness và validity.

PostgreSQL phân biệt:

```sql
SELECT
    ('{"quantity":null}'::jsonb ? 'quantity')
       AS has_field,
    jsonb_typeof('{"quantity":null}'::jsonb -> 'quantity')
       AS explicit_json_null_type,
    ('{}'::jsonb ? 'quantity') AS field_missing;
-- true, 'null', false
```

`jsonb_typeof` của JSON null là **chuỗi `'null'`**; toán tử `->` với key không tồn tại trả **SQL NULL**. Cần xử lý điều kiện SQL ba giá trị bằng `IS NULL`/`IS DISTINCT FROM`, không dùng `= NULL`.

### 4.4. Cha sai kiểu: không phát tán lỗi con giả

```json
{"customer": null, "items": "oops"}
```

Rule yêu cầu customer object và items array. Ghi:

```text
/customer    EXPECTED_CUSTOMER_OBJECT
/items       EXPECTED_ITEMS_ARRAY
```

**Không** tự ghi `/customer/id MISSING` hay `/items/0/sku MISSING` khi cha không phải object/mảng thích hợp. Rule con nên là **NOT_EVALUATED_DUE_TO_PARENT** nếu theo dõi applicability, không biến thành FAIL accuracy giả.

### 4.5. Mảng rỗng và item sai kiểu

| JSON input | Location | Reason |
|---|---|---|
| `{"items":[]}` | `/items` | `EMPTY_ITEMS` |
| `{"items":null}` | `/items` | `EXPECTED_ITEMS_ARRAY` |
| `{"items":[null]}` | `/items/0` | `EXPECTED_ITEM_OBJECT` |
| `{"items":[{"quantity":0}]}` | `/items/0/quantity` | `NON_POSITIVE_QUANTITY` |
| `{"items":[{"sku":"A"}]}` | `/items/0/quantity` | `MISSING_QUANTITY` |

**Dùng 0-based index trong pointer** kể cả khi SQL `WITH ORDINALITY` cho **1-based ordinality**. Mọi phép tính path phải trừ `1` trước khi encode số thứ tự SQL thành pointer.

### 4.6. Thứ tự đánh giá không nên gây “cascade error”

```mermaid
flowchart TD
    A["Raw document + provenance"] --> B{"Parse và root type hợp lệ?"}
    B -->|"Không"| C["Root error; không đi vào children"]
    B -->|"Có"| D{"Required containers đúng kiểu?"}
    D -->|"Không"| E["Report tại parent path"]
    D -->|"Có"| F["Traverse member keys và 0-based items"]
    F --> G["Field-level rule outcomes + concrete paths"]
    G --> H["Cross-field / reference rules theo dependencies"]
    C --> I["Persist error ledger + disposition"]
    E --> I
    H --> I
```

Nếu validator dừng ở parent sai kiểu, vẫn có thể lưu **reason con chưa được đánh giá** để đo rule coverage, nhưng không được tính chúng là nhiều sự kiện FAIL của một payload chỉ vì parent không thể đi sâu.

## 5. Golden dataset: bốn đơn hàng, chín lỗi định vị cụ thể

Bài thực hành dùng bốn tài liệu JSON có `documentId` độc lập. Bốn tài liệu nằm trong cùng một batch `B-2026-12-09` của tenant `training`, source `ORDER_API`, schema/rule version `order-v1`. Chỉ để minh họa, đầu vào giả định đã parse thành JSON thành công, **không có duplicate raw object keys**, và thứ tự phần tử mảng được bảo toàn.

### 5.1. Hợp đồng rule đơn giản

| Rule | Điều kiện | Vị trí lỗi |
|---|---|---|
| `DQ-CUSTOMER-OBJECT` | `customer` phải tồn tại và là object. | `/customer`. |
| `DQ-CUSTOMER-ID` | Nếu customer object: `id` phải có và là string không rỗng sau kiểm tra whitespace. | `/customer/id`. |
| `DQ-ITEMS-ARRAY` | `items` là mảng không rỗng. | `/items`. |
| `DQ-ITEM-OBJECT` | Mỗi phần tử items là object. | `/items/i`. |
| `DQ-ITEM-SKU` | Mỗi item object có `sku` nonblank string. | `/items/i/sku`. |
| `DQ-ITEM-QUANTITY` | `quantity` phải là **JSON number nguyên dương**. | `/items/i/quantity`. |
| `DQ-ITEM-PRICE` | `unitPrice` phải là JSON number **không âm**. | `/items/i/unitPrice`. |
| `DQ-SHIPPING` | `shipping.address` phải là object chứa `zip` đúng **5 chữ số ASCII**. | Node cha sai kiểu hoặc `/shipping/address/zip`. |

**Lưu ý nghiệp vụ:** giá 0 được cho phép trong *ví dụ rule*; production có thể yêu cầu amount/price khác 0, scale, currency và hạn mức riêng. Mã bưu chính được kiểm dưới dạng string, không chuyển thành integer làm mất số 0 đầu. Việc áp dụng đúng định dạng không chứng minh địa chỉ có tồn tại hay được giao tới nơi: đó là kiểm tra reference/accuracy khác.

### 5.2. Bốn payload

**order-001 — hợp lệ theo các rule đã nêu**

```json
{
  "orderId": "O-001",
  "customer": {"id": "C-1"},
  "items": [
    {"sku": "A", "quantity": 2, "unitPrice": 100},
    {"sku": "B", "quantity": 1, "unitPrice": 50}
  ],
  "shipping": {"address": {"zip": "70000"}},
  "metadata": {"shelf/row": {"~label": "premium"}}
}
```

`metadata` minh họa tên field chứa slash/tilde. Pointer tới giá trị `premium` là `/metadata/shelf~1row/~0label`. Rule catalog hiện tại **không** đánh giá `metadata`, nên field này không được tự tính PASS/FAIL.

**order-002 — sáu lỗi field/element**

```json
{
  "orderId": "O-002",
  "customer": {},
  "items": [
    {"sku": "", "quantity": 0, "unitPrice": 30},
    {"sku": "B", "quantity": -2, "unitPrice": -5}
  ],
  "shipping": {"address": {"zip": "70A00"}}
}
```

**order-003 — ba lỗi, trong đó hai lỗi ở container cha**

```json
{
  "orderId": "O-003",
  "customer": null,
  "items": "not-an-array",
  "shipping": {"address": {}}
}
```

**order-004 — hợp lệ theo các rule đã nêu**

```json
{
  "orderId": "O-004",
  "customer": {"id": "C-4"},
  "items": [
    {"sku": "C", "quantity": 1, "unitPrice": 80},
    {"sku": "D", "quantity": 3, "unitPrice": 0}
  ],
  "shipping": {"address": {"zip": "10000"}}
}
```

### 5.3. Chín lỗi kỳ vọng

| # | Document | Instance location | Reason code | Tầng |
|---:|---|---|---|---|
| 1 | order-002 | `/customer/id` | `MISSING_CUSTOMER_ID` | Thuộc tính thiếu, parent `/customer`. |
| 2 | order-002 | `/items/0/sku` | `BLANK_SKU` | Trường của item đầu. |
| 3 | order-002 | `/items/0/quantity` | `NON_POSITIVE_QUANTITY` | Trường của item đầu. |
| 4 | order-002 | `/items/1/quantity` | `NON_POSITIVE_QUANTITY` | Trường của item thứ hai. |
| 5 | order-002 | `/items/1/unitPrice` | `NEGATIVE_UNIT_PRICE` | Trường của item thứ hai. |
| 6 | order-002 | `/shipping/address/zip` | `INVALID_ZIP_PATTERN` | Trường nested object. |
| 7 | order-003 | `/customer` | `EXPECTED_CUSTOMER_OBJECT` | Container cha sai kiểu. |
| 8 | order-003 | `/items` | `EXPECTED_ITEMS_ARRAY` | Container cha sai kiểu. |
| 9 | order-003 | `/shipping/address/zip` | `MISSING_ZIP` | Thuộc tính thiếu, parent `/shipping/address`. |

**Không thêm** `/customer/id` cho order-003: `customer` đang null. **Không thêm** các lỗi `/items/0/...` cho order-003: `items` là string, không phải array. Đây là cách hạn chế cascade errors theo rule prerequisites.

### 5.4. Kết quả theo tài liệu

| Document | Số lỗi | Document disposition | Diễn giải |
|---|---:|---|---|
| order-001 | **0** | PASS các rule áp dụng | Metadata optional không được chấm. |
| order-002 | **6** | QUARANTINE / FAIL | Có cả missing, blank, nonpositive, negative và format error. |
| order-003 | **3** | QUARANTINE / FAIL | Parent sai kiểu; không phát tán lỗi con. |
| order-004 | **0** | PASS các rule áp dụng | Unit price 0 hợp lệ theo rule demo. |
| **Tổng** | **9** | **2 PASS, 2 FAIL documents** | **4 documents** và **9 issue occurrences** khác grain. |

Các chỉ số:

\[
\mathrm{DocumentFailureRate}
=\frac{2}{4}=50\%.
\]

\[
\mathrm{IssueOccurrencesPerDocument}
=\frac{9}{4}=2{,}25.
\]

**Không** gọi `9/4` là “tỷ lệ record lỗi 225%”: đó là mật độ **issue occurrences** trên mỗi document, có thể lớn hơn 1. **Không** lấy 2 document FAIL và 9 issue occurrences cộng lại thành 11 document. Muốn đo field-rule evaluation coverage, cần có cả **số lần rule có thể áp dụng** và **trạng thái NOT_EVALUATED do parent sai kiểu**, không chỉ bảng FAIL.

### 5.5. Hai path nhìn giống nhưng khác bản chất

`order-002 /customer/id` và `order-003 /shipping/address/zip` là đường dẫn tới **trường bị thiếu**. Trên JSON hiện tại, hai pointer **không resolve được**; UI cần dùng `parentLocation` và `missingProperty` để hiển thị field được kỳ vọng.

Ngược lại, `order-003 /customer` và `order-003 /items` là **node có thật** nhưng sai kiểu. UI có thể highlight chính giá trị `null` hoặc `"not-an-array"` (nếu quyền hiển thị cho phép).

### 5.6. Hai chiều chất lượng khác nhau dù cùng path

`/items/1/unitPrice` có thể:

- **Validity FAIL:** số âm, sai kiểu hoặc vượt miền cho phép.
- **Accuracy FAIL:** giá khác giá có thẩm quyền trong catalog tại `as_of` phù hợp.
- **Consistency FAIL:** giá nhân số lượng không khớp tổng dòng trên invoice.
- **Timeliness FAIL:** giá tham chiếu quá cũ hoặc dữ liệu đến sau SLA.

Vẫn có thể cùng `instanceLocation` nhưng phải có **rule ID, dimension, reason, reference snapshot và evidence khác nhau**. Một location không biểu diễn toàn bộ logic của rule và không nên dùng để gộp mọi lỗi thành một.

## 6. Schema bản ghi lỗi và định danh bền vững

### 6.1. Mẫu error record đề xuất

```json
{
  "runId": "dq-run-example-001",
  "sourceSystem": "ORDER_API",
  "tenantId": "training",
  "sourceDocumentId": "order-002",
  "documentVersion": "v1",
  "instanceSnapshotRef": "snapshots://B-2026-12-09/order-002/v1",
  "coordinateSpace": "CANONICAL_JSON_POINTER_RFC6901",
  "instanceLocation": "/items/1/quantity",
  "locationKind": "EXISTING_VALUE",
  "parentLocation": "/items/1",
  "fieldName": "quantity",
  "arrayIndex": 1,
  "ruleId": "DQ-ITEM-QUANTITY",
  "ruleVersion": "v1",
  "dimension": "VALIDITY",
  "outcome": "FAIL",
  "reasonCode": "NON_POSITIVE_QUANTITY",
  "observedJsonType": "number",
  "severity": "HIGH",
  "detectedAt": "2026-12-09T11:00:00Z",
  "evidenceRef": "dq-evidence://restricted/case-42",
  "reviewStatus": "OPEN"
}
```

Các giá trị là **ví dụ dữ liệu học tập**, không được hiểu là record thật hay evidence có thể truy cập. `detectedAt` là metadata thời gian mô phỏng; validator thật phải lấy từ đồng hồ/transaction do hệ thống vận hành xác nhận.

### 6.2. Trường nào bắt buộc, trường nào nên để optional?

| Nhóm | Thuộc tính | Vì sao |
|---|---|---|
| Source identity | `sourceSystem,tenantId,sourceDocumentId,documentVersion` | Không nhầm document/tenant/version. |
| Evaluation | `runId,ruleId,ruleVersion,dimension,outcome,reasonCode` | Reproduce rule và phân biệt lỗi. |
| Location | `coordinateSpace,instanceLocation,locationKind,instanceSnapshotRef` | Trỏ đúng cây dữ liệu tại thời điểm chấm. |
| Parent/token | `parentLocation,fieldName,arrayIndex` | Dễ xử lý missing field và UI highlight. |
| Schema/reference | `schemaVersion,keywordLocation,referenceSnapshotId` | Giải thích expected type/domain và source of truth. |
| Provenance | `rawObjectRef,topic,partition,offset,recordByteSpan` | Điều tra byte gốc và nguồn vận chuyển. |
| Operations | `severity,detectedAt,status,owner,firstSeenAt,lastSeenAt` | Quarantine, SLA, triage và monitoring. |
| Protection | `accessClass,evidenceRef,redactionPolicy` | Không lộ raw PII trong log/dashboard. |

Không phải error nào cũng có `arrayIndex` hoặc `fieldName`: lỗi tại root, kiểu array tổng và cross-field rules có thể không gắn với một phần tử. **Không điền `arrayIndex=0` chỉ để đủ schema** khi lỗi không nằm trong mảng.

### 6.3. Một issue có thể có nhiều vị trí liên quan

Rule `lineTotal = quantity × unitPrice` có thể liên quan:

```text
/items/1/quantity
/items/1/unitPrice
/items/1/lineTotal
```

Đừng chọn ngẫu nhiên một location rồi xóa các location còn lại. Có thể dùng:

```json
{
  "primaryLocation": "/items/1/lineTotal",
  "relatedLocations": [
    "/items/1/quantity",
    "/items/1/unitPrice"
  ],
  "reasonCode": "LINE_TOTAL_MISMATCH"
}
```

Primary location hướng người dùng đến kết quả đang sai, related locations cho biết dependency. Với cross-record mismatch (ví dụ order item ↔ product catalog), **reference location thuộc document khác** phải có source/ref riêng; không giả vờ một JSON Pointer trong order trỏ sang catalog.

### 6.4. Idempotency key cho issue và occurrence history

Một thiết kế có thể có:

```text
current_issue_key:
  source, tenant, document_id, document_version,
  coordinate_space, instance_location,
  rule_id, rule_version, reason_code

occurrence_key:
  current_issue_key + evaluation_run_id + evaluation_attempt_id
```

**Không đưa `detectedAt` hoặc receipt ID vào khóa issue logic** khiến broker redelivery sinh một issue mới. Ngược lại, issue cùng path nhưng document version/rule version khác có thể là một kết luận mới cần lưu. Nếu có nhiều violations thực sự khác nhau của cùng rule tại cùng path, bổ sung **violation instance discriminator** có hợp đồng rõ thay vì unique key gộp nhầm.

Điều chỉnh độ ổn định: path có index không bền qua reorder; dùng **item/business key và lineage** cho việc nhóm issue liên phiên bản, không thay khóa instance snapshot của bằng chứng cũ.

### 6.5. Outcome, disposition và severity phải độc lập

- **Rule outcome:** `PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE`.
- **Document disposition:** `ACCEPTED, QUARANTINED, RETRY_SCHEDULED, REVIEW_PENDING` theo policy.
- **Severity:** `CRITICAL/HIGH/MEDIUM/LOW` theo rủi ro và downstream.
- **Workflow status:** `OPEN, ASSIGNED, CORRECTED, REEVALUATED, WAIVED`.

Một document có 6 error occurrences vẫn là **một document** trong mẫu số document failure rate. Một issue được reviewer WAIVE vẫn giữ outcome FAIL gốc và bằng chứng, không tự chuyển thành PASS. Nếu reference service chưa có, rule phụ thuộc **NOT_EVALUATED** chứ không phải FAIL mặc định.

### 6.6. Đường dẫn và bản ghi lỗi có dữ liệu nhạy cảm

Đừng nhét giá trị nhạy cảm vào pointer tên field nếu tên field do user sinh, hoặc vào message/URL:

```text
Không nên: /customers/real-email@example.com/paymentAccount
Tốt hơn:   documentId token hóa + instanceLocation /customer/paymentAccount
```

Nếu JSON object có dynamic keys là email/số tài khoản, **pointer bản thân cũng có thể chứa PII**. Khi lưu trong security-restricted evidence giữ location nguyên vẹn; khi lên dashboard có thể chỉ hiển thị masked token/digest, reason và opaque link. Masking cần bảo toàn khả năng truy tìm có kiểm soát, không sửa path gốc rồi dùng nó làm tọa độ để sửa dữ liệu.

## 7. PostgreSQL: lấy vị trí lỗi của trường và phần tử mảng

PostgreSQL có `jsonb`, `jsonb_typeof`, toán tử `?` để kiểm tra key, `->`/`#>` để truy cập node và `jsonb_array_elements(...) WITH ORDINALITY` để duyệt mảng. Điểm khó không phải đọc được giá trị mà là:

1. **Không làm mất document PASS** hoặc document không có node items.
2. **Không ép cast sai kiểu** gây SQL error khi JSON value là string/null thay vì number.
3. **Không quên chuyển ordinality 1-based sang JSON Pointer array index 0-based**.
4. **Không tự phát hiện lỗi field con nếu container cha sai kiểu**.
5. **Không đếm JSON null như key missing** và ngược lại.
6. **Không coi JSONB là bản gốc bảo toàn duplicate object keys hoặc byte offsets**.

### 7.1. Truy vấn độc lập, tự chứa bốn document

Đoạn dưới dùng PostgreSQL 12+ và chỉ các hàm JSONB cơ bản. Mọi giá trị là dữ liệu thực hành; có thể chạy trực tiếp mà không cần tạo bảng ngoài. Các rule dùng chung một thứ tự xác định, không cập nhật/repair giá trị đầu vào.

```sql
WITH
docs(doc_id,payload) AS (
    VALUES
    ('order-001'::text,
      '{
        "orderId":"O-001","customer":{"id":"C-1"},
        "items":[
          {"sku":"A","quantity":2,"unitPrice":100},
          {"sku":"B","quantity":1,"unitPrice":50}
        ],
        "shipping":{"address":{"zip":"70000"}},
        "metadata":{"shelf/row":{"~label":"premium"}}
      }'::jsonb),
    ('order-002',
      '{
        "orderId":"O-002","customer":{},
        "items":[
          {"sku":"","quantity":0,"unitPrice":30},
          {"sku":"B","quantity":-2,"unitPrice":-5}
        ],
        "shipping":{"address":{"zip":"70A00"}}
      }'::jsonb),
    ('order-003',
      '{
        "orderId":"O-003","customer":null,
        "items":"not-an-array",
        "shipping":{"address":{}}
      }'::jsonb),
    ('order-004',
      '{
        "orderId":"O-004","customer":{"id":"C-4"},
        "items":[
          {"sku":"C","quantity":1,"unitPrice":80},
          {"sku":"D","quantity":3,"unitPrice":0}
        ],
        "shipping":{"address":{"zip":"10000"}}
      }'::jsonb)
),
root_checks AS (
    SELECT
        doc_id, ''::text AS instance_location,
        CASE WHEN jsonb_typeof(payload) <> 'object'
             THEN 'EXPECTED_ROOT_OBJECT'
             ELSE NULL::text END AS reason_code
    FROM docs
),
objects AS (
    SELECT doc_id,payload
    FROM docs
    WHERE jsonb_typeof(payload)='object'
),
customer_container AS (
    SELECT
        doc_id, '/customer'::text AS instance_location,
        CASE
            WHEN NOT (payload ? 'customer')
                THEN 'MISSING_CUSTOMER'
            WHEN jsonb_typeof(payload->'customer')
                     IS DISTINCT FROM 'object'
                THEN 'EXPECTED_CUSTOMER_OBJECT'
            ELSE NULL::text
        END AS reason_code
    FROM objects
),
customer_id AS (
    SELECT
        doc_id, '/customer/id'::text AS instance_location,
        CASE
            WHEN NOT ((payload->'customer') ? 'id')
                THEN 'MISSING_CUSTOMER_ID'
            WHEN jsonb_typeof(payload #> '{customer,id}')
                     IS DISTINCT FROM 'string'
                THEN 'INVALID_CUSTOMER_ID_TYPE'
            WHEN btrim(payload #>> '{customer,id}') = ''
                THEN 'BLANK_CUSTOMER_ID'
            ELSE NULL::text
        END AS reason_code
    FROM objects
    WHERE jsonb_typeof(payload->'customer')='object'
),
items_container AS (
    SELECT
        doc_id, '/items'::text AS instance_location,
        CASE
            WHEN NOT (payload ? 'items') THEN 'MISSING_ITEMS'
            WHEN jsonb_typeof(payload->'items')
                     IS DISTINCT FROM 'array'
                THEN 'EXPECTED_ITEMS_ARRAY'
            WHEN (
                CASE WHEN jsonb_typeof(payload->'items')='array'
                     THEN jsonb_array_length(payload->'items')
                     ELSE NULL END
                )=0 THEN 'EMPTY_ITEMS'
            ELSE NULL::text
        END AS reason_code
    FROM objects
),
item_nodes AS (
    SELECT
        d.doc_id,
        el.item,
        (el.ordinality-1)::bigint AS zero_based_index,
        '/items/' || (el.ordinality-1)::text AS item_location
    FROM objects AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE WHEN jsonb_typeof(d.payload->'items')='array'
             THEN d.payload->'items'
             ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS el(item,ordinality)
),
item_object AS (
    SELECT
        doc_id,item_location AS instance_location,
        CASE WHEN jsonb_typeof(item)<>'object'
             THEN 'EXPECTED_ITEM_OBJECT'
             ELSE NULL::text END AS reason_code
    FROM item_nodes
),
item_fields AS (
    SELECT *
    FROM item_nodes
    WHERE jsonb_typeof(item)='object'
),
sku_checks AS (
    SELECT
        doc_id,item_location || '/sku' AS instance_location,
        CASE
            WHEN NOT (item ? 'sku') THEN 'MISSING_SKU'
            WHEN jsonb_typeof(item->'sku')
                     IS DISTINCT FROM 'string'
                THEN 'INVALID_SKU_TYPE'
            WHEN btrim(item->>'sku') = '' THEN 'BLANK_SKU'
            ELSE NULL::text
        END AS reason_code
    FROM item_fields
),
quantity_checks AS (
    SELECT
        doc_id,
        item_location || '/quantity' AS instance_location,
        CASE
            WHEN NOT (item ? 'quantity')
                THEN 'MISSING_QUANTITY'
            WHEN jsonb_typeof(item->'quantity')
                     IS DISTINCT FROM 'number'
                THEN 'INVALID_QUANTITY_TYPE'
            WHEN (item->>'quantity')::numeric <= 0
                THEN 'NON_POSITIVE_QUANTITY'
            WHEN (item->>'quantity')::numeric
                    <> trunc((item->>'quantity')::numeric)
                THEN 'NON_INTEGER_QUANTITY'
            ELSE NULL::text
        END AS reason_code
    FROM item_fields
),
price_checks AS (
    SELECT
        doc_id,
        item_location || '/unitPrice' AS instance_location,
        CASE
            WHEN NOT (item ? 'unitPrice')
                THEN 'MISSING_UNIT_PRICE'
            WHEN jsonb_typeof(item->'unitPrice')
                     IS DISTINCT FROM 'number'
                THEN 'INVALID_UNIT_PRICE_TYPE'
            WHEN (item->>'unitPrice')::numeric < 0
                THEN 'NEGATIVE_UNIT_PRICE'
            ELSE NULL::text
        END AS reason_code
    FROM item_fields
),
shipping_checks AS (
    SELECT
        doc_id,
        CASE
            WHEN NOT (payload ? 'shipping')
              OR jsonb_typeof(payload->'shipping')
                    IS DISTINCT FROM 'object'
                THEN '/shipping'
            WHEN NOT ((payload->'shipping') ? 'address')
              OR jsonb_typeof(
                    payload #> '{shipping,address}'
                 ) IS DISTINCT FROM 'object'
                THEN '/shipping/address'
            ELSE '/shipping/address/zip'
        END::text AS instance_location,
        CASE
            WHEN NOT (payload ? 'shipping')
                THEN 'MISSING_SHIPPING'
            WHEN jsonb_typeof(payload->'shipping')
                     IS DISTINCT FROM 'object'
                THEN 'EXPECTED_SHIPPING_OBJECT'
            WHEN NOT ((payload->'shipping') ? 'address')
                THEN 'MISSING_ADDRESS'
            WHEN jsonb_typeof(
                    payload #> '{shipping,address}'
                 ) IS DISTINCT FROM 'object'
                THEN 'EXPECTED_ADDRESS_OBJECT'
            WHEN NOT (
                (payload #> '{shipping,address}') ? 'zip'
            ) THEN 'MISSING_ZIP'
            WHEN jsonb_typeof(
                    payload #> '{shipping,address,zip}'
                 ) IS DISTINCT FROM 'string'
                THEN 'INVALID_ZIP_TYPE'
            WHEN (payload #>> '{shipping,address,zip}')
                    !~ '^[0-9]{5}$'
                THEN 'INVALID_ZIP_PATTERN'
            ELSE NULL::text
        END AS reason_code
    FROM objects
),
all_checks AS (
    SELECT * FROM root_checks
    UNION ALL SELECT * FROM customer_container
    UNION ALL SELECT * FROM customer_id
    UNION ALL SELECT * FROM items_container
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM item_object
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM sku_checks
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM quantity_checks
    UNION ALL SELECT doc_id,instance_location,reason_code
              FROM price_checks
    UNION ALL SELECT * FROM shipping_checks
),
issues AS (
    SELECT doc_id,instance_location,reason_code
    FROM all_checks
    WHERE reason_code IS NOT NULL
)
SELECT
    d.doc_id,
    CASE WHEN i.reason_code IS NULL
         THEN 'PASS' ELSE 'FAIL' END AS finding_outcome,
    i.instance_location,
    i.reason_code,
    CASE
        WHEN i.reason_code LIKE 'MISSING_%'
            THEN 'EXPECTED_MISSING_PROPERTY'
        WHEN i.reason_code IS NULL THEN NULL
        ELSE 'EXISTING_VALUE'
    END AS location_kind,
    CASE WHEN i.instance_location IS NOT NULL
         THEN regexp_replace(
            i.instance_location,'/[^/]*$',''
         )
         ELSE NULL END AS parent_location,
    COUNT(i.reason_code) OVER (
        PARTITION BY d.doc_id
    ) AS issue_count_in_document
FROM docs AS d
LEFT JOIN issues AS i
  ON i.doc_id=d.doc_id
ORDER BY d.doc_id,i.instance_location,i.reason_code;
```

### 7.2. Kết quả cần nhận

Truy vấn trả **11 result rows**: 2 dòng PASS cho hai documents không có issue và **9 dòng FAIL** cho documents còn lại. Các document PASS có `instance_location=NULL` trong **dòng kết quả truy vấn** vì không có lỗi; đây **không** phải JSON Pointer root `""` và không phải bản ghi issue đã lưu.

| Document | Finding outcome | Instance location | Reason |
|---|---|---|---|
| order-001 | PASS | *NULL* | *NULL* |
| order-002 | FAIL | `/customer/id` | `MISSING_CUSTOMER_ID` |
| order-002 | FAIL | `/items/0/quantity` | `NON_POSITIVE_QUANTITY` |
| order-002 | FAIL | `/items/0/sku` | `BLANK_SKU` |
| order-002 | FAIL | `/items/1/quantity` | `NON_POSITIVE_QUANTITY` |
| order-002 | FAIL | `/items/1/unitPrice` | `NEGATIVE_UNIT_PRICE` |
| order-002 | FAIL | `/shipping/address/zip` | `INVALID_ZIP_PATTERN` |
| order-003 | FAIL | `/customer` | `EXPECTED_CUSTOMER_OBJECT` |
| order-003 | FAIL | `/items` | `EXPECTED_ITEMS_ARRAY` |
| order-003 | FAIL | `/shipping/address/zip` | `MISSING_ZIP` |
| order-004 | PASS | *NULL* | *NULL* |

Trong từng dòng order-002, `issue_count_in_document=6`; trong từng dòng order-003 là **3**; order-001/004 là **0**. **Không SUM(issue_count_in_document) trên 11 dòng**, vì cùng count bị lặp trên từng finding và sẽ bị nhân. Để tính tổng issues, đếm **9 dòng FAIL**; để tính số documents FAIL, đếm **2 doc IDs distinct có FAIL** trong dataset bốn docs.

### 7.3. Vì sao query dùng `CASE` và lọc cha trước khi cast?

Nếu `quantity` là string `"oops"`, phép cast vô điều kiện `(item->>'quantity')::numeric` sẽ lỗi SQL và **làm hỏng toàn batch validation**. Nhánh `CASE` chỉ cast sau khi `jsonb_typeof(...)= 'number'`, còn trường sai kiểu trả `INVALID_QUANTITY_TYPE`.

Tương tự, `jsonb_array_elements` chỉ được gọi trên một JSON array; query dùng:

```sql
jsonb_array_elements(
  CASE
    WHEN jsonb_typeof(payload->'items')='array'
      THEN payload->'items'
    ELSE '[]'::jsonb
  END
)
```

**Không phải thao tác “làm sạch”**: trường items sai kiểu đã được báo **tại `/items`**; mảng rỗng ở đây chỉ là giá trị **an toàn về mặt traversal** để không cố duyệt con của dữ liệu sai.

### 7.4. Truy cập key chứa slash mà không nối sai path

`metadata` trong order-001 chứa `shelf/row` và `~label`. Khi SQL cần lấy node, hãy dùng **path segments dạng mảng**:

```sql
SELECT
    '/metadata/' ||
    replace(
      replace('shelf/row','~','~0'),
      '/','~1'
    ) || '/' ||
    replace(
      replace('~label','~','~0'),
      '/','~1'
    ) AS instance_location,
    '{
      "metadata":{"shelf/row":{"~label":"premium"}}
    }'::jsonb #> ARRAY[
      'metadata','shelf/row','~label'
    ] AS value_at_location;
-- /metadata/shelf~1row/~0label
-- "premium" (giá trị JSONB string)
```

Phép `#> ARRAY[...]` không tự hiểu slash trong `shelf/row` là separator, nhờ vậy tránh lỗi đường dẫn. Khi hiển thị canonical pointer, encode **mỗi token** theo quy tắc `~0`/`~1`.

### 7.5. Chỉ số `WITH ORDINALITY` khác JSON Pointer

```sql
SELECT
    el.ordinality AS sql_ordinality,
    el.ordinality-1 AS json_array_index,
    '/items/' || (el.ordinality-1)::text AS pointer
FROM jsonb_array_elements(
    '[{"sku":"A"},{"sku":"B"}]'::jsonb
) WITH ORDINALITY AS el(item,ordinality);
-- 1  0  /items/0
-- 2  1  /items/1
```

Nếu quên trừ 1, report `/items/1` cho item đầu tiên và `/items/2` cho item thứ hai; pointer thứ hai có thể không resolve. **Đây là bug một đơn vị (off-by-one) có thể làm người dùng sửa nhầm bản ghi**.

### 7.6. Kiểm thử giá trị null, number không nguyên và mảng item sai kiểu

Những input sau không nằm trong golden dataset chính nhưng nên có trong test:

```json
{
  "customer": {"id": null},
  "items": [
    {"sku": "A", "quantity": 1.5, "unitPrice": 0},
    null
  ],
  "shipping": {"address": {"zip": "01234"}}
}
```

Kết luận:

- `/customer/id` → `INVALID_CUSTOMER_ID_TYPE` (node tồn tại, JSON null).
- `/items/0/quantity` → `NON_INTEGER_QUANTITY`.
- `/items/1` → `EXPECTED_ITEM_OBJECT`; **không** phát thêm child errors ở item1.
- `/shipping/address/zip` có năm chữ số ASCII, **PASS rule định dạng**, dù kiểm tra địa chỉ thực tế là rule khác.
- Giá `unitPrice=0` PASS theo hợp đồng demo, không tự đổi thành FAIL.

### 7.7. Những ranh giới của `jsonb`

Không thể dùng truy vấn trên `jsonb` để xác minh mọi lỗi của **raw text JSON**:

- JSON syntax error xảy ra **trước** khi cast `::jsonb`; nếu ingest cả batch bằng một câu SQL cast không kiểm soát, một raw payload hỏng có thể khiến statement thất bại. Cần raw staging và safe parse/quarantine per record.
- **Duplicate keys** trong cùng object thường bị `jsonb` chuẩn hóa và chỉ giữ giá trị sau, không còn tất cả occurrences để report `DUPLICATE_OBJECT_KEY`. Muốn bắt lỗi này, dùng parser hỗ trợ duplicate-key detection **trước** khi chuyển sang JSONB.
- `jsonb` không bảo toàn thứ tự keys hoặc raw byte spans. Nếu cần line/column/byte offset, ghi từ parser trên **raw bytes**, không reconstruct từ JSONB output.
- SQL query đo **vị trí trên parsed canonical JSON**, không tự bảo đảm rằng source event/business identity là unique; phải có source/tenant/version + lineage ở ingestion.
- Regex `^[0-9]{5}$` dùng để minh họa format; production có thể thêm country/territory/reference rules và proper Unicode/locale handling theo hợp đồng.

## 8. Java 17: validator cho tree object/array và bộ tạo JSON Pointer

JDK 17 không cung cấp một JSON parser chuẩn chung đủ để dùng ngay cho mọi cấu hình. Để ví dụ **tự chứa và chạy bằng JDK thuần**, code dưới đây biểu diễn **parsed JSON tree** bằng `Map<String,Object>`, `List<?>`, `String`, `BigDecimal` và Java `null`. Trong production, thay phần dựng tree bằng một parser JSON **giới hạn depth/size, hỗ trợ phát hiện duplicate keys và ghi raw source positions**; không bỏ qua source provenance.

Thuật toán:

1. Kiểm tra root trước.
2. Kiểm tra kiểu container, dừng traverse con nếu cha sai kiểu.
3. Mỗi khi đi xuống object/array, **tạo pointer bằng cách append từng token đã escape**, không tự nối tên trường chứa dấu slash.
4. Tạo một `Issue` có document ID, instance location, parent location, location kind, rule ID và reason code.
5. Không tự sửa dữ liệu sai và không giả rằng vị trí missing property có giá trị.

### 8.1. Chương trình đầy đủ `NestedLocationValidator.java`

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class NestedLocationValidator {
    public record Document(String documentId, Object tree) {}

    public record Issue(
        String documentId,
        String instanceLocation,
        String parentLocation,
        String locationKind,
        String ruleId,
        String reasonCode
    ) {}

    public record Resolution(boolean exists, Object value) {}

    private NestedLocationValidator() {}

    // RFC 6901: encode từng reference token, KHÔNG encode toàn path.
    public static String escapeToken(String token) {
        Objects.requireNonNull(token);
        return token.replace("~", "~0").replace("/", "~1");
    }

    public static String append(String parent, String token) {
        Objects.requireNonNull(parent);
        return parent + "/" + escapeToken(token);
    }

    public static String appendIndex(String parent, int index) {
        if (index < 0) {
            throw new IllegalArgumentException("NEGATIVE_ARRAY_INDEX");
        }
        return append(parent, Integer.toString(index));
    }

    private static String parentOf(String pointer) {
        if (pointer.isEmpty()) return null; // root không có parent
        int slash = pointer.lastIndexOf('/');
        return pointer.substring(0, slash); // /customer -> ""
    }

    private static void issue(
        List<Issue> out,
        String docId,
        String pointer,
        String ruleId,
        String reasonCode
    ) {
        String kind = reasonCode.startsWith("MISSING_")
            ? "EXPECTED_MISSING_PROPERTY"
            : "EXISTING_VALUE";
        out.add(new Issue(
            docId, pointer, parentOf(pointer), kind,
            ruleId, reasonCode));
    }

    private static BigDecimal asNumber(Object v) {
        // Parser nên cung cấp BigDecimal/BigInteger khi cần tiền;
        // demo hỗ trợ Number và từ chối NaN/Infinity.
        if (!(v instanceof Number n)) return null;
        if (n instanceof Double d && !Double.isFinite(d)) return null;
        if (n instanceof Float f && !Float.isFinite(f)) return null;
        try {
            return new BigDecimal(n.toString());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static boolean positiveInteger(BigDecimal n) {
        return n.signum() > 0
            && n.stripTrailingZeros().scale() <= 0;
    }

    public static List<Issue> validate(Document document) {
        Objects.requireNonNull(document);
        String id = Objects.requireNonNull(
            document.documentId());
        List<Issue> out = new ArrayList<>();

        if (!(document.tree() instanceof Map<?, ?> root)) {
            issue(out,id,"","DQ-ROOT","EXPECTED_ROOT_OBJECT");
            return List.copyOf(out);
        }

        // CUSTOMER: xét parent trước, chỉ xét id khi có object.
        String customerPath = append("", "customer");
        if (!root.containsKey("customer")) {
            issue(out,id,customerPath,
                "DQ-CUSTOMER-OBJECT","MISSING_CUSTOMER");
        } else if (!(root.get("customer") instanceof Map<?, ?> c)) {
            issue(out,id,customerPath,
                "DQ-CUSTOMER-OBJECT","EXPECTED_CUSTOMER_OBJECT");
        } else {
            String idPath = append(customerPath,"id");
            if (!c.containsKey("id")) {
                issue(out,id,idPath,
                    "DQ-CUSTOMER-ID","MISSING_CUSTOMER_ID");
            } else if (!(c.get("id") instanceof String value)) {
                issue(out,id,idPath,
                    "DQ-CUSTOMER-ID","INVALID_CUSTOMER_ID_TYPE");
            } else if (value.isBlank()) {
                issue(out,id,idPath,
                    "DQ-CUSTOMER-ID","BLANK_CUSTOMER_ID");
            }
        }

        // ITEMS: không giả tạo lỗi con khi items không phải array.
        String itemsPath = append("","items");
        if (!root.containsKey("items")) {
            issue(out,id,itemsPath,
                "DQ-ITEMS-ARRAY","MISSING_ITEMS");
        } else if (!(root.get("items") instanceof List<?> items)) {
            issue(out,id,itemsPath,
                "DQ-ITEMS-ARRAY","EXPECTED_ITEMS_ARRAY");
        } else if (items.isEmpty()) {
            issue(out,id,itemsPath,
                "DQ-ITEMS-ARRAY","EMPTY_ITEMS");
        } else {
            for (int i=0; i<items.size(); i++) {
                String itemPath = appendIndex(itemsPath,i);
                if (!(items.get(i) instanceof Map<?, ?> item)) {
                    issue(out,id,itemPath,
                        "DQ-ITEM-OBJECT","EXPECTED_ITEM_OBJECT");
                    continue;
                }

                String skuPath = append(itemPath,"sku");
                if (!item.containsKey("sku")) {
                    issue(out,id,skuPath,
                        "DQ-ITEM-SKU","MISSING_SKU");
                } else if (!(item.get("sku") instanceof String sku)) {
                    issue(out,id,skuPath,
                        "DQ-ITEM-SKU","INVALID_SKU_TYPE");
                } else if (sku.isBlank()) {
                    issue(out,id,skuPath,
                        "DQ-ITEM-SKU","BLANK_SKU");
                }

                String qtyPath = append(itemPath,"quantity");
                if (!item.containsKey("quantity")) {
                    issue(out,id,qtyPath,
                        "DQ-ITEM-QUANTITY","MISSING_QUANTITY");
                } else {
                    BigDecimal qty = asNumber(item.get("quantity"));
                    if (qty == null) {
                        issue(out,id,qtyPath,
                            "DQ-ITEM-QUANTITY","INVALID_QUANTITY_TYPE");
                    } else if (qty.signum() <= 0) {
                        issue(out,id,qtyPath,
                            "DQ-ITEM-QUANTITY","NON_POSITIVE_QUANTITY");
                    } else if (!positiveInteger(qty)) {
                        issue(out,id,qtyPath,
                            "DQ-ITEM-QUANTITY","NON_INTEGER_QUANTITY");
                    }
                }

                String pricePath = append(itemPath,"unitPrice");
                if (!item.containsKey("unitPrice")) {
                    issue(out,id,pricePath,
                        "DQ-ITEM-PRICE","MISSING_UNIT_PRICE");
                } else {
                    BigDecimal price = asNumber(item.get("unitPrice"));
                    if (price == null) {
                        issue(out,id,pricePath,
                            "DQ-ITEM-PRICE","INVALID_UNIT_PRICE_TYPE");
                    } else if (price.signum() < 0) {
                        issue(out,id,pricePath,
                            "DQ-ITEM-PRICE","NEGATIVE_UNIT_PRICE");
                    }
                }
            }
        }

        // SHIPPING: kiểm từng container level.
        String shippingPath = append("","shipping");
        if (!root.containsKey("shipping")) {
            issue(out,id,shippingPath,
                "DQ-SHIPPING","MISSING_SHIPPING");
        } else if (!(root.get("shipping") instanceof Map<?, ?> shipping)) {
            issue(out,id,shippingPath,
                "DQ-SHIPPING","EXPECTED_SHIPPING_OBJECT");
        } else {
            String addressPath = append(shippingPath,"address");
            if (!shipping.containsKey("address")) {
                issue(out,id,addressPath,
                    "DQ-SHIPPING","MISSING_ADDRESS");
            } else if (!(shipping.get("address") instanceof Map<?, ?> a)) {
                issue(out,id,addressPath,
                    "DQ-SHIPPING","EXPECTED_ADDRESS_OBJECT");
            } else {
                String zipPath = append(addressPath,"zip");
                if (!a.containsKey("zip")) {
                    issue(out,id,zipPath,
                        "DQ-SHIPPING","MISSING_ZIP");
                } else if (!(a.get("zip") instanceof String zip)) {
                    issue(out,id,zipPath,
                        "DQ-SHIPPING","INVALID_ZIP_TYPE");
                } else if (!zip.matches("[0-9]{5}")) {
                    issue(out,id,zipPath,
                        "DQ-SHIPPING","INVALID_ZIP_PATTERN");
                }
            }
        }

        out.sort(
            Comparator.comparing(Issue::instanceLocation)
                .thenComparing(Issue::reasonCode));
        return List.copyOf(out);
    }

    // Công cụ resolve giúp phân biệt missing node với JSON null.
    public static Resolution resolve(Object tree, String pointer) {
        Objects.requireNonNull(pointer);
        if (pointer.isEmpty()) return new Resolution(true,tree);
        if (!pointer.startsWith("/")) {
            throw new IllegalArgumentException("INVALID_JSON_POINTER");
        }

        Object node = tree;
        String[] encodedTokens = pointer.substring(1).split("/",-1);
        for (String encoded : encodedTokens) {
            // Từ chối escape ~ sai thay vì tự đoán tên field.
            for (int j=0;j<encoded.length();j++) {
                if (encoded.charAt(j) == '~') {
                    if (j+1 >= encoded.length()
                      || (encoded.charAt(j+1) != '0'
                       && encoded.charAt(j+1) != '1')) {
                        throw new IllegalArgumentException(
                            "INVALID_POINTER_ESCAPE");
                    }
                    j++;
                }
            }
            String token = encoded.replace("~1","/")
                                  .replace("~0","~");
            if (node instanceof Map<?, ?> object) {
                if (!object.containsKey(token)) {
                    return new Resolution(false,null);
                }
                node = object.get(token);
            } else if (node instanceof List<?> array) {
                if (!token.matches("0|[1-9][0-9]*")) {
                    throw new IllegalArgumentException(
                        "INVALID_ARRAY_INDEX");
                }
                final int index;
                try {
                    index = Integer.parseInt(token);
                } catch (NumberFormatException e) {
                    return new Resolution(false,null);
                }
                if (index >= array.size()) {
                    return new Resolution(false,null);
                }
                node = array.get(index);
            } else {
                return new Resolution(false,null);
            }
        }
        return new Resolution(true,node);
    }

    // Map builder dùng cho golden dataset; Map.of không chấp nhận null.
    public static Map<String,Object> obj(Object... keyValues) {
        if (keyValues.length % 2 != 0) {
            throw new IllegalArgumentException("ODD_KEY_VALUE_COUNT");
        }
        Map<String,Object> out = new LinkedHashMap<>();
        for (int i=0;i<keyValues.length;i+=2) {
            String key = (String) keyValues[i];
            if (out.containsKey(key)) {
                throw new IllegalArgumentException("DUPLICATE_OBJECT_KEY");
            }
            out.put(key,keyValues[i+1]);
        }
        return out;
    }
}
```

### 8.2. Golden dataset và chương trình `main`

Lưu class ở trên vào `NestedLocationValidator.java` và lớp sau vào `NestedLocationDemo.java`. Cả hai dùng Java 17 thuần.

```java
import java.math.BigDecimal;
import java.util.List;

class NestedLocationDemo {
    static BigDecimal n(String value) {
        return new BigDecimal(value);
    }

    public static void main(String[] args) {
        var d1 = new NestedLocationValidator.Document(
            "order-001",
            NestedLocationValidator.obj(
                "orderId","O-001",
                "customer",NestedLocationValidator.obj("id","C-1"),
                "items",List.of(
                    NestedLocationValidator.obj(
                        "sku","A","quantity",n("2"),
                        "unitPrice",n("100")),
                    NestedLocationValidator.obj(
                        "sku","B","quantity",n("1"),
                        "unitPrice",n("50"))
                ),
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj(
                        "zip","70000")),
                "metadata",NestedLocationValidator.obj(
                    "shelf/row",NestedLocationValidator.obj(
                        "~label","premium"))
            )
        );

        var d2 = new NestedLocationValidator.Document(
            "order-002",
            NestedLocationValidator.obj(
                "orderId","O-002",
                "customer",NestedLocationValidator.obj(),
                "items",List.of(
                    NestedLocationValidator.obj(
                        "sku","","quantity",n("0"),
                        "unitPrice",n("30")),
                    NestedLocationValidator.obj(
                        "sku","B","quantity",n("-2"),
                        "unitPrice",n("-5"))
                ),
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj(
                        "zip","70A00"))
            )
        );

        var d3 = new NestedLocationValidator.Document(
            "order-003",
            NestedLocationValidator.obj(
                "orderId","O-003",
                "customer",null,
                "items","not-an-array",
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj())
            )
        );

        var d4 = new NestedLocationValidator.Document(
            "order-004",
            NestedLocationValidator.obj(
                "orderId","O-004",
                "customer",NestedLocationValidator.obj("id","C-4"),
                "items",List.of(
                    NestedLocationValidator.obj(
                        "sku","C","quantity",n("1"),
                        "unitPrice",n("80")),
                    NestedLocationValidator.obj(
                        "sku","D","quantity",n("3"),
                        "unitPrice",n("0"))
                ),
                "shipping",NestedLocationValidator.obj(
                    "address",NestedLocationValidator.obj(
                        "zip","10000"))
            )
        );

        var documents = List.of(d1,d2,d3,d4);
        int issueCount = 0;
        int documentFailureCount = 0;
        for (var d : documents) {
            var issues = NestedLocationValidator.validate(d);
            System.out.println(d.documentId() + ": " + issues.size()
                               + " issues");
            issues.forEach(System.out::println);
            issueCount += issues.size();
            if (!issues.isEmpty()) documentFailureCount++;
        }
        System.out.println("issues=" + issueCount);
        // 9
        System.out.println("failedDocuments=" + documentFailureCount);
        // 2

        var specialPointer = NestedLocationValidator.append(
            NestedLocationValidator.append(
                NestedLocationValidator.append("","metadata"),
                "shelf/row"),
            "~label");
        System.out.println(specialPointer);
        // /metadata/shelf~1row/~0label
        System.out.println(
            NestedLocationValidator.resolve(
                d1.tree(),specialPointer).value());
        // premium

        System.out.println(
            NestedLocationValidator.resolve(
                d2.tree(),"/customer/id").exists());
        // false (field bị thiếu)
        var nullNode = NestedLocationValidator.resolve(
            d3.tree(),"/customer");
        System.out.println(nullNode.exists()
                           + " / " + nullNode.value());
        // true / null (field tồn tại nhưng JSON null)
    }
}
```

### 8.3. Những bất biến mã Java bảo vệ

| Bất biến | Cách làm |
|---|---|
| JSON Pointer escaping | `append` encode từng token bằng `~0` rồi `~1`. |
| Mảng 0-based | `appendIndex` nhận index bắt đầu từ0. |
| Parent existence | Chỉ đi vào fields khi parent là Map/List đúng kiểu. |
| Missing vs null | `containsKey` và `Resolution.exists` khác nhau; node có thể tồn tại với value null. |
| Numeric validation | Dùng `BigDecimal` để so dấu và kiểm số nguyên, không cast ngầm string thành number. |
| Root error | Pointer `""` cho root sai kiểu. |
| Reproducibility | Kết quả sorted theo pointer/reason, không phụ thuộc Map iteration order. |
| Immutability của result | Trả `List.copyOf`, không để caller tùy ý thay findings sau đánh giá. |

Với production, còn phải gắn `documentId` với source/tenant/version, raw snapshot, rule version, reference cutoff và stage. Code minh họa mới sinh **logical Issue** trên parsed tree, **chưa** tự xác minh source bytes, duplicate object keys từ parser, timing/late events, permission hay database transaction.

### 8.4. Khác biệt nhỏ giữa Java và SQL cần thống nhất bằng policy

Java `String.isBlank()` và PostgreSQL `btrim(text)` không xử lý tất cả Unicode whitespace theo cùng một tập ký tự. Với input chứa NBSP hoặc ký tự zero-width, hai hệ thống có thể không đồng ý rằng một SKU “rỗng”. Khi cần kết quả **đồng nhất**:

1. Định nghĩa rõ whitespace/Unicode normalization/case rules theo **field và schema version**.
2. Dùng thư viện/logic tương đương, có test Unicode và documented semantics.
3. Lưu `normalization_policy_version`, raw value ref và canonical value/snapshot.
4. Không tự xóa dấu tiếng Việt, các ký tự có nghĩa hoặc toàn bộ ký tự không ASCII để làm sạch dữ liệu.
5. So sánh SQL và Java bằng golden test có tên field Unicode/`/~`, JSON null, array index và số thập phân.

**Một SQL/Java validator trả cùng số lỗi 9 chưa đủ để chứng minh cùng kết luận**, nếu reason codes hoặc instance locations khác nhau. Golden tests phải so **bộ `(documentId,instanceLocation,ruleId,reasonCode)`**, không chỉ tổng.

### 8.5. Bài test path resolver tối thiểu

```java
import java.util.List;

class PointerResolverChecks {
    public static void main(String[] args) {
        var tree = NestedLocationValidator.obj(
            "items",List.of(
                NestedLocationValidator.obj("quantity",1),
                NestedLocationValidator.obj("quantity",null)),
            "a/b",NestedLocationValidator.obj("~key","ok"),
            "", "empty-name-key"
        );

        assert NestedLocationValidator.resolve(
            tree,"/items/0/quantity").exists();
        assert NestedLocationValidator.resolve(
            tree,"/items/1/quantity").exists();
        assert NestedLocationValidator.resolve(
            tree,"/items/1/quantity").value() == null;
        assert !NestedLocationValidator.resolve(
            tree,"/items/2/quantity").exists();
        assert "ok".equals(
            NestedLocationValidator.resolve(
                tree,"/a~1b/~0key").value());
        assert "empty-name-key".equals(
            NestedLocationValidator.resolve(tree,"/").value());
        assert NestedLocationValidator.resolve(
            tree,"").exists();
        System.out.println("pointer checks passed");
    }
}
```

Để bật các lệnh `assert` trong ví dụ, chạy JVM với `-ea`. **Không** dùng Java assertions làm cơ chế validation production vì assertions thường tắt mặc định và được bật/tắt bằng runtime flag. Thay bằng explicit checks, exceptions và unit tests ở bước QA.

## 9. Giữ đường dẫn đúng qua parse, biến đổi và schema evolution

Đường dẫn lỗi chỉ đáng tin khi người đọc biết **cây dữ liệu nào** đã được dùng để đánh giá. Trong pipeline có ingestion → normalization → flattening → enrichment → publishing, cùng một giá trị có thể có nhiều vị trí.

### 9.1. Raw path và canonical path

Ví dụ payload nguồn:

```json
{
  "lines": [
    {"product_code": "A", "qty": -2}
  ]
}
```

Sau transform v2:

```json
{
  "items": [
    {"sku": "A", "quantity": -2}
  ]
}
```

Nếu rule chạy trên canonical tree, location là `/items/0/quantity`. Trên raw source tree, giá trị tương ứng ở `/lines/0/qty`. Ghi:

```json
{
  "coordinateSpace": "CANONICAL_JSON_POINTER_RFC6901",
  "instanceLocation": "/items/0/quantity",
  "instanceSnapshotRef": "canonical://order-77/v2",
  "originLocations": [
    {
      "rawSnapshotRef": "raw://order-77/v1",
      "rawPointer": "/lines/0/qty"
    }
  ],
  "transformVersion": "normalize-order-v2",
  "reasonCode": "NON_POSITIVE_QUANTITY"
}
```

**Không tự coi đường dẫn canonical là đường dẫn raw**. Khi transform rename, flatten hoặc reorder, nên có **source map/lineage** của từng field. Nếu transform tổng hợp nhiều inputs, `originLocations` có thể chứa nhiều source refs. Nếu transform sinh derived field không có một origin duy nhất, ghi biểu thức và input dependencies thay vì bịa một raw pointer.

### 9.2. Flattening làm thay đổi grain

Một bảng đích:

```text
order_id | item_index | sku | quantity
O-002    | 0          | ""  | 0
O-002    | 1          | B   | -2
```

không tự giữ được đầy đủ cấu trúc nested JSON. Để ghép error tại `/items/1/quantity` trở về source, bảng flatten cần:

- `source_document_id` và `source_document_version`.
- `source_event_id` hoặc raw/source snapshot reference.
- `item_index_at_source_snapshot` và **stable item ID** nếu có.
- `source_field_pointer` hoặc metadata transform mapping.
- `normalization_version` và `lineage_ref`.

**Không tạo pointer từ row number trên bảng đã sort**: nếu bảng đích sắp xếp items theo `sku`, row thứ hai chưa chắc là phần tử `items[1]` ở raw source. Chỉ số array được tính từ **thứ tự mảng của source snapshot**, không phải thứ tự kết quả SQL thiếu `ORDER BY`.

### 9.3. Điều gì xảy ra khi mảng được sắp xếp lại?

Source v1:

```text
/items/0  itemId=L-10
/items/1  itemId=L-11  <- lỗi quantity
```

Source v2 sau reorder:

```text
/items/0  itemId=L-11  <- cùng item, path mới
/items/1  itemId=L-10
```

Cần giữ issue lịch sử v1 tại `/items/1/quantity`; khi reevaluate v2, report issue mới tại `/items/0/quantity` hoặc close nếu đã sửa. Có thể liên kết theo `(source_order_id,itemId,ruleId)` cho workflow. **Không overwrite** path v1 bằng path v2 làm mất khả năng reproduce screenshot/evidence cũ.

Nếu không có item ID ổn định, có thể dùng composite business key theo source contract hoặc record match có review. Không tự dùng `sku` như unique item ID nếu một đơn được phép có hai dòng cùng SKU.

### 9.4. Các kiểu đường dẫn khác: map keys, array sâu, union

Với nested arrays:

```json
{
  "shipments": [
    {
      "packages": [
        {"scans": [{"status": "OK"}, {"status": ""}]}
      ]
    }
  ]
}
```

Lỗi `status` rỗng của scan thứ hai:

```text
/shipments/0/packages/0/scans/1/status
```

Với dynamic map:

```json
{
  "attributes": {
    "brand/name": {
      "~display": null
    }
  }
}
```

Vị trí null:

```text
/attributes/brand~1name/~0display
```

**Điều kiện tiên quyết:** node đang xét thực sự là JSON object/array. Với dữ liệu Avro, Protobuf hay Parquet nested, JSON Pointer chỉ dùng nếu đã có **JSON-compatible projection** rõ. Một field number của Protobuf hoặc union branch tag có thể cần định danh native khác; ghi `coordinateSpace` và schema mapping, không giả rằng path JSON tự tương đương mọi encoding.

### 9.5. JSON Schema validator và nhiều output formats

Nếu dùng JSON Schema, những output structures như **basic/detailed/verbose** có thể cung cấp:

- `instanceLocation`: vị trí trong instance được đánh giá.
- `keywordLocation`: vị trí của keyword/schema rule đang gây ra outcome.
- `absoluteKeywordLocation`: schema URI/pointer khi khả dụng.
- `error` hoặc nested `details` tùy output format/validator.

**Phải kiểm tra draft và thư viện thực tế** vì mỗi validator có thông điệp, cách ghi `required`/`additionalProperties` và extension khác nhau. Đừng parse chuỗi message kiểu “Property 'id' is required” để đoán pointer nếu thư viện đã có structured output; ngôn ngữ message có thể đổi theo locale/version.

Với field thiếu theo `required`, validator có thể báo tại **container instance location** `/customer`. Nếu UI muốn focus trường kỳ vọng `/customer/id`, hãy **xây một enriched expected pointer** và lưu cả `schemaOriginalInstanceLocation`, `parentLocation`, `missingProperty`, không ghi đè provenance gốc.

### 9.6. Duplicate JSON object keys phải bắt trước khi mất thông tin

Raw:

```json
{
  "items": [
    {"quantity": 2, "quantity": -2}
  ]
}
```

JSON tree chỉ có thể đại diện một giá trị cho mỗi object key. Tùy parser, duplicate keys có thể bị **reject** hoặc **giữ giá trị đầu/cuối**; `jsonb` của PostgreSQL không bảo tồn cả hai occurrences. Vì vậy:

1. Lưu raw bytes/receipt reference có kiểm soát.
2. Dùng parser hỗ trợ **strict duplicate-key detection** nếu contract cấm key trùng.
3. Report `DUPLICATE_OBJECT_KEY` với **raw source span hoặc parser context** khi có; không chỉ tạo một pointer logic như thể đủ để phân biệt hai occurrences.
4. Khi parser reject toàn document, lưu `parseStage=RAW_JSON`, root/source span, reason, source event ID nếu envelope đã đáng tin.
5. Không ghi “field quantity -2 là giá trị duy nhất nguồn gửi” nếu raw có hai entries cùng tên.

Nếu parser fail trước khi xây instance tree, một error ở **byte span/raw stage** có thể không có JSON Pointer hợp lệ. Đó là **đúng ngữ nghĩa**, không được bịa đường dẫn chỉ để có field `instanceLocation`.

### 9.7. Không để đường dẫn thay thế rule evidence

Một location kiểu `/items/1/unitPrice` chỉ nói **nơi quan sát**. Để giải thích “giá không khớp”, còn cần:

```text
rule_id + rule_version
expected price source + reference snapshot
currency + scale + timestamp cutoff
business product/order-line identity
observed vs expected comparison (redacted if sensitive)
source/schema/transform version
```

Đường dẫn giúp mở đúng field, nhưng **không thay thế kiểm chứng nghiệp vụ**.

## 10. Lưu error ledger trong SQL và đối soát mẫu số

### 10.1. Lược đồ gợi ý

Đây là schema minh họa cho ứng dụng PostgreSQL, **không cần tạo bảng để chạy CTE ở mục 7**:

```sql
CREATE TABLE dq_document_evaluations (
    evaluation_run_id text NOT NULL,
    source_system     text NOT NULL,
    tenant_id         text NOT NULL,
    document_id       text NOT NULL,
    document_version  text NOT NULL,
    instance_ref      text NOT NULL,
    rule_set_version  text NOT NULL,
    overall_status    text NOT NULL,
    evaluated_at      timestamptz NOT NULL,
    PRIMARY KEY (
      evaluation_run_id,source_system,tenant_id,
      document_id,document_version
    )
);

CREATE TABLE dq_validation_issues (
    evaluation_run_id text NOT NULL,
    source_system     text NOT NULL,
    tenant_id         text NOT NULL,
    document_id       text NOT NULL,
    document_version  text NOT NULL,
    coordinate_space  text NOT NULL,
    instance_ref      text NOT NULL,
    instance_location text NOT NULL,
    location_kind     text NOT NULL,
    parent_location   text,
    rule_id           text NOT NULL,
    rule_version      text NOT NULL,
    reason_code       text NOT NULL,
    severity          text NOT NULL,
    evidence_ref      text,
    created_at        timestamptz NOT NULL,
    PRIMARY KEY (
      evaluation_run_id,source_system,tenant_id,
      document_id,document_version,
      coordinate_space,instance_location,
      rule_id,rule_version,reason_code
    )
);
```

**Cần cân nhắc khóa thực tế:** khóa trên cho phép tối đa một issue mỗi `(doc version,rule,path,reason)` trong một run. Nếu cùng rule/path/reason có nhiều vi phạm độc lập có ý nghĩa, thêm `violation_instance_id` để tránh gộp nhầm; cũng có thể dùng surrogate issue key với unique constraint theo domain. Lịch sử retry attempts nên lưu bảng riêng, không làm đầy issue ledger bằng cùng logical finding sau broker redelivery.

`instance_location` là `text NOT NULL` để phân biệt **root path `""`** với **SQL NULL**. Nếu parse fail trước khi có instance, nên lưu trong **parse-error table/stage riêng** có `rawSpan` thay vì ép một fake JSON Pointer.

### 10.2. Một lỗi là một issue occurrence; một document chỉ đếm một lần

Giả sử nạp **9 issue rows** của golden dataset vào `dq_validation_issues`. Để tính document-level quality trên population độc lập:

```sql
SELECT
    COUNT(*) AS evaluated_documents,
    COUNT(*) FILTER (
        WHERE e.overall_status='FAIL'
    ) AS failed_documents,
    COUNT(*) FILTER (
        WHERE e.overall_status='PASS'
    ) AS passed_documents
FROM dq_document_evaluations AS e
WHERE e.evaluation_run_id=:run_id
  AND e.source_system=:source_system
  AND e.tenant_id=:tenant_id;
```

Trên golden dataset: **4 evaluated, 2 FAIL, 2 PASS**. Đừng JOIN evaluations trực tiếp với issue ledger rồi `COUNT(*)` vì document order-002 có sáu issue rows và order-003 ba; JOIN sẽ nhân mẫu số documents.

Đếm issue occurrences riêng:

```sql
SELECT reason_code,COUNT(*) AS issue_occurrences
FROM dq_validation_issues
WHERE evaluation_run_id=:run_id
  AND source_system=:source_system
  AND tenant_id=:tenant_id
GROUP BY reason_code
ORDER BY issue_occurrences DESC,reason_code;
```

Ví dụ:

| Reason | Số occurrences |
|---|---:|
| `NON_POSITIVE_QUANTITY` | **2** |
| `BLANK_SKU` | 1 |
| `MISSING_CUSTOMER_ID` | 1 |
| `NEGATIVE_UNIT_PRICE` | 1 |
| `INVALID_ZIP_PATTERN` | 1 |
| `EXPECTED_CUSTOMER_OBJECT` | 1 |
| `EXPECTED_ITEMS_ARRAY` | 1 |
| `MISSING_ZIP` | 1 |
| **Tổng** | **9** |

### 10.3. Group theo path template, không group theo index cụ thể

Hai lỗi:

```text
/items/0/quantity
/items/1/quantity
```

cùng một **rule path template** `/items/*/quantity`. Nếu chỉ group raw `instance_location`, chúng thành hai nhóm riêng và có thể tạo cardinality rất lớn. Validator nên xuất thêm:

```text
instance_location: /items/1/quantity
rule_path_template: /items/*/quantity
schema_rule_id: DQ-ITEM-QUANTITY
array_index: 1
```

**Đừng chỉ dùng regex thay mọi token số bằng `*`**: `/attributes/2026/rate` có thể là object property `"2026"` chứ không phải array index. Pattern cần được tạo **theo schema traversal**, biết parent nào là array. Hơn nữa, tên dynamic map key có thể chứa PII; dashboard nhóm theo template/rule thay vì xuất tất cả raw instance locations.

### 10.4. Các mẫu số kiểm tra chất lượng khác nhau

| Chỉ số | Công thức | Kết quả dataset |
|---|---|---|
| Documents có bất kỳ FAIL | Distinct failed documents / evaluated documents | **2/4 = 50%** |
| Lỗi trung bình mỗi document | Issue occurrences / evaluated documents | **9/4 = 2,25** |
| Quantity violations trên item objects đã reachable | Quantity FAIL / quantity rule evaluations trên item objects | **2/6 ≈ 33,33%** |
| Price violations trên item objects đã reachable | Price FAIL / price rule evaluations | **1/6 ≈ 16,67%** |
| SKU violations trên item objects đã reachable | SKU FAIL / SKU rule evaluations | **1/6 ≈ 16,67%** |
| Shipping ZIP errors trên address objects | Zip FAIL / zip rule evaluations | **2/4 = 50%** |

Có **6 item objects** reachable: 2 từ order-001, 2 từ order-002, 0 từ order-003 vì `items` sai kiểu, 2 từ order-004. Vì vậy quantity rule được đánh giá **6 lần**, không được tính một quantity FAIL giả cho order-003. Nếu muốn đo **rule applicability coverage trên cả expected data**, phải có expected item population/schema and parent-dependency result; `6/6 reachable` không chứng minh đủ expected items toàn nguồn.

### 10.5. Bản ghi không bao giờ đến không có instance location

Giả sử manifest nguồn kỳ vọng **5 documents**, nhưng ingestion chỉ có 4 như golden dataset. Document thứ năm **chưa có JSON tree để kiểm tra**. Không được gắn cho nó `/customer/id FAIL` hay một danh sách missing fields tưởng tượng.

Hai metric riêng:

\[
\mathrm{SourceDocumentPresence}=\frac{4}{5}=80\%.
\]

\[
\mathrm{DocumentFailureRateAmongEvaluated}=\frac{2}{4}=50\%.
\]

Một cái là **completeness của nguồn**, cái kia là **chất lượng trên documents đã đánh giá**. Không lấy `2/5` rồi gọi là failure rate của các documents đã evaluated. Sự kiện chưa tới phải nằm ở **manifest/presence alert** với source ID/cutoff, không phải field-error ledger.

### 10.6. Kết hợp profiling, window và cảnh báo

Các metric nên group theo `source_system,tenant_id,schema_version,rule_id,reason_code,rule_path_template,window_start` và cung cấp:

- Total observed/evaluated document count.
- Unique documents có ít nhất một issue.
- Số issue occurrences theo reason/template.
- Parent-type error rate và số child rules không thể đánh giá.
- Null vs missing property counts.
- Max nested depth, array length distribution, index range của lỗi.
- Quarantine/review backlog, aging và top impacted consumers.
- Source expected presence và pipeline lag theo partition/cutoff.
- Error location coverage: % FAIL issues có valid coordinate space + snapshot ref.

Một dashboard báo “số lỗi giảm” có thể vì **pipeline bỏ qua nhiều documents hơn**, schema validator không duyệt được parent, hoặc một rule tạm không được thực thi. Luôn xem cùng **source coverage, evaluation coverage và issue occurrence counts**.

## 11. Xử lý lỗi và vòng đời correction theo đường dẫn

### 11.1. Đường dẫn giúp sửa đúng nhưng không cấp quyền tự sửa

Một pipeline không nên biến:

```text
order-002 /items/1/quantity = -2
```

thành số dương bằng `ABS(-2)` hoặc tự gán `quantity=1` chỉ vì đã biết location. Location cho biết **nơi phát hiện lỗi**; quyết định sửa cần:

- Source of truth: hệ thống bán hàng/đơn hàng đã tạo event.
- Rule version, input snapshot và giá trị được chứng thực.
- Business owner/reviewer có quyền.
- Correction type: source resend, authorized patch, versioned re-evaluation hay waiver.
- Tác động downstream: order totals, inventory, shipping, invoice và customer notification.

Nếu một giá trị invalid có thể gây ảnh hưởng thanh toán, shipping hoặc ghi sai tồn kho, quality gate có thể **HOLD/QUARANTINE document**, dù chỉ một field lỗi. Nếu hệ thống hỗ trợ publish phần hợp lệ, phải xác định phần độc lập và contract partial acceptance; không tự publish cả đơn.

### 11.2. Lưu cả trước–sau khi sửa

Ví dụ order-002 được nguồn sửa quantity của item B:

```text
before:
  documentVersion=v1
  location=/items/1/quantity
  observed=-2
  outcome=FAIL
  reason=NON_POSITIVE_QUANTITY

after:
  documentVersion=v2
  location=/items/1/quantity
  observed=2 (do nguồn xác nhận)
  outcome=PASS cho rule quantity

audit:
  parentEvaluationRun, newEvaluationRun
  approvedCorrectionRef, sourceEventVersion
  correctedAt, reviewer, ruleVersion
```

Không xóa `FAIL v1`. Nếu v2 reorder mảng, location có thể đổi; lúc ấy cần item identity và lineage, không lấy path v1 làm địa chỉ update trên v2.

### 11.3. Chống sửa nhầm node vì dữ liệu đã thay đổi

Một UI hiển thị lỗi `/items/1/quantity` từ snapshot v1. Trong khi người dùng đang xem, source phát v2, thêm sản phẩm mới vào đầu mảng. Nếu UI gửi patch `replace /items/1/quantity` trên **v2**, nó có thể sửa nhầm item.

Thiết kế an toàn:

1. Form báo lỗi luôn đi kèm `sourceDocumentId,documentVersion,instanceSnapshotRef`.
2. Khi submit, server kiểm tra **optimistic version/ETag hoặc digest precondition**.
3. Nếu version đã đổi, trả **VERSION_CONFLICT**, reload snapshot và remap error bằng business item ID/lineage sau review.
4. Nếu patch được phép, validate pointer và expected old value/type dưới cùng snapshot.
5. Source of truth ghi correction version mới và emit event có idempotency key.
6. Rerun DQ trên version mới, giữ lịch sử validation.

JSON Patch có thao tác `test` để hỗ trợ optimistic precondition ở cấp node, nhưng **chỉ test một giá trị không thay thế document version check** khi business identity/array order có thể đổi. Với dữ liệu nhạy cảm cần authorization trên cả document và field, không chỉ kiểm tra pointer syntax.

### 11.4. Phân loại theo khả năng khắc phục

| Signal | Ví dụ location | Hướng xử lý |
|---|---|---|
| Required field thiếu | `/customer/id` | Source correction hoặc contract validation fail, không bịa ID. |
| Sai kiểu parent | `/items` | Kiểm producer schema/version, quarantine. |
| Sai giá trị đơn định | `/items/1/unitPrice` | Source correction có evidence. |
| Reference chưa sẵn | `/items/0/sku` | Rule dependency NOT_EVALUATED + bounded retry; chưa kết luận SKU sai. |
| Item ID conflict | `/items/1` cùng version | Review/quarantine, không chọn bản bất kỳ. |
| Parse error trước khi có tree | Raw byte span, không có pointer | Parser/transport staging và giữ raw evidence. |
| Late source event | Source event/window ID | Timeliness/correction; không tự là field validity fail. |
| Cross-record reconciliation | Một hoặc nhiều related locations | Dùng provenance cả hai records/reference snapshots. |

### 11.5. Thực hiện re-evaluation theo phiên bản

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> ACCEPTED: Required rules pass
    VALIDATING --> QUARANTINED: Deterministic FAIL
    VALIDATING --> REVIEW_PENDING: Ambiguous conflict
    VALIDATING --> NOT_EVALUATED: Missing dependency/reference
    QUARANTINED --> CORRECTION_PENDING: Owner notified
    REVIEW_PENDING --> CORRECTION_PENDING: Approved source resolution
    CORRECTION_PENDING --> REEVALUATING: New source/document version
    REEVALUATING --> ACCEPTED: New run passes
    REEVALUATING --> QUARANTINED: Still fails
    NOT_EVALUATED --> REEVALUATING: Dependency ready
    ACCEPTED --> [*]
```

**Lược đồ là vòng đời của evidence/decisions**, không xóa outcome của run trước. Nếu cùng document bị broker redelivery mà không có revision, hệ thống nên dedupe theo source identity/version; không tạo thêm issue occurrences logic dù physical receipt tăng.

### 11.6. Đường dẫn giúp định tuyến ticket

Một bảng routing có thể gán:

| Rule path template | Mức độ | Team/owner gợi ý | SLA minh họa |
|---|---|---|---|
| `/customer/id` | HIGH | Order ingestion/API owner | Trước publish. |
| `/items/*/quantity` | HIGH | Order domain owner | Trước inventory reservation. |
| `/items/*/unitPrice` | CRITICAL | Pricing/finance owner | Trước thanh toán. |
| `/shipping/address/zip` | MEDIUM/HIGH | Shipping data owner | Trước label generation. |
| `/items` type/shape | HIGH | Source schema owner | Fix producer/schema contract. |

Các mức/SLA là **ví dụ**; owner phải thiết lập theo consumer impact. Không suy severity chỉ từ việc path dài/nhỏ hoặc số lỗi ít. Một lỗi tại một phần tử duy nhất vẫn có thể chặn toàn bộ giao dịch.

## 12. Vận hành an toàn: parser, hiệu năng, logging và chất lượng

### 12.1. Bảo vệ đầu vào trước khi đi sâu

Validation của dữ liệu phân cấp có rủi ro đặc thù:

- JSON **rất sâu** gây stack overflow nếu dùng recursion không giới hạn.
- Mảng hàng triệu phần tử làm sinh issue rows quá lớn, tốn bộ nhớ và storage.
- Object có dynamic keys cực dài hoặc chứa dữ liệu nhạy cảm.
- Duplicate keys, malformed UTF-8 hoặc JSON syntax error cần được phát hiện ở raw stage.
- Payload có source timestamps/versions không hợp lệ làm path audit không reproducible.
- Parser và validator chạy khác Unicode/numeric policies dẫn tới SQL/Java mismatch.

Đề xuất có **`max_payload_bytes`, `max_depth`, `max_array_length`, `max_issue_count_per_document`** và structured outcome khi vượt giới hạn, ví dụ `VALIDATION_LIMIT_EXCEEDED` tại nearest existing container/root. **Không tự công bố PASS** chỉ vì đã ngừng duyệt sau 100 issues. Nếu giới hạn chặn đánh giá toàn bộ, phải ghi `PARTIAL_EVALUATION/NOT_EVALUATED_REMAINDER` kèm coverage.

### 12.2. Một vấn đề quan trọng: vị trí lỗi không thể giúp khôi phục byte bị mất

Một số pipeline chuyển:

```text
raw UTF-8 bytes -> JSON parser -> canonical JSONB
-> flattened table -> validation issue paths
```

Nếu bước parser áp replacement characters, chuẩn hóa/lược bỏ fields hoặc mất duplicate keys, pointer trên canonical JSON **không đủ để tái tạo raw input**. Lưu raw object ref + digest, parser mode/version, transformation versions và source offsets; chính sách retention/phân quyền phải tương ứng dữ liệu gốc.

Nếu raw bytes bị xóa theo policy retention, ghi rõ **source evidence unavailable**; không hứa replay hoặc correction từ một pointer logic mà không có data source.

### 12.3. Bốn loại lỗi ingestion cần tách

| Stage | Ví dụ | Location representation |
|---|---|---|
| **Transport/envelope** | Thiếu event ID; message sai encoding trước parse. | Topic/partition/offset, raw receipt ID, source span nếu có. |
| **Syntax/parser** | Dấu ngoặc sai, duplicate raw key theo strict parser. | Parse stage, line/column/byte span; có thể **không có pointer**. |
| **Schema/tree** | `items` là string, `customer.id` thiếu. | JSON Pointer tới node/expected location, parent và kind. |
| **Business/reference** | Item price không khớp catalog. | Primary/related JSON Pointers + reference record/snapshot/cutoff. |

Không nhét mọi lỗi vào cột `fieldName='unknown'` rồi tính “100% location coverage”. **Không có pointer vì chưa tạo được tree** là một trạng thái hợp lệ; dùng `coordinateSpace=RAW_BYTE_SPAN` với nguồn đáng tin.

### 12.4. Đo chất lượng location tự thân

Khi error pipeline đã có findings, cần kiểm tra **chính dữ liệu error ledger**:

1. **Source reference present:** issue có source, tenant, document ID/version, snapshot ref.
2. **Pointer syntax valid:** đúng JSON Pointer, escape hợp lệ, array index canonical.
3. **Location kind consistent:** `EXPECTED_MISSING_PROPERTY` không được báo như node đã resolve.
4. **Existing-value pointer resolves:** nếu location kind là EXISTING_VALUE, pointer phải resolve trong snapshot tương ứng.
5. **Parent pointer resolves:** cho missing property, parent phải tồn tại và đúng object type.
6. **Rule applicability recorded:** rule ID/version hợp lệ, không sinh child FAIL khi parent sai kiểu.
7. **No unexplained duplicates:** một logical finding không tạo nhiều dòng vì retries.
8. **Evidence permissions:** raw refs có ACL, không lộ PII trong path/message công khai.
9. **Lineage version present:** nếu path là canonical, có transform version và nguồn gốc khi cần.
10. **Temporal reproducibility:** có input snapshot/as-of, source/ref cutoffs và evaluation run version.

Một validator ghi đúng giá trị lỗi nhưng pointer sai vẫn làm giảm chất lượng vận hành: người dùng có thể sửa nhầm trường, dashboard nhóm sai và remediator replay không đúng.

### 12.5. Validation fail do parent type có bao nhiêu “unassessed child rules”?

Trên order-003, `items` là string. Rule kiểm `sku,quantity,unitPrice` **không thể áp lên các item object chưa hề tồn tại**; không có số item kỳ vọng để tuyên bố “ba lỗi con”. Tùy hợp đồng:

- Ghi một issue `/items EXPECTED_ITEMS_ARRAY`.
- Ghi rule-set applicability `ITEM_CHILD_VALIDATION_BLOCKED_BY_PARENT` với **một reason cấp container**, không nhân thành N lỗi giả.
- Nếu manifest/schema nói trước **expected item IDs** và đủ evidence, completeness có thể biết thiếu các item; đó là một **rule với population khác**, không suy chỉ từ một string.

**Không lấy số issue occurrences làm tổng “số field sai trong nguồn”** khi một parent error làm nhiều child rules chưa được đánh giá.

### 12.6. DQ quality gate theo bản ghi và batch

Một gate tham khảo:

| Gate | Điều kiện | Hành động |
|---|---|---|
| `PARSE_GATE` | Raw parse hợp lệ, duplicate-key policy thỏa. | Không đạt → raw quarantine. |
| `ROOT_SHAPE_GATE` | JSON root và required containers đúng type. | Không đạt → không duyệt sâu, quarantine. |
| `CRITICAL_FIELD_GATE` | ID, quantities, prices đúng contract. | Critical FAIL → HOLD affected order. |
| `REFERENCE_GATE` | Cross-record consistency đủ nguồn/knowledge cutoff. | Reference thiếu → NOT_EVALUATED, chờ/retry. |
| `LOCATION_EVIDENCE_GATE` | Required issue metadata/path/parent/evidence đầy đủ. | Issue record thiếu coordinate → operations alert. |
| `SOURCE_PRESENCE_GATE` | Expected document/event coverage đủ theo manifest. | Missing source sau SLA → incident. |
| `PUBLICATION_GATE` | Consumer constraints, rule version và owner approval thỏa. | Không đạt → BLOCK/HOLD/provisional có nhãn. |

Trong golden dataset, **order-002 và order-003** nên bị giữ lại theo các rule bắt buộc; **order-001 và order-004** chỉ có thể nói **PASS những rule đã mô tả**, không chứng nhận accuracy/uniqueness của toàn hệ thống nếu chưa kiểm các rule đó.

### 12.7. Alert theo path template thay vì hàng triệu locations

Dashboard có thể báo:

```text
source=ORDER_API tenant=training
schema=order-v1 rule=DQ-ITEM-QUANTITY
path_template=/items/*/quantity
issue_occurrences=2
affected_documents=1
reachable_item_objects=6
evaluation_coverage=6/6 of reachable objects
source_document_coverage=4/4 in this example
```

**Affected documents = 1** vì cả hai quantity violations đều thuộc order-002. Tỷ lệ quantity violation trên reachable item objects `2/6≈33,33%`, nhưng **document failure rate** `2/4=50%`. Từng metric có mẫu số riêng, không được hoán đổi.

Nếu schema thay đổi làm quantity path từ `/items/*/quantity` thành `/lines/*/qty`, muốn so xu hướng cần **schema/transform mapping có version**. Không gọi số lỗi giảm là cải thiện chất lượng nếu chỉ là đổi tên field hoặc rule ngừng chạy.

### 12.8. Bảo mật logging và phòng rò rỉ thông tin

**Không** log toàn bộ raw JSON/PII cho mọi FAIL; thay bằng:

```text
runId + hashed/tokenized document identity
ruleId + reasonCode + pathTemplate
redacted instanceLocation khi chứa sensitive dynamic key
severity + source partition + error count
opaque evidenceRef (có ACL, TTL và audit)
```

Khi error path nằm dưới dynamic map key là email hoặc account number, chính pointer có thể mang dữ liệu nhạy cảm. Mã hóa evidence, áp tenant isolation, hạn chế URL/log retention; tránh query parameter chứa raw pointer có PII vì có thể bị lưu trong reverse proxy/browser history.

### 12.9. Reproducibility và retry sau khi sửa

Khi producer gửi order-002 v2:

1. Ingest v2 với source/version rõ, giữ v1 raw ref theo retention policy.
2. Chạy parser và field rules bằng rule version được duyệt.
3. Tạo **new evaluation run** và error locations trên **v2 tree**.
4. Đối chiếu issue v1→v2 bằng business item ID/lineage, không chỉ exact pointer.
5. Ghi resolved, still-open hoặc new issues, owner/approval và downstream impact.
6. Không overwrite historical FAIL v1.

Một pipeline dùng at-least-once có thể nhận lại cùng v2 nhiều lần; dedupe giúp không nhân logical issues. Nếu sink/outbox publish correction, cần stable operation ID và version-aware consumer để không nhân doanh số hoặc xử lý cùng correction hai lần.

## 13. Bài thực hành

Các bài sử dụng **golden dataset bốn documents** ở mục 5. Mỗi câu thay đổi payload được xem là **kịch bản độc lập**, trừ khi đề nói rõ tích lũy. Khi trả lời, hãy nêu `documentId`, **instance snapshot/coordinate space**, location, reason, mẫu số và điều kiện rule được áp dụng.

### Bài 1 — Viết và đọc JSON Pointer

Từ JSON:

```json
{
  "": "empty-key",
  "a/b": {"~key": 5},
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 0}
  ],
  "metadata": {
    "shelf/row": {
      "~label": "premium"
    }
  }
}
```

1. Viết JSON Pointer tới toàn bộ root.
2. Viết pointer tới property có tên rỗng ở root.
3. Viết pointer tới số `5` trong key `a/b → ~key`.
4. Viết pointer tới quantity của **item thứ hai**.
5. Viết pointer tới giá trị `premium`.
6. Nếu tên field là `a~/b`, hãy encode đúng token.
7. `/items/01/sku` có hợp lệ khi `items` là array không? Khi parent là object chứa key `"01"` thì sao?
8. Tại sao `/items/-` không phải địa chỉ một phần tử có sẵn để đọc?
9. JSON Pointer string `/a b` khi dùng URI fragment cần có dạng nào?

### Bài 2 — Field thiếu, JSON null và sai kiểu cha

Với rule `customer.id` bắt buộc là nonblank string, hãy ghi `instanceLocation,locationKind,reasonCode,parentLocation` cho:

1. `{"customer":{"id":""}}`.
2. `{"customer":{}}`.
3. `{"customer":null}`.
4. `{}`, thiếu cả customer.
5. `{"customer":{"id":null}}`.
6. `{"customer":{"id":0}}`.
7. Nếu root là JSON array nhưng schema yêu cầu object, vị trí lỗi nên là gì?
8. Vì sao không nên đồng thời phát `MISSING_CUSTOMER_ID` khi `customer` là string/null?

### Bài 3 — Đếm chính xác golden dataset

1. Liệt kê đầy đủ **chín findings** theo document, pointer và reason.
2. Document nào PASS những rule hiện tại? Document nào bị giữ?
3. Tính document failure rate.
4. Tính issue occurrences/document và giải thích tại sao tỷ lệ này có thể lớn hơn 100%.
5. Có bao nhiêu **reachable item objects** và bao nhiêu quantity FAIL?
6. Tính quantity violation rate trên những item objects đã thực sự được kiểm tra.
7. Có bao nhiêu ZIP checks đã đánh giá và bao nhiêu ZIP FAIL?
8. Nếu manifest kỳ vọng năm documents nhưng chỉ nhận bốn docs trong ví dụ, tính source presence và giải thích tại sao document thứ năm **không thể** có field-level pointer.

### Bài 4 — Sửa một lỗi, ảnh hưởng số đếm

Các thay đổi dưới đây độc lập:

1. Sửa order-002 `customer.id` thành `"C-2"`, còn mọi field khác giữ nguyên. Tổng issues, issues của order-002 và failed documents là bao nhiêu?
2. Sửa riêng `order-002/items/1/unitPrice` từ `−5` thành `0`. Lỗi nào biến mất và tổng issues còn bao nhiêu?
3. Sửa riêng ZIP của order-002 từ `"70A00"` thành `"70000"`. Tổng issues còn bao nhiêu?
4. Thay `order-003.items` từ string thành mảng rỗng `[]`. Error ở `/items` có biến mất không? Reason mới là gì?
5. Thay `order-003.items` thành `[null]`. Error ở đâu? Có nên thêm ba child errors cho item0 không?
6. Nếu **cả sáu lỗi** của order-002 được sửa với source approval, còn order-003 chưa đổi, số failed documents và tổng issue occurrences mới là bao nhiêu?
7. Nếu chỉ reorder hai item của order-002 (chưa sửa giá trị), các path của bốn lỗi trong `items` chuyển thế nào?

### Bài 5 — SQL JSONB và off-by-one

1. Chạy query `WITH docs(...)` ở mục 7.1. Vì sao kết quả có **11 dòng**, không phải 9?
2. Dòng nào có `finding_outcome=PASS` và `instance_location=NULL`? NULL này có đồng nghĩa root pointer `""` không?
3. Tại sao `WITH ORDINALITY` trả 1 cho phần tử đầu nhưng pointer cần `0`?
4. Đổi item đầu của order-002 thành `"bad-item"`. Có bao nhiêu lỗi còn ở order-002, và location mới nào xuất hiện?
5. Thay `items` của order-003 thành mảng `[{"sku":"C","quantity":1.5,"unitPrice":0}]`. Những lỗi nào liên quan items trong order-003?
6. Vì sao `jsonb_typeof(payload->'customer')` phải được kiểm trước khi truy cập `id`?
7. Vì sao query tránh cast `(item->>'quantity')::numeric` ngay từ đầu?
8. Với key `shelf/row`, tại sao không nên dùng chuỗi split by slash như các field names đơn giản?
9. Một raw JSON chứa hai khóa `quantity` trong cùng object. PostgreSQL JSONB còn đủ thông tin để báo **hai occurrences** theo byte location không?

### Bài 6 — Java validator và resolver

1. Chạy `NestedLocationDemo` với Java 17. Đối chiếu `issues=9` và `failedDocuments=2`.
2. Resolver trả gì cho order-002 `/customer/id`?
3. Resolver trả gì cho order-003 `/customer`?
4. Vì sao hàm `append` phải escape **mỗi token** chứ không thay `/` trong cả path?
5. Java `Map.of` có tạo được object chứa `"customer":null` không? Vì sao dùng builder `obj`?
6. Nếu `quantity=1.5`, reason từ Java là gì?
7. Nếu `unitPrice=0`, Java có FAIL theo rule demo không?
8. `resolve` nên làm gì khi pointer là `/items/01` và items là list?
9. Vì sao không dùng assertions của Java làm validator production?
10. Nếu SQL và Java cùng tổng issues9 nhưng một bên ghi `/items/0/quantity`, bên kia ghi `/items/1/quantity` cho cùng error, kết quả đã đạt parity chưa?

### Bài 7 — Nhiều mảng lồng nhau và dynamic map keys

Từ:

```json
{
  "shipments": [
    {
      "packages": [
        {
          "scans": [
            {"status": "OK"},
            {"status": ""}
          ]
        }
      ]
    }
  ],
  "attributes": {
    "brand/name": {"~display": null}
  }
}
```

1. Viết pointer tới status rỗng trong scan thứ hai.
2. Viết pointer tới `~display` null.
3. Đâu là parent pointer trực tiếp của hai lỗi?
4. Nếu chèn scan mới vào đầu mảng `scans`, path của lỗi status đổi thế nào?
5. Nếu một rule cross-field cần cả `/items/1/quantity` và `/items/1/unitPrice`, thiết kế primary/related locations ra sao?
6. Nếu một transform gom hai shipments thành một, có thể tự suy một raw pointer duy nhất cho trường tổng hợp mới không?

### Bài 8 — Schema evolution và correction an toàn

1. V1 raw có `/lines/0/qty`, v2 canonical có `/items/0/quantity`. Ghi location/provenance thế nào?
2. Sắp xếp lại array ở bản mới có thể làm lỗi pointer cũ trỏ nhầm node như thế nào?
3. UI đang xem order version1 nhưng nguồn đã gửi version2. Server cần precondition gì trước khi áp patch?
4. Có thể chỉ dùng JSON Patch `test` mà không cần document version check không?
5. Nếu e02/v2 là correction hợp lệ, có được xoá mọi FAIL ở e02/v1 không?
6. Nếu duplicate broker receipt cùng source/version/payload, error ledger có nên tạo nhiều logical issues không?
7. Với JSON Schema keyword `required`, validator có thể report instance location ở đâu so với enriched missing pointer?

### Bài 9 — Security, parsing và observability

1. Khi JSON syntax sai trước khi parse thành tree, location nên ở dạng nào?
2. Nếu raw có duplicate object keys, cần phát hiện ở giai đoạn nào?
3. Nếu dynamic key của object là email, pointer có thể chứa dữ liệu nhạy cảm không?
4. Đề xuất tối thiểu mười metadata fields cho error ledger có thể audit.
5. Vì sao phải có `sourceSnapshotRef` hoặc raw digest bên cạnh pointer?
6. Nếu số issue occurrences giảm nhưng source received documents cũng giảm 90%, điều gì cần báo?
7. Nếu validator dừng sau 100 issues vì resource limit, có được báo document PASS cho phần còn lại không?
8. Nếu reference catalog chưa có, rule SKU exists nên là FAIL hay NOT_EVALUATED? Khác gì với SKU missing trong payload?
9. Nêu hai trường hợp `NOT_APPLICABLE` và `NOT_EVALUATED_DUE_TO_PARENT`.

### Bài 10 — Thiết kế ticket và quality gate

1. Một đơn có 6 issues. Bạn sẽ tạo 6 documents FAIL hay một document FAIL với 6 issue occurrences?
2. Nếu hai quantity violations đều thuộc order-002, tính `affectedDocuments` và `issueOccurrences` cho template `/items/*/quantity`.
3. Vì sao không thay mọi token số bằng wildcard bằng regex mà không biết schema?
4. Nếu một severity CRITICAL chỉ nằm ở một field, quality gate có được bỏ qua vì 99% field khác PASS không?
5. Nếu chỉ có một field malformed nhưng parser/transform không giữ raw source ref, có thể reprocess chứng cứ cũ chắc chắn không?
6. Một waiver được duyệt cho order-002 quantity của item B có làm historical FAIL biến mất không?
7. Hãy viết một thông báo vận hành ngắn gọn phân biệt **document count**, **issue count**, **missing source documents** và **rule coverage**.
8. Hãy lập checklist tối thiểu để kiểm tra một error pointer đã lưu còn đúng trên snapshot gốc.

## 14. Đáp án và lời giải

### 14.1. Bài 1 — RFC 6901

| Câu | Đáp án |
|---|---|
| Root | `""` (chuỗi rỗng). |
| Property tên rỗng ở root | `/`. |
| Giá trị 5 của `a/b → ~key` | `/a~1b/~0key`. |
| Quantity của item thứ hai | `/items/1/quantity`. |
| Premium trong metadata | `/metadata/shelf~1row/~0label`. |
| Encode tên `a~/b` | `a~0~1b`. |
| `/items/01` trên array | Không hợp lệ như array index canonical; object key `"01"` có thể hợp lệ. |
| `/items/-` | Không có phần tử `-` để đọc; JSON Patch dùng `-` cho append. |
| Fragment cho key `"a b"` | `#/a%20b`. |

Quy tắc then chốt: encode từng token `~ → ~0` rồi `/ → ~1`, không tự percent-encode pointer string đang lưu trong error record. Fragment URI có lớp escaping riêng. Nếu parent là object, key `"0"` không phải một array index chỉ vì nó trông giống số.

### 14.2. Bài 2 — Missing/null/container errors

| Payload | Instance location | Location kind | Reason | Parent |
|---|---|---|---|---|
| `{"customer":{"id":""}}` | `/customer/id` | EXISTING_VALUE | BLANK_CUSTOMER_ID | `/customer` |
| `{"customer":{}}` | `/customer/id` | EXPECTED_MISSING_PROPERTY | MISSING_CUSTOMER_ID | `/customer` |
| `{"customer":null}` | `/customer` | EXISTING_VALUE | EXPECTED_CUSTOMER_OBJECT | `""` |
| `{}` | `/customer` | EXPECTED_MISSING_PROPERTY | MISSING_CUSTOMER | `""` |
| `{"customer":{"id":null}}` | `/customer/id` | EXISTING_VALUE | INVALID_CUSTOMER_ID_TYPE | `/customer` |
| `{"customer":{"id":0}}` | `/customer/id` | EXISTING_VALUE | INVALID_CUSTOMER_ID_TYPE | `/customer` |

Root JSON array với rule yêu cầu object → `instanceLocation=""`, reason `EXPECTED_ROOT_OBJECT`, không có parent. Field `customer` null/string làm rule `customer object` FAIL; rule con `id` **không được đánh giá**, nên không phát thêm `MISSING_CUSTOMER_ID` vô căn cứ.

Một bộ JSON Schema validator có thể báo `required` tại parent object thay vì expected child pointer. Bài này chọn **expected child pointer + parentLocation + locationKind** cho lỗi thiếu; không bắt mọi thư viện phải có cùng cách biểu diễn.

### 14.3. Bài 3 — Chín findings, bốn documents

`order-002` có:

```text
/customer/id           MISSING_CUSTOMER_ID
/items/0/sku           BLANK_SKU
/items/0/quantity      NON_POSITIVE_QUANTITY
/items/1/quantity      NON_POSITIVE_QUANTITY
/items/1/unitPrice     NEGATIVE_UNIT_PRICE
/shipping/address/zip  INVALID_ZIP_PATTERN
```

`order-003` có:

```text
/customer              EXPECTED_CUSTOMER_OBJECT
/items                 EXPECTED_ITEMS_ARRAY
/shipping/address/zip  MISSING_ZIP
```

`order-001` và `order-004` PASS **những rule trong danh mục**, còn `order-002/003` FAIL/quarantine. Tổng:

\[
\mathrm{FailedDocs}=2,\quad
\mathrm{AllDocs}=4,\quad
\mathrm{DocFailRate}=2/4=50\%.
\]

\[
\mathrm{IssueOccurrences}=6+3=9,\qquad
\mathrm{IssuesPerDoc}=9/4=2{,}25.
\]

**2,25 issues/document** là mức trung bình, không phải xác suất hay tỷ lệ documents FAIL 225%.

Có **6 reachable item objects** (2 order-001, 2 order-002, 0 order-003 do sai container, 2 order-004). Quantity FAIL **2/6≈33,33%**. Shipping address có object hợp lệ trong cả bốn docs, ZIP checks **4**, ZIP FAIL **2** (format của order-002 và missing của order-003), tỷ lệ **2/4=50%**.

Nếu manifest expected **5 docs** nhưng mới nhận 4, source presence `4/5=80%`. Doc thứ năm chưa có JSON instance; phải báo **missing source document** ở manifest, không thể khẳng định các field của nó có null, thiếu hay sai type.

### 14.4. Bài 4 — Correction và reorder

Các ca độc lập trên golden dataset:

| Thay đổi | order-002 issues | order-003 issues | Tổng issues | Failed documents |
|---|---:|---:|---:|---:|
| Sửa customer.id của order-002 | **5** | 3 | **8** | 2 |
| Đổi unitPrice item1 của order-002 thành 0 | **5** | 3 | **8** | 2 |
| Sửa ZIP của order-002 thành 70000 | **5** | 3 | **8** | 2 |
| Thay order-003 items string thành `[]` | 6 | **3** | **9** | 2 |
| Thay order-003 items string thành `[null]` | 6 | **3** | **9** | 2 |
| Sửa tất cả sáu lỗi order-002 | **0** | 3 | **3** | **1** |

Khi order-003 items thành `[]`, reason ở `/items` đổi **EXPECTED_ITEMS_ARRAY → EMPTY_ITEMS** nhưng chưa PASS. Khi thành `[null]`, reason **EXPECTED_ITEM_OBJECT** ở `/items/0` thay cho container type error; không tạo thêm child SKU/quantity/price errors.

Reorder hai item order-002:

```text
Before:
  /items/0/sku          BLANK_SKU
  /items/0/quantity     NON_POSITIVE_QUANTITY (qty=0)
  /items/1/quantity     NON_POSITIVE_QUANTITY (qty=-2)
  /items/1/unitPrice    NEGATIVE_UNIT_PRICE

After:
  /items/0/quantity     NON_POSITIVE_QUANTITY (qty=-2)
  /items/0/unitPrice    NEGATIVE_UNIT_PRICE
  /items/1/sku          BLANK_SKU
  /items/1/quantity     NON_POSITIVE_QUANTITY (qty=0)
```

Tổng lỗi **không đổi**, nhưng **path cho từng business item đổi**. Giữ document version và item identity khi liên kết tickets xuyên phiên bản.

### 14.5. Bài 5 — SQL và JSONB

Truy vấn trả **9 issue rows** và **2 PASS summary rows** qua `LEFT JOIN docs→issues`, tổng **11 rows**. PASS documents là order-001/order-004; `instance_location=NULL` trong dòng summary nghĩa **không có finding row**, không phải root pointer `""`.

`WITH ORDINALITY` trả 1-based (item đầu 1); JSON Pointer array indexes bắt đầu0. Phải trừ 1, nếu không sẽ chỉ sai element.

Nếu thay item0 của order-002 thành string:

- Hai lỗi cũ `/items/0/sku` và `/items/0/quantity` biến mất vì item không phải object.
- Thêm một lỗi `/items/0 EXPECTED_ITEM_OBJECT`.
- order-002 từ **6 còn 5 issues**; toàn dataset từ **9 còn 8**.

Nếu order-003 items trở thành mảng chứa một item `sku=C,quantity=1.5,unitPrice=0`, `/items EXPECTED_ITEMS_ARRAY` biến mất và lỗi mới `/items/0/quantity NON_INTEGER_QUANTITY` xuất hiện. Order-003 vẫn có ba issues nếu customer và ZIP chưa được sửa.

Validator phải xác minh parent object/array trước khi đi vào children. Cast `::numeric` trên field chưa chắc là JSON number sẽ làm query lỗi với string `"oops"`; `CASE` và `jsonb_typeof` giúp phân loại typed error thay vì làm hỏng batch. Key `shelf/row` là một **token** khi truy cập object, không được tách thành hai cấp; dùng `#> ARRAY['metadata','shelf/row','~label']`. `jsonb` không còn raw duplicate-key occurrences và byte spans; phát hiện ở parser **trước** khi đổi sang jsonb.

### 14.6. Bài 6 — Java

`NestedLocationDemo` tính **9 issues, 2 failed documents**. Resolver cho order-002 `/customer/id` trả `exists=false,value=null` vì field thiếu; order-003 `/customer` trả `exists=true,value=null` vì JSON null tồn tại.

`append` chỉ escape token mới; nếu thay tất cả dấu `/` của **toàn pointer**, sẽ phá các dấu separator vốn có giữa các levels. `Map.of` không chấp nhận null values, nên ví dụ dùng custom `obj` builder để mô phỏng JSON null.

`quantity=1.5` ⇒ `NON_INTEGER_QUANTITY`; `unitPrice=0` PASS theo rule demo. `resolve("/items/01")` phải reject `INVALID_ARRAY_INDEX` khi parent là List; nếu parent là Map với key `"01"` thì lại là object property hợp lệ.

Assertions Java có thể bị tắt, không phù hợp làm production validation. Hai bộ validator có cùng tổng9 nhưng path khác (chẳng hạn lệch index 1 đơn vị) **không đạt parity**: người dùng có thể sửa nhầm item. Phải so bộ `(document ID,rule ID,instance location,reason)` với snapshot/version tương đương.

### 14.7. Bài 7 — Mảng lồng nhau

Pointer tới status rỗng của scan thứ hai:

```text
/shipments/0/packages/0/scans/1/status
```

Parent trực tiếp là `/shipments/0/packages/0/scans/1`. Pointer tới null của dynamic key:

```text
/attributes/brand~1name/~0display
```

Parent là `/attributes/brand~1name`. Chèn một scan vào đầu mảng làm status cũ chuyển từ index1 sang index2, tức `/shipments/0/packages/0/scans/2/status` trong **phiên bản mới** nếu scan ấy vẫn tồn tại.

Một rule cross-field có thể dùng `primaryLocation=/items/1/lineTotal` và `relatedLocations=[/items/1/quantity,/items/1/unitPrice]`; nếu không có lineTotal, chọn một primary policy có lý do và vẫn giữ dependencies. Derived field từ **hai shipments** không có raw pointer duy nhất; giữ nhiều origin locations và transform/aggregation semantics.

### 14.8. Bài 8 — Version và correction

Đối với raw v1 `/lines/0/qty` và canonical v2 `/items/0/quantity`, lưu **canonical instance location + canonical snapshot** cùng `origin raw pointer/raw snapshot` và transform version. Nếu sắp xếp lại mảng, index có thể trỏ sang item khác; dùng stable item ID/source version/lineage để nhận diện.

UI patch phải kiểm document ETag/version và quyền; nếu phiên bản thay đổi, reject/reload/reattach business item identity. JSON Patch `test` giúp kiểm old value, nhưng chỉ test không đủ cho các trường hợp array reorder có business identity bị đổi. Correction e02/v2 được ghi vào run/version mới, **không xóa FAIL v1**. Broker redelivery identical không sinh issue logic mới; chỉ tăng transport receipt count.

Trong JSON Schema, `required` thường gắn lỗi ở **instance object cha**; khi UI cần expected child pointer, lưu nó như một enriched location có kind, parent và tên field thiếu. Không xóa output gốc của validator.

### 14.9. Bài 9 — Parsing, security và monitoring

JSON syntax error xảy ra trước khi tạo tree ⇒ dùng raw receipt ref, parser stage, byte span/line-column nếu parser cung cấp; **không bịa JSON Pointer**. Duplicate raw object keys cần strict parser/ingestion detection trước JSONB. Dynamic object key có thể là email/account number và làm pointer chứa PII; dashboard dùng redacted display/path template và evidence store phân quyền.

Metadata cần có: `source,tenant,documentId,documentVersion,runId,ruleId,ruleVersion,instanceSnapshotRef,coordinateSpace,instanceLocation,locationKind,parentLocation,reasonCode,outcome,detectedAt,evidenceRef,severity,owner` (và source offset/schema/ref cutoff khi có).

Snapshot/raw digest giúp chứng minh pointer đã gắn vào **đúng bản dữ liệu**; nếu tài liệu bị reorder hoặc cập nhật mà không có version, pointer có thể trỏ nhầm. Số issues giảm cùng với 90% documents không còn đến là **source presence alert**, không phải dấu hiệu tự động chất lượng tăng.

Validator bị giới hạn 100 issues phải ghi `VALIDATION_LIMIT_EXCEEDED` và partial evaluation, không PASS phần chưa chấm. Catalog chưa sẵn ⇒ SKU-reference rule **NOT_EVALUATED**, khác với SKU field thiếu trong payload là **completeness FAIL**. Ví dụ `NOT_APPLICABLE`: rule ZIP không áp cho digital-only order theo contract. `NOT_EVALUATED_DUE_TO_PARENT`: quantity rule không thể duyệt khi `items` là string, không có item objects reachable.

### 14.10. Bài 10 — Ticket, template và gate

Một order có sáu issues là **một document FAIL và sáu issue occurrences**. Với quantity violations của order-002:

```text
rule_path_template=/items/*/quantity
issue_occurrences=2
affected_documents=1
reachable_item_objects=6
quantity_rule_failure_rate=2/6≈33.33%
```

Không thay mọi token dạng số bằng wildcard, vì object key `"2026"` có thể hoàn toàn hợp lệ và không phải array index. Template cần dựa trên **schema node types**. Critical FAIL vẫn có thể chặn dù 99% fields khác PASS; severity/consumer impact không bị thay bằng trung bình.

Nếu thiếu raw source/ref, pointer chỉ định vị trên một canonical snapshot còn tồn tại, không đủ chứng minh hoặc tái xử lý raw thật. Waiver được phê duyệt không xóa historical FAIL; giữ scope/approver/expiry/permission.

Thông báo gợi ý:

> “Batch ORDER_API hiện có bốn tài liệu đã đánh giá, trong đó hai tài liệu chứa lỗi, tổng cộng chín lượt phát hiện tại các trường và phần tử xác định; đây là hai số đếm theo grain khác nhau. Nếu manifest kỳ vọng năm tài liệu, nguồn mới đạt 4/5=80% presence và tài liệu thứ năm chưa thể chấm field rules. Một số rule con ở order-003 còn bị chặn bởi kiểu container sai, nên cần theo dõi evaluation coverage riêng trước khi chứng nhận chất lượng toàn batch.”

Checklist xác minh pointer đã lưu:

1. Đúng `source/tenant/document ID` và document version.
2. `instanceSnapshotRef` còn truy cập được với đúng quyền.
3. `coordinateSpace` đúng raw/canonical; transform version phù hợp.
4. Pointer syntax/escaping hợp lệ theo RFC 6901.
5. Với `EXISTING_VALUE`, pointer resolve trong instance snapshot được chỉ định.
6. Với `EXPECTED_MISSING_PROPERTY`, parent resolve là object, missing property thực sự không tồn tại.
7. Array indices 0-based, chỉ ra đúng item ở snapshot ấy.
8. Rule ID/version và reason khớp outcome, parent prerequisites đã đánh giá.
9. Evidence/ref snapshot và raw lineage đủ để reproduce hoặc ghi rõ giới hạn.
10. Display/log đã redacted theo data classification, không thay đổi pointer evidence gốc.

## 15. Checklist triển khai ghi vị trí lỗi trong pipeline DATA_QUALITY

### 15.1. Định nghĩa nguồn và instance

1. **Source identity đầy đủ:** source, tenant, document ID, event/version và run/batch.
2. **Raw snapshot và canonical snapshot tách biệt:** có source ref/digest, coordinate space và transform lineage.
3. **Input parser có chính sách rõ:** UTF-8, duplicate keys, max depth/size, non-standard JSON và error stage.
4. **Không bịa location khi parse fail:** dùng raw byte span/line/column nếu có, không cố tạo JSON Pointer không tồn tại.
5. **Root pointer chính xác:** `""` là root, `"/"` là property tên rỗng.
6. **Schema/rule version lưu kèm:** không ghi location thiếu ngữ cảnh định nghĩa field và rule.

### 15.2. JSON Pointer và nested traversal

7. **Escape từng token:** `~→~0` rồi `/→~1`.
8. **Không double escape URI fragment:** raw pointer string và `#` fragment có contract khác.
9. **Array 0-based:** SQL `WITH ORDINALITY` trừ 1, không suy index từ vị trí row trong bảng đã reorder.
10. **Parent type guard:** chỉ đi vào object/array khi type đúng; không phát tán child FAIL giả.
11. **Missing khác null:** dùng existence flag và kiểu giá trị thực, không dựa `value==null` để phân biệt cả hai.
12. **Missing expected location có kind:** parent pointer và missing property, không giả node đã tồn tại.
13. **Số token không tự là index:** cần parent actual type; object property `"0"` và array index0 khác nhau.
14. **Giữ related locations:** cross-field/cross-record rule có thể có nhiều dependency nodes.
15. **Dynamic keys được mã hóa an toàn:** slash/tilde/Unicode và data classification được kiểm soát.

### 15.3. Rule evaluation và error ledger

16. **Outcome tách biệt:** PASS, FAIL, NOT_EVALUATED, NOT_APPLICABLE và missing result.
17. **Error có rule ID/version, reason và dimension:** pointer không tự giải thích vi phạm.
18. **Document disposition khác số issues:** một document có nhiều issue occurrences nhưng chỉ một logical document.
19. **Idempotency:** broker retry không sinh lại issue logic; evaluation attempts được lưu riêng.
20. **Ngăn cascade:** parent sai kiểu chỉ report parent issue, child rules bị blocked/not evaluated.
21. **Không coi mọi field đã đánh giá:** khi traversal bị chặn, phải ghi rule coverage hoặc reason rõ.
22. **Lưu primary/related locations và evidence:** nếu một rule liên quan nhiều trường/reference snapshots.
23. **Quarantine/review/backfill có owner:** không để issue mở vô hạn hoặc tự disappear khỏi dashboard.
24. **Waiver không xóa FAIL:** scope/approver/effective time phải có version và audit.

### 15.4. Chất lượng, monitoring và bảo mật

25. **Mẫu số đúng:** documents, field-rule evaluations, issue occurrences, source expected documents và receipts khác nhau.
26. **Group theo path template có schema:** không regex thay mọi token số bằng `*` khi không biết node type.
27. **Rule critical vẫn chặn:** không dùng tỷ lệ lỗi thấp để tự hợp thức hóa giao dịch rủi ro.
28. **Không suy source complete từ 0 issues:** manifest/heartbeat/source watermark độc lập.
29. **Không log raw sensitive data:** pointer chứa dynamic keys cũng có thể là PII.
30. **Evidence store có ACL/retention:** người dùng UI chỉ thấy dữ liệu đúng thẩm quyền.
31. **Thực thi giới hạn tài nguyên:** max payload/depth/array/issues và outcome cho partial evaluation.
32. **Kiểm tra location quality:** existing pointer phải resolve, missing pointer có parent đúng, root/array/path escapes hợp lệ.
33. **Parity SQL/Java bằng từng finding:** không chỉ so tổng count, phải so document+path+rule+reason.
34. **Version-aware correction:** document version/digest preconditions, source approval và before–after audit.
35. **Giữ các kết luận lịch sử:** không sửa pointer/FAIL trên bản cũ khi mảng thay thứ tự.

### 15.5. Bốn câu hỏi kiểm tra nhanh

**Câu 1:** Một JSON object có `customer={}`. Có thể resolve `/customer/id` thành một giá trị không?

**Đáp án:** không. Nó là **expected missing location**; parent `/customer` tồn tại và cần ghi missing property `id`.

**Câu 2:** SQL `WITH ORDINALITY` trả 2 cho phần tử mảng thứ hai. JSON Pointer phải chứa `/items/2` hay `/items/1`?

**Đáp án:** `/items/1`, vì array indexes trong JSON Pointer bắt đầu từ **0**.

**Câu 3:** Sau khi sắp xếp lại mảng, pointer cũ `/items/1/quantity` có đủ để sửa đúng item không?

**Đáp án:** không. Cần source document version/snapshot và stable item identity; nếu version đã đổi, phải kiểm tra precondition và remap.

**Câu 4:** Hai documents có tổng chín issues. Tỷ lệ documents FAIL là bao nhiêu nếu bốn documents được đánh giá?

**Đáp án:** `2/4=50%`. Số `9/4=2,25` là issues/document, **không phải 225% documents FAIL**.

## 16. Tổng kết: một vị trí lỗi đáng tin gồm những gì?

Một finding có ích cho DATA_QUALITY cần tối thiểu bốn lớp thông tin:

| Lớp | Thành phần | Vai trò |
|---|---|---|
| **Định danh** | Source/tenant/document/version/instance snapshot | Biết chính xác **bản dữ liệu nào** đang được chấm. |
| **Tọa độ** | JSON Pointer + coordinate space + location kind/parent | Biết chính xác **node nào** hoặc field **được kỳ vọng nhưng vắng**. |
| **Bằng chứng** | Rule/version/reason/outcome/reference snapshots | Biết **vì sao FAIL** và có thể reproduce hay không. |
| **Xử lý** | Severity, owner, disposition, correction/waiver, audit | Biết **ai làm gì tiếp theo** và ảnh hưởng downstream. |

Một số quy tắc quyết định:

- **Nếu đã parse được JSON tree:** dùng JSON Pointer (RFC 6901) tới node/expected location; encode tên field có `/~` và mảng dùng 0-based index.
- **Nếu parser chưa tạo tree:** dùng raw source span/parse-stage evidence, không tạo pointer giả.
- **Nếu field không tồn tại:** ghi parent pointer và location kind; đừng giả pointer resolve được.
- **Nếu parent sai kiểu:** dừng traversal con, không nhân errors.
- **Nếu array bị reorder hoặc transform đổi cấu trúc:** ghi snapshot/version/lineage, không coi pointer cũ là stable business key.
- **Nếu theo dõi chất lượng toàn pipeline:** tách source presence, document failure rate, field-rule coverage, issue occurrences và downstream gate.

**Ghi nhớ:** **Ghi đúng đường dẫn lỗi là một yêu cầu chất lượng của chính hệ thống kiểm soát dữ liệu.** Đường dẫn `/items/1/quantity` chỉ có giá trị khi đi kèm **đúng document version, JSON Pointer escaping, rule và evidence**; với field thiếu phải chỉ rõ đó là tọa độ kỳ vọng, còn với node sai kiểu phải chỉ đúng parent và không bịa lỗi con. Trong bài thực hành, **4 documents có 9 issue occurrences nhưng chỉ 2 documents FAIL**, và hai bản ghi không có lỗi chỉ PASS **các rule đã thực sự áp dụng**. Khi kết hợp **PostgreSQL JSONB, Java 17, bản ghi lỗi có provenance, giới hạn parser, quality gates và audit qua correction**, pipeline **DATA_QUALITY** có thể hướng người vận hành sửa đúng vị trí mà không làm mất lịch sử, đếm sai lỗi hoặc sửa nhầm phần tử.
