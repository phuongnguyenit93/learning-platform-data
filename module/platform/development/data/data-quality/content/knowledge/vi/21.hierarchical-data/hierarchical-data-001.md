# Kiểm tra tài liệu JSON và cấu trúc lồng nhau

Một dịch vụ nhận đơn hàng dưới dạng JSON. Tài liệu có thể **parse thành công** nhưng trường `customer` lại là `null`, `items` là một object thay vì array, một dòng hàng có `qty="2"` là chuỗi, hoặc hai phần tử cùng `lineNo`. Nếu hệ thống chỉ kiểm tra “JSON hợp lệ” rồi cho qua, báo cáo tồn kho, tiền hàng và các phép join với khách hàng có thể sai dù không có lỗi cú pháp.

Bài **“Kiểm tra tài liệu JSON và cấu trúc lồng nhau”** thuộc chương **Dữ liệu phân cấp** của module **DATA_QUALITY**. Người học sẽ kiểm tra từ lớp **cú pháp JSON → kiểu và hình dạng cây → quy tắc trên từng phần tử → quan hệ giữa các trường → kiểm tra tham chiếu và chất lượng theo nghiệp vụ**. Kết quả phải chỉ rõ **tài liệu nào, đường dẫn nào, vi phạm quy tắc gì, và quy tắc nào không thể đánh giá vì thiếu tiền đề**.

Bài có ví dụ **12 bản ghi JSON nguồn**: 11 bản có thể parse, một bản sai cú pháp; trong số 11 bản parse được có các lỗi thiếu trường lồng nhau, `null` sai vị trí, array rỗng, sai kiểu mảng, kiểu số, khóa dòng trùng, tổng tiền không khớp, đơn vị tiền tệ sai và `documentId` bị dùng lại. Với chính sách minh họa, **2 bản đạt và 10 bản có finding cần xử lý**. Người học sẽ xây một kiểm tra có thể truy vết bằng **PostgreSQL `jsonb`** và một chương trình **Java 17 dùng Jackson**, sau đó thực hành tính chỉ số, phân loại lỗi, giữ raw, quarantine và version hóa schema.

Trong **DATA_QUALITY**, không nên đồng nhất “parse được JSON” với “dữ liệu chất lượng cao”. Cần đánh giá **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; việc một trường có đúng kiểu string/number chỉ mới là một lớp bằng chứng. Tài liệu JSON lồng nhau thường làm các lỗi này **ẩn ở sâu trong cây hoặc ở mối quan hệ giữa nhiều phần tử**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **JSON syntax validation**, **schema/shape validation**, **domain validation**, **cross-field validation**, **reference validation** và **source reconciliation**.
2. Phân biệt chính xác **thuộc tính không tồn tại**, **JSON `null`**, **SQL `NULL`**, chuỗi rỗng, mảng rỗng, object rỗng và một giá trị sai kiểu.
3. Kiểm tra object/array lồng nhau, required properties, `minItems`, kiểu của từng phần tử, cardinality, giá trị enum, precision và ràng buộc giữa các node.
4. Sử dụng các cách biểu diễn path như **JSONPath**, **JSON Pointer** và PostgreSQL `#>`, `#>>` mà không nhầm chỉ số mảng.
5. Phát hiện **hai phần tử có cùng `lineNo`** dù hai object không hoàn toàn giống nhau, và phân biệt với trùng `documentId` giữa các tài liệu.
6. Hiểu rủi ro **duplicate keys** trong chính một JSON object khi parser chọn giá trị cuối, cũng như khác biệt giữa `json` và `jsonb` của PostgreSQL.
7. Xây bộ dữ liệu 12 bản ghi, giải thích vì sao có **11 parseable, 1 syntax error, 2 PASS và 10 FAIL** theo policy.
8. Viết SQL PostgreSQL parse có kiểm soát, duyệt phần tử qua `jsonb_array_elements`, sinh finding kèm path/rule và tính tổng tiền chỉ khi tiền đề hợp lệ.
9. Viết Java 17 dùng Jackson để parse nghiêm ngặt, kiểm nested tree, phát hiện khóa JSON trùng, kiểm số tiền chính xác bằng `BigInteger/BigDecimal` và ghi lỗi theo record/path.
10. Phân biệt **`FAIL`**, **`UNKNOWN`** và **`NOT_EVALUATED`** trong chuỗi rule phụ thuộc, không nhân đôi lỗi cha thành nhiều lỗi con.
11. Thiết kế version hóa schema, chính sách unknown fields, array mở rộng, limits cho độ sâu/kích thước và phòng chống lạm dụng tài nguyên khi parse.
12. Xây KPI cho **parse success, structural validity, nested completeness, item-level validity, document uniqueness, evaluation coverage, accuracy và quarantine**.
13. Thiết kế cách xử lý **raw bất biến → validation findings → review/correction → publish derived canonical**, không ghi đè tài liệu nguồn khi chưa có bằng chứng.
14. Thực hành bài tập có dữ liệu và lời giải, bao gồm edge cases **mảng không có phần tử**, **property bị omit**, **`null`** và **kiểu số JSON**.

## 2. JSON là cây dữ liệu, không phải bảng phẳng

JSON có sáu nhóm giá trị cơ bản:

| Loại JSON | Ví dụ | Ghi chú kiểm tra |
|---|---|---|
| **object** | `{"a":1}` | Chứa cặp tên thuộc tính và giá trị; cần contract về required/unknown properties |
| **array** | `[{"sku":"A"},{"sku":"B"}]` | Phải kiểm **từng phần tử**, thứ tự, độ dài và ràng buộc chéo |
| **string** | `"VN"` | Không tự là date/UUID/number chỉ vì giống định dạng |
| **number** | `120000`, `2.0`, `1e3` | Cần giới hạn số học, precision và ngữ nghĩa integer/decimal |
| **boolean** | `true`, `false` | Khác `"true"` là chuỗi |
| **null** | `null` | Thuộc tính có mặt với giá trị null, khác **không có thuộc tính** |

**Root JSON không bắt buộc là object theo cú pháp JSON.** `null`, `[]`, `123` hoặc `"hello"` vẫn có thể là JSON hợp lệ. Nếu hợp đồng của API yêu cầu một **object đơn hàng**, parser có thể thành công nhưng **schema root phải FAIL**.

Ví dụ object đơn hàng tối thiểu của bài:

~~~json
{
  "documentId": "ORD-101",
  "schemaVersion": "1.0",
  "customer": {
    "customerId": "C-101",
    "address": {
      "countryCode": "VN",
      "postalCode": "700000"
    }
  },
  "items": [
    {
      "lineNo": 1,
      "sku": "SKU-01",
      "qty": 2,
      "unitPrice": 120000
    },
    {
      "lineNo": 2,
      "sku": "SKU-02",
      "qty": 1,
      "unitPrice": 60000
    }
  ],
  "summary": {
    "currency": "VND",
    "totalAmount": 300000
  },
  "createdAt": "2026-12-09T09:00:00+07:00"
}
~~~

Trong document này, đơn hàng có **hai dòng hàng**, không phải hai đơn; grain là **một root document / một order**, còn grain của bảng `items` là **một line trong một order**.

\[
\mathrm{totalAmount}
=2\times120000+1\times60000
=\boxed{300000\ \mathrm{VND}}.
\]

Một số trường hợp JSON `items` có thể chứa **subitems** nhiều tầng (ví dụ cấu hình sản phẩm hoặc category tree), trong khi schema này chỉ cho phép **một tầng item objects**. Không tự flatten hoặc đệ quy theo mọi mảng nếu contract không chỉ định.

## 3. Sáu lớp kiểm tra độc lập nhưng có phụ thuộc

| Lớp | Câu hỏi | Lỗi mẫu | Kết quả/hành động |
|---|---|---|---|
| **1. Syntax/parse** | Chuỗi ký tự có phải JSON hợp lệ? | Thiếu dấu `}` | `JSON_SYNTAX`, quarantine raw |
| **2. Root/shape** | Root là object, `customer` object, `items` array? | `"items": {}` | `ITEMS_ARRAY_REQUIRED` |
| **3. Field/type** | Required path có mặt? Đúng kiểu? | `"qty": "2"` | `ITEM_QTY_INVALID` |
| **4. Domain/cardinality** | Value đúng enum/range? Array đủ phần tử? | `items=[]`, currency USD | `ITEMS_MIN_COUNT`, `CURRENCY_INVALID` |
| **5. Cross-field/within-document** | Dòng hàng không trùng, tổng tiền khớp? | `lineNo=1` lặp, `totalAmount` lệch | `ITEM_LINE_NO_DUPLICATE`, `TOTAL_MISMATCH` |
| **6. Cross-document/reference** | `documentId` duy nhất? Customer/SKU có thật? | Cùng `documentId` hai payload; SKU không tồn tại | `DUPLICATE_DOCUMENT_ID`, `REFERENCE_MISSING` |

**Accuracy không thể chứng minh chỉ bằng hình dạng JSON.** Một JSON có `qty=2`, `unitPrice=120000` và `totalAmount=240000` thỏa tổng tiền, nhưng vẫn có thể **sai giá so với bảng giá/hóa đơn có thẩm quyền**. Kiểm cross-field chỉ chứng minh **nhất quán nội bộ**, không phải sự thật ngoài nguồn.

Cần **rule graph** để không chấm rule con khi parent không hợp lệ:

~~~mermaid
flowchart TD
  A["Raw UTF-8 bytes"] --> B{"JSON parse hợp lệ?"}
  B -- "Không" --> C["JSON_SYNTAX; giữ raw, không truy node"]
  B -- "Có" --> D{"Root object?"}
  D -- "Không" --> E["ROOT_OBJECT_REQUIRED"]
  D -- "Có" --> F["Validate required paths, types"]
  F --> G["Validate items array + mỗi item"]
  G --> H{"Đủ tiền đề item/summary?"}
  H -- "Không" --> I["TOTAL_CHECK = NOT_EVALUATED"]
  H -- "Có" --> J["SUM(qty*unitPrice) vs totalAmount"]
  F --> K["Cross-document ID uniqueness"]
  J --> L["Findings + metrics + publish gate"]
  I --> L
  K --> L
~~~

### 3.1. FAIL, UNKNOWN, NOT_EVALUATED không đồng nghĩa

- `FAIL`: có bằng chứng rule bị vi phạm, ví dụ `qty` là string thay vì number.
- `NOT_EVALUATED`: rule **phụ thuộc** không thể chạy, ví dụ tổng tiền khi `items` không phải array. Đây không tự là một **lỗi thứ hai**.
- `UNKNOWN`: không có đủ dữ liệu tham chiếu hoặc quy trình bị lỗi, ví dụ không truy được bảng SKU master. Không tự đánh `PASS` hoặc `FAIL_REFERENCE_MISSING` nếu reference source chưa sẵn sàng.
- `NOT_APPLICABLE`: một field hoặc rule không áp dụng cho loại document đã xác định.
- `PASS`: rule đã thực sự được chạy trên **đúng input, scope và version** và không thấy vi phạm.

Một document có **parent FAIL** có thể không chấm được nhiều rule con. Không báo “15 lỗi” chỉ vì bộ validator đã ném 15 `NullPointerException` khi cố truy sâu vào `customer=null`.

## 4. Missing property khác JSON null và empty value

Xét path `$.customer.address.countryCode`:

~~~json
{"customer":{"address":{}}}
~~~

Ở đây `countryCode` **không tồn tại**; cần phân loại `MISSING_REQUIRED_PATH` nếu parent `address` hợp lệ.

~~~json
{"customer":{"address":{"countryCode":null}}}
~~~

Ở đây `countryCode` **có mặt** nhưng có **giá trị JSON null**. Nếu schema yêu cầu string `"VN"`, đây là `NULL_NOT_ALLOWED`/type failure.

~~~json
{"customer":{"address":{"countryCode":""}}}
~~~

Ở đây là **string rỗng**, một dạng giá trị **hiện diện nhưng không đáp ứng miền**. Cần rule `minLength` hoặc enum.

~~~json
{"customer":{"address":{"countryCode":"VN"}}}
~~~

Giá trị hợp lệ theo contract của bộ demo.

### 4.1. Bảng phân biệt

| Input tại một property `x` | Property có tồn tại? | JSON type | Hợp lệ nếu required string nonblank? |
|---|---|---|---|
| Bị omit | Không | Không có node | Không |
| `"x":null` | Có | null | Không |
| `"x":""` | Có | string | Không |
| `"x":" "` | Có | string | Không sau trim/whitespace policy |
| `"x":0` | Có | number | Không |
| `"x":"0"` | Có | string | Có thể hợp lệ, tùy domain |
| `"x":false` | Có | boolean | Không |
| `"x":"VN"` | Có | string | Có theo contract |

**Cẩn thận với SQL `NULL`:** PostgreSQL `jsonb` có **giá trị JSON null** `'null'::jsonb` khác với **SQL NULL**. Truy đường dẫn không tồn tại có thể trả SQL NULL, trong khi một node JSON null vẫn có `jsonb_typeof(...)= 'null'`. Nếu dùng `COALESCE` quá sớm, ta có thể làm mất ranh giới này.

### 4.2. Trường nullable và optional có nghĩa khác

- **Required + nonnullable**: property phải tồn tại và không được JSON null.
- **Required + nullable**: property phải tồn tại nhưng có thể JSON null, nếu contract cho phép.
- **Optional + nonnullable when present**: có thể bỏ qua, nhưng nếu xuất hiện phải có đúng type.
- **Optional + nullable**: cả omit và null đều hợp lệ, nhưng có thể mang hai ý nghĩa nghiệp vụ khác nhau.

JSON Schema `required` chỉ kiểm **tên thuộc tính có mặt**; để cấm `null`, schema của thuộc tính phải loại `null` khỏi `type`.

## 5. JSONPath, JSON Pointer và cách truy cập nested node

Đường dẫn có thể được diễn đạt khác nhau:

| Mục đích | Cách biểu diễn | Ví dụ |
|---|---|---|
| JSONPath thông dụng | `$.items[0].qty` | Phần tử đầu, field qty |
| JSON Pointer (RFC 6901) | `/items/0/qty` | Dùng trong API, schema errors, patch |
| PostgreSQL path array | `'{items,0,qty}'` | Với `#>` hoặc `#>>` |
| Java Jackson | `root.at("/items/0/qty")` | Truy JSON Pointer, trả MissingNode nếu thiếu |

**Chỉ số mảng trong các cách này thường bắt đầu từ 0**. Nhưng `lineNo` trong nghiệp vụ có thể bắt đầu từ 1; đây là **giá trị của field**, không phải vị trí array. `items[1].lineNo=1` có thể phát hiện duplicate với `items[0].lineNo=1`, dù hai node ở hai vị trí khác nhau.

JSON Pointer cần escape ký tự `~` thành `~0`, `/` thành `~1` trong tên property. JSONPath cần cách quote riêng nếu key chứa `.`, ngoặc hoặc khoảng trắng. Khi lưu finding có path ở production, nên chọn **một chuẩn canonical** để không nhập nhằng đường dẫn.

### 5.1. Tránh nhầm `->` và `->>` của PostgreSQL

~~~sql
SELECT
    ('{"x":null}'::jsonb -> 'x')
        AS json_null_value,
    jsonb_typeof('{"x":null}'::jsonb -> 'x')
        AS json_type_null,
    ('{"x":null}'::jsonb ->> 'x')
        AS text_value_null,

    ('{"x":null}'::jsonb ? 'x') AS key_exists,
    ('{"x":null}'::jsonb ? 'y') AS other_key_exists,

    ('{"a":{"b":3}}'::jsonb #> '{a,b}')
        AS nested_json,
    ('{"a":{"b":3}}'::jsonb #>> '{a,b}')
        AS nested_text;
~~~

Trong ví dụ:

- `->` giữ **kiểu JSONB**; `->>` trả text hoặc SQL NULL.
- `jsonb_typeof(...)` trả `'null'` khi gặp JSON null; nếu path không tồn tại, kết quả là **SQL NULL**.
- `?` kiểm top-level object key tồn tại; `? 'x'` TRUE ngay cả khi `x:null`.
- `#>`/ `#>>` theo nested path; khi không tồn tại, không tự tạo node.

Không dùng `doc->>'qty'` rồi ép số **trước khi kiểm type**; nếu chuỗi là `"hai"` hoặc object, cast có thể gây lỗi SQL và làm hỏng cả batch validation.

## 6. Hợp đồng schema cho document đơn hàng

Bộ quy tắc bài học dùng một contract **MINIMAL V1**:

| Path | Kiểu/điều kiện | Khi không đạt |
|---|---|---|
| `$` | Root phải là object | ROOT_OBJECT_REQUIRED |
| `$.documentId` | Required string theo `ORD-[0-9]{3}`, nonblank | DOCUMENT_ID_INVALID |
| `$.schemaVersion` | Required string `"1.0"` | SCHEMA_VERSION_UNSUPPORTED |
| `$.customer` | Required object | CUSTOMER_OBJECT_REQUIRED |
| `$.customer.customerId` | Required nonblank string | CUSTOMER_ID_INVALID |
| `$.customer.address` | Required object | ADDRESS_OBJECT_REQUIRED |
| `$.customer.address.countryCode` | Required string `"VN"` | COUNTRY_CODE_INVALID |
| `$.items` | Required array, tối thiểu một item | ITEMS_ARRAY_REQUIRED / ITEMS_MIN_COUNT |
| `$.items[i]` | Object | ITEM_OBJECT_REQUIRED |
| `$.items[i].lineNo` | Positive integer, không trùng trong items | ITEM_LINE_NO_INVALID / ITEM_LINE_NO_DUPLICATE |
| `$.items[i].sku` | Nonblank string | ITEM_SKU_INVALID |
| `$.items[i].qty` | Positive integer | ITEM_QTY_INVALID |
| `$.items[i].unitPrice` | Nonnegative integer **VND** | ITEM_UNIT_PRICE_INVALID |
| `$.summary` | Required object | SUMMARY_OBJECT_REQUIRED |
| `$.summary.currency` | Required `"VND"` | CURRENCY_INVALID |
| `$.summary.totalAmount` | Nonnegative integer VND | TOTAL_AMOUNT_INVALID |
| `$.createdAt` | String datetime có timezone offset, parse được | CREATED_AT_INVALID |
| Tập `items` ↔ `summary` | \(\sum qty\times unitPrice=totalAmount\) khi đủ tiền đề | TOTAL_MISMATCH |
| Toàn bộ nguồn | `documentId` duy nhất theo source/tenant/scope | DUPLICATE_DOCUMENT_ID |

Trong bài, **VND được mô tả bằng số nguyên**, không có đơn vị nghìn đồng. Một hệ khác có thể cho phép `unitPrice` là decimal với số chữ số thập phân nhất định, nhưng phải dùng **decimal chính xác**, quy tắc rounding/tax và hợp đồng currency. **Không tự ép `"2"` thành 2**: coercion có thể hợp lệ trong một bước normalization riêng có provenance, nhưng validator này chỉ chấm kiểu raw.

### 6.1. Một số điều kiện cố tình chưa được khẳng định

Ví dụ này **không** tự chứng minh:

- `customerId` tồn tại trong customer master và thuộc đúng tenant.
- `sku` là sản phẩm thực sự có bán hoặc còn hiệu lực vào `createdAt`.
- `unitPrice` khớp bảng giá hoặc hóa đơn tham chiếu.
- `createdAt` là timestamp đúng nghiệp vụ, không chỉ parse được.
- `documentId` duy nhất **toàn hệ thống** nếu các source có namespace riêng.
- Tổng tiền đã gồm VAT, phí vận chuyển, giảm giá hay hoàn tiền nếu contract thực tế cần những thành phần đó.

Các kiểm tra ấy thuộc **accuracy/referential integrity/consistency/timeliness** cần nguồn thẩm quyền và quy tắc bổ sung. Bài chọn **total = sum(qty × unitPrice)** chỉ vì policy dataset minh họa không có thuế/phí/giảm giá.

## 7. Đặt ranh giới validation cho từng phần tử mảng

Hai document có `items` cùng số phần tử vẫn có thể khác chất lượng:

~~~json
{
  "items": [
    {"lineNo":1,"sku":"SKU-A","qty":1,"unitPrice":100000},
    {"lineNo":1,"sku":"SKU-B","qty":2,"unitPrice":30000}
  ]
}
~~~

Có hai item hợp lệ về type, và tổng hai line là **160.000**, nhưng `lineNo=1` **bị trùng**. Lỗi là **ITEM_LINE_NO_DUPLICATE**; không dùng `uniqueItems:true` đơn thuần để bắt, vì hai object **không bằng nhau** và JSON Schema `uniqueItems` chỉ xét phần tử toàn bộ có trùng hay không.

Nếu array có phần tử `null`:

~~~json
{"items":[{"lineNo":1,"sku":"A","qty":1,"unitPrice":50000},null]}
~~~

phần tử thứ hai vi phạm `ITEM_OBJECT_REQUIRED`. Rule các field `qty/sku/lineNo` bên trong phần tử null nên **NOT_EVALUATED** để không tạo bốn lỗi trùng từ một nguyên nhân sai hình dạng.

Nếu array rỗng:

~~~json
{"items":[],"summary":{"currency":"VND","totalAmount":0}}
~~~

có tổng 0 hợp thức về phép cộng toán học, **nhưng vẫn vi phạm `minItems=1`**. Không cho qua chỉ vì `SUM(empty)=0`.

### 7.1. Array có thứ tự, object properties không có thứ tự nghiệp vụ

- `items[0]` và `items[1]` là **hai vị trí khác nhau**.
- Trong object, thứ tự `"qty"` trước hay sau `"sku"` không được dùng làm cơ sở quyết định chất lượng.
- Nếu thứ tự dòng hàng có ý nghĩa, dùng `lineNo` hoặc một field thứ tự có contract; không phụ thuộc việc JSON serializer giữ thứ tự key.
- Hai list có cùng item nhưng thứ tự khác có thể vẫn tương đương về tổng tiền; nhưng **thứ tự** có thể quan trọng cho workflow/sự kiện (ví dụ nhiều bước được thực hiện theo trình tự).

## 8. Duplicate JSON object keys và duplicate business IDs là hai lỗi khác nhau

Xét raw JSON:

~~~json
{"customerId":"C-100","customerId":"C-999"}
~~~

Đây không phải một cách có nghĩa để biểu diễn **hai khách hàng**. Chuẩn JSON yêu cầu **tên trong object nên duy nhất**; hành vi khi trùng key khác nhau giữa parser: có nơi lấy giá trị cuối, có nơi lấy giá trị đầu hoặc từ chối. Vì vậy, **kiểm tra sau khi đã biến thành tree/map có thể quá muộn**: thông tin rằng raw có hai key đã mất.

Trong PostgreSQL, kiểu `jsonb` chuẩn hóa object và **không giữ các key trùng**; nếu nhận raw vào `jsonb` trước rồi mới kiểm, có thể không còn phát hiện được vi phạm này. Cần **giữ raw text/bytes** và dùng **parser nghiêm ngặt có duplicate-key detection** trước normalization nếu contract cấm. Java Jackson hỗ trợ chế độ đó; phần Java sẽ bật chế độ kiểm tra.

Ngược lại:

~~~text
Record doc01: {"documentId":"ORD-101", ...}
Record doc10: {"documentId":"ORD-101", ...}
~~~

mỗi object có thể **không trùng key bên trong**, nhưng hai tài liệu **trùng business documentId**. Đây là bài toán **duy nhất trên nhiều record**: cần khóa `(source,tenant,documentId)`, window/as-of và chính sách chọn bản chính, thay vì coi hai lần gửi mặc nhiên là một đơn khác.

### 8.1. Payload giống hệt và phiên bản hợp lệ

Cùng `documentId` hai lần có thể là:

- **Redelivery/retry** cùng event ID/payload: xử lý idempotent.
- **Conflict**: hai payload khác nhau cùng khóa, nhưng không có `version` hợp lệ.
- **Correction/versioned document**: cùng ID nhưng có `documentVersion`, `effectiveAt`, `replaces`, bằng chứng và ordering rõ.
- **Gộp nhầm namespace**: cùng ID ở hai tenant/source khác nhau.

Bộ demo cố ý không có `documentVersion`; nó phân loại bản tới **sau** dùng lại `ORD-101` là **DUPLICATE_DOCUMENT_ID**. **First-wins trong demo là quy tắc phân loại để đếm**, không phải chính sách mặc định an toàn cho production.

## 9. Chọn schema cứng, schema mở và versioning

Có hai cực đoan đều rủi ro:

- **Quá lỏng:** parser cho phép mọi trường và mọi kiểu; hệ thống phát hiện lỗi tận lúc tính toán/ghi báo cáo.
- **Quá cứng:** một field tùy chọn mới từ producer làm fail toàn bộ document, dù consumer cũ có thể bỏ qua an toàn.

Một thiết kế version hóa:

| Thành phần | Hợp đồng minh họa |
|---|---|
| `schemaVersion` | `"1.0"` |
| Required fields | documentId, schemaVersion, customer, items, summary, createdAt |
| Allowed extra fields | Chấp nhận các property mới **không thay nghĩa các field đã có** |
| Nested extra fields | Cho phép `customer.loyaltyTier`, `items[i].note` nếu policy cho phép |
| Forbidden breaking change | Đổi items từ array thành object, qty từ number thành string |
| Evolution policy | Schema 1.1 có thể thêm optional; schema 2.0 cần contract/migration |
| Consumer strategy | Chọn validator theo `schemaVersion`, không mặc định version mới là 1.0 |
| Canonical normalization | Ghi source schema version và transformation version |
| Error strategy | Unknown schema version → `UNSUPPORTED_SCHEMA`, không parse rồi ép mù |

Trong bộ ví dụ, **doc12** có `sourceTag`, `customer.loyaltyTier` và `items[0].note` mà vẫn **PASS**, vì schema V1 trong bài **cho phép unknown optional properties**. Nếu nghiệp vụ cần **closed schema**, phải công bố danh sách thuộc tính cho phép và trả error khi có field lạ; không tự dùng chính sách “cấm mọi field mới” mà chưa có backward-compatibility plan.

## 10. JSON Schema giải quyết phần nào của bài toán?

JSON Schema là cách khai báo **cấu trúc, required/optional, type, enum, pattern, minItems, giới hạn số** của tài liệu. Ví dụ minh họa theo **JSON Schema Draft 2020-12** cho bộ V1:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderDocumentV1",
  "type": "object",
  "required": [
    "documentId", "schemaVersion",
    "customer", "items", "summary", "createdAt"
  ],
  "properties": {
    "documentId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{3}$"
    },
    "schemaVersion": {
      "const": "1.0"
    },
    "customer": {
      "type": "object",
      "required": ["customerId", "address"],
      "properties": {
        "customerId": {
          "type": "string",
          "minLength": 1
        },
        "address": {
          "type": "object",
          "required": ["countryCode"],
          "properties": {
            "countryCode": {
              "const": "VN"
            },
            "postalCode": {
              "type": "string"
            }
          },
          "additionalProperties": true
        }
      },
      "additionalProperties": true
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": [
          "lineNo", "sku", "qty", "unitPrice"
        ],
        "properties": {
          "lineNo": {
            "type": "integer",
            "minimum": 1
          },
          "sku": {
            "type": "string",
            "minLength": 1
          },
          "qty": {
            "type": "integer",
            "minimum": 1
          },
          "unitPrice": {
            "type": "integer",
            "minimum": 0
          }
        },
        "additionalProperties": true
      }
    },
    "summary": {
      "type": "object",
      "required": ["currency", "totalAmount"],
      "properties": {
        "currency": {
          "const": "VND"
        },
        "totalAmount": {
          "type": "integer",
          "minimum": 0
        }
      },
      "additionalProperties": true
    },
    "createdAt": {
      "type": "string",
      "format": "date-time"
    }
  },
  "additionalProperties": true
}
~~~

**Giới hạn cần công bố:**

1. JSON Schema **không tự đối chiếu** \(\sum qty\times unitPrice\) với `summary.totalAmount` bằng các keyword cơ bản này; cần custom validator hoặc business rule riêng.
2. `uniqueItems` kiểm bằng nhau **toàn phần**, không kiểm `lineNo` duy nhất theo một field.
3. Không tự kiểm `customerId`/SKU có mặt trong bảng tham chiếu hay invoice đúng.
4. Hành vi kiểm `format: "date-time"` có thể **tùy validator/chế độ format assertion**; không dựa vào annotation mà không test cấu hình.
5. `minLength:1` chấp nhận chuỗi toàn khoảng trắng; cần normalize/trim policy hoặc custom rule cho nonblank.
6. Khả năng tránh **duplicate object keys** phụ thuộc parser chạy **trước** JSON Schema validation.
7. Cần **schema registry/version pinning**, không lấy “latest schema” không rõ phiên bản để chấm lại dữ liệu lịch sử.

Có thể dùng JSON Schema như **lớp contract**, sau đó bổ sung **business checks** trên những node đủ điều kiện. Bài SQL/Java ở các mục sau triển khai logic thủ công để thấy rõ từng rule và dependency; production có thể kết hợp một JSON Schema engine đã kiểm thử với các rule custom.

## 11. Bộ dữ liệu thực hành: 12 raw documents

Grain dữ liệu là `source_record_id` — mỗi lần nhận một raw document có mã riêng (`doc01` đến `doc12`). `documentId` **nằm bên trong JSON** và được kiểm tra uniqueness **trong cùng source/tenant/phạm vi demo**.

| Raw ID | `documentId` trong JSON | Nội dung gây chú ý | Finding chính |
|---|---|---|---|
| **doc01** | ORD-101 | Hai item hợp lệ, tổng 300.000 | **PASS** |
| **doc02** | ORD-102 | Có `address={}`, thiếu `countryCode` | COUNTRY_CODE_INVALID |
| **doc03** | ORD-103 | `customer=null` | CUSTOMER_OBJECT_REQUIRED |
| **doc04** | ORD-104 | `items=[]` | ITEMS_MIN_COUNT |
| **doc05** | ORD-105 | `items` là object, không phải array | ITEMS_ARRAY_REQUIRED |
| **doc06** | ORD-106 | `items[0].qty="2"` string | ITEM_QTY_INVALID |
| **doc07** | ORD-107 | Hai item cùng `lineNo=1` | ITEM_LINE_NO_DUPLICATE |
| **doc08** | ORD-108 | Hai đơn vị × 90.000 nhưng `totalAmount=150000` | TOTAL_MISMATCH |
| **doc09** | ORD-109 | `summary.currency="USD"` trong nguồn VND | CURRENCY_INVALID |
| **doc10** | **ORD-101** | Bản nguồn mới dùng lại ID của doc01 | DUPLICATE_DOCUMENT_ID |
| **doc11** | Chưa parse được | Thiếu dấu ngoặc ở raw JSON | JSON_SYNTAX |
| **doc12** | ORD-112 | Đủ required, có vài optional properties mới | **PASS** |

### 11.1. KPI kiểm tra trước khi xử lý

| Chỉ số | Kết quả mong đợi |
|---|---:|
| Raw documents được nhận | **12** |
| JSON parse thành công | **11** |
| Lỗi cú pháp JSON | **1** |
| Tài liệu có ít nhất một finding FAIL | **10** |
| Tài liệu PASS theo toàn bộ policy | **2** |
| Số documentId phân biệt trong 11 parseable | **10** |
| Bản trùng documentId **đến sau** theo thứ tự ingest | **1** |
| Finding được phân loại ở dữ liệu demo | **10** |
| Parse success rate | **11/12 ≈ 91,67%** |
| Document pass rate (trên toàn raw) | **2/12 ≈ 16,67%** |
| Document fail rate (trên toàn raw) | **10/12 ≈ 83,33%** |

**Đếm theo grain:** cùng một document có thể có **nhiều findings** nếu nhiều rule độc lập sai; trong bộ demo, mỗi document lỗi cố tình có **một finding chính**, nên `10 findings = 10 affected documents` **chỉ đúng cho dataset này**. Với dữ liệu thật, **finding count** không được thế chỗ **affected-document count**.

Đối với `doc11`, **parse failed** nên không thể đánh giá nested schema; không báo hàng loạt lỗi “thiếu customer/items/summary” trên bytes chưa tạo thành một cây JSON. Với `doc03`, `customer=null` khiến các rule ở dưới customer **NOT_EVALUATED** thay vì tạo thêm lỗi về `customerId` và address.

### 11.2. Chú thích về chất lượng độc lập giữa nguồn và parser

JSON có thể **hợp lệ về cấu trúc nhưng sai sự thật**. Ngay cả doc01 và doc12 PASS theo **policy kiểm tra hiện có**, kết quả ấy không xác minh giá bán đã giao dịch thực tế hoặc customer/SKU thật trong master. Cần nói rõ **scope của PASS**: vượt qua bộ kiểm tra minh họa với reference/assumption đã nêu, **không phải “dữ liệu hoàn hảo”**.


## 12. PostgreSQL: lưu raw JSON text trước khi chuyển sang JSONB

Các ví dụ chạy trong **một session PostgreSQL** bằng `TEMP TABLE`; không sửa production. Luôn giữ raw text/bytes: nếu cast trực tiếp mọi message thành `jsonb`, một tài liệu malformed có thể làm lỗi cả lần INSERT; thông tin **duplicate object keys** cũng bị chuẩn hóa mất.

~~~sql
CREATE TEMP TABLE dq_demo_json_raw (
    ingest_seq INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_record_id TEXT NOT NULL UNIQUE,
    source_system TEXT NOT NULL DEFAULT 'ORDER_API',
    tenant_id TEXT NOT NULL DEFAULT 'T1',
    raw_payload TEXT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL
      DEFAULT TIMESTAMPTZ '2026-12-10 08:00+07'
);
~~~

### 12.1. Nạp 12 tài liệu mẫu

Các literal ở đây là **chuỗi SQL**. `doc11` cố ý thiếu dấu ngoặc đóng root object và chỉ được giữ ở raw text. Những thuộc tính `createdAt` đều mang timezone offset; các tài liệu parse được có cùng `schemaVersion="1.0"`.

~~~sql
INSERT INTO dq_demo_json_raw
    (source_record_id,raw_payload)
VALUES
('doc01',
 '{"documentId":"ORD-101","schemaVersion":"1.0",
 "customer":{"customerId":"C-101","address":{"countryCode":"VN","postalCode":"700000"}},
 "items":[{"lineNo":1,"sku":"SKU-01","qty":2,"unitPrice":120000},
          {"lineNo":2,"sku":"SKU-02","qty":1,"unitPrice":60000}],
 "summary":{"currency":"VND","totalAmount":300000},
 "createdAt":"2026-12-09T09:00:00+07:00"}'),
('doc02',
 '{"documentId":"ORD-102","schemaVersion":"1.0",
 "customer":{"customerId":"C-102","address":{}},
 "items":[{"lineNo":1,"sku":"SKU-03","qty":1,"unitPrice":80000}],
 "summary":{"currency":"VND","totalAmount":80000},
 "createdAt":"2026-12-09T09:01:00+07:00"}'),
('doc03',
 '{"documentId":"ORD-103","schemaVersion":"1.0",
 "customer":null,
 "items":[{"lineNo":1,"sku":"SKU-04","qty":1,"unitPrice":110000}],
 "summary":{"currency":"VND","totalAmount":110000},
 "createdAt":"2026-12-09T09:02:00+07:00"}'),
('doc04',
 '{"documentId":"ORD-104","schemaVersion":"1.0",
 "customer":{"customerId":"C-104","address":{"countryCode":"VN"}},
 "items":[],
 "summary":{"currency":"VND","totalAmount":0},
 "createdAt":"2026-12-09T09:03:00+07:00"}'),
('doc05',
 '{"documentId":"ORD-105","schemaVersion":"1.0",
 "customer":{"customerId":"C-105","address":{"countryCode":"VN"}},
 "items":{"lineNo":1,"sku":"SKU-05","qty":1,"unitPrice":50000},
 "summary":{"currency":"VND","totalAmount":50000},
 "createdAt":"2026-12-09T09:04:00+07:00"}'),
('doc06',
 '{"documentId":"ORD-106","schemaVersion":"1.0",
 "customer":{"customerId":"C-106","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-06","qty":"2","unitPrice":50000}],
 "summary":{"currency":"VND","totalAmount":100000},
 "createdAt":"2026-12-09T09:05:00+07:00"}'),
('doc07',
 '{"documentId":"ORD-107","schemaVersion":"1.0",
 "customer":{"customerId":"C-107","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-07","qty":1,"unitPrice":100000},
          {"lineNo":1,"sku":"SKU-08","qty":2,"unitPrice":30000}],
 "summary":{"currency":"VND","totalAmount":160000},
 "createdAt":"2026-12-09T09:06:00+07:00"}'),
('doc08',
 '{"documentId":"ORD-108","schemaVersion":"1.0",
 "customer":{"customerId":"C-108","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-09","qty":2,"unitPrice":90000}],
 "summary":{"currency":"VND","totalAmount":150000},
 "createdAt":"2026-12-09T09:07:00+07:00"}'),
('doc09',
 '{"documentId":"ORD-109","schemaVersion":"1.0",
 "customer":{"customerId":"C-109","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-10","qty":1,"unitPrice":75000}],
 "summary":{"currency":"USD","totalAmount":75000},
 "createdAt":"2026-12-09T09:08:00+07:00"}'),
('doc10',
 '{"documentId":"ORD-101","schemaVersion":"1.0",
 "customer":{"customerId":"C-110","address":{"countryCode":"VN"}},
 "items":[{"lineNo":1,"sku":"SKU-11","qty":1,"unitPrice":120000}],
 "summary":{"currency":"VND","totalAmount":120000},
 "createdAt":"2026-12-09T09:09:00+07:00"}'),
('doc11',
 '{"documentId":"ORD-111","customer":{"customerId":"C-111"}'),
('doc12',
 '{"documentId":"ORD-112","schemaVersion":"1.0",
 "customer":{"customerId":"C-112",
             "address":{"countryCode":"VN"},"loyaltyTier":"GOLD"},
 "items":[{"lineNo":1,"sku":"SKU-12","qty":3,
           "unitPrice":40000,"note":"promotion"}],
 "summary":{"currency":"VND","totalAmount":120000},
 "createdAt":"2026-12-09T09:11:00+07:00","sourceTag":"WEB"}');
~~~

**Nên có thêm metadata ở raw production:** tenant/source, partition/offset, event/message ID, payload hash, raw schema version, file name, checksum, encoding, received time, producer contract và retention. `source_record_id` là ID nhận message, **không** là business `documentId`.

## 13. PostgreSQL: parse có kiểm soát và phân biệt JSON null

Một hàm chỉ bắt lỗi cú pháp JSON minh họa để một record sai không làm dừng kiểm tra cả lô:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.try_parse_jsonb(
    p_raw TEXT
)
RETURNS JSONB
LANGUAGE plpgsql
AS $fn$
BEGIN
    RETURN p_raw::JSONB;
EXCEPTION
    WHEN invalid_text_representation THEN
        RETURN NULL;
END
$fn$;

CREATE TEMP VIEW dq_demo_json_parsed AS
SELECT
    r.ingest_seq,
    r.source_record_id,
    r.source_system,
    r.tenant_id,
    r.raw_payload,
    pg_temp.try_parse_jsonb(r.raw_payload) AS doc
FROM dq_demo_json_raw AS r;
~~~

Trong production, cần ghi **SQLSTATE/vị trí/lý do parse error** và xử lý trường hợp JSON number vượt miền `jsonb`. Không nên dùng `WHEN OTHERS THEN NULL` để che lỗi hạ tầng thành dữ liệu hỏng.

~~~sql
SELECT
    COUNT(*) AS raw_documents,
    COUNT(doc) AS parseable_documents,
    COUNT(*) FILTER (WHERE doc IS NULL)
        AS parse_errors,
    ROUND(100.0 * COUNT(doc) / NULLIF(COUNT(*),0),2)
        AS parse_success_pct
FROM dq_demo_json_parsed;
~~~

| raw_documents | parseable_documents | parse_errors | parse_success_pct |
|---:|---:|---:|---:|
| **12** | **11** | **1** | **91,67** |

**JSON literal `null` parse thành công**, được biểu diễn bằng giá trị `'null'::jsonb`, khác SQL NULL. Nếu root contract yêu cầu object, đó là **ROOT_OBJECT_REQUIRED** chứ không phải `JSON_SYNTAX`.

~~~sql
SELECT
    ('{"x":null}'::jsonb ? 'x') AS has_x,
    jsonb_typeof('{"x":null}'::jsonb->'x')
        AS type_of_x,
    ('{"x":null}'::jsonb ? 'y') AS has_y,
    jsonb_typeof('{"x":null}'::jsonb->'y')
        AS type_of_missing_y;
~~~

Kết quả `has_x=TRUE`, `type_of_x='null'`, `has_y=FALSE`; `type_of_missing_y` là SQL NULL. Hai trường hợp có thể cùng trả SQL NULL nếu lấy text bằng `->>`, nhưng ý nghĩa DQ khác nhau.

## 14. PostgreSQL: helper kiểm JSON integer và datetime

Trong bộ mẫu, `unitPrice/totalAmount` dùng **số nguyên VND**. Kiểm type JSON trước khi chuyển sang `NUMERIC`. `"2"` (string) không được im lặng ép thành 2, nhưng JSON number `2.0` có giá trị toán học nguyên.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.is_positive_integer(
    p_value JSONB
)
RETURNS BOOLEAN LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE v_number NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(p_value),'missing')
       <> 'number' THEN
        RETURN FALSE;
    END IF;
    v_number := p_value::TEXT::NUMERIC;
    RETURN v_number>0 AND v_number=trunc(v_number);
END
$fn$;

CREATE OR REPLACE FUNCTION pg_temp.is_nonnegative_integer(
    p_value JSONB
)
RETURNS BOOLEAN LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE v_number NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(p_value),'missing')
       <> 'number' THEN
        RETURN FALSE;
    END IF;
    v_number := p_value::TEXT::NUMERIC;
    RETURN v_number>=0 AND v_number=trunc(v_number);
END
$fn$;
~~~

Hàm kiểm ISO datetime với timezone offset **giây nguyên theo contract của bài**:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.valid_iso_offset(
    p_text TEXT
)
RETURNS BOOLEAN LANGUAGE plpgsql
AS $fn$
BEGIN
    IF p_text IS NULL
       OR p_text !~ (
          '^[0-9]{4}-[0-9]{2}-[0-9]{2}T'
          || '[0-9]{2}:[0-9]{2}:[0-9]{2}'
          || '(Z|[+-][0-9]{2}:[0-9]{2})$'
       )
    THEN
        RETURN FALSE;
    END IF;
    PERFORM p_text::TIMESTAMPTZ;
    RETURN TRUE;
EXCEPTION
    WHEN invalid_datetime_format
      OR datetime_field_overflow THEN
        RETURN FALSE;
END
$fn$;
~~~

Đây là **validity gate theo định dạng/parse**, không chứng minh `createdAt` đúng nghiệp vụ, clock không lệch hoặc đơn nằm trong SLA. Nếu producer có milliseconds/fractional seconds, regex phải đổi theo schema version.

## 15. PostgreSQL: tạo finding theo path và rule

~~~sql
CREATE TEMP TABLE dq_demo_json_findings (
    source_record_id TEXT NOT NULL
        REFERENCES dq_demo_json_raw(source_record_id),
    json_path TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL DEFAULT 'FAIL'
        CHECK (outcome='FAIL'),
    reason TEXT NOT NULL,
    PRIMARY KEY (source_record_id,json_path,rule_id)
);
~~~

Mỗi finding có **grain `(source_record_id,json_path,rule_id)`**. Production cần thêm `run_id`, `rule_version`, `schema_version`, severity, evidence, evaluated_at, source snapshot và owner; không lấy exception text không ổn định thay reason code.

### 15.1. Syntax và root type

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$','JSON_SYNTAX',
       'Raw document cannot be parsed as JSONB'
FROM dq_demo_json_parsed
WHERE doc IS NULL;

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$','ROOT_OBJECT_REQUIRED',
       'Root must be JSON object'
FROM dq_demo_json_parsed
WHERE doc IS NOT NULL
  AND jsonb_typeof(doc)<>'object';
~~~

`doc11` có `JSON_SYNTAX`; không tạo các lỗi “thiếu customer/items” khi chưa parse được JSON.

### 15.2. Các field top-level và customer

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.documentId',
       'DOCUMENT_ID_INVALID',
       'Required documentId must match ORD-[0-9]{3}'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND NOT COALESCE(
    jsonb_typeof(doc->'documentId')='string'
    AND (doc->>'documentId') ~ '^ORD-[0-9]{3}$',
    FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.schemaVersion',
       'SCHEMA_VERSION_UNSUPPORTED',
       'Expected schemaVersion string 1.0'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND NOT COALESCE(
    jsonb_typeof(doc->'schemaVersion')='string'
    AND (doc->>'schemaVersion')='1.0',
    FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.customer',
       'CUSTOMER_OBJECT_REQUIRED',
       'customer must be JSON object'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND jsonb_typeof(doc->'customer')
      IS DISTINCT FROM 'object';

-- Chỉ đánh giá rule con khi parent customer là object.
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.customer.customerId',
       'CUSTOMER_ID_INVALID','Required nonblank string'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'customer')='object'
  AND NOT COALESCE(
    jsonb_typeof(doc#>'{customer,customerId}')='string'
    AND btrim(doc#>>'{customer,customerId}')<>'',
    FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.customer.address',
       'ADDRESS_OBJECT_REQUIRED','address must be object'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'customer')='object'
  AND jsonb_typeof(doc#>'{customer,address}')
      IS DISTINCT FROM 'object';

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,
       '$.customer.address.countryCode',
       'COUNTRY_CODE_INVALID','Expected string VN'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc#>'{customer,address}')='object'
  AND NOT COALESCE(
    jsonb_typeof(
      doc#>'{customer,address,countryCode}'
    )='string'
    AND (doc#>>'{customer,address,countryCode}')='VN',
    FALSE
  );
~~~

Kết quả: `doc02` có **COUNTRY_CODE_INVALID**, `doc03` có **CUSTOMER_OBJECT_REQUIRED**. Với `customer=null`, các rule con phải **NOT_EVALUATED**, không nhân lỗi giả.

### 15.3. Items, summary và createdAt

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.items','ITEMS_ARRAY_REQUIRED',
       'items must be array'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND jsonb_typeof(doc->'items')
      IS DISTINCT FROM 'array';

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.items','ITEMS_MIN_COUNT',
       'items must not be empty'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND CASE
    WHEN jsonb_typeof(doc->'items')='array'
      THEN jsonb_array_length(doc->'items')=0
    ELSE FALSE
  END;

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.summary',
       'SUMMARY_OBJECT_REQUIRED','summary must be object'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND jsonb_typeof(doc->'summary')
      IS DISTINCT FROM 'object';

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.summary.currency',
       'CURRENCY_INVALID','Expected VND'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'summary')='object'
  AND NOT COALESCE(
    jsonb_typeof(doc#>'{summary,currency}')='string'
    AND (doc#>>'{summary,currency}')='VND',FALSE
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.summary.totalAmount',
       'TOTAL_AMOUNT_INVALID',
       'Expected nonnegative integer VND'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'summary')='object'
  AND NOT pg_temp.is_nonnegative_integer(
    doc#>'{summary,totalAmount}'
  );

INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT source_record_id,'$.createdAt',
       'CREATED_AT_INVALID',
       'Expected datetime with timezone offset'
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc)='object'
  AND NOT CASE
    WHEN jsonb_typeof(doc->'createdAt')='string'
      THEN pg_temp.valid_iso_offset(doc->>'createdAt')
    ELSE FALSE
  END;
~~~

Ở bộ demo, `doc04` vi phạm **ITEMS_MIN_COUNT**, `doc05` vi phạm **ITEMS_ARRAY_REQUIRED**, `doc09` vi phạm **CURRENCY_INVALID**. Việc `totalAmount=0` ở doc04 có đúng kiểu không **cho phép** mảng `items=[]` được thông qua.


## 16. PostgreSQL: duyệt từng phần tử của mảng items

Một kiểm tra chỉ xét `items[0]` có thể bỏ sót phần tử lỗi ở `items[1]` hoặc sâu hơn. Dùng `jsonb_array_elements` để duyệt **mọi phần tử**, lấy vị trí theo chỉ số **0-based**.

Để không gây exception khi `items` là object/null/missing, chỉ mở những node thật sự có JSON type array; các trường hợp sai shape đã có finding `ITEMS_ARRAY_REQUIRED` ở bước trước.

~~~sql
CREATE TEMP VIEW dq_demo_json_items AS
SELECT
    p.source_record_id,
    e.ordinality::INTEGER-1 AS item_index,
    e.item
FROM dq_demo_json_parsed AS p
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(p.doc->'items')='array'
        THEN p.doc->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(item,ordinality)
WHERE jsonb_typeof(p.doc)='object';
~~~

### 16.1. Phần tử không phải JSON object

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,
    format('$.items[%s]',item_index),
    'ITEM_OBJECT_REQUIRED',
    'Every item must be JSON object'
FROM dq_demo_json_items
WHERE jsonb_typeof(item)<>'object';
~~~

Nếu array chứa `null`, `"abc"` hoặc số thay cho object, chỉ tạo finding **ITEM_OBJECT_REQUIRED** trên vị trí đó; các rule `qty/lineNo/sku/unitPrice` trong phần tử ấy nên `NOT_EVALUATED`.

### 16.2. Các field trên từng item object

~~~sql
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    i.source_record_id,
    format('$.items[%s].%s',i.item_index,r.field_name),
    r.rule_id,r.reason
FROM dq_demo_json_items AS i
CROSS JOIN LATERAL (
    VALUES
    (
      'lineNo','ITEM_LINE_NO_INVALID',
      pg_temp.is_positive_integer(i.item->'lineNo'),
      'lineNo must be positive integer'
    ),
    (
      'sku','ITEM_SKU_INVALID',
      COALESCE(
        jsonb_typeof(i.item->'sku')='string'
        AND btrim(i.item->>'sku')<>'',FALSE
      ),
      'sku must be nonblank string'
    ),
    (
      'qty','ITEM_QTY_INVALID',
      pg_temp.is_positive_integer(i.item->'qty'),
      'qty must be positive integer'
    ),
    (
      'unitPrice','ITEM_UNIT_PRICE_INVALID',
      pg_temp.is_nonnegative_integer(i.item->'unitPrice'),
      'unitPrice must be nonnegative integer VND'
    )
) AS r(field_name,rule_id,is_valid,reason)
WHERE jsonb_typeof(i.item)='object'
  AND NOT r.is_valid;
~~~

Kết quả: `doc06` có finding `$.items[0].qty` với **ITEM_QTY_INVALID** do `"2"` là string. `doc05` không tạo lỗi item giả: root `items` của nó không phải array, nên hàm duyệt không có phần tử để kiểm.

### 16.3. Kiểm tra trùng lineNo theo từng tài liệu

~~~sql
WITH valid_lines AS (
    SELECT
        source_record_id,
        (item->>'lineNo')::NUMERIC AS line_no,
        item_index
    FROM dq_demo_json_items
    WHERE jsonb_typeof(item)='object'
      AND pg_temp.is_positive_integer(item->'lineNo')
),
duplicates AS (
    SELECT
        source_record_id,line_no,
        COUNT(*) AS occurrences
    FROM valid_lines
    GROUP BY source_record_id,line_no
    HAVING COUNT(*)>1
)
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,'$.items',
    'ITEM_LINE_NO_DUPLICATE',
    format('lineNo %s appears %s times',
           line_no,occurrences)
FROM duplicates;
~~~

Kết quả: `doc07` có **ITEM_LINE_NO_DUPLICATE** vì hai item cùng `lineNo=1`. Dù mỗi item có một `sku` và giá khác nhau, **giá trị lineNo phải duy nhất theo order**. Nếu cùng lineNo xuất hiện ba lần, số cặp trùng có thể nhiều hơn một; metric cần nói rõ đếm **nhóm giá trị trùng**, **phần tử trong nhóm** hay **cặp trùng**.

## 17. PostgreSQL: đối soát tổng tiền chỉ khi đủ tiền đề

Một document có `qty="2"` chưa đủ dữ liệu **đúng kiểu** để chấm rule tổng. Không nên thay chuỗi sai bằng 0 rồi báo `TOTAL_MISMATCH`, vì sẽ đếm **một sai kiểu thành hai lỗi**. Thay vào đó lưu **ITEM_QTY_INVALID=FAIL** và **TOTAL_CHECK=NOT_EVALUATED**.

### 17.1. Tính cờ hợp lệ và tổng của mỗi line

~~~sql
CREATE TEMP VIEW dq_demo_json_item_checks AS
SELECT
    i.source_record_id,i.item_index,i.item,
    COALESCE(
      jsonb_typeof(i.item)='object'
      AND pg_temp.is_positive_integer(i.item->'lineNo')
      AND COALESCE(
        jsonb_typeof(i.item->'sku')='string'
        AND btrim(i.item->>'sku')<>'',FALSE
      )
      AND pg_temp.is_positive_integer(i.item->'qty')
      AND pg_temp.is_nonnegative_integer(
        i.item->'unitPrice'
      ),
      FALSE
    ) AS item_is_valid,
    CASE
      WHEN pg_temp.is_positive_integer(i.item->'qty')
       AND pg_temp.is_nonnegative_integer(
           i.item->'unitPrice'
       )
      THEN
        (i.item->>'qty')::NUMERIC
        * (i.item->>'unitPrice')::NUMERIC
      ELSE NULL
    END AS computed_line_amount_vnd
FROM dq_demo_json_items AS i;
~~~

**`CASE` bảo vệ phép cast numeric**: chỉ nhân khi validator đã xác nhận số JSON phù hợp. Không gọi `COALESCE((item->>'qty')::numeric,0)` trên mọi node, vì chuỗi không phải số có thể gây lỗi SQL hoặc bị ép không đúng nghiệp vụ.

### 17.2. So tổng khi tất cả items hợp lệ

~~~sql
WITH rollup AS (
    SELECT
        source_record_id,
        COUNT(*) AS item_count,
        COUNT(*) FILTER (
          WHERE NOT item_is_valid
        ) AS invalid_item_count,
        SUM(computed_line_amount_vnd)
          AS calculated_total_vnd
    FROM dq_demo_json_item_checks
    GROUP BY source_record_id
),
eligible AS (
    SELECT
        p.source_record_id,
        r.calculated_total_vnd,
        (p.doc#>>'{summary,totalAmount}')::NUMERIC
          AS declared_total_vnd
    FROM dq_demo_json_parsed AS p
    JOIN rollup AS r
      ON r.source_record_id=p.source_record_id
    WHERE jsonb_typeof(p.doc->'items')='array'
      AND r.item_count>0
      AND r.invalid_item_count=0
      AND jsonb_typeof(p.doc->'summary')='object'
      AND pg_temp.is_nonnegative_integer(
          p.doc#>'{summary,totalAmount}'
      )
)
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,
    '$.summary.totalAmount',
    'TOTAL_MISMATCH',
    format(
      'Calculated %s VND but declared %s VND',
      calculated_total_vnd,declared_total_vnd
    )
FROM eligible
WHERE calculated_total_vnd<>declared_total_vnd;
~~~

Kết quả: chỉ `doc08` có **TOTAL_MISMATCH**:

\[
2\times90000=180000\text{ VND}
\]

nhưng `totalAmount=150000`; sai lệch **30.000 VND**.

Với `doc07`, mặc dù `lineNo` bị trùng, mỗi dòng có type hợp lệ và tổng \(\,100000+2\times30000=160000\,\) khớp, nên lỗi duy nhất là **trùng dòng theo key**. Nếu chính sách coi `lineNo` trùng làm phép tổng không còn ý nghĩa nghiệp vụ, có thể gán TOTAL_CHECK=`NOT_EVALUATED` thay vì PASS; cần quy định dependency rõ.

**Giới hạn:** trong hệ thống thực có VAT, discount, fees, refunds hoặc nhiều currency, `totalAmount` không nhất thiết bằng \(\sum qty\times unitPrice\). Phải pin **formula version, unit/currency và rounding policy**; ví dụ này chọn đúng một công thức đơn giản để minh họa.

## 18. PostgreSQL: phát hiện trùng documentId giữa các tài liệu

Raw `doc01` và `doc10` cùng `documentId="ORD-101"` nhưng nội dung khác. Đây là **business key uniqueness conflict giữa hai raw records**, không phải duplicate JSON object key.

Chính sách **đếm minh họa**: bản đến sau theo `ingest_seq` nhận finding; bản trước vẫn được giữ làm candidate. Production phải so source version, idempotency key, event time, authority và correction intent trước khi chọn bản nào là canonical.

~~~sql
WITH ranked AS (
    SELECT
        source_record_id,
        doc->>'documentId' AS document_id,
        ROW_NUMBER() OVER (
          PARTITION BY source_system,tenant_id,
                       doc->>'documentId'
          ORDER BY ingest_seq
        ) AS occurrence_rank
    FROM dq_demo_json_parsed
    WHERE jsonb_typeof(doc)='object'
      AND jsonb_typeof(doc->'documentId')='string'
      AND (doc->>'documentId') ~ '^ORD-[0-9]{3}$'
)
INSERT INTO dq_demo_json_findings
    (source_record_id,json_path,rule_id,reason)
SELECT
    source_record_id,
    '$.documentId','DUPLICATE_DOCUMENT_ID',
    'Later arrival reuses documentId in same source/tenant'
FROM ranked
WHERE occurrence_rank>1;
~~~

Kết quả: `doc10` nhận **DUPLICATE_DOCUMENT_ID**. Nếu KPI đếm **mọi record tham gia một nhóm ID trùng**, số record là **2** (doc01, doc10); nếu đếm **những lần xuất hiện bổ sung**, số là **1**. Chọn đúng grain và sample denominator.

**Không dùng `DISTINCT documentId` để âm thầm bỏ bản trùng**: sẽ che xung đột và có thể làm mất một correction hợp lệ.

## 19. PostgreSQL: findings và KPI sau tất cả các bước

~~~sql
SELECT
    source_record_id,json_path,rule_id,reason
FROM dq_demo_json_findings
ORDER BY source_record_id,rule_id;
~~~

Kết quả mong đợi:

| source_record_id | json_path | rule_id |
|---|---|---|
| doc02 | `$.customer.address.countryCode` | COUNTRY_CODE_INVALID |
| doc03 | `$.customer` | CUSTOMER_OBJECT_REQUIRED |
| doc04 | `$.items` | ITEMS_MIN_COUNT |
| doc05 | `$.items` | ITEMS_ARRAY_REQUIRED |
| doc06 | `$.items[0].qty` | ITEM_QTY_INVALID |
| doc07 | `$.items` | ITEM_LINE_NO_DUPLICATE |
| doc08 | `$.summary.totalAmount` | TOTAL_MISMATCH |
| doc09 | `$.summary.currency` | CURRENCY_INVALID |
| doc10 | `$.documentId` | DUPLICATE_DOCUMENT_ID |
| doc11 | `$` | JSON_SYNTAX |

### 19.1. Tạo quality status theo raw record

~~~sql
CREATE TEMP VIEW dq_demo_json_document_status AS
SELECT
    r.source_record_id,
    p.doc IS NOT NULL AS parse_success,
    COUNT(f.rule_id) AS finding_count,
    CASE
      WHEN COUNT(f.rule_id)=0 THEN 'PASS'
      ELSE 'FAIL'
    END AS quality_status
FROM dq_demo_json_raw AS r
JOIN dq_demo_json_parsed AS p
  ON p.source_record_id=r.source_record_id
LEFT JOIN dq_demo_json_findings AS f
  ON f.source_record_id=r.source_record_id
GROUP BY r.source_record_id,p.doc;

SELECT *
FROM dq_demo_json_document_status
ORDER BY source_record_id;
~~~

`doc01` và `doc12` PASS, các bản khác FAIL. **Đây là phép tổng hợp dành riêng cho bộ demo** khi tất cả rule cần thiết đều đã chạy và không có nguồn reference bị lỗi. Với production, **không findings không tự đồng nghĩa PASS** nếu validator thiếu coverage, chưa chạy đủ rules hoặc external reference chưa sẵn sàng. Phải lưu evaluation manifest/run status và phân biệt UNKNOWN, NOT_EVALUATED.

### 19.2. Đo parse success và document pass

~~~sql
SELECT
    COUNT(*) AS raw_documents,
    COUNT(*) FILTER (
      WHERE parse_success
    ) AS parsed_count,
    COUNT(*) FILTER (
      WHERE quality_status='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
      WHERE quality_status='FAIL'
    ) AS fail_count,
    SUM(finding_count) AS finding_total,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE parse_success)
      / NULLIF(COUNT(*),0),2
    ) AS parse_success_pct,
    ROUND(
      100.0 * COUNT(*) FILTER (
          WHERE quality_status='PASS'
      ) / NULLIF(COUNT(*),0),2
    ) AS document_pass_pct
FROM dq_demo_json_document_status;
~~~

Kết quả:

| raw_documents | parsed_count | pass_count | fail_count | finding_total | parse_success_pct | document_pass_pct |
|---:|---:|---:|---:|---:|---:|---:|
| **12** | **11** | **2** | **10** | **10** | **91,67** | **16,67** |

**Tỷ lệ PASS trên tất cả raw** là \(2/12\approx16{,}67\%\). **Conditional pass rate** trên tài liệu parse được là \(2/11\approx18{,}18\%\). Hai mẫu số khác nhau; không chỉ công bố con số đẹp hơn và bỏ qua bản malformed.

~~~sql
SELECT
    rule_id,
    COUNT(*) AS findings,
    COUNT(DISTINCT source_record_id)
      AS affected_documents
FROM dq_demo_json_findings
GROUP BY rule_id
ORDER BY rule_id;
~~~

Bộ mẫu có **10 rule_id khác nhau**, mỗi rule một finding. Trong thực tế, một document có thể sai nhiều phần tử và nhiều rule độc lập; **finding count** và **affected-document count** thường không bằng nhau.

### 19.3. Map sang chiều chất lượng

| Rule group | Chiều chất lượng |
|---|---|
| JSON_SYNTAX, ROOT_OBJECT_REQUIRED | Validity/structural integrity |
| CUSTOMER/COUNTRY_CODE/ITEMS_MIN_COUNT | Completeness + validity |
| ITEM_QTY, ITEM_UNIT_PRICE, CURRENCY | Validity/domain |
| ITEM_LINE_NO_DUPLICATE, DUPLICATE_DOCUMENT_ID | Uniqueness |
| TOTAL_MISMATCH | Consistency giữa các trường |
| Customer/SKU reference bên ngoài | Referential integrity + accuracy |
| CREATED_AT, freshness | Timeliness |
| External master unavailable | UNKNOWN, evaluation coverage |

Khi xây quality score, một nguyên nhân sai cấu trúc không nên bị phạt nhiều lần vì tạo chuỗi rule con NOT_EVALUATED. Muốn chấm điểm cần khai báo **grain của lỗi, mức quan trọng và dependency**, không chỉ cộng số finding.

## 20. PostgreSQL JSONPath và giới hạn của indexing

PostgreSQL có `jsonb_path_exists`, `jsonb_path_query`, `jsonb_array_elements` và `jsonb_object_keys`. Chúng hữu ích cho profiling nhưng không thay thế toàn bộ custom business validation.

### 20.1. Tìm phần tử có qty là string

~~~sql
SELECT source_record_id
FROM dq_demo_json_parsed
WHERE jsonb_typeof(doc->'items')='array'
  AND jsonb_path_exists(
    doc,
    '$.items[*] ? (@.qty.type() == "string")'
  )
ORDER BY source_record_id;
~~~

Dự kiến chỉ `doc06`. Khi dùng JSONPath, cần kiểm rõ **lax/strict semantics**, cấu hình và cách nó xử lý path missing; đừng coi “không match” là bằng chứng mọi field hợp lệ nếu query chưa duyệt hết trường hợp lỗi shape.

### 20.2. Kiểm tra thuộc tính root ngoài catalog

~~~sql
SELECT
    p.source_record_id,
    k.key_name AS unexpected_root_key
FROM dq_demo_json_parsed AS p
CROSS JOIN LATERAL jsonb_object_keys(
    CASE
      WHEN jsonb_typeof(p.doc)='object'
        THEN p.doc
      ELSE '{}'::jsonb
    END
) AS k(key_name)
WHERE k.key_name NOT IN (
    'documentId','schemaVersion',
    'customer','items','summary','createdAt'
)
ORDER BY p.source_record_id,k.key_name;
~~~

Kết quả: `doc12/sourceTag`. **Đây không phải FAIL** theo schema V1 mở của bài. Với closed schema, phải ghi rõ `additionalProperties=false`, version hóa catalog field và kiểm backward compatibility trước khi dùng hard gate.

### 20.3. Index không bảo đảm đúng JSON

GIN indexes hỗ trợ một số truy vấn containment/path, expression indexes giúp lọc thuộc tính hay dùng, unique index trên business key của canonical layer có thể ngăn trùng theo một scope đã định nghĩa. Nhưng:

- Không có index tự chứng minh `sum(qty*unitPrice)=totalAmount`.
- Một index trên `doc->>'documentId'` không bao phủ raw malformed.
- Index không khôi phục được duplicate JSON object keys đã bị `jsonb` chuẩn hóa.
- Nếu tạo index trên mọi path tùy ý, ingestion/storage và cardinality có thể tăng mạnh.
- Validation vẫn phải đọc đúng **snapshot/version/source/tenant**.

## 21. Dữ liệu lồng nhau cần kiểm accuracy và reference theo đúng as-of

Một JSON đúng schema vẫn có thể sai ngoài đời:

| Rule | Nguồn tham chiếu cần thiết | Rủi ro nếu bỏ |
|---|---|---|
| `customerId` tồn tại | Customer master đúng tenant/as-of | Gán nhầm khách hàng |
| `sku` hợp lệ | Product catalog/effective interval | SKU hết hiệu lực |
| `unitPrice` đúng | Price history, promotions, currency | Tiền nội bộ khớp nhưng giá sai |
| `totalAmount` đúng | Tax/discount/shipping/rounding contract | Báo doanh thu sai |
| `createdAt` đúng | Source event time, timezone, SLA | Lệch partition/time window |
| `documentId` duy nhất | Source + tenant + document/version | Gộp nhầm bản sửa |

Nếu reference source không có mặt, rule accuracy/referential integrity nên `UNKNOWN`, không tự gán PASS. Nếu schema mới thêm `discounts`, phép tổng phải dùng **formula version** mới thay vì tiếp tục áp \(\sum qty\times unitPrice\) cho mọi document cũ.

**Quy trình version hóa:** giữ `raw_schema_version`, `validation_policy_version`, `normalization_version`, `reference_snapshot_id`, `evaluation_run_id` và `effective_at`. Khi revalidate dữ liệu lịch sử theo rule mới, tạo **evaluation version mới**; không ghi đè quyết định cũ khiến báo cáo không thể tái lập.


## 22. Java 17: parse nghiêm ngặt và kiểm tra cây JSON

**JDK 17 không cung cấp sẵn JSON tree parser đầy đủ trong thư viện chuẩn**. Ví dụ dùng **Jackson 2.x** làm dependency ngoài để:

- Parse JSON bằng `ObjectMapper.readTree`.
- Bật **STRICT_DUPLICATE_DETECTION** ngay trong parser, trước khi biến thành `Map/JsonNode`.
- Giữ số theo `BigDecimal`, tính amount bằng `BigInteger` để tránh `double` khi kiểm tiền.
- Phân biệt `MissingNode/null`, sai type và các field được omit.
- Tạo `Finding(path,ruleId)`, không tạo lỗi con khi parent sai shape.
- Phân loại trùng `documentId` theo thứ tự raw trong **một nguồn/tenant** giả định.

Ví dụ dependency Maven:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.3</version>
  </dependency>
</dependencies>
~~~

Đây là **phiên bản minh họa**; khi chạy thực cần dùng bản Jackson được tổ chức phê duyệt, kiểm security advisories và pin version qua BOM/dependency lock. Lớp Java sau giả định source/tenant cố định `ORDER_API/T1` cho toàn bộ 12 raw documents; môi trường nhiều tenant phải đặt namespace vào khóa uniqueness.

### 22.1. Validator và dữ liệu mẫu Java 17

Lưu lớp `NestedJsonQualityDemo.java` trong dự án có dependency Jackson.

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.math.BigInteger;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class NestedJsonQualityDemo {
    static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build());

    static {
        MAPPER.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    static final Pattern DOC_ID =
        Pattern.compile("^ORD-[0-9]{3}$");

    static final Pattern OFFSET_TIME = Pattern.compile(
        "^[0-9]{4}-[0-9]{2}-[0-9]{2}T" +
        "[0-9]{2}:[0-9]{2}:[0-9]{2}" +
        "(Z|[+-][0-9]{2}:[0-9]{2})$");

    record Raw(String recordId, String json) {}
    record Finding(String path, String ruleId) {}

    record Verdict(
        boolean parsed, boolean totalEvaluated,
        List<Finding> findings
    ) {
        Verdict {
            findings = List.copyOf(findings);
        }
        boolean pass() {
            return findings.isEmpty();
        }
    }

    static void add(
        List<Finding> errors, String path, String rule
    ) {
        errors.add(new Finding(path,rule));
    }

    static boolean textNotBlank(JsonNode n) {
        return n != null && n.isTextual()
            && !n.asText().isBlank();
    }

    static BigInteger integerOrNull(JsonNode n) {
        if (n == null || !n.isNumber()) {
            return null;
        }
        try {
            return n.decimalValue().toBigIntegerExact();
        } catch (ArithmeticException ex) {
            return null;
        }
    }

    static boolean positive(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() > 0;
    }

    static boolean nonnegative(JsonNode n) {
        BigInteger x = integerOrNull(n);
        return x != null && x.signum() >= 0;
    }

    static boolean dateWithOffset(JsonNode n) {
        if (n == null || !n.isTextual()
            || !OFFSET_TIME.matcher(n.asText()).matches()) {
            return false;
        }
        try {
            OffsetDateTime.parse(
                n.asText(),DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            return true;
        } catch (DateTimeParseException ex) {
            return false;
        }
    }

    static Verdict validate(Raw raw, Set<String> seenIds) {
        List<Finding> errors = new ArrayList<>();
        JsonNode root;
        try {
            root = MAPPER.readTree(raw.json());
        } catch (JsonProcessingException ex) {
            add(errors,"$","JSON_PARSE_REJECTED");
            return new Verdict(false,false,errors);
        }

        if (root == null || !root.isObject()) {
            add(errors,"$","ROOT_OBJECT_REQUIRED");
            return new Verdict(true,false,errors);
        }

        JsonNode docId = root.get("documentId");
        if (!textNotBlank(docId)
            || !DOC_ID.matcher(docId.asText()).matches()) {
            add(errors,"$.documentId","DOCUMENT_ID_INVALID");
        } else if (!seenIds.add(docId.asText())) {
            add(errors,"$.documentId","DUPLICATE_DOCUMENT_ID");
        }

        JsonNode schema = root.get("schemaVersion");
        if (schema == null || !schema.isTextual()
            || !"1.0".equals(schema.asText())) {
            add(errors,"$.schemaVersion",
                "SCHEMA_VERSION_UNSUPPORTED");
        }

        JsonNode customer = root.get("customer");
        if (customer == null || !customer.isObject()) {
            add(errors,"$.customer","CUSTOMER_OBJECT_REQUIRED");
        } else {
            if (!textNotBlank(customer.get("customerId"))) {
                add(errors,"$.customer.customerId",
                    "CUSTOMER_ID_INVALID");
            }

            JsonNode address = customer.get("address");
            if (address == null || !address.isObject()) {
                add(errors,"$.customer.address",
                    "ADDRESS_OBJECT_REQUIRED");
            } else {
                JsonNode country = address.get("countryCode");
                if (country == null || !country.isTextual()
                    || !"VN".equals(country.asText())) {
                    add(errors,
                        "$.customer.address.countryCode",
                        "COUNTRY_CODE_INVALID");
                }
            }
        }

        JsonNode items = root.get("items");
        boolean canCheckTotal = false;
        BigInteger computed = BigInteger.ZERO;

        if (items == null || !items.isArray()) {
            add(errors,"$.items","ITEMS_ARRAY_REQUIRED");
        } else if (items.size() == 0) {
            add(errors,"$.items","ITEMS_MIN_COUNT");
        } else {
            canCheckTotal = true;
            Set<BigInteger> lineNumbers = new HashSet<>();

            for (int i=0; i<items.size(); i++) {
                JsonNode item = items.get(i);
                String path = "$.items[" + i + "]";

                if (!item.isObject()) {
                    add(errors,path,"ITEM_OBJECT_REQUIRED");
                    canCheckTotal = false;
                    continue;
                }

                JsonNode line = item.get("lineNo");
                if (!positive(line)) {
                    add(errors,path+".lineNo",
                        "ITEM_LINE_NO_INVALID");
                    canCheckTotal = false;
                } else if (!lineNumbers.add(integerOrNull(line))) {
                    add(errors,"$.items",
                        "ITEM_LINE_NO_DUPLICATE");
                }

                if (!textNotBlank(item.get("sku"))) {
                    add(errors,path+".sku","ITEM_SKU_INVALID");
                    canCheckTotal = false;
                }

                JsonNode qty = item.get("qty");
                JsonNode price = item.get("unitPrice");
                boolean qtyValid = positive(qty);
                boolean priceValid = nonnegative(price);

                if (!qtyValid) {
                    add(errors,path+".qty","ITEM_QTY_INVALID");
                    canCheckTotal = false;
                }
                if (!priceValid) {
                    add(errors,path+".unitPrice",
                        "ITEM_UNIT_PRICE_INVALID");
                    canCheckTotal = false;
                }
                if (qtyValid && priceValid) {
                    BigInteger lineAmount =
                        integerOrNull(qty).multiply(
                            integerOrNull(price));
                    computed = computed.add(lineAmount);
                }
            }
        }

        JsonNode summary = root.get("summary");
        boolean validDeclaredTotal = false;
        BigInteger declared = null;

        if (summary == null || !summary.isObject()) {
            add(errors,"$.summary",
                "SUMMARY_OBJECT_REQUIRED");
        } else {
            JsonNode currency = summary.get("currency");
            if (currency == null || !currency.isTextual()
                || !"VND".equals(currency.asText())) {
                add(errors,"$.summary.currency",
                    "CURRENCY_INVALID");
            }

            JsonNode amount = summary.get("totalAmount");
            validDeclaredTotal = nonnegative(amount);
            if (!validDeclaredTotal) {
                add(errors,"$.summary.totalAmount",
                    "TOTAL_AMOUNT_INVALID");
            } else {
                declared = integerOrNull(amount);
            }
        }

        boolean totalEvaluated =
            canCheckTotal && validDeclaredTotal;

        if (totalEvaluated && !computed.equals(declared)) {
            add(errors,"$.summary.totalAmount",
                "TOTAL_MISMATCH");
        }

        if (!dateWithOffset(root.get("createdAt"))) {
            add(errors,"$.createdAt","CREATED_AT_INVALID");
        }

        return new Verdict(true,totalEvaluated,errors);
    }

    // Helper tạo fixture chỉ cho dữ liệu hằng đã biết.
    // Không dùng string concat với raw input không tin cậy.
    static String customer(
        String id,String addressJson,String extra
    ) {
        return "{\"customerId\":\"" + id +
            "\",\"address\":" + addressJson + extra + "}";
    }

    static String item(
        int lineNo,String sku,String qtyJson,
        long price,String extra
    ) {
        return "{\"lineNo\":" + lineNo +
            ",\"sku\":\"" + sku +
            "\",\"qty\":" + qtyJson +
            ",\"unitPrice\":" + price + extra + "}";
    }

    static String items(String... elements) {
        return "[" + String.join(",",elements) + "]";
    }

    static String doc(
        String id,String customerJson,String itemJson,
        String currency,long total,int minute,String extra
    ) {
        String created = String.format(
            Locale.ROOT,
            "2026-12-09T09:%02d:00+07:00",minute);
        return "{\"documentId\":\"" + id +
            "\",\"schemaVersion\":\"1.0\"" +
            ",\"customer\":" + customerJson +
            ",\"items\":" + itemJson +
            ",\"summary\":{\"currency\":\"" +
            currency + "\",\"totalAmount\":" + total + "}" +
            ",\"createdAt\":\"" + created + "\"" +
            extra + "}";
    }

    static List<Raw> fixtures() {
        String vn = "{\"countryCode\":\"VN\"}";
        return List.of(
            new Raw("doc01",doc(
                "ORD-101",
                customer("C-101",
                    "{\"countryCode\":\"VN\"," +
                    "\"postalCode\":\"700000\"}",""),
                items(
                    item(1,"SKU-01","2",120000,""),
                    item(2,"SKU-02","1",60000,"")),
                "VND",300000,0,"")),

            new Raw("doc02",doc(
                "ORD-102",customer("C-102","{}",""),
                items(item(1,"SKU-03","1",80000,"")),
                "VND",80000,1,"")),

            new Raw("doc03",doc(
                "ORD-103","null",
                items(item(1,"SKU-04","1",110000,"")),
                "VND",110000,2,"")),

            new Raw("doc04",doc(
                "ORD-104",customer("C-104",vn,""),
                items(),"VND",0,3,"")),

            new Raw("doc05",doc(
                "ORD-105",customer("C-105",vn,""),
                item(1,"SKU-05","1",50000,""),
                "VND",50000,4,"")),

            new Raw("doc06",doc(
                "ORD-106",customer("C-106",vn,""),
                items(item(1,"SKU-06","\"2\"",50000,"")),
                "VND",100000,5,"")),

            new Raw("doc07",doc(
                "ORD-107",customer("C-107",vn,""),
                items(
                    item(1,"SKU-07","1",100000,""),
                    item(1,"SKU-08","2",30000,"")),
                "VND",160000,6,"")),

            new Raw("doc08",doc(
                "ORD-108",customer("C-108",vn,""),
                items(item(1,"SKU-09","2",90000,"")),
                "VND",150000,7,"")),

            new Raw("doc09",doc(
                "ORD-109",customer("C-109",vn,""),
                items(item(1,"SKU-10","1",75000,"")),
                "USD",75000,8,"")),

            new Raw("doc10",doc(
                "ORD-101",customer("C-110",vn,""),
                items(item(1,"SKU-11","1",120000,"")),
                "VND",120000,9,"")),

            new Raw("doc11",
                "{\"documentId\":\"ORD-111\"," +
                "\"customer\":{\"customerId\":\"C-111\"}"),

            new Raw("doc12",doc(
                "ORD-112",customer("C-112",vn,
                    ",\"loyaltyTier\":\"GOLD\""),
                items(item(1,"SKU-12","3",40000,
                    ",\"note\":\"promotion\"")),
                "VND",120000,11,
                ",\"sourceTag\":\"WEB\""))
        );
    }

    public static void main(String[] args) {
        Set<String> seenIds = new LinkedHashSet<>();
        int rawCount = 0, parsed = 0, passed = 0;
        int findingCount = 0, totalChecked = 0;

        for (Raw raw : fixtures()) {
            Verdict v = validate(raw,seenIds);
            rawCount++;

            if (v.parsed()) parsed++;
            if (v.pass()) passed++;
            if (v.totalEvaluated()) totalChecked++;
            findingCount += v.findings().size();

            System.out.println(
                raw.recordId() + " " +
                (v.pass() ? "PASS " : "FAIL ") +
                v.findings().stream()
                    .map(Finding::ruleId)
                    .toList());
        }

        System.out.printf(
            Locale.ROOT,
            "raw=%d parsed=%d pass=%d fail=%d " +
            "findings=%d total_check_evaluated=%d " +
            "total_check_not_evaluated=%d%n",
            rawCount,parsed,passed,rawCount-passed,
            findingCount,totalChecked,rawCount-totalChecked);
    }
}
~~~

### 22.2. Đầu ra kỳ vọng

~~~text
doc01 PASS []
doc02 FAIL [COUNTRY_CODE_INVALID]
doc03 FAIL [CUSTOMER_OBJECT_REQUIRED]
doc04 FAIL [ITEMS_MIN_COUNT]
doc05 FAIL [ITEMS_ARRAY_REQUIRED]
doc06 FAIL [ITEM_QTY_INVALID]
doc07 FAIL [ITEM_LINE_NO_DUPLICATE]
doc08 FAIL [TOTAL_MISMATCH]
doc09 FAIL [CURRENCY_INVALID]
doc10 FAIL [DUPLICATE_DOCUMENT_ID]
doc11 FAIL [JSON_PARSE_REJECTED]
doc12 PASS []
raw=12 parsed=11 pass=2 fail=10 findings=10 total_check_evaluated=8 total_check_not_evaluated=4
~~~

**Khác biệt có chủ đích:** SQL gọi lỗi doc11 `JSON_SYNTAX`, còn Java dùng `JSON_PARSE_REJECTED` bao trùm cả lỗi syntax và **lỗi duplicate object keys bị strict parser từ chối**. Với production, cần mã phân loại sâu hơn (`JSON_SYNTAX`, `DUPLICATE_JSON_OBJECT_KEY`, `UNSUPPORTED_NUMBER`, `LIMIT_EXCEEDED`) dựa trên loại lỗi parser, không dựa vào tìm một từ trong text exception.

### 22.3. So sánh Java và PostgreSQL

| Khía cạnh | PostgreSQL | Java 17/Jackson |
|---|---|---|
| Cú pháp/tree | `try_parse_jsonb` | `readTree` |
| Duplicate keys trong object | `jsonb` đã chuẩn hóa, không còn bằng chứng đầy đủ | `STRICT_DUPLICATE_DETECTION` trước khi dựng tree |
| Nested paths | `#>`, `#>>`, `jsonb_array_elements` | `get`, `at`, array iteration |
| Numeric | `NUMERIC` | `BigInteger/BigDecimal` |
| Missing/null | `?`, `jsonb_typeof`, SQL NULL | `get==null`, `isNull()` |
| Cross-document uniqueness | `ROW_NUMBER` theo scope, DB unique index khi canonical | `Set` chỉ trong một lần demo |
| Dependency | WHERE/CASE để chặn invalid child calculations | Parent shape guard và `totalEvaluated` |
| Production durability | DB transaction/outbox | Cần DB/sink transaction, không chỉ in-memory |

Cả hai cùng cho **12 raw, 11 parseable, 2 PASS, 10 FAIL, 10 findings**. Java có **8 tài liệu đủ tiền đề để chấm tổng**, 4 tài liệu `NOT_EVALUATED` ở rule này (`doc04`, `doc05`, `doc06`, `doc11`). **NOT_EVALUATED không đồng nghĩa TOTAL_MISMATCH FAIL**.

### 22.4. Trường hợp kiểm tra duplicate object key

Thử input riêng:

~~~json
{"customerId":"C-100","customerId":"C-999"}
~~~

Jackson ở chế độ strict cần **từ chối khi parse**, vì object chứa cùng tên thuộc tính hai lần. PostgreSQL `jsonb` không còn đầy đủ bằng chứng trùng key sau khi chuyển đổi; nếu contract cấm, cần kiểm ngay từ raw/parser layer.

### 22.5. Giới hạn của mã minh họa

- `Set` trong Java không đồng bộ giữa nhiều process/worker và **không bảo đảm uniqueness toàn hệ thống**. Cần canonical unique key theo `source,tenant,documentId,version`.
- Không giới hạn depth/bytes/numeric digits trong fixture; production phải cấu hình **parser constraints/size budget** để chống memory/CPU exhaustion.
- Không xử lý stream backpressure, retries, reference outage hoặc multi-tenant namespace trong chương trình demo.
- Không tự coi một phép kiểm schema chạy thành công là chứng minh **reference accuracy**.
- Helper `doc()` nối chuỗi chỉ dùng **fixtures hằng của bài**; khi tạo JSON từ input thật, dùng serializer thay vì ghép chuỗi có thể lỗi escaping/injection.
- Dữ liệu tài chính dùng VND nguyên theo hợp đồng bài; số decimal/currency khác phải có unit/scale/rounding policy được version hóa.


## 23. Độ sâu JSON, array lớn và an toàn tài nguyên

Một JSON document có thể chứa hàng nghìn object lồng nhau, hàng triệu array elements hoặc một number rất dài. **Validator đúng về logic vẫn có thể gây lỗi vận hành** nếu không kiểm soát kích thước/cấu trúc input.

| Rủi ro | Hệ quả | Kiểm soát |
|---|---|---|
| **Nesting depth lớn** | Parser/recursive validator có thể hết stack hoặc CPU | Max nesting depth, budget cho traversal |
| **Array rất dài** | Nhiều rows sau `jsonb_array_elements`, memory/spill | Max elements, streaming parse, chunk |
| **Chuỗi rất dài** | Tăng heap/log size; lộ dữ liệu nhạy cảm | Max code points/bytes và redact |
| **Numbers với exponent lớn** | Numeric overflow, CPU/memory cost | Giới hạn numeric magnitude/digits |
| **Duplicate keys trong object** | Giá trị bị parser overwrite/ambiguity | Strict parser ngay từ raw |
| **Tên property lạ** | Schema drift hoặc nested object không kiểm | Unknown-field policy/version |
| **Recursion không giới hạn** | Validator lặp nhiều bước, timeout | Depth/visit budget, cancellation |
| **High-cardinality paths** | Findings và metrics phát nổ | Giới hạn findings, group reason codes |
| **Payload bị nén quá mức** | Giải nén gây resource exhaustion | Giới hạn decompressed bytes, compression ratio |
| **Input encoding sai** | JSON parse/Unicode corruption | UTF-8 contract, kiểm byte-level |
| **Path injection trong log** | Log/search khó truy vấn, nguy cơ lộ PII | Canonical JSON Pointer, safe encoding |
| **Quarantine vô hạn** | Chi phí lưu trữ và bảo mật tăng | Retention, sampling, owner và quota |

### 23.1. JSON object tree và đồ thị tham chiếu

Một cây JSON đã parse không chứa chu trình con trỏ theo kiểu object graph trong heap Java: nó là một cấu trúc phân cấp hữu hạn. Nhưng document có thể chứa `parentId`, `childIds` hoặc reference đến record khác, tạo **đồ thị quan hệ logic** có thể có vòng:

~~~json
{
  "nodes": [
    {"id":"A","parentId":"B"},
    {"id":"B","parentId":"A"}
  ]
}
~~~

Cả hai node có shape đúng, nhưng hierarchy có cycle. Muốn kiểm **acyclic ancestry** phải dựng graph theo ID và kiểm reachability/cycle hoặc dùng recursive query có visited set; **chỉ dùng JSON Schema type string không đủ**. Cần quy định xử lý dangling parent, multi-parent, root count, max depth và business hierarchy boundaries.

### 23.2. Không dùng regex để parse JSON

Một regex tìm chuỗi `"qty":` có thể sai khi:

- Field nằm trong nested object khác.
- String có escaped quote, backslash hoặc chứa text `"qty":`.
- `qty` xuất hiện nhiều lần với những ý nghĩa khác nhau.
- Định dạng khoảng trắng, newline hoặc key order thay đổi.
- Input có duplicate JSON keys mà regex không có parser semantics.

Regex chỉ phù hợp cho **giá trị string sau parse** (ví dụ pattern của documentId), không thay thế parser và schema validator của toàn document.

### 23.3. Budget tối thiểu cho production

Một policy có thể khai báo:

~~~text
max_document_bytes
max_decompressed_bytes
max_nesting_depth
max_array_elements
max_total_nodes
max_string_length
max_numeric_digits
max_validation_millis
max_findings_per_document
max_quarantine_storage_bytes
~~~

Các field này chỉ là cấu hình minh họa; giá trị phải được xác định qua workload tests và SLA. Khi vượt budget, báo **LIMIT_EXCEEDED** (hoặc **UNKNOWN** nếu rule không hoàn tất); **không** tự đánh PASS chỉ vì đến timeout vẫn chưa thấy lỗi.

## 24. Thiết kế xử lý sau validation và khả năng khôi phục

~~~mermaid
flowchart TD
    A["Raw JSON bytes + source metadata"] --> B["Parser limits + strict duplicate key"]
    B -- "Syntax/parse rejected" --> Q["Quarantine raw + parser reason"]
    B -- "Parsed" --> C["Schema and nested structural checks"]
    C --> D["Item/cardinality/uniqueness checks"]
    D --> E["Cross-field consistency checks"]
    E --> F{"External reference available?"}
    F -- "No" --> U["UNKNOWN + retry/reference SLA"]
    F -- "Yes" --> G["Domain accuracy + temporal reference"]
    G --> H{"Required rules complete/pass?"}
    H -- "No" --> R["Findings + remediation review"]
    H -- "Yes" --> P["Approved canonical version + lineage"]
    R --> S["Source correction or reviewed normalization"]
    S --> B
    U --> F
    P --> M["Quality metrics + downstream monitoring"]
~~~

**Không sửa raw JSON chỉ để dashboard đạt 100%**. Một luồng xử lý nên:

1. Lưu nguyên raw bytes/encoding và source identity.
2. Parse có giới hạn, gắn parser version và error class.
3. Kiểm schema theo `schemaVersion`, từ parent đến child.
4. Tính các kiểm tra cross-field chỉ khi có đủ tiền đề.
5. Xác minh external references theo as-of nếu contract yêu cầu.
6. Tạo findings có `rule_id`, `json_path`, reason và severity.
7. Ghi decision `PASS/FAIL/UNKNOWN` cùng **rule coverage**.
8. Giữ bản lỗi ở quarantine, không hiển thị như canonical PASS.
9. Khi nguồn gửi sửa lại hoặc có correction được duyệt, tạo **canonical/evaluation version mới**.
10. Nếu downstream đã dùng bản cũ, backfill/restatement theo lineage.

### 24.1. Metadata tối thiểu

~~~text
raw_record_id
source_system
tenant_id
source_offset_or_message_id
raw_payload_hash
ingested_at
parsed_document_id
raw_schema_version
parser_version
validator_policy_version
normalization_version
reference_snapshot_id
validation_run_id
evaluated_at
validation_status
evaluated_rule_count
required_rule_count
not_evaluated_rules
finding_ids
canonical_document_version
approved_by
published_at
supersedes_version
~~~

**Audit và retention không được gắn chung với TTL của cache/parser.** Raw đã lưu có thể cần bảo vệ theo privacy/legal retention; kết quả derived có thể được tái lập theo snapshot/rule version; một cache JSONB tạm thời có thể dọn sớm hơn mà không xóa evidence.

### 24.2. Tự sửa format khác với tự đoán sự thật

Nếu producer gửi `"qty":"2"`:

- Parser thấy JSON string, rule numeric **FAIL**.
- Một bước **normalization có hợp đồng** có thể cho chuyển string digits sang integer 2, nhưng cần giữ raw `"2"`, method/version và dấu vết.
- Nếu giá trị là `"2O"` với chữ O hoặc `"hai"`, không tự đoán là 20 hay 2.
- Nếu field là **payment amount, tax number, beneficiary ID**, không impute/đoán để thay bằng chứng nghiệp vụ.
- Với `countryCode` bị omit, không tự đặt `VN` chỉ vì đa số đơn đến từ Việt Nam nếu schema cần thông tin thật từ khách hàng.

**Rule tự động nên ưu tiên correction có thể chứng minh và có đường rollback.** Sự cải thiện completeness của cột dẫn xuất không được báo thành raw-source completeness.

## 25. Các chỉ số chất lượng và phạm vi đánh giá

| KPI | Công thức/đơn vị | Mẫu số và giới hạn |
|---|---|---|
| **Parse success rate** | Parseable raw / total raw | Bao gồm raw malformed ở mẫu số |
| **Root-shape validity** | Object roots / parsed roots | Không đồng nghĩa all nested valid |
| **Structural pass rate** | Docs vượt schema/shape / docs đã được chấm | Nêu rõ policy và reference scope |
| **Document overall pass rate** | PASS docs / all eligible raw docs | Cần complete rule coverage |
| **Nested required-field completeness** | Required paths có mặt và hợp lệ / expected required paths | Cần xác định parent-not-applicable |
| **Items array validity** | Documents có `items` đúng array / scoped docs | Array empty là cardinality violation riêng |
| **Item element validity** | Items pass type/domain / elements thực sự đánh giá | Phần tử missing/không parse không nên biến mất |
| **Duplicate lineNo group rate** | Documents/groups có lineNo duplicate / scoped documents/groups | Khác duplicate object keys |
| **Duplicate document IDs** | Số business keys lặp / distinct business keys | Hoặc đếm dư bản đến sau; phải nói rõ grain |
| **Cross-field total mismatch** | TOTAL_MISMATCH / documents đủ điều kiện chấm tổng | Không bao gồm NOT_EVALUATED |
| **External reference coverage** | Docs có master snapshot đáng tin / docs cần reference | Thiếu reference → UNKNOWN |
| **Evaluation coverage** | Required rules evaluated / required rules applicable | Không đồng nhất với PASS |
| **Quarantine rate** | Raw docs bị giữ lại / raw docs nhận | Tách syntax/structure/business |
| **Schema version drift** | Unsupported version / raw docs | Theo source/producer |
| **Nested-path error P95** | Phân phối số findings / affected document | Có thể bị parent error cascade |
| **Time-to-repair** | Sửa xong − detect time | Timeliness xử lý lỗi |
| **Downstream revalidation coverage** | Outputs đã retest / outputs affected | Không chỉ current table |

### 25.1. KPI từ ví dụ 12 tài liệu

\[
\mathrm{ParseSuccess}
=\frac{11}{12}\times100
=\boxed{91{,}67\%}.
\]

\[
\mathrm{DocumentPass}
=\frac{2}{12}\times100
=\boxed{16{,}67\%}.
\]

\[
\mathrm{ConditionalPassGivenParsed}
=\frac2{11}\times100
\approx\boxed{18{,}18\%}.
\]

Tổng `items` thực sự được mở từ những document có array là **11 phần tử**. Chỉ **một item** có `qty` sai kiểu trong bộ này (`doc06`); `doc07` còn có trùng `lineNo` ở quan hệ giữa **hai item** nhưng từng phần tử riêng vẫn đúng type. Một item-level type metric có thể là **10/11 item đủ các điều kiện type/miền**, nhưng điều đó không đồng nghĩa **10/11 items đạt toàn bộ điều kiện uniqueness/cross-field**.

Rule tổng tiền có **8/12 tài liệu đủ tiền đề**, **1/8 phát hiện TOTAL_MISMATCH**; bốn tài liệu còn lại **NOT_EVALUATED** cho rule tổng (`doc04`, `doc05`, `doc06`, `doc11`). Nếu báo `1/12` là tỷ lệ total mismatch mà không kèm **coverage 8/12**, người đọc có thể hiểu sai mức tin cậy.

**Không tính một document parent-invalid thành hàng loạt child missing errors.** Để so với dashboard, cần định nghĩa các mẫu số `required`, `evaluable`, `evaluated` và `passed` riêng.

### 25.2. Dashboard cần nhóm theo source và version

Tổng parse pass có thể che một producer mới hỏng toàn bộ payload. Theo dõi:

- Source/tenant/endpoint.
- `schemaVersion` và deployment version.
- Business partition/event time và ingestion time.
- Document size/depth/array cardinality.
- `rule_id`/reason code/JSON path.
- Rate `UNKNOWN`, `NOT_EVALUATED`, `LIMIT_EXCEEDED`.
- Số affected documents vs số findings.
- Last-known-good baseline và drift theo cohort.
- Incident owner/SLA và tỷ lệ đóng lỗi sau correction.

Nếu một version mới thêm optional property `sourceTag` ở doc12 và policy cho phép, nó **không phải schema regression**. Nếu items chuyển từ array sang object như doc05, đây là **breaking structural drift** cần alert.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ cần `JSON.parse` thành công là PASS | Sai nested shape/business value vẫn lọt | Schema + nested + semantic checks |
| Coi property missing giống `null` | Sai completeness và reason codes | Kiểm existence và type riêng |
| Dùng `#>>` rồi quên kiểm JSON type | Chuỗi `"2"` được ép thành số | Type gate trước cast |
| Chỉ kiểm `items[0]` | Bỏ lỗi ở các phần tử sau | Duyệt toàn bộ array |
| Không kiểm empty array | `items=[]` vẫn qua vì tổng bằng 0 | `minItems` theo contract |
| Dùng `uniqueItems` bắt lineNo | Hai object khác nhau nhưng cùng lineNo vẫn lọt | Group theo `lineNo` |
| Nhận JSONB rồi mới tìm duplicate object keys | Parser đã bỏ thông tin trùng | Raw + strict parser |
| Dùng `DISTINCT documentId` xóa conflict | Mất redelivery/version evidence | Scope, version, payload comparison |
| Ngầm lấy `"USD"` như VND | Sai đơn vị tiền và tổng | Currency enum + conversion policy |
| Dùng `double` để tính tổng tiền | Floating point/rounding sai | NUMERIC/BigDecimal/BigInteger |
| Tính total sau khi qty sai type | Gây lỗi hoặc thêm finding giả | Parent/dependency gating |
| Gọi `NOT_EVALUATED` là PASS | Đánh giá phủ thiếu | Run/rule coverage |
| Parent null tạo hàng chục lỗi con | Sai lệch score và điều tra | Ghi parent FAIL, child SKIP |
| Không giới hạn nesting/array size | CPU/memory exhaustion | Parsing budgets |
| Gọi enum pass là accuracy pass | Giá trị có thể sai nguồn | External authority/reference |
| Chọn schema latest cho document cũ | Replay không tái lập | Pin schema/policy/as-of |
| Reject mọi extra field | Phá backward compatibility | Unknown field policy/version |
| Accept mọi extra field mà không quan sát | Schema drift bị che | Monitor field/path evolution |
| Ghi đè raw JSON sau repair | Mất bằng chứng nguồn | Immutable raw + canonical version |
| Log cả raw PII vào findings | Rủi ro bảo mật và privacy | Safe reason/path/hash, ACL |
| Bỏ malformed khỏi denominator | Báo parse/pass rate giả cao | Raw population làm mẫu số |
| Bỏ kiểm uniqueness qua nhiều worker | Trùng business documents | Canonical unique constraints/idempotency |
| Gộp parse error với reference unavailable | Không biết nguồn hỏng hay dependency lỗi | FAIL vs UNKNOWN rõ ràng |
| Không đối soát downstream khi sửa | Báo cáo còn đọc bản cũ | Lineage/retest/restatement |

## 27. Bài tập thực hành

Một hệ thống nhận **8 raw JSON documents** theo hợp đồng rút gọn:

- Root là object có `documentId` string theo `INV-[0-9]{2}`.
- `customer` phải là object (chi tiết bên trong không xét ở bài tập).
- `items` là array **ít nhất một phần tử**, mỗi item có `lineNo` positive integer unique trong array, `qty` positive integer, `unitPrice` nonnegative integer VND.
- `summary.totalAmount` nonnegative integer VND, bằng \(\sum qty\times unitPrice\) nếu đủ tiền đề.
- `documentId` duy nhất trong cùng source/tenant (bản đến sau bị đánh dấu).
- Lỗi JSON parse dừng nested checks; sai shape parent dừng child checks.
- Mỗi raw record có source ID riêng từ X01 đến X08.

| Raw record | Payload tóm tắt | Gợi ý |
|---|---|---|
| **X01** | INV-01, customer object, items [(lineNo1,qty2,price40000),(lineNo2,qty1,price20000)], total100000 | Có thể hợp lệ |
| **X02** | INV-02, customer object, `items=[]`, total0 | Kiểm cardinality |
| **X03** | INV-03, customer object, qty `"3"` (string), price10000, total30000 | Type khác value |
| **X04** | INV-04, customer object, items [(lineNo1,qty1,price50000),(lineNo1,qty2,price20000)], total90000 | Kiểm unique lineNo |
| **X05** | INV-05, `customer=null`, item hợp lệ (qty1,price70000), total70000 | Parent sai kiểu |
| **X06** | Raw text bị thiếu dấu `}` của root | Parse error |
| **X07** | **INV-01** xuất hiện lần thứ hai, customer/items/total tự nhất quán | Cross-document duplicate |
| **X08** | INV-08, customer object, item qty2 × price35000, total60000 | Cross-field mismatch |

Giả định tất cả các field khác trong payload parse được đều hợp lệ, đúng schema và không có additional errors; `X06` là raw duy nhất không parse được.

### 27.1. Câu hỏi

1. Có bao nhiêu raw records, bao nhiêu parseable documents và bao nhiêu syntax errors?
2. Document nào PASS toàn bộ policy? Tính tỷ lệ PASS trên tất cả raw.
3. X02 thuộc lỗi **type**, **cardinality** hay **total mismatch**? Vì sao?
4. Với X03, phép total có nên được chấm `TOTAL_MISMATCH` không? Vì sao?
5. X04 có bao nhiêu item, bao nhiêu nhóm `lineNo` trùng? Tổng tiền có khớp không?
6. X05 cần ghi bao nhiêu finding liên quan `customer` khi chỉ có rule customer object? Có nên thêm lỗi về `customerId`?
7. Với X07, có bao nhiêu `documentId` phân biệt trong 7 tài liệu parse được? Bao nhiêu bản **đến sau bị gắn duplicate**?
8. X08 sai tổng bao nhiêu VND?
9. Có bao nhiêu tài liệu **đủ tiền đề để đánh giá total**? Có bao nhiêu `NOT_EVALUATED` ở rule total?
10. Nêu sự khác nhau giữa JSON `null`, SQL NULL và property missing.
11. Một raw document có hai thuộc tính `"qty"` cùng tên nhưng giá trị khác nhau. Vì sao kiểm sau `jsonb` là không đủ?
12. Nếu producer thêm optional `customer.loyaltyTier`, có nhất thiết FAIL theo schema mở không?
13. Viết SQL dùng `jsonb_array_elements` duyệt toàn bộ phần tử, tránh exception khi `items` không phải array.
14. Viết biểu thức SQL hoặc pseudocode kiểm `qty` JSON number nguyên dương mà không ép chuỗi `"3"`.
15. Phân biệt `FAIL`, `UNKNOWN`, `NOT_EVALUATED` khi product catalog không truy vấn được.
16. Nếu customer ID có đúng format nhưng không tồn tại trong master, cần rule bổ sung gì?
17. Tại sao không dùng `double` cho phép tính tiền JSON?
18. Nêu ít nhất **12 metadata** của một finding hoặc evaluation record để tái lập sau sáu tháng.
19. Đề xuất sáu thử nghiệm edge cases cho validator trong production.
20. Nếu schema V2 cho phép price decimal và discount nested, làm thế nào tránh áp công thức V1 vào toàn bộ lịch sử?

### 27.2. Đáp án gợi ý

**Câu 1.** Có **8 raw**, **7 parseable** và **1 syntax error** (`X06`). Tỷ lệ parse success \(=7/8=\boxed{87{,}5\%}\).

**Câu 2.** Chỉ **X01 PASS**. Các bản khác lần lượt sai cardinality, type, uniqueness, customer shape, parse, document ID hoặc total. Pass rate \(1/8=\boxed{12{,}5\%}\); fail rate \(7/8=\boxed{87{,}5\%}\). Có **7 affected documents** và **7 findings chính** theo dữ liệu đã giản lược.

**Câu 3.** X02 là **ITEMS_MIN_COUNT**: items **đúng kiểu array** nhưng rỗng. Tổng 0 không làm array đạt yêu cầu tối thiểu một item. Rule total **không đánh giá** do chưa đủ item.

**Câu 4.** `qty="3"` là string; rule **ITEM_QTY_INVALID=FAIL**, còn total check **NOT_EVALUATED**. Không ép chuỗi thành 3 trong validator raw nếu chưa có normalization contract.

**Câu 5.** X04 có **2 items**, **1 nhóm lineNo trùng** (giá trị 1). Tổng tính được \(1\times50000+2\times20000=\boxed{90000}\), khớp declared total. Lỗi là **ITEM_LINE_NO_DUPLICATE**, không phải TOTAL_MISMATCH.

**Câu 6.** Chỉ một finding **CUSTOMER_OBJECT_REQUIRED** ở `$.customer`; rules con customerId/address **NOT_EVALUATED** vì parent không phải object. Không biến một lỗi cha thành nhiều lỗi giả.

**Câu 7.** Có 7 parseable nhưng hai tài liệu dùng `INV-01`, nên **6 document IDs phân biệt**, **1 bản đến sau nhận duplicate finding**. Nếu đếm các record trong nhóm ID trùng, là **2**.

**Câu 8.** \(\,2\times35000=70000\,\); declared = 60000. \(\,70000-60000=\boxed{10000\text{ VND}}\,\).

**Câu 9.** Total check đủ tiền đề ở **X01, X04, X05, X07, X08 = 5** tài liệu. **X02, X03, X06 = 3** tài liệu NOT_EVALUATED cho total. Trong số 5 lần chấm, **1 TOTAL_MISMATCH** (X08), tương đương **1/5 = 20%** conditional mismatch theo bộ mẫu.

**Câu 10.** JSON `null` là node có mặt mang giá trị null; SQL NULL là không có giá trị SQL; missing property nghĩa là key **không tồn tại** trong object. PostgreSQL `jsonb` `?` hoặc Jackson `get/isMissingNode` giúp phân biệt, không chỉ dùng text cast.

**Câu 11.** Khi đã tạo `jsonb`, hai object keys giống nhau thường bị **gộp lại theo hành vi parser**; phải giữ raw và bật **strict duplicate-key detection** trước normalization. Không coi hai key là hai phần tử array.

**Câu 12.** Với schema mở cho optional property, **không FAIL**; theo dõi schema drift và version. Nếu schema đóng, cần policy và backward-compatibility tests.

**Câu 13.** Ví dụ:

~~~sql
SELECT
    p.source_record_id,
    e.ordinality-1 AS item_index,
    e.item
FROM parsed AS p
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(p.doc->'items')='array'
      THEN p.doc->'items'
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS e(item,ordinality);
~~~

Đây là phác thảo với bảng `parsed`; mã đầy đủ chạy với dữ liệu demo có ở mục 16. **Ghi finding riêng cho items sai shape** vì query không tạo phần tử nào trong trường hợp ấy.

**Câu 14.** Điều kiện: `jsonb_typeof(qty)='number'` và sau khi chuyển sang numeric có `qty>0 AND qty=trunc(qty)`. Phải đặt type guard trước cast, ví dụ dùng helper `pg_temp.is_positive_integer` ở mục 14.

**Câu 15.** `FAIL` khi có chứng cứ rõ ràng SKU không tồn tại trong snapshot master đã chốt; `UNKNOWN` khi master service unavailable hoặc reference snapshot thiếu; `NOT_EVALUATED` khi không thể xét SKU vì `items` không phải array hoặc item không có SKU đúng kiểu.

**Câu 16.** Thêm rule **CUSTOMER_REFERENCE_EXISTS** (và tenant/effective-time matching), đối soát customer master đáng tin; format `C-...` chỉ kiểm validity, không chứng minh accuracy.

**Câu 17.** IEEE floating point có thể không biểu diễn chính xác nhiều phân số thập phân, dẫn tới so tổng/rounding không như business rules. Dùng `NUMERIC` ở SQL và `BigDecimal/BigInteger` ở Java, pin currency/scale/rounding.

**Câu 18.** Ví dụ: `source_record_id`, `source_system`, `tenant_id`, `ingest_offset`, `raw_payload_hash`, `raw_schema_version`, `parser_version`, `validation_policy_version`, `reference_snapshot_id`, `validation_run_id`, `json_path`, `rule_id`, `rule_outcome`, `reason_code`, `severity`, `evaluated_at`, `source_event_at`, `finding_id`, `review_status`, `correction_id`, `canonical_version`, `supersedes_version`.

**Câu 19.** Ví dụ: root là `null`; property required bị omit; property present JSON `null`; `items=[]`; item là number thay object; `qty="3"`; duplicate `lineNo`; duplicate object property name; array cực dài/nesting rất sâu; total sai; external reference unavailable; same documentId ở hai tenant khác nhau. Mỗi test cần expected **FAIL/UNKNOWN/NOT_EVALUATED** và path phù hợp.

**Câu 20.** Chọn validator theo `schemaVersion` và thời gian hiệu lực; version hóa công thức total, tiền tệ/rounding và reference. Giữ evaluation V1 như lịch sử, tạo evaluation V2 cho document theo V2 hoặc revalidation được phê duyệt. Nếu cần restatement, ghi correction/canonical version mới và downstream lineage, không âm thầm thay số báo cáo đã phát hành.

## 28. Checklist triển khai

- [ ] Đã xác định đúng **source/tenant/document grain, raw ID và business documentId**.
- [ ] Đã giữ **raw bytes/text**, không cast mất bằng chứng trước khi kiểm parse.
- [ ] Đã dùng parser có **duplicate object key detection** nếu contract cấm.
- [ ] Đã phân biệt **root object, property missing, JSON null, SQL NULL, empty string, empty array**.
- [ ] Đã chọn **schema version** đúng theo producer, scope và as-of.
- [ ] Đã kiểm **required/optional, nullable, type, enum, pattern và nested object shape**.
- [ ] Đã duyệt **mọi phần tử array**, không chỉ `items[0]`.
- [ ] Đã kiểm **minItems/maxItems**, item shape, lineNo/sku/qty/unitPrice.
- [ ] Đã phân biệt **unique lineNo** với `uniqueItems` và unique documentId toàn nguồn.
- [ ] Đã chấm cross-field total bằng **numeric chính xác** và đủ tiền đề.
- [ ] Đã chặn **coercion không có contract** từ string sang numeric/identity.
- [ ] Đã kiểm reference và accuracy theo **đúng tenant/as-of/source authority**.
- [ ] Đã lưu **FAIL/UNKNOWN/NOT_EVALUATED** cùng reason và evaluation coverage.
- [ ] Đã tính KPI theo **raw documents, parseable documents, items và affected documents** với mẫu số rõ ràng.
- [ ] Đã công bố chính sách **unknown optional fields/closed schema** và compatibility plan.
- [ ] Đã đặt **size/depth/array/number limits** chống input không tin cậy.
- [ ] Đã có **source snapshot, rule/schema version, raw hash, path, finding ID và audit**.
- [ ] Đã thiết kế **quarantine, correction review, canonical version và rollback**.
- [ ] Đã phân quyền **PII logging/quarantine retention**, không sao chép raw dữ liệu nhạy cảm vào lỗi.
- [ ] Đã kiểm thử **malformed JSON, duplicate keys, nulls, empty arrays, recursive depth, huge numbers và schema drift**.
- [ ] Đã có **downstream retest/restatement** sau khi correction và reference thay đổi.
- [ ] Đã phân biệt **schema pass** với **business accuracy pass** trong mọi báo cáo.

## 29. Ghi nhớ

- JSON parse thành công **không chứng minh** tài liệu đúng shape, đủ thuộc tính, hợp lệ nghiệp vụ hoặc chính xác.
- **Missing property, JSON null, SQL NULL, empty array và wrong type là các trạng thái khác nhau**; cần phân loại trước khi tính KPI.
- Validate **từ parent tới child**: nếu `customer=null` hoặc `items` không phải array, rule con **NOT_EVALUATED** thay vì tạo nhiều lỗi giả.
- Kiểm **mọi phần tử của array**, cả số lượng, type, range, uniqueness theo field và mối quan hệ giữa các items.
- **Duplicate JSON object keys khác duplicate business documentId**; parser/JSONB có thể làm mất bằng chứng trùng key bên trong.
- Chỉ chấm **totalAmount** khi đủ tiền đề và với **đúng công thức, currency, scale và rounding policy**.
- Dùng **PostgreSQL JSONB + JSONPath/array elements** để profiling và kiểm nested; dùng **Java 17/Jackson strict** khi cần validate raw và bắt duplicate object keys.
- **JSON Schema** hữu ích cho structure/type, nhưng không tự chứng minh **tổng tiền, lineNo uniqueness theo field, external references hay độ chính xác theo nguồn**.
- Trong bộ 12 raw documents, **11 parseable, 10 documents có finding, 2 PASS**, với **10 findings** theo dữ liệu cố ý thiết kế.
- **Chất lượng được đo trên raw population và đánh giá coverage đầy đủ**, không chỉ số document còn lại sau khi loại malformed.
- Có schema/version, raw hash, rule results, path, quarantine, correction evidence và lineage thì kết quả kiểm tra mới có thể tái lập, giải thích và khôi phục.

Trong **DATA_QUALITY**, kiểm tra tài liệu JSON và cấu trúc lồng nhau không phải một phép xác nhận duy nhất rằng **chuỗi trông giống JSON**. Đó là một chuỗi kiểm soát từ **raw bytes, syntax, shape, per-item domain, cross-field consistency, uniqueness đến external reference và timing**, được vận hành với **rule dependency, evaluation coverage, provenance và khả năng sửa có chứng cứ**. Khi một pipeline biết rõ **vì sao một path FAIL, vì sao rule khác NOT_EVALUATED và một bản được PASS dưới schema/version nào**, hệ thống có thể đánh giá đúng **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu phân cấp mà không che giấu lỗi trong các object và array lồng sâu.
