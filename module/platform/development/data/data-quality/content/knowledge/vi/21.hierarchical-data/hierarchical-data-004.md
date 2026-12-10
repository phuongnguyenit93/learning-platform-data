# Kiểm tra trường bắt buộc theo loại tài liệu

> **Chương:** Dữ liệu phân cấp  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế quy tắc kiểm tra trường bắt buộc có điều kiện đối với tài liệu JSON/XML hoặc payload phân cấp theo `document_type`, `schema_version` và ngữ cảnh nghiệp vụ. Người học phân biệt trường vắng mặt, `null`, chuỗi trống, cấu trúc sai, mảng trống và phần tử mảng thiếu trường; thực hành phát hiện lỗi, tính coverage theo đúng phạm vi, xây SQL PostgreSQL `jsonb`, Java 17, định tuyến quarantine và giám sát pipeline mà không đánh đồng thiếu dữ liệu với lỗi định dạng.

## 1. Vì sao không thể có một danh sách trường bắt buộc cho mọi tài liệu?

Một nền tảng thương mại nhận dữ liệu ở dạng JSON từ nhiều nghiệp vụ:

- **`INVOICE`** (hóa đơn): phải có người mua, số tiền, tiền tệ và các dòng hàng; mã số thuế có thể bắt buộc khi người mua là doanh nghiệp tại Việt Nam.
- **`CREDIT_NOTE`** (phiếu điều chỉnh): phải biết hóa đơn gốc nào được điều chỉnh, lý do và các dòng điều chỉnh.
- **`SHIPMENT_NOTICE`** (thông báo giao hàng): nếu giao qua hãng vận chuyển (`COURIER`) cần kiện hàng và mã theo dõi; nếu nhận tại cửa hàng (`PICKUP`) cần điểm nhận, nhưng mã theo dõi có thể không áp dụng.

Một chương trình chỉ kiểm rằng tất cả tài liệu đều có trường `buyer.tax_id` sẽ báo sai cho thông báo giao hàng và người mua cá nhân. Ngược lại, chỉ kiểm những trường chung như `document_id` và `issued_at` sẽ bỏ sót `original_invoice.id` ở CREDIT_NOTE hoặc `packages[].tracking_code` ở SHIPMENT_NOTICE.

### 1.1. Ba payload ngắn để so sánh

**Hóa đơn cho doanh nghiệp, hợp lệ về các trường bắt buộc minh họa:**

```json
{
  "document_type": "INVOICE",
  "schema_version": "v1",
  "document_id": "INV-1001",
  "issued_at": "2026-12-09T10:00:00+07:00",
  "country": "VN",
  "buyer": {
    "id": "B-42",
    "kind": "BUSINESS",
    "tax_id": "0312345678"
  },
  "currency": "VND",
  "total": {"amount": 1700000},
  "lines": [
    {"line_id": "L1", "sku": "P-11", "quantity": 2},
    {"line_id": "L2", "sku": "P-12", "quantity": 1}
  ]
}
```

**Phiếu điều chỉnh thiếu liên kết tới hóa đơn gốc:**

```json
{
  "document_type": "CREDIT_NOTE",
  "schema_version": "v1",
  "document_id": "CN-1002",
  "issued_at": "2026-12-10T09:00:00+07:00",
  "original_invoice": {},
  "reason_code": "RETURN",
  "adjustments": [
    {"line_id": "L1", "amount": -250000}
  ]
}
```

**Thông báo giao hàng qua hãng vận chuyển có một kiện thiếu mã:**

```json
{
  "document_type": "SHIPMENT_NOTICE",
  "schema_version": "v1",
  "document_id": "SHP-1003",
  "issued_at": "2026-12-10T11:00:00+07:00",
  "delivery_mode": "COURIER",
  "packages": [
    {"package_id": "PK-1", "tracking_code": "TRK-887"},
    {"package_id": "PK-2", "tracking_code": "  "}
  ]
}
```

**Kết luận từ ba ví dụ:** danh sách trường bắt buộc phải được chọn theo **loại tài liệu**, **phiên bản hợp đồng**, đôi khi theo **điều kiện bên trong payload**. Phép kiểm trên mảng phải xác minh **từng phần tử**, không chỉ xác nhận mảng tồn tại.

### 1.2. Chất lượng dữ liệu không dừng ở khả năng parse JSON

Một tài liệu parse thành công và có key `buyer` chưa chắc đủ dữ liệu:

```json
{
  "document_type": "INVOICE",
  "buyer": {
    "id": null,
    "kind": "BUSINESS",
    "tax_id": ""
  },
  "lines": [],
  "total": {"amount": null}
}
```

JSON trên **đọc được** về mặt cú pháp nhưng thiếu `schema_version`, `document_id`, `issued_at`, `buyer.id`, `buyer.tax_id`, dòng hàng và `total.amount` theo contract minh họa. Bên cạnh đó, validity còn cần kiểm `amount` là số, `kind` thuộc enum; accuracy cần đối chiếu hóa đơn/chứng từ gốc; uniqueness cần phát hiện tài liệu phát lặp; timeliness cần theo dõi thời điểm phát và nhận. **Không dùng một cờ `valid_json=true` làm chất lượng PASS.**

## 2. Hai khóa quyết định bộ quy tắc: `document_type` và `schema_version`

### 2.1. `document_type` là discriminator

Trong tài liệu đa hình (*polymorphic document*), trường phân biệt loại (*discriminator*) cho biết nhánh quy tắc nào có nghĩa. Ví dụ:

```text
document
├── document_type = INVOICE
│   ├── buyer.id
│   ├── lines[].sku
│   └── total.amount
├── document_type = CREDIT_NOTE
│   ├── original_invoice.id
│   ├── reason_code
│   └── adjustments[].amount
└── document_type = SHIPMENT_NOTICE
    ├── delivery_mode = COURIER
    │   └── packages[].tracking_code
    └── delivery_mode = PICKUP
        └── pickup_location.id
```

Nếu `document_type` thiếu hoặc là loại chưa được hỗ trợ, **không tự đoán loại** từ những field tình cờ hiện có để áp rule bắt buộc. Ghi lỗi validity/completeness của discriminator, đồng thời những rule riêng theo loại có thể **`INSUFFICIENT_DATA`** cho tới khi biết áp dụng nhánh nào.

### 2.2. `schema_version` chọn contract theo thời điểm

Giả sử:

- `INVOICE/v1` yêu cầu `buyer.id`, `lines[].sku`, `lines[].quantity`, `currency` và `total.amount`.
- `INVOICE/v2` giữ các yêu cầu v1, **thêm `seller.id`**.
- `CREDIT_NOTE/v1` yêu cầu `original_invoice.id` và `adjustments[].line_id/amount`.
- `SHIPMENT_NOTICE/v1` phân nhánh theo `delivery_mode`.

Một hóa đơn v1 lịch sử không được tự đánh FAIL vì thiếu `seller.id` mới trở thành bắt buộc trong v2, trừ khi chính sách migration/restatement đã được phê duyệt. Ngược lại, ghi `schema_version=v1` cho payload thực chất dùng v2 để né kiểm là **vi phạm hợp đồng**, cần xác minh producer/schema registry và thời điểm hiệu lực.

### 2.3. Không phải tất cả versions đều tương thích

Một bản v2 có thể **đổi nghĩa** `buyer.id` (customer nội bộ sang mã khách toàn hệ thống) hoặc biến `total.amount` từ số tiền gross sang net. Chỉ có key tồn tại không đủ đảm bảo đúng nghĩa. Bản ghi cần mang:

```text
source_system
tenant_id
document_type
schema_version
document_id / event_id
event_at / issued_at
payload_hash
contract_version / rule_set_version
```

Ghi `schema_version` trong payload và kiểm với source contract/registry; không dùng “phiên bản mới nhất hiện nay” để chấm mọi tài liệu lịch sử.

### 2.4. Loại tài liệu không xác định và rule scope

| Tình huống | Rule `DOCUMENT_TYPE_REQUIRED` | Rule `CREDIT_NOTE_ORIGINAL_INVOICE_REQUIRED` |
| --- | --- | --- |
| `document_type` vắng hẳn | FAIL completeness nếu bắt buộc | U vì chưa biết có phải CREDIT_NOTE. |
| `document_type=null` | FAIL completeness/validity | U. |
| `document_type="CREDIT_NOTE"` | PASS | Áp dụng, đánh giá `original_invoice.id`. |
| `document_type="INVOICE"` | PASS | N/A có chứng cứ loại khác. |
| `document_type="OLD_CREDIT"` chưa có registry | Có thể FAIL validity unsupported enum | U, không tự áp mapping chưa duyệt. |

Không dùng `N/A` để che việc **không phân loại được tài liệu**; N/A cần có bằng chứng chắc rằng rule không áp dụng cho loại được nhận diện hợp lệ.

## 3. “Trường bắt buộc” nghĩa chính xác là gì?

### 3.1. Năm trạng thái quan trọng của một đường dẫn

Ví dụ kiểm `buyer.id`:

| JSON | Tình trạng | Diễn giải |
| --- | --- | --- |
| `{"buyer":{"id":"B-42"}}` | Có giá trị | Có thể PASS presence; còn validity/accuracy riêng. |
| `{"buyer":{}}` | Path không tồn tại | FAIL completeness nếu required và parent đúng cấu trúc. |
| `{"buyer":{"id":null}}` | Có key nhưng JSON null | Thường FAIL required-value (trừ contract cho phép null). |
| `{"buyer":{"id":""}}` | Chuỗi rỗng | Thường FAIL vì không có giá trị dùng được. |
| `{"buyer":{"id":"   "}}` | Chỉ khoảng trắng | Thường FAIL sau chuẩn hóa Unicode/whitespace theo policy. |
| `{"buyer":"B-42"}` | Parent sai kiểu | FAIL structural validity; không giả định `buyer.id` đã được kiểm bình thường. |

Không áp một quy tắc “NULL giống absent” cho mọi nhu cầu: audit/schema evolution cần phân biệt **vắng path** và **giá trị null khai báo rõ**, dù cả hai có thể làm required-value FAIL. Khi báo lỗi, lưu `error_kind=MISSING_PATH`, `EXPLICIT_NULL`, `BLANK_STRING`, `WRONG_PARENT_TYPE` để dễ sửa đúng.

### 3.2. Presence, non-null, non-blank và đúng kiểu là bốn lớp

| Lớp kiểm | Ví dụ tiêu chí | Chiều DQ chính |
| --- | --- | --- |
| **Path presence** | `buyer.id` tồn tại dưới `buyer` object. | Completeness/cấu trúc. |
| **Non-null** | `buyer.id` không phải JSON `null`. | Completeness. |
| **Non-blank** | ID dạng string có ký tự nội dung sau normalize. | Completeness/validity theo contract. |
| **Type + domain** | ID là string hợp lệ, `buyer.kind∈{BUSINESS,PERSON}`. | Validity. |
| **Reference existence** | `buyer.id` tìm được trong registry ở business time. | Referential integrity, có thể accuracy. |
| **Truth confirmation** | Đúng người mua trên chứng từ. | Accuracy. |

Một error `buyer.id=123` có thể **không rỗng** nhưng sai kiểu nếu contract bắt buộc string. Tách kết quả để tránh đếm một record 5 lần và hiểu sai “5 lỗi là 5 record lỗi”.

### 3.3. Mảng rỗng và object rỗng

`lines=[]`: key có mặt và đúng kiểu array, nhưng có thể FAIL `MIN_ITEMS_1` đối với hóa đơn. `lines=[{}]`: array không rỗng, nhưng dòng thứ nhất thiếu `sku/quantity`. `lines=null`: thiếu dữ liệu; `lines={}`: sai kiểu structural validity. **`jsonb_array_length(lines)>0` không chứng minh các phần tử đầy đủ.**

### 3.4. Số 0, false và chuỗi "0" không phải missing mặc định

- `total.amount=0`: trường có giá trị; có hợp lệ hay không phụ thuộc nghiệp vụ (hóa đơn miễn phí, hoàn tiền, giảm giá).
- `quantity=0`: có thể FAIL rule domain/range, **không phải** missing-value.
- `is_gift=false`: boolean false vẫn là giá trị đã khai báo.
- `tax_id="0"`: không rỗng nhưng có thể FAIL format/domain; đừng dùng `isFalsy()` chung của JavaScript để kiểm required.

Trường bắt buộc cần rõ **“phải hiện diện”** hay **“phải có giá trị sử dụng được”**, có cho phép null, zero, empty map/array và whitespace không.

## 4. Điều kiện nghiệp vụ làm thay đổi required fields

### 4.1. Hóa đơn và mã số thuế người mua

Quy tắc minh họa:

```text
IF document_type = INVOICE
AND country = VN
AND buyer.kind = BUSINESS
THEN buyer.tax_id REQUIRED_NON_BLANK_STRING
```

Với `buyer.kind=PERSON` và `country=VN`: rule riêng `BUYER_TAX_ID_REQUIRED_FOR_BUSINESS_VN` là **N/A**, nhưng `buyer.id` vẫn bắt buộc. Nếu `buyer.kind` không có, không thể quyết định điều kiện: rule tax ID = **U**, còn rule `BUYER_KIND_REQUIRED` = **FAIL** (đủ chứng cứ contract đã chọn). Nếu `country` chưa biết, tax ID rule cũng có thể U, không tự đoán VN từ IP.

### 4.2. Thông báo giao hàng: COURIER và PICKUP

```text
IF document_type = SHIPMENT_NOTICE
AND delivery_mode = COURIER
THEN packages MIN_ITEMS 1
AND FOR_EACH packages[i] REQUIRE package_id, tracking_code

IF document_type = SHIPMENT_NOTICE
AND delivery_mode = PICKUP
THEN pickup_location.id REQUIRED_NON_BLANK_STRING
```

Trong chế độ PICKUP, `packages[].tracking_code` không được coi “thiếu” nếu contract không đòi packages. Còn trong COURIER, không thể PASS chỉ vì phần tử đầu có tracking code; **mọi phần tử bắt buộc** phải được kiểm theo index.

### 4.3. Phiếu điều chỉnh: liên kết và từng dòng

```text
IF document_type = CREDIT_NOTE
THEN original_invoice.id REQUIRED_NON_BLANK_STRING
AND reason_code REQUIRED_NON_BLANK_STRING
AND adjustments MIN_ITEMS 1
AND FOR_EACH adjustments[i]:
    line_id REQUIRED_NON_BLANK_STRING
    amount REQUIRED_NUMBER
```

`amount=-250000` có mặt và là số, không phải FAIL completeness chỉ vì âm; valid business domain/approval phải kiểm riêng. `original_invoice.id` có mặt cũng chưa chứng minh hóa đơn gốc thực sự tồn tại hay thuộc đúng tenant.

### 4.4. Nếu điều kiện không đủ dữ liệu

Một rule phụ thuộc hai trường `country` và `buyer.kind` không nên phát sinh `FAIL tax_id` khi `country` bị thiếu, trừ khi policy xác định default/country scope bằng bằng chứng độc lập. Mô hình:

```text
condition = TRUE  -> evaluate required target field.
condition = FALSE -> NOT_APPLICABLE with condition evidence.
condition = UNKNOWN -> INSUFFICIENT_DATA + reason.
```

Đây là logic ba giá trị cho **applicability**, tách với quality result PASS/FAIL/U/N/A. Không biến UNKNOWN thành FALSE rồi gán N/A, vì sẽ bỏ qua một trường thực sự có thể bắt buộc.

## 5. Cấu trúc phân cấp và phạm vi một rule

### 5.1. Path là cấu trúc, không phải phép tìm chuỗi

Các đường dẫn:

```text
$.buyer.id
$.lines[*].sku
$.lines[*].quantity
$.original_invoice.id
$.packages[*].tracking_code
$.pickup_location.id
```

Khác nhau giữa:

- `buyer.id` là một field trong object người mua.
- `lines[*].sku` là một field **cho mỗi dòng hàng**.
- `packages[*].tracking_code` chỉ áp dụng nếu tài liệu và delivery mode phù hợp.

Không kiểm JSON bằng `LIKE '%"tax_id"%'`: có thể match key trong comment/string, object sai cấp hoặc trường tên giống nằm ở seller thay vì buyer.

### 5.2. Rule ở level tài liệu, object và array item

| Grain | Rule | Đơn vị mẫu số |
| --- | --- | --- |
| Document | `DOCUMENT_ID_REQUIRED` | Số tài liệu được yêu cầu kiểm. |
| Document subtype | `INVOICE_TOTAL_AMOUNT_REQUIRED` | Số tài liệu INVOICE áp dụng. |
| Object | `BUYER_ID_REQUIRED` | Số invoice có buyer object cần được đánh giá. |
| Array | `INVOICE_LINES_MIN_1` | Số invoice bắt buộc có ít nhất 1 dòng. |
| Array item | `INVOICE_LINE_SKU_REQUIRED` | Tổng **dòng hàng** trong các invoice có line array hợp lệ. |
| Conditional item | `COURIER_PACKAGE_TRACKING_REQUIRED` | Số kiện hàng trong shipment COURIER có packages hợp lệ. |

Nếu báo cáo “10 lỗi trên 100” phải ghi rõ **10 document failures/100 documents** hay **10 invalid line items/100 expected items**. Một invoice có ba dòng thiếu SKU vẫn chỉ là **một invoice có lỗi**, không phải ba hóa đơn lỗi.

### 5.3. Parent sai kiểu: kiểm thế nào để không tạo cảnh báo rác?

`buyer = "B-42"` vi phạm `BUYER_OBJECT_REQUIRED` hoặc structural validity. Khi không thể duyệt `buyer.id` vì parent không phải object:

1. Phân loại `WRONG_PARENT_TYPE` và ghi FAIL **một rule structural**.
2. Đặt dependent leaf rule = U/not evaluated theo policy, **không gắn N/A** vì invoice vẫn cần buyer ID.
3. Khi buyer được sửa thành object, chạy lại leaf rules.

Ở hệ cần một outcome FAIL chung cho `BUYER_ID_REQUIRED`, có thể gộp lỗi parent/leaf trong cùng rule, nhưng phải ghi `reason_code` phân biệt và tránh tính trùng. Bài này chọn **tách structural rule và leaf rule** để minh họa.

### 5.4. Mảng có phần tử `null` hoặc kiểu sai

```json
{
  "document_type": "INVOICE",
  "lines": [
    {"sku": "P-11", "quantity": 2},
    null,
    "P-13",
    {"quantity": 1}
  ]
}
```

- Item 0: đủ trường bắt buộc minh họa.
- Item 1: `null`, FAIL item structural validity, leaf cannot be evaluated normally.
- Item 2: string, FAIL item structural validity.
- Item 3: object nhưng thiếu `sku` → FAIL required SKU.

Đừng `jsonb_array_elements` mù trên `lines` khi nó không phải array, vì SQL có thể lỗi. Kiểm type trước và chỉ bung mảng trong nhánh hợp lệ.

### 5.5. Key lặp trong JSON và rủi ro parser

JSON text có thể chứa hai key `"buyer"` trong cùng object. Nhiều parser chọn giá trị cuối; PostgreSQL `jsonb` chuẩn hóa object keys và không giữ được dấu vết duplicate-key ở raw text. Nếu nguồn cho phép/không cho phép key trùng, **kiểm raw payload tại ingest/parser layer trước khi ép sang `jsonb`** hoặc chọn parser có chính sách reject duplicates. Không tuyên bố uniqueness của cấu trúc chỉ từ JSONB sau parse.

## 6. Viết hợp đồng dữ liệu có khả năng kiểm thử và truy vết

### 6.1. Ma trận required fields được phê duyệt

| `document_type` | `schema_version` | Yêu cầu chung | Yêu cầu theo loại |
| --- | --- | --- | --- |
| Mọi loại hợp lệ | v1/v2 được hỗ trợ | `document_type`, `schema_version`, `document_id`, `issued_at`. | Kiểm nhánh tương ứng. |
| `INVOICE` | v1 | Như trên | `buyer.id`, `buyer.kind`, `country`, `currency`, `total.amount`, `lines[]` ít nhất 1 phần tử; mỗi dòng có `line_id,sku,quantity`. |
| `INVOICE` | v2 | Như trên | Toàn bộ yêu cầu v1, thêm `seller.id`. |
| `CREDIT_NOTE` | v1 | Như trên | `original_invoice.id`, `reason_code`, `adjustments[]` ít nhất 1 phần tử; mỗi adjustment có `line_id,amount`. |
| `SHIPMENT_NOTICE` | v1 | Như trên | `delivery_mode`; nếu COURIER thì `packages[]` không rỗng và mỗi kiện có `package_id,tracking_code`; nếu PICKUP thì `pickup_location.id`. |

**Bổ sung điều kiện cho invoice:** `buyer.tax_id` bắt buộc **chỉ** nếu `country=VN` và `buyer.kind=BUSINESS`. Những trường không có trong bảng này có thể **tùy chọn**, nhưng vẫn phải tuân các quy tắc validity/security nếu xuất hiện. Ma trận là **contract ví dụ**, không phải kết luận về nghĩa vụ pháp lý thực tế của mọi hóa đơn tại Việt Nam; hệ thống thật phải căn cứ quy định và policy có hiệu lực.

### 6.2. Trường hợp `issued_at` có giá trị nhưng sai ngày

`"issued_at": "yesterday"` có path và string nonblank, nhưng không phải timestamp theo `date-time` contract. Required-value kiểm có thể PASS, **format validity FAIL**. `"issued_at": null` thiếu giá trị, có thể FAIL required-value. Khi parser trả lỗi hoặc không thể đọc payload, phải ghi execution/parse status, không gán mặc định từng trường là FAIL nếu chưa có dữ liệu hợp lệ để đánh giá.

### 6.3. Dùng JSON Schema nhưng đừng coi đó là toàn bộ DQ

JSON Schema là cách mô tả bắt buộc/kiểu/điều kiện có cấu trúc. Ví dụ sau là **schema minh họa cho INVOICE v1**, dùng các keyword quen thuộc của JSON Schema 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/schemas/invoice-v1",
  "type": "object",
  "required": [
    "document_type",
    "schema_version",
    "document_id",
    "issued_at",
    "country",
    "buyer",
    "currency",
    "total",
    "lines"
  ],
  "properties": {
    "document_type": {"const": "INVOICE"},
    "schema_version": {"const": "v1"},
    "document_id": {"type": "string", "minLength": 1},
    "issued_at": {"type": "string", "format": "date-time"},
    "country": {"type": "string", "minLength": 1},
    "currency": {"type": "string", "minLength": 1},
    "buyer": {
      "type": "object",
      "required": ["id", "kind"],
      "properties": {
        "id": {"type": "string", "minLength": 1},
        "kind": {"enum": ["BUSINESS", "PERSON"]},
        "tax_id": {"type": "string", "pattern": "\\S"}
      }
    },
    "total": {
      "type": "object",
      "required": ["amount"],
      "properties": {
        "amount": {"type": "number"}
      }
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["line_id", "sku", "quantity"],
        "properties": {
          "line_id": {"type": "string", "minLength": 1},
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "number"}
        }
      }
    }
  },
  "allOf": [
    {
      "if": {
        "required": ["country", "buyer"],
        "properties": {
          "country": {"const": "VN"},
          "buyer": {
            "type": "object",
            "required": ["kind"],
            "properties": {
              "kind": {"const": "BUSINESS"}
            }
          }
        }
      },
      "then": {
        "properties": {
          "buyer": {
            "required": ["tax_id"]
          }
        }
      }
    }
  ]
}
```

**Điểm cần hiểu:**

1. `required` yêu cầu **key tồn tại**; muốn cấm `null` phải thêm kiểu (`type`) hoặc ràng buộc tương đương.
2. `minItems: 1` không kiểm được `sku` của từng item nếu không có `items`.
3. `minLength: 1` không cấm chuỗi chỉ có khoảng trắng; có thể thêm `pattern: "\\S"` hoặc normalize/trim tại tầng kiểm, lưu nguyên raw input.
4. `format: "date-time"` có thể chỉ là **annotation** tùy validator/vocabulary/config; phải kiểm validator đang thật sự bật kiểm định format.
5. Nhánh `if` phải có `required` cho những field làm điều kiện, nếu không điều kiện dựa `properties` có thể **đúng rỗng** khi property vắng và kích hoạt `then` sai.
6. Schema này **chưa cấm** mọi extra fields hoặc định nghĩa tất cả business truth; mức mở rộng tương thích cần policy `additionalProperties/unevaluatedProperties` theo từng schema.
7. `quantity` được định nghĩa number để minh họa kiểu; rule `quantity > 0` là validity domain riêng, không nhầm lỗi range với lỗi thiếu trường.

### 6.4. Chọn schema nhờ discriminator đã được kiểm

Một lược đồ hỗ trợ nhiều loại có thể dùng `oneOf` hoặc `if/then` dựa `document_type`. Nhưng có hai vấn đề:

- Khi không nhận diện được discriminator, hệ thống cần **error code rõ**, không chỉ nhận danh sách hàng chục lỗi từ mọi nhánh.
- Khi versions khác nhau, chọn **chính xác một (type,version)**; không áp v2 lên v1 chỉ vì có vài trường chung.

Điển hình một registry:

```text
registry_key = (tenant/source contract, document_type, schema_version)
registry_value = schema + DQ rule set + effective_from
status = ACTIVE / DEPRECATED / BLOCKED
```

Một schema có thể deprecated nhưng vẫn hợp lệ cho dữ liệu lịch sử theo policy; một producer mới tiếp tục gửi deprecated version sau deadline có thể FAIL **contract-timeliness/version policy**, không tự chấm từng field theo v2.

### 6.5. Version migration không được phá vỡ đối chiếu lịch sử

Trước khi đổi v1→v2:

1. Lưu schema v1 và fixtures v1 đã duyệt để tái đánh giá lịch sử.
2. Định nghĩa thời gian cho phép hỗ trợ song song.
3. Kiểm producer/consumer compatibility với schema v2.
4. Đặt `seller.id` mandatory **chỉ** cho v2 theo hợp đồng.
5. Đo tỷ lệ `UNKNOWN_SCHEMA_VERSION`, `SCHEMA_REGISTRY_NOT_READY` và trường thiếu v2.
6. Chạy shadow validation trước hard gate nếu rollout nhạy cảm.
7. Gắn `rule_set_version` và `schema_version` vào mọi decision để tránh lấy PASS cũ dùng cho policy mới.

## 7. Kết quả P/F/U/N/A khi kiểm trường bắt buộc

### 7.1. Trạng thái chất lượng của một rule instance

| Outcome | Điều kiện | Ví dụ |
| --- | --- | --- |
| `PASS` | Có đủ schema, áp dụng rule và có bằng chứng field thỏa required-value. | `INVOICE/v1` có `buyer.id="B-42"` đúng kiểu. |
| `FAIL` | Đủ điều kiện đánh giá và có chứng cứ rule áp dụng nhưng field không đạt. | `CREDIT_NOTE` thiếu `original_invoice.id` trong object hợp lệ. |
| `INSUFFICIENT_DATA` | Thiếu dữ liệu/contract để quyết định hoặc parent sai cấu trúc khiến rule leaf không đánh giá tin cậy. | `buyer.kind` vắng, rule tax ID chưa biết áp dụng. |
| `NOT_APPLICABLE` | Chứng minh bằng type/version/condition rằng rule không áp dụng. | Rule tracking không áp cho `SHIPMENT_NOTICE/PICKUP`. |

Khi **chưa chạy được rule vì timeout/parser exception**, không nên tự ghi data FAIL. Lưu `execution_status=TIMEOUT/FAILED` và `MISSING_RESULT` trong bảng expected-vs-actual. Khi **payload JSON không parse**, rule `JSON_PARSEABLE` có thể FAIL validity và các conditional field checks được giữ **blocked/unassessable** theo policy, không tạo hàng trăm lỗi field giả.

### 7.2. Điều kiện ba giá trị và kết quả bốn trạng thái

```mermaid
flowchart TD
    A["Chọn contract: type + schema version"] --> B{"Contract và discriminator đủ?"}
    B -->|Không| U["INSUFFICIENT_DATA cho rule theo loại; discriminator rule riêng FAIL"]
    B -->|Có| C{"Rule có áp dụng?"}
    C -->|FALSE có proof| N["NOT_APPLICABLE"]
    C -->|UNKNOWN| U2["INSUFFICIENT_DATA + reason/recheck"]
    C -->|TRUE| D{"Parent structure đúng?"}
    D -->|Không| S["Structural FAIL; dependent leaf U/blocked"]
    D -->|Có| E{"Required field có giá trị đúng contract?"}
    E -->|Có| P["PASS"]
    E -->|Không| F["FAIL + exact path/error kind"]
```

**Không đồng nhất `NOT_APPLICABLE` với `INSUFFICIENT_DATA`.** Một tax ID không áp dụng cho hóa đơn người mua PERSON (đã xác minh) là N/A; tax ID chưa thể đánh giá vì `buyer.kind` missing là U.

### 7.3. Trạng thái bản ghi và trạng thái từng rule không đồng nghĩa

```text
document_id       = INV-1002
type/version      = INVOICE/v1
execution_status  = SUCCEEDED

DOCUMENT_ID_REQUIRED         = PASS
BUYER_KIND_REQUIRED          = PASS
BUYER_ID_REQUIRED            = PASS
BUYER_TAX_ID_BUSINESS_VN     = FAIL
INVOICE_LINES_MIN_1          = PASS
INVOICE_LINE_SKU_REQUIRED    = FAIL at $.lines[1].sku
SHIPMENT_TRACKING_REQUIRED   = NOT_APPLICABLE

document_publish_gate        = BLOCKED
```

Vẫn là **một tài liệu lỗi** với hai violations trong ví dụ. Hệ thống không được báo “2 hóa đơn sai” nếu thực tế chỉ có một hóa đơn.

### 7.4. Đánh giá được nhưng chưa có reference

`buyer.id` có giá trị nên required-field PASS; kiểm **reference existence** của `buyer.id` có thể U khi customer registry chưa chốt; nếu snapshot đã đủ và key không có, referential integrity FAIL. Không chuyển `BUYER_ID_REQUIRED` thành U chỉ vì **một rule khác** cần reference. Ngược lại, việc có người mua trong registry không chứng minh `tax_id` là đúng thực tế trên chứng từ.

### 7.5. Báo lỗi sao cho sửa được

Một violation nên có:

```json
{
  "document_id": "SHP-1003",
  "document_type": "SHIPMENT_NOTICE",
  "schema_version": "v1",
  "rule_id": "COURIER_TRACKING_REQUIRED",
  "rule_version": "1.0",
  "json_path": "$.packages[1].tracking_code",
  "item_index": 1,
  "quality_outcome": "FAIL",
  "error_kind": "BLANK_STRING",
  "reason_code": "REQUIRED_NON_BLANK_TRACKING",
  "evidence_ref": "payload-sha256:...",
  "evaluated_at": "2026-12-10T12:00:00+07:00"
}
```

Trong thực tế, `evidence_ref` phải là khóa/hash/trỏ tới kho bằng chứng có phân quyền; chuỗi `...` ở đây chỉ là ký hiệu minh họa, không phải SHA-256 thật. Với dữ liệu nhạy cảm như tax ID, **không in raw value** ra log công khai. Cần log đủ path, reason, type/version, hash và quyền truy xuất bản gốc.

## 8. Data profiling trước khi bật hard gate

### 8.1. Profile theo đúng nhóm tài liệu

Đừng tính tỉ lệ thiếu `original_invoice.id` trên **tất cả 10 triệu tài liệu** rồi báo 99% thiếu: phần lớn không phải CREDIT_NOTE. Profile theo:

```text
(tenant, source_system, document_type, schema_version,
 business_date / ingestion cohort)
```

Mỗi nhóm lưu: expected documents, parseability, discriminator coverage, parent-object validity, path missing/null/blank, array cardinality, per-item failure, rule applicability, N/A/U/MISSING và consumer/publish status.

### 8.2. Các chỉ số cần tách

| Chỉ số | Mẫu số | Diễn giải |
| --- | --- | --- |
| `parse_success_share` | Tất cả raw documents kỳ vọng. | Tỷ lệ cú pháp có thể đọc. |
| `recognized_type_share` | Những tài liệu đã parse. | Độ bao phủ discriminator/type registry. |
| `known_schema_version_share` | Những tài liệu có type/version có thể đọc. | Khả năng áp contract. |
| `buyer_id_presence_share` | Invoice đủ điều kiện áp buyer rule. | Không pha credit notes/shipments. |
| `buyer_tax_id_required_coverage` | Invoice BUSINESS/VN đã xác minh. | Không lấy PERSON hoặc unknown làm false fail. |
| `line_item_completeness_share` | Expected line items trong invoice có array valid. | Không đồng nghĩa document completeness. |
| `mandatory_rule_decision_coverage` | Rule instances dự kiến áp dụng. | Chỉ kết luận P/F có proof, công khai U/MISSING. |
| `document_gate_pass_share` | Expected documents thuộc scope. | Có thể bị giảm bởi hard FAIL hoặc thiếu evidence. |

Nếu một invoice có `lines=null`, denominator `line_item_completeness_share` có thể **không có item để duyệt**, nhưng `INVOICE_LINES_ARRAY_REQUIRED` đã FAIL ở cấp document. Phải báo cả **parent failure count** để không tạo 100% giả cho per-item completeness.

### 8.3. Bằng chứng độc lập cho mẫu số

Nếu nguồn đáng lẽ gửi 1.000 INVOICE/v1 trong partition nhưng chỉ nhận được 950, việc 950 hồ sơ đều PASS required fields không chứng minh completeness tổng thể. Cần manifest/sequence/range từ producer hoặc source ledger, kiểm 50 tài liệu chưa đến. **Không lấy chỉ dữ liệu đã nhập thành công để xây expected set**, vì source vắng biến mất khỏi dashboard.

### 8.4. Bất thường của phân phối khác lỗi đã xác minh

Tỷ lệ thiếu `buyer.tax_id` tăng từ 1% lên 20% có thể do:

- Bug producer bỏ trường.
- Thay đổi cohort từ BUSINESS sang PERSON.
- Schema rollout v2 chưa tương thích.
- Đổi quy định/loại hóa đơn hợp lệ.
- Một source chậm nên denominator thay đổi.
- Detector/cách chuẩn hóa whitespace đổi phiên bản.

Đó là **tín hiệu điều tra**, không tự chứng minh 20% hóa đơn có lỗi. Phải so cùng type/version/conditional applicability và source readiness; với accuracy cần bằng chứng độc lập.

### 8.5. Kiểm mẫu hồi quy trước khi chuyển rule thành hard gate

Tạo fixture ít nhất cho: missing key, JSON null, empty/blank, zero/false hợp lệ, wrong parent type, array empty, array item null, item missing, unknown type/version, conditional unknown, positive and negative subtype, v1 vs v2. Chạy rule ở **shadow mode** và đối chiếu reviewer trên cả trường hợp được cảnh báo lẫn không cảnh báo để đo báo sai/bỏ sót. Không bật hard gate chỉ vì regex nhìn có vẻ đúng.

## 9. PostgreSQL: dữ liệu mẫu và những phép toán JSONB cơ bản

Ví dụ bên dưới dùng **PostgreSQL** trong schema `dq_doc`; các tên bảng là mô hình thực hành, không yêu cầu đọc file nào ngoài bài này. Mỗi row là một **phiên bản tài liệu đã parse thành JSONB**. Raw payload không parse được phải được lưu/cách ly ở ingest layer riêng cùng lý do parse FAIL; chúng **không** xuất hiện trong bảng JSONB nên không được biến khỏi mẫu số nguồn kỳ vọng.

### 9.1. Tạo bảng tài liệu

```sql
CREATE SCHEMA IF NOT EXISTS dq_doc;

CREATE TABLE dq_doc.documents (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    document_key text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    business_date date NOT NULL,
    payload jsonb NOT NULL,
    payload_hash text NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (
        tenant_id, source_system, document_key, source_revision
    )
);

CREATE INDEX doc_type_version_idx
ON dq_doc.documents (
    tenant_id,
    source_system,
    business_date,
    (payload ->> 'document_type'),
    (payload ->> 'schema_version')
);
```

`document_key` là ID từ **envelope/source ledger**, không tin ngay `payload.document_id` đã đúng. Các bản `source_revision` khác nhau có thể là update hợp lệ của cùng tài liệu; nếu chấm chất lượng **current state**, phải chọn một revision authoritative mỗi logical key, không đếm mọi revision như nhiều tài liệu. `payload_hash` chỉ có ích khi canonicalization/hash algorithm có contract.

### 9.2. Thêm tài liệu hợp lệ và bị lỗi

```sql
INSERT INTO dq_doc.documents (
    tenant_id, source_system, document_key, source_revision,
    business_date, payload, payload_hash
) VALUES
(
    'T1','ERP_A','INV-1001',1,'2026-12-09',
    '{
      "document_type":"INVOICE",
      "schema_version":"v1",
      "document_id":"INV-1001",
      "issued_at":"2026-12-09T10:00:00+07:00",
      "country":"VN",
      "buyer":{"id":"B-42","kind":"BUSINESS",
               "tax_id":"0312345678"},
      "currency":"VND",
      "total":{"amount":1700000},
      "lines":[
        {"line_id":"L1","sku":"P-11","quantity":2},
        {"line_id":"L2","sku":"P-12","quantity":1}
      ]
    }'::jsonb,
    'hash-inv1001'
),
(
    'T1','ERP_A','INV-1002',1,'2026-12-09',
    '{
      "document_type":"INVOICE",
      "schema_version":"v1",
      "document_id":"INV-1002",
      "issued_at":"2026-12-09T11:00:00+07:00",
      "country":"VN",
      "buyer":{"id":"B-43","kind":"BUSINESS"},
      "currency":"VND",
      "total":{"amount":800000},
      "lines":[
        {"line_id":"L1","sku":"P-21","quantity":1},
        {"line_id":"L2","quantity":2}
      ]
    }'::jsonb,
    'hash-inv1002'
),
(
    'T1','ERP_A','CN-1003',1,'2026-12-10',
    '{
      "document_type":"CREDIT_NOTE",
      "schema_version":"v1",
      "document_id":"CN-1003",
      "issued_at":"2026-12-10T09:00:00+07:00",
      "original_invoice":{},
      "reason_code":"RETURN",
      "adjustments":[
        {"line_id":"L1","amount":-250000}
      ]
    }'::jsonb,
    'hash-cn1003'
),
(
    'T1','WMS_A','SHP-1004',1,'2026-12-10',
    '{
      "document_type":"SHIPMENT_NOTICE",
      "schema_version":"v1",
      "document_id":"SHP-1004",
      "issued_at":"2026-12-10T11:00:00+07:00",
      "delivery_mode":"COURIER",
      "packages":[
        {"package_id":"PK-1","tracking_code":"TRK-887"},
        {"package_id":"PK-2","tracking_code":"  "}
      ]
    }'::jsonb,
    'hash-shp1004'
),
(
    'T1','WMS_A','SHP-1005',1,'2026-12-10',
    '{
      "document_type":"SHIPMENT_NOTICE",
      "schema_version":"v1",
      "document_id":"SHP-1005",
      "issued_at":"2026-12-10T12:00:00+07:00",
      "delivery_mode":"PICKUP",
      "pickup_location":{"id":"STORE-07"}
    }'::jsonb,
    'hash-shp1005'
),
(
    'T1','ERP_A','INV-1006',1,'2026-12-10',
    '{
      "document_type":"INVOICE",
      "schema_version":"v2",
      "document_id":"INV-1006",
      "issued_at":"2026-12-10T13:00:00+07:00",
      "country":"VN",
      "buyer":{"id":"B-44","kind":"PERSON"},
      "currency":"VND",
      "total":{"amount":0},
      "lines":[{"line_id":"L1","sku":"GIFT","quantity":1}]
    }'::jsonb,
    'hash-inv1006'
),
(
    'T1','ERP_A','INV-1007',1,'2026-12-10',
    '{
      "document_type":"INVOICE",
      "schema_version":"v1",
      "document_id":"INV-1007",
      "issued_at":"2026-12-10T14:00:00+07:00",
      "country":"VN",
      "buyer":"B-45",
      "currency":"VND",
      "total":{"amount":50000},
      "lines":[]
    }'::jsonb,
    'hash-inv1007'
),
(
    'T1','ERP_A','DOC-1008',1,'2026-12-10',
    '{
      "document_type":"UNKNOWN_TYPE",
      "schema_version":"v1",
      "document_id":"DOC-1008",
      "issued_at":"2026-12-10T15:00:00+07:00"
    }'::jsonb,
    'hash-doc1008'
);
```

Các hash bắt đầu `hash-...` chỉ là **giá trị minh họa**, không phải giá trị SHA-256 thật. Các trường timestamp/country cũng chỉ phục vụ bài học. Trong sản xuất, raw và staged data cần lineage/ACL, timezone, hash tin dùng và records lỗi parse không được bị loại bỏ khỏi thống kê nguồn.

### 9.3. Khảo sát type/version trước khi chạy rule

```sql
SELECT
    payload ->> 'document_type' AS document_type,
    payload ->> 'schema_version' AS schema_version,
    COUNT(*) AS source_revisions_in_sample,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(payload) <> 'object'
    ) AS wrong_root_type_count,
    COUNT(*) FILTER (
        WHERE payload ->> 'document_id' IS NULL
    ) AS no_document_id_value_count
FROM dq_doc.documents
GROUP BY
    payload ->> 'document_type',
    payload ->> 'schema_version'
ORDER BY document_type, schema_version;
```

Đây là profile của **source revisions hiện có**, không phải số logical documents nếu có nhiều revisions. Khi cần `current`, dùng source sequence/recorded cutoff và quyền chọn version. Không tự `DISTINCT(document_key)` nếu nguồn tái dùng ID giữa tenants/systems hoặc effective dates.

### 9.4. Các toán tử JSONB cần nhớ

| Cách viết | Ý nghĩa | Điểm cần chú ý |
| --- | --- | --- |
| `payload ? 'buyer'` | Có key `buyer` ở top level object. | Không kiểm value usable. |
| `payload -> 'buyer'` | Trả JSONB value hoặc SQL NULL nếu path vắng. | JSON `null` vẫn là JSONB `null`. |
| `payload ->> 'document_type'` | Lấy text của value. | Mất phân biệt JSON number/string nếu không kiểm kiểu. |
| `payload #> '{buyer,id}'` | Lấy JSONB ở nested path. | SQL NULL nếu path vắng. |
| `payload #>> '{buyer,id}'` | Lấy text ở nested path. | Dùng kèm `jsonb_typeof` khi cần string. |
| `jsonb_typeof(value)` | Cho `object,array,string,number,boolean,null`. | Với SQL NULL input, trả SQL NULL. |
| `jsonb_array_length(array)` | Số phần tử array. | Không gọi trên object/string/null. |
| `jsonb_array_elements(array)` | Bung từng phần tử. | Guard type, dùng `WITH ORDINALITY` để giữ index. |

### 9.5. Path missing khác JSON null

```sql
SELECT
    document_key,
    payload #> '{buyer,id}' IS NULL
        AS buyer_id_path_absent,
    jsonb_typeof(payload #> '{buyer,id}')
        AS buyer_id_json_type,
    payload #>> '{buyer,id}' AS buyer_id_text
FROM dq_doc.documents
WHERE payload ->> 'document_type' = 'INVOICE';
```

**Không** dùng riêng `payload #>> '{buyer,id}' IS NULL` để phân biệt key vắng và JSON null, vì cả hai chuyển thành SQL NULL ở dạng text. Khi cần chi tiết error kind, kiểm path existence, `jsonb_typeof` và sau đó mới `BTRIM`.

## 10. PostgreSQL: kiểm trường chung và phân nhánh loại tài liệu

### 10.1. Nhận diện contract có thể đánh giá

```sql
SELECT
    tenant_id,
    source_system,
    document_key,
    payload ->> 'document_type' AS declared_type,
    payload ->> 'schema_version' AS declared_schema,
    CASE
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'INVALID_ROOT_STRUCTURE'
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR BTRIM(payload ->> 'document_type') = ''
            THEN 'DOCUMENT_TYPE_MISSING_OR_INVALID'
        WHEN payload ->> 'document_type'
                NOT IN (
                    'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
                )
            THEN 'UNSUPPORTED_DOCUMENT_TYPE'
        WHEN jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'SCHEMA_VERSION_MISSING_OR_INVALID'
        WHEN payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'UNKNOWN_SCHEMA_VERSION'
        WHEN payload ->> 'schema_version' = 'v2'
         AND payload ->> 'document_type' <> 'INVOICE'
            THEN 'UNSUPPORTED_TYPE_VERSION_PAIR'
        ELSE 'CONTRACT_READY'
    END AS contract_state
FROM dq_doc.documents
ORDER BY source_system, document_key;
```

Trong sản xuất không hardcode version list vô hạn trong SQL: JOIN registry theo tenant/source/type/version/effective time và đánh `REGISTRY_NOT_READY` khi reference chưa chốt. `UNKNOWN_SCHEMA_VERSION` có thể là một validity FAIL đã xác minh hoặc U khi registry chưa kịp cập nhật; việc chọn outcome dựa evidence của catalog, không chỉ chuỗi `v3`.

### 10.2. Kiểm `document_id` và `issued_at` chung

```sql
SELECT
    document_key,
    payload ->> 'document_type' AS declared_type,
    CASE
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload -> 'document_id' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(payload -> 'document_id')
                = 'null'
            THEN 'FAIL_EXPLICIT_NULL'
        WHEN jsonb_typeof(payload -> 'document_id')
                <> 'string'
            THEN 'FAIL_WRONG_VALUE_TYPE'
        WHEN BTRIM(payload ->> 'document_id') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS document_id_required_outcome,
    CASE
        WHEN jsonb_typeof(payload) <> 'object'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload -> 'issued_at' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(payload -> 'issued_at')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_NOT_A_STRING'
        WHEN BTRIM(payload ->> 'issued_at') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS_VALUE_PRESENT'
    END AS issued_at_value_presence
FROM dq_doc.documents
ORDER BY document_key;
```

**`PASS_VALUE_PRESENT` không chứng minh date-time đúng**: cần parser/validator riêng cho timezone, định dạng và future-date policy. `document_id` trong payload có mặt cũng chưa chắc trùng `document_key` của envelope; đối soát hai ID là rule consistency/identity riêng.

### 10.3. Kiểm đúng cấu trúc object trước khi đi sâu

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
          OR payload ->> 'document_type' NOT IN (
              'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
          )
          OR (
              payload ->> 'document_type' = 'INVOICE'
              AND payload ->> 'schema_version'
                    NOT IN ('v1','v2')
          )
          OR (
              payload ->> 'document_type' IN (
                  'CREDIT_NOTE','SHIPMENT_NOTICE'
              )
              AND payload ->> 'schema_version' <> 'v1'
          )
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'buyer') = 'object'
            THEN 'PASS'
        WHEN payload -> 'buyer' IS NULL
            THEN 'FAIL_BUYER_MISSING'
        WHEN jsonb_typeof(payload -> 'buyer') = 'null'
            THEN 'FAIL_BUYER_NULL'
        ELSE 'FAIL_BUYER_NOT_OBJECT'
    END AS buyer_object_rule,
    CASE
        WHEN payload ->> 'document_type' <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'total') = 'object'
            THEN 'PASS'
        ELSE 'FAIL_TOTAL_OBJECT_REQUIRED'
    END AS total_object_rule
FROM dq_doc.documents
ORDER BY document_key;
```

Trong query này, các nhánh đầu tiên cố ý kiểm discriminator/schema và pair được hỗ trợ: loại/version thiếu hoặc không hợp lệ sẽ cho U, **không bị đánh FAIL buyer/total** hoặc N/A tùy ý. Ở production, nên chọn `contract_state='CONTRACT_READY'` qua registry được quản trị rồi mới phát các type-specific check instances; với version mới, cập nhật policy registry thay vì hardcode không kiểm soát.

### 10.4. Mỗi loại có các parent structures khác nhau

- INVOICE cần `buyer` object, `total` object và `lines` array.
- CREDIT_NOTE cần `original_invoice` object và `adjustments` array.
- SHIPMENT_NOTICE COURIER cần `packages` array; PICKUP cần `pickup_location` object.

Một parser thông thường vẫn có thể đọc `"packages": {}`; nhưng rule structural phải FAIL vì sai kiểu array. Không bung `jsonb_array_elements` trên object để “thử xem có item nào không”.

## 11. PostgreSQL: kiểm conditional required field theo loại và điều kiện

### 11.1. Mã số thuế chỉ bắt buộc với INVOICE/BUSINESS/VN

Truy vấn minh họa này **không đánh tax ID là FAIL** khi `buyer.kind` hoặc `country` chưa rõ, và không đánh N/A cho `INVOICE` nếu chưa xác định điều kiện:

```sql
WITH typed AS (
    SELECT
        document_key,
        payload,
        payload ->> 'document_type' AS doc_type,
        payload ->> 'schema_version' AS schema_ver,
        payload ->> 'country' AS country_code,
        payload #>> '{buyer,kind}' AS buyer_kind
    FROM dq_doc.documents
)
SELECT
    document_key,
    doc_type,
    schema_ver,
    country_code,
    buyer_kind,
    CASE
        WHEN jsonb_typeof(payload) IS DISTINCT FROM 'object'
          OR jsonb_typeof(payload -> 'document_type')
                    IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                    IS DISTINCT FROM 'string'
          OR doc_type NOT IN (
              'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
          )
          OR (
              doc_type = 'INVOICE'
              AND schema_ver NOT IN ('v1','v2')
          )
          OR (
              doc_type IN ('CREDIT_NOTE','SHIPMENT_NOTICE')
              AND schema_ver IS DISTINCT FROM 'v1'
          )
            THEN 'INSUFFICIENT_DATA'
        WHEN doc_type <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'buyer')
                    IS DISTINCT FROM 'object'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'country')
                    IS DISTINCT FROM 'string'
          OR BTRIM(country_code) = ''
          OR jsonb_typeof(payload #> '{buyer,kind}')
                    IS DISTINCT FROM 'string'
          OR buyer_kind NOT IN ('BUSINESS','PERSON')
            THEN 'INSUFFICIENT_DATA'
        WHEN country_code <> 'VN'
          OR buyer_kind = 'PERSON'
            THEN 'NOT_APPLICABLE'
        WHEN payload #> '{buyer,tax_id}' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(payload #> '{buyer,tax_id}')
                    = 'null'
            THEN 'FAIL_EXPLICIT_NULL'
        WHEN jsonb_typeof(payload #> '{buyer,tax_id}')
                    <> 'string'
            THEN 'FAIL_WRONG_VALUE_TYPE'
        WHEN BTRIM(payload #>> '{buyer,tax_id}') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS buyer_tax_id_required_result
FROM typed
ORDER BY document_key;
```

**Lưu ý về `NULL` và SQL ba giá trị:** điều kiện `doc_type NOT IN (...)` trả UNKNOWN khi `doc_type IS NULL`, còn `schema_ver NOT IN ('v1','v2')` cũng UNKNOWN nếu schema vắng. Vì thế câu SQL đã **kiểm kiểu của cả discriminator và schema_version bằng `IS DISTINCT FROM` trước khi so tập giá trị**. Với production, cách tốt hơn là chạy từng rule sau một cổng chọn contract/registry đã PASS, thay vì lặp lại logic nhận diện phiên bản.

### 11.2. Đường dẫn thiếu nhưng điều kiện chưa biết

| Document | `country` | `buyer.kind` | `buyer.tax_id` | Kết quả riêng tax-ID-required |
| --- | --- | --- | --- | --- |
| INVOICE/v1 | VN | BUSINESS | `"031..."` | PASS. |
| INVOICE/v1 | VN | BUSINESS | Vắng | FAIL. |
| INVOICE/v1 | VN | PERSON | Vắng | N/A. |
| INVOICE/v1 | US | BUSINESS | Vắng | N/A **theo policy minh họa**. |
| INVOICE/v1 | Vắng | BUSINESS | Vắng | U, country rule riêng FAIL. |
| INVOICE/v1 | VN | Vắng | Vắng | U, buyer-kind rule riêng FAIL. |
| CREDIT_NOTE/v1 | — | — | Vắng | N/A. |
| UNKNOWN_TYPE | — | — | Vắng | U; discriminator validity FAIL. |

**Không tính tất cả N/A là PASS** trong một score. Một hóa đơn BUSINESS/VN thiếu tax ID là lỗi dù giá trị `buyer.id` đã có; còn một hóa đơn PERSON/VN không có tax ID **không** nên được đếm vào mẫu số “tax ID bắt buộc”.

### 11.3. Phiên bản v2 bổ sung `seller.id`

```sql
SELECT
    document_key,
    payload ->> 'schema_version' AS schema_version,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' = 'v1'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v2'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'seller')
                IS DISTINCT FROM 'object'
            THEN 'FAIL_SELLER_OBJECT_REQUIRED'
        WHEN jsonb_typeof(payload #> '{seller,id}')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_SELLER_ID_MISSING_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(payload #>> '{seller,id}') = ''
            THEN 'FAIL_SELLER_ID_BLANK'
        ELSE 'PASS'
    END AS invoice_v2_seller_id_rule
FROM dq_doc.documents
ORDER BY document_key;
```

Trong dữ liệu mẫu, `INV-1006` là INVOICE/v2 thiếu `seller` nên FAIL theo v2; `INV-1001` là INVOICE/v1 nên N/A cho **rule thêm mới v2**, không bị chấm sai. Với một `seller` sai kiểu, tốt hơn tách structural validity FAIL khỏi leaf required-value U theo cách mục 5.3; truy vấn gộp ở đây trả một reason ở cấp rule `SELLER_OBJECT_AND_ID_REQUIRED`.

### 11.4. Cẩn thận với SQL `CASE` và ngữ nghĩa unknown

Trong SQL, một phép so sánh với `NULL` có thể trả `UNKNOWN`, không phải FALSE. Do đó các câu `CASE` bên trên dùng `jsonb_typeof(...) IS DISTINCT FROM 'string'` để từ chối dữ liệu discriminator/schema không có kiểu string, và kiểm danh mục loại hợp lệ **trước** khi gán N/A cho một rule khác loại. Nếu value là chuỗi rỗng, contract registry phải trả invalid/unknown tương ứng. **Hướng an toàn nhất** là chạy mọi type-specific rule **sau khi contract selection đã PASS**, thay vì dùng các biểu thức phiên bản tự chế có thể thiếu điều kiện.

## 12. PostgreSQL: CREDIT_NOTE và SHIPMENT_NOTICE

### 12.1. CREDIT_NOTE bắt buộc có hóa đơn gốc

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'CREDIT_NOTE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'original_invoice')
                IS DISTINCT FROM 'object'
            THEN 'FAIL_ORIGINAL_INVOICE_PARENT'
        WHEN payload #> '{original_invoice,id}' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(
                payload #> '{original_invoice,id}'
            ) IS DISTINCT FROM 'string'
            THEN 'FAIL_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(payload #>> '{original_invoice,id}') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS original_invoice_required_rule
FROM dq_doc.documents
ORDER BY document_key;
```

`CN-1003` trả `FAIL_MISSING_PATH` vì `original_invoice={}`. Nhưng nếu field có giá trị `"INV-0000"`, required-value có thể PASS, còn **referential existence/accuracy** vẫn cần đối chiếu hóa đơn gốc theo tenant/source/time, không coi chỉ có ID là đúng.

### 12.2. Kiểm `delivery_mode` trước khi chọn nhánh

```sql
SELECT
    document_key,
    payload ->> 'delivery_mode' AS delivery_mode,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'SHIPMENT_NOTICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'delivery_mode')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_REQUIRED_DELIVERY_MODE'
        WHEN payload ->> 'delivery_mode'
                NOT IN ('COURIER','PICKUP')
            THEN 'FAIL_UNSUPPORTED_DELIVERY_MODE'
        ELSE 'PASS'
    END AS delivery_mode_rule
FROM dq_doc.documents
ORDER BY document_key;
```

Một `delivery_mode="OTHER"` **có trường** nên không nên gọi missing, nhưng FAIL validity nếu contract chỉ cho COURIER/PICKUP. Các rule tracking/pickup phụ thuộc phải U khi mode sai/unknown; không tự đánh N/A cho tất cả nhánh.

### 12.3. PICKUP cần điểm nhận, COURIER không bắt buộc

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'SHIPMENT_NOTICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'delivery_mode')
                IS DISTINCT FROM 'string'
          OR payload ->> 'delivery_mode'
                NOT IN ('COURIER','PICKUP')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'delivery_mode' = 'COURIER'
            THEN 'NOT_APPLICABLE'
        WHEN jsonb_typeof(payload -> 'pickup_location')
                IS DISTINCT FROM 'object'
            THEN 'FAIL_PICKUP_LOCATION_PARENT'
        WHEN jsonb_typeof(payload #> '{pickup_location,id}')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_PICKUP_LOCATION_ID_MISSING_OR_NULL'
        WHEN BTRIM(payload #>> '{pickup_location,id}') = ''
            THEN 'FAIL_PICKUP_LOCATION_ID_BLANK'
        ELSE 'PASS'
    END AS pickup_location_id_required_rule
FROM dq_doc.documents
ORDER BY document_key;
```

Trong dữ liệu mẫu, `SHP-1005` là PICKUP với `pickup_location.id` đầy đủ, rule này PASS; `SHP-1004` là COURIER nên N/A **riêng rule pickup**, không có nghĩa toàn shipment PASS (vì có kiện tracking rỗng).

### 12.4. Kiểm mảng `packages` khi COURIER

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'document_type')
                IS DISTINCT FROM 'string'
          OR jsonb_typeof(payload -> 'schema_version')
                IS DISTINCT FROM 'string'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' NOT IN (
            'INVOICE','CREDIT_NOTE','SHIPMENT_NOTICE'
        ) THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' = 'INVOICE'
         AND payload ->> 'schema_version' NOT IN ('v1','v2')
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'INVOICE'
         AND payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'document_type' <> 'SHIPMENT_NOTICE'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'schema_version' <> 'v1'
            THEN 'INSUFFICIENT_DATA'
        WHEN payload ->> 'delivery_mode' = 'PICKUP'
            THEN 'NOT_APPLICABLE'
        WHEN payload ->> 'delivery_mode' IS DISTINCT FROM 'COURIER'
            THEN 'INSUFFICIENT_DATA'
        WHEN jsonb_typeof(payload -> 'packages')
                IS DISTINCT FROM 'array'
            THEN 'FAIL_PACKAGES_NOT_ARRAY'
        WHEN jsonb_array_length(payload -> 'packages') = 0
            THEN 'FAIL_PACKAGES_EMPTY'
        ELSE 'PASS_ARRAY_PRESENT_AND_NONEMPTY'
    END AS courier_packages_array_rule
FROM dq_doc.documents
ORDER BY document_key;
```

`PASS_ARRAY_PRESENT_AND_NONEMPTY` chỉ xác nhận parent array; **chưa kiểm `packages[*].tracking_code`**. Với source số lượng kiện hàng kỳ vọng từ manifest, còn phải kiểm package counts/key sets và uniqueness (không chỉ length).

## 13. PostgreSQL: kiểm từng phần tử mảng đúng index

### 13.1. Invoice line items: không bỏ qua phần tử thứ hai

```sql
WITH invoice_items AS (
    SELECT
        d.tenant_id,
        d.source_system,
        d.document_key,
        d.source_revision,
        (li.ordinality - 1)::integer AS item_index,
        li.item_payload
    FROM dq_doc.documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'lines') = 'array'
                THEN d.payload -> 'lines'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS li(item_payload, ordinality)
    WHERE d.payload ->> 'document_type' = 'INVOICE'
      AND d.payload ->> 'schema_version' IN ('v1','v2')
)
SELECT
    document_key,
    item_index,
    FORMAT('$.lines[%s].sku', item_index) AS json_path,
    CASE
        WHEN jsonb_typeof(item_payload) <> 'object'
            THEN 'FAIL_WRONG_ITEM_STRUCTURE'
        WHEN item_payload -> 'sku' IS NULL
            THEN 'FAIL_MISSING_PATH'
        WHEN jsonb_typeof(item_payload -> 'sku')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(item_payload ->> 'sku') = ''
            THEN 'FAIL_BLANK_STRING'
        ELSE 'PASS'
    END AS item_sku_result,
    CASE
        WHEN jsonb_typeof(item_payload) <> 'object'
            THEN 'INSUFFICIENT_DATA_ITEM_NOT_OBJECT'
        WHEN jsonb_typeof(item_payload -> 'quantity')
                IS DISTINCT FROM 'number'
            THEN 'FAIL_QUANTITY_MISSING_OR_WRONG_TYPE'
        ELSE 'PASS_VALUE_PRESENT'
    END AS item_quantity_required_result
FROM invoice_items
ORDER BY document_key, item_index;
```

Trong dữ liệu mẫu, `INV-1002` có `lines[1]` thiếu `sku` → đường dẫn lỗi **`$.lines[1].sku`**. Phép `quantity` chỉ xác minh có number, chưa kiểm `quantity > 0` hay `quantity` phải nguyên; đó là **validity/range rule riêng**. Mảng `lines=[]` không sinh item rows, nên **phải có `INVOICE_LINES_MIN_1` ở cấp document**. Không được báo 100% sku PASS trên một mảng rỗng.

### 13.2. Điểm khác biệt giữa mảng chứa null và không có mảng

```sql
SELECT
    document_key,
    CASE
        WHEN jsonb_typeof(payload -> 'lines') = 'array'
            THEN jsonb_array_length(payload -> 'lines')
        ELSE NULL
    END AS line_count_if_array,
    jsonb_typeof(payload -> 'lines') AS lines_json_type
FROM dq_doc.documents
WHERE payload ->> 'document_type' = 'INVOICE';
```

| JSON | `lines_json_type` | Kết luận |
| --- | --- | --- |
| `"lines":[]` | array, length 0 | FAIL `MIN_ITEMS_1`. |
| `"lines":null` | null | FAIL array required-value. |
| Không có `lines` | SQL NULL | FAIL missing array path. |
| `"lines":{}` | object | FAIL structural type. |
| `"lines":[null]` | array, length 1 | Parent count PASS, **item structural FAIL**. |
| `"lines":[{"sku":"X"}]` | array, length 1 | Item SKU PASS, item quantity FAIL. |

Đừng ép mọi trường hợp thành `ARRAY_LENGTH=0`: bạn sẽ làm mất chứng cứ phân biệt absent/null/wrong type.

### 13.3. Kiểm tracking code của từng kiện trong COURIER

```sql
WITH courier_packages AS (
    SELECT
        d.document_key,
        (p.ordinality - 1)::integer AS package_index,
        p.package_payload
    FROM dq_doc.documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'packages') = 'array'
                THEN d.payload -> 'packages'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS p(package_payload, ordinality)
    WHERE d.payload ->> 'document_type' = 'SHIPMENT_NOTICE'
      AND d.payload ->> 'schema_version' = 'v1'
      AND d.payload ->> 'delivery_mode' = 'COURIER'
)
SELECT
    document_key,
    package_index,
    FORMAT(
        '$.packages[%s].tracking_code',
        package_index
    ) AS json_path,
    CASE
        WHEN jsonb_typeof(package_payload) <> 'object'
            THEN 'FAIL_PACKAGE_NOT_OBJECT'
        WHEN package_payload -> 'tracking_code' IS NULL
            THEN 'FAIL_MISSING_TRACKING'
        WHEN jsonb_typeof(package_payload -> 'tracking_code')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_NULL_OR_WRONG_TYPE'
        WHEN BTRIM(package_payload ->> 'tracking_code') = ''
            THEN 'FAIL_BLANK_TRACKING'
        ELSE 'PASS'
    END AS tracking_required_result
FROM courier_packages
ORDER BY document_key, package_index;
```

`SHP-1004` có kiện 0 PASS, kiện 1 `FAIL_BLANK_TRACKING`. Phải kiểm thêm `package_id` per item và phát hiện duplicate package IDs. Nếu hợp đồng cho phép một số hãng vận chuyển không cần tracking thì điều kiện phải có thêm `carrier_service_type`/effective policy; không tự biến mọi tracking thiếu thành N/A.

### 13.4. CREDIT_NOTE: mỗi adjustment cần line ID và amount

```sql
WITH credit_adjustments AS (
    SELECT
        d.document_key,
        (a.ordinality - 1)::integer AS adjustment_index,
        a.adjustment_payload
    FROM dq_doc.documents AS d
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(d.payload -> 'adjustments') = 'array'
                THEN d.payload -> 'adjustments'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS a(adjustment_payload, ordinality)
    WHERE d.payload ->> 'document_type' = 'CREDIT_NOTE'
      AND d.payload ->> 'schema_version' = 'v1'
)
SELECT
    document_key,
    adjustment_index,
    CASE
        WHEN jsonb_typeof(adjustment_payload) <> 'object'
            THEN 'FAIL_ITEM_NOT_OBJECT'
        WHEN jsonb_typeof(adjustment_payload -> 'line_id')
                IS DISTINCT FROM 'string'
            THEN 'FAIL_LINE_ID_MISSING_OR_WRONG_TYPE'
        WHEN BTRIM(adjustment_payload ->> 'line_id') = ''
            THEN 'FAIL_LINE_ID_BLANK'
        ELSE 'PASS'
    END AS line_id_required_result,
    CASE
        WHEN jsonb_typeof(adjustment_payload) <> 'object'
            THEN 'INSUFFICIENT_DATA_ITEM_NOT_OBJECT'
        WHEN jsonb_typeof(adjustment_payload -> 'amount')
                IS DISTINCT FROM 'number'
            THEN 'FAIL_AMOUNT_MISSING_OR_WRONG_TYPE'
        ELSE 'PASS'
    END AS amount_required_result
FROM credit_adjustments
ORDER BY document_key, adjustment_index;
```

`amount=0` vẫn được coi **present**. Giá trị 0 có được phép hoặc sign/credit cap có hợp lý hay không thuộc business validity/accuracy và cần nguồn đối chứng.

### 13.5. Đối soát lượng phần tử từ nguồn

Một mảng có 5 items, trong đó 4 đủ trường, không thể gọi “document đầy đủ” chỉ vì phần tử thứ nhất PASS. Tổng quan:

```text
expected_items_from_manifest = 5
observed_array_items = 5
verified_item_required_pass = 4
verified_item_required_fail = 1

item_required_pass_share = 4/5 = 80%
document_has_mandatory_fail = true
```

**Nhưng** nếu nguồn thực tế kỳ vọng 6 items và payload chỉ gửi 5, bạn còn có **một item hoàn toàn vắng**. Không thể phát hiện nó bằng `jsonb_array_elements(payload)`; cần expected line IDs/counts từ manifest/source order hoặc source ledger độc lập. Các count khác nhau phải có mẫu số riêng.

## 14. PostgreSQL: lưu rule instances, số lỗi và coverage

### 14.1. Quy tắc là dữ liệu có version, không chỉ là vài câu `CASE`

Một rule entry:

```yaml
rule_id: INVOICE_LINE_SKU_REQUIRED
rule_version: "v1.0"
contract_key:
  document_type: "INVOICE"
  schema_version: ["v1", "v2"]
scope: "FOR_EACH_ITEM"
parent_path: "$.lines"
target_path: "$.lines[*].sku"
parent_requirement: "NONEMPTY_ARRAY"
target_requirement: "NON_BLANK_STRING"
severity: "BLOCK_PUBLISH"
owner: "invoice-data-steward"
effective_from: "2026-11-01"
```

Từ rule catalog, tạo **expected check instances** gồm document-level và per-item rows khi parent array hợp lệ. Nếu parent array vắng/sai kiểu, expected **parent structural check** vẫn phải có; không tự báo mọi item pass chỉ vì 0 item checks được sinh.

### 14.2. Mô hình expected-vs-actual có khóa ổn định

```sql
CREATE TABLE dq_doc.expected_checks (
    verification_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    document_key text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    item_path text NOT NULL DEFAULT '$',
    mandatory boolean NOT NULL DEFAULT true,
    hard_gate boolean NOT NULL DEFAULT false,
    PRIMARY KEY (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    ),
    FOREIGN KEY (
        tenant_id, source_system, document_key, source_revision
    ) REFERENCES dq_doc.documents (
        tenant_id, source_system, document_key, source_revision
    )
);

CREATE TABLE dq_doc.rule_results (
    verification_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    document_key text NOT NULL,
    source_revision bigint NOT NULL,
    rule_id text NOT NULL,
    item_path text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMEOUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    reason_code text,
    error_kind text,
    evidence_ref text,
    evaluated_payload_hash text,
    applicability_verified boolean NOT NULL DEFAULT false,
    evaluated_at timestamptz,
    PRIMARY KEY (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    ),
    FOREIGN KEY (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    ) REFERENCES dq_doc.expected_checks (
        verification_run_id, tenant_id, source_system,
        document_key, source_revision, rule_id, item_path
    )
);
```

`item_path` ví dụ `$` cho document rule hoặc `$.lines[1].sku` cho item-level rule. Nếu các dòng trong mảng có `line_id` ổn định, nên lưu **line_id** ngoài index để truy vết qua reorder; index là vị trí ở **payload version đang đánh giá**, không phải identity vĩnh viễn. Với source sửa thứ tự lines, không dùng index cũ để nhận diện cùng business line giữa hai revisions.

### 14.3. Đối chiếu mọi check được kỳ vọng

```sql
WITH checks AS (
    SELECT
        e.verification_run_id,
        e.document_key,
        e.source_revision,
        e.rule_id,
        e.rule_version,
        e.item_path,
        e.mandatory,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.reason_code,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.evaluated_payload_hash
                 IS DISTINCT FROM d.payload_hash
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_result
    FROM dq_doc.expected_checks AS e
    JOIN dq_doc.documents AS d
      ON d.tenant_id = e.tenant_id
     AND d.source_system = e.source_system
     AND d.document_key = e.document_key
     AND d.source_revision = e.source_revision
    LEFT JOIN dq_doc.rule_results AS r
      ON r.verification_run_id = e.verification_run_id
     AND r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.document_key = e.document_key
     AND r.source_revision = e.source_revision
     AND r.rule_id = e.rule_id
     AND r.item_path = e.item_path
    WHERE e.verification_run_id = :run_id
)
SELECT
    document_key,
    source_revision,
    rule_id,
    item_path,
    mandatory,
    hard_gate,
    execution_status,
    quality_outcome,
    effective_result,
    reason_code
FROM checks
ORDER BY document_key, rule_id, item_path;
```

Nếu một expected rule không có result, nó vẫn hiện là **`MISSING_RESULT`**. `TIMEOUT` cũng không được gán quality FAIL. Nếu `PASS` của revision trước được tái sử dụng với hash khác, kết quả bị đánh MISSING. **Một kết quả N/A không có evidence** không được đưa vào verified N/A chỉ vì producer khai nó “không cần kiểm”.

### 14.4. Tổng hợp rule results không đồng nghĩa đếm tài liệu

Đặt lại CTE `checks` của mục 14.3, thay SELECT cuối bằng:

```sql
SELECT
    COUNT(*) AS expected_rule_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'PASS'
    ) AS pass_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'FAIL'
    ) AS fail_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'INSUFFICIENT_DATA'
    ) AS insufficient_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'MISSING_RESULT'
    ) AS missing_instances,
    COUNT(*) FILTER (
        WHERE effective_result = 'NOT_APPLICABLE'
    ) AS verified_na_instances,
    COUNT(*) FILTER (
        WHERE mandatory IS TRUE
          AND effective_result NOT IN (
              'PASS','NOT_APPLICABLE'
          )
    ) AS mandatory_not_satisfied,
    COUNT(*) FILTER (
        WHERE hard_gate IS TRUE
          AND effective_result = 'FAIL'
    ) AS hard_fail_instances
FROM checks;
```

Đây là **số rule instances**, có thể có nhiều trên một document. Muốn báo “số tài liệu có lỗi”, aggregate riêng theo `(tenant,source,document_key,source_revision)`, chẳng hạn `COUNT(DISTINCT (tenant_id, source_system, document_key, source_revision)) FILTER (WHERE effective_result='FAIL')` trên CTE có đủ các cột khóa. Không dùng `COUNT(*)` của bảng item checks làm số tài liệu.

### 14.5. Mẫu số bị thiếu do tài liệu chưa parse

`expected_checks` như ví dụ chỉ có FK tới các documents đã parse. Điều đó có nghĩa nó **không thể tự phát hiện tài liệu hoàn toàn chưa đến hoặc raw không parse được**. Để kiểm đúng completion của pipeline:

1. Lấy `expected_documents` từ producer/source manifest độc lập.
2. JOIN tới raw ingest receipts và parsed documents để có `MISSING_SOURCE/UNPARSABLE/READY`.
3. Với READY, sinh expected rules theo contract và đánh P/F/U/N/A.
4. Chỉ khi các bước trên đầy đủ mới tính document-level quality score và publish gate.

Một source có 1.000 tài liệu expected nhưng chỉ 900 parse được có thể đạt 100% PASS trên 900 tài liệu đó **mà vẫn FAIL completeness/parseability trên toàn 1.000**. Không quảng bá 100% data quality từ subset đã lọc lỗi.

### 14.6. Đếm tỷ lệ có đơn vị rõ ràng

Giả sử 100 invoices BUSINESS/VN trong manifest đã đủ:

```text
tax_rule_expected_invoices = 100
tax_id_pass = 86
tax_id_fail = 10
tax_id_insufficient = 4
tax_id_verified_n_a = 0

verified_tax_presence_pass_share
    = 86 / 100 = 86%

tax_rule_decision_coverage
    = (86 + 10) / 100 = 96%
```

Nếu có thêm 200 invoice PERSON được xác minh N/A thì **không** đưa 200 vào mẫu số 100 của tax-ID-required rule. Nếu 4 UNKNOWN sau đó được xác minh thành BUSINESS/VN, mẫu số và lịch sử quyết định cần được cập nhật theo manifest version, không tự chuyển UNKNOWN thành N/A vì không có tax ID.

## 15. Java 17: kiểm tra bắt buộc theo type/version và đường dẫn phân cấp

Java 17 không cung cấp JSON parser chuẩn trong JDK. Ví dụ sau nhận `Map<String,Object>` đã được **một JSON decoder tin cậy** tạo từ raw payload. Decoder phải phân biệt key vắng (`containsKey=false`) với JSON null (`containsKey=true, get=null`), bảo toàn list/object và chính sách numeric/string. **Không tự parse JSON bằng tách chuỗi hoặc regex.**

### 15.1. Mô hình kết quả có đường dẫn chính xác

Lớp Java dưới đây không gọi database, không gửi broker, không xóa dữ liệu nguồn. Đây là **validator thuần** giúp hiểu contract; production cần thêm schema registry/version/effective-date, owner và raw parser layer.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class RequiredDocumentFields {

    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Finding(
        String ruleId,
        String jsonPath,
        Outcome outcome,
        String reasonCode
    ) {}

    public static List<Finding> evaluate(
        Map<String, Object> document
    ) {
        List<Finding> findings = new ArrayList<>();

        if (document == null) {
            findings.add(new Finding(
                "DOCUMENT_STRUCTURE",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "PARSED_DOCUMENT_NOT_AVAILABLE"
            ));
            return List.copyOf(findings);
        }

        requiredString(
            findings, document, "document_type",
            "DOCUMENT_TYPE_REQUIRED", "$.document_type"
        );
        requiredString(
            findings, document, "schema_version",
            "SCHEMA_VERSION_REQUIRED", "$.schema_version"
        );
        requiredString(
            findings, document, "document_id",
            "DOCUMENT_ID_REQUIRED", "$.document_id"
        );
        requiredString(
            findings, document, "issued_at",
            "ISSUED_AT_REQUIRED", "$.issued_at"
        );

        Object typeRaw = document.get("document_type");
        Object versionRaw = document.get("schema_version");
        if (!(typeRaw instanceof String type)
                || type.isBlank()
                || !(versionRaw instanceof String version)
                || version.isBlank()) {
            findings.add(new Finding(
                "DOCUMENT_CONTRACT_READY",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "DISCRIMINATOR_OR_VERSION_NOT_DECIDABLE"
            ));
            return List.copyOf(findings);
        }

        boolean supported = switch (type) {
            case "INVOICE" ->
                "v1".equals(version) || "v2".equals(version);
            case "CREDIT_NOTE", "SHIPMENT_NOTICE" ->
                "v1".equals(version);
            default -> false;
        };
        if (!supported) {
            findings.add(new Finding(
                "DOCUMENT_CONTRACT_SUPPORTED",
                "$",
                Outcome.FAIL,
                "UNSUPPORTED_TYPE_VERSION_PAIR"
            ));
            findings.add(new Finding(
                "TYPE_SPECIFIC_RULES",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "NO_APPROVED_RULE_SET_FOR_DOCUMENT"
            ));
            return List.copyOf(findings);
        }

        findings.add(new Finding(
            "DOCUMENT_CONTRACT_SUPPORTED",
            "$",
            Outcome.PASS,
            "SUPPORTED_TYPE_AND_SCHEMA_VERSION"
        ));

        switch (type) {
            case "INVOICE" ->
                validateInvoice(document, version, findings);
            case "CREDIT_NOTE" ->
                validateCreditNote(document, findings);
            case "SHIPMENT_NOTICE" ->
                validateShipment(document, findings);
            default -> throw new IllegalStateException(
                "Previously validated discriminator"
            );
        }

        return List.copyOf(findings);
    }

    private static void validateInvoice(
        Map<String, Object> d,
        String schemaVersion,
        List<Finding> out
    ) {
        requiredString(
            out, d, "country",
            "INVOICE_COUNTRY_REQUIRED", "$.country"
        );
        requiredString(
            out, d, "currency",
            "INVOICE_CURRENCY_REQUIRED", "$.currency"
        );

        Map<?, ?> buyer = requiredObject(
            out, d, "buyer",
            "INVOICE_BUYER_OBJECT", "$.buyer"
        );
        if (buyer != null) {
            requiredString(
                out, buyer, "id",
                "INVOICE_BUYER_ID", "$.buyer.id"
            );
            requiredString(
                out, buyer, "kind",
                "INVOICE_BUYER_KIND", "$.buyer.kind"
            );
        }
        checkConditionalBuyerTaxId(d, buyer, out);

        Map<?, ?> total = requiredObject(
            out, d, "total",
            "INVOICE_TOTAL_OBJECT", "$.total"
        );
        if (total != null) {
            requiredNumber(
                out, total, "amount",
                "INVOICE_TOTAL_AMOUNT", "$.total.amount"
            );
        }

        List<?> lines = requiredNonEmptyArray(
            out, d, "lines",
            "INVOICE_LINES_NONEMPTY", "$.lines"
        );
        if (lines != null) {
            for (int i = 0; i < lines.size(); i++) {
                String path = "$.lines[" + i + "]";
                Map<?, ?> line = itemObject(
                    out, lines.get(i), "INVOICE_LINE_OBJECT", path
                );
                if (line == null) {
                    continue;
                }
                requiredString(
                    out, line, "line_id",
                    "INVOICE_LINE_ID", path + ".line_id"
                );
                requiredString(
                    out, line, "sku",
                    "INVOICE_LINE_SKU", path + ".sku"
                );
                requiredNumber(
                    out, line, "quantity",
                    "INVOICE_LINE_QUANTITY",
                    path + ".quantity"
                );
            }
        }

        if ("v2".equals(schemaVersion)) {
            Map<?, ?> seller = requiredObject(
                out, d, "seller",
                "INVOICE_V2_SELLER_OBJECT", "$.seller"
            );
            if (seller != null) {
                requiredString(
                    out, seller, "id",
                    "INVOICE_V2_SELLER_ID", "$.seller.id"
                );
            }
        } else {
            out.add(new Finding(
                "INVOICE_V2_SELLER_ID",
                "$.seller.id",
                Outcome.NOT_APPLICABLE,
                "INVOICE_V1_CONTRACT"
            ));
        }
    }

    private static void checkConditionalBuyerTaxId(
        Map<String, Object> document,
        Map<?, ?> buyer,
        List<Finding> out
    ) {
        String rule = "INVOICE_BUSINESS_VN_TAX_ID";
        String path = "$.buyer.tax_id";
        if (buyer == null) {
            out.add(new Finding(
                rule, path, Outcome.INSUFFICIENT_DATA,
                "BUYER_OBJECT_INVALID"
            ));
            return;
        }

        Object countryRaw = document.get("country");
        Object kindRaw = buyer.get("kind");
        if (!(countryRaw instanceof String country)
                || country.isBlank()
                || !(kindRaw instanceof String kind)
                || (!"BUSINESS".equals(kind)
                    && !"PERSON".equals(kind))) {
            out.add(new Finding(
                rule, path, Outcome.INSUFFICIENT_DATA,
                "CONDITIONAL_APPLICABILITY_UNKNOWN"
            ));
            return;
        }
        // The caller must independently verify canonical country
        // and buyer kind code sets before treating this condition as proof.
        if (!"VN".equals(country)
                || "PERSON".equals(kind)) {
            out.add(new Finding(
                rule, path, Outcome.NOT_APPLICABLE,
                "BUSINESS_VN_CONDITION_FALSE"
            ));
            return;
        }
        requiredString(
            out, buyer, "tax_id", rule, path
        );
    }

    private static void validateCreditNote(
        Map<String, Object> d,
        List<Finding> out
    ) {
        Map<?, ?> original = requiredObject(
            out, d, "original_invoice",
            "CREDIT_ORIGINAL_INVOICE_OBJECT",
            "$.original_invoice"
        );
        if (original != null) {
            requiredString(
                out, original, "id",
                "CREDIT_ORIGINAL_INVOICE_ID",
                "$.original_invoice.id"
            );
        }
        requiredString(
            out, d, "reason_code",
            "CREDIT_REASON_CODE", "$.reason_code"
        );
        List<?> adjustments = requiredNonEmptyArray(
            out, d, "adjustments",
            "CREDIT_ADJUSTMENTS_NONEMPTY",
            "$.adjustments"
        );
        if (adjustments == null) {
            return;
        }
        for (int i = 0; i < adjustments.size(); i++) {
            String path = "$.adjustments[" + i + "]";
            Map<?, ?> a = itemObject(
                out, adjustments.get(i),
                "CREDIT_ADJUSTMENT_OBJECT", path
            );
            if (a == null) {
                continue;
            }
            requiredString(
                out, a, "line_id",
                "CREDIT_ADJUSTMENT_LINE_ID",
                path + ".line_id"
            );
            requiredNumber(
                out, a, "amount",
                "CREDIT_ADJUSTMENT_AMOUNT",
                path + ".amount"
            );
        }
    }

    private static void validateShipment(
        Map<String, Object> d,
        List<Finding> out
    ) {
        requiredString(
            out, d, "delivery_mode",
            "SHIPMENT_DELIVERY_MODE",
            "$.delivery_mode"
        );
        Object modeRaw = d.get("delivery_mode");
        if (!(modeRaw instanceof String mode)) {
            out.add(new Finding(
                "SHIPMENT_DELIVERY_MODE_ALLOWED",
                "$.delivery_mode",
                Outcome.INSUFFICIENT_DATA,
                "DELIVERY_MODE_NOT_USABLE_FOR_BRANCH"
            ));
            return;
        }
        if (!"COURIER".equals(mode)
                && !"PICKUP".equals(mode)) {
            out.add(new Finding(
                "SHIPMENT_DELIVERY_MODE_ALLOWED",
                "$.delivery_mode",
                Outcome.FAIL,
                "DELIVERY_MODE_OUTSIDE_ALLOWED_SET"
            ));
            out.add(new Finding(
                "SHIPMENT_BRANCH_REQUIRED_FIELDS",
                "$",
                Outcome.INSUFFICIENT_DATA,
                "CANNOT_SELECT_BRANCH_FOR_INVALID_MODE"
            ));
            return;
        }

        if ("PICKUP".equals(mode)) {
            out.add(new Finding(
                "COURIER_TRACKING_REQUIRED",
                "$.packages[*].tracking_code",
                Outcome.NOT_APPLICABLE,
                "PICKUP_MODE"
            ));
            Map<?, ?> pickup = requiredObject(
                out, d, "pickup_location",
                "PICKUP_LOCATION_OBJECT",
                "$.pickup_location"
            );
            if (pickup != null) {
                requiredString(
                    out, pickup, "id",
                    "PICKUP_LOCATION_ID",
                    "$.pickup_location.id"
                );
            }
            return;
        }

        out.add(new Finding(
            "PICKUP_LOCATION_ID",
            "$.pickup_location.id",
            Outcome.NOT_APPLICABLE,
            "COURIER_MODE"
        ));
        List<?> packages = requiredNonEmptyArray(
            out, d, "packages",
            "COURIER_PACKAGES_NONEMPTY", "$.packages"
        );
        if (packages == null) {
            return;
        }
        for (int i = 0; i < packages.size(); i++) {
            String path = "$.packages[" + i + "]";
            Map<?, ?> p = itemObject(
                out, packages.get(i),
                "COURIER_PACKAGE_OBJECT", path
            );
            if (p == null) {
                continue;
            }
            requiredString(
                out, p, "package_id",
                "COURIER_PACKAGE_ID",
                path + ".package_id"
            );
            requiredString(
                out, p, "tracking_code",
                "COURIER_TRACKING_REQUIRED",
                path + ".tracking_code"
            );
        }
    }

    private static Map<?, ?> requiredObject(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        Object value = parent.get(name);
        if (value instanceof Map<?, ?> obj) {
            out.add(new Finding(
                rule, path, Outcome.PASS, "OBJECT_PRESENT"
            ));
            return obj;
        }
        out.add(new Finding(
            rule, path, Outcome.FAIL,
            !parent.containsKey(name)
                ? "MISSING_OBJECT"
                : value == null
                    ? "EXPLICIT_NULL_OBJECT"
                    : "WRONG_PARENT_TYPE"
        ));
        return null;
    }

    private static Map<?, ?> itemObject(
        List<Finding> out,
        Object value,
        String rule,
        String path
    ) {
        if (value instanceof Map<?, ?> obj) {
            out.add(new Finding(
                rule, path, Outcome.PASS, "ITEM_OBJECT_PRESENT"
            ));
            return obj;
        }
        out.add(new Finding(
            rule, path, Outcome.FAIL,
            value == null ? "NULL_ARRAY_ITEM" : "WRONG_ITEM_TYPE"
        ));
        return null;
    }

    private static List<?> requiredNonEmptyArray(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        Object value = parent.get(name);
        if (!(value instanceof List<?> items)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL,
                !parent.containsKey(name)
                    ? "MISSING_ARRAY"
                    : value == null
                        ? "NULL_ARRAY"
                        : "WRONG_ARRAY_TYPE"
            ));
            return null;
        }
        if (items.isEmpty()) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "EMPTY_ARRAY"
            ));
            return items;
        }
        out.add(new Finding(
            rule, path, Outcome.PASS, "ARRAY_NONEMPTY"
        ));
        return items;
    }

    private static void requiredString(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        if (!parent.containsKey(name)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "MISSING_PATH"
            ));
        } else if (parent.get(name) == null) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "EXPLICIT_NULL"
            ));
        } else if (!(parent.get(name) instanceof String s)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "WRONG_VALUE_TYPE"
            ));
        } else if (s.strip().isEmpty()) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "BLANK_STRING"
            ));
        } else {
            out.add(new Finding(
                rule, path, Outcome.PASS, "STRING_VALUE_PRESENT"
            ));
        }
    }

    private static void requiredNumber(
        List<Finding> out,
        Map<?, ?> parent,
        String name,
        String rule,
        String path
    ) {
        Object value = parent.get(name);
        if (!parent.containsKey(name)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "MISSING_PATH"
            ));
        } else if (value == null) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "EXPLICIT_NULL"
            ));
        } else if (!(value instanceof Number)) {
            out.add(new Finding(
                rule, path, Outcome.FAIL, "WRONG_VALUE_TYPE"
            ));
        } else {
            out.add(new Finding(
                rule, path, Outcome.PASS, "NUMBER_VALUE_PRESENT"
            ));
        }
    }
}
```

### 15.2. Những giả định không được bỏ qua

1. `Map<String,Object>` là kết quả **đã parse**; nếu decoder throw exception, ghi `parse_status=FAILED`, lưu raw evidence và không gọi `evaluate(null)` rồi coi đó là kết luận completeness của tất cả paths.
2. `Map.containsKey` phân biệt **vắng path** với JSON null, còn `Map.get` không; ví dụ dùng cả hai.
3. Java `String.strip()` loại nhiều Unicode whitespace nhưng không bao phủ mọi biến thể khoảng trắng/zero-width characters; nếu dùng làm hard gate pháp lý, chuẩn hóa theo policy rõ, giữ raw bytes và test Unicode.
4. `Number` thể hiện có giá trị số; nhưng một `Double.NaN` hoặc infinity từ decoder tự chế, số vượt giới hạn, precision/tỷ lệ tiền không được PASS validity mặc định. Dùng `BigDecimal` cho tiền, kiểm kiểu/precision/range riêng.
5. Mã `country` ngoài VN được coi nhánh tax-ID N/A sau khi đọc string; trong hệ thật, **country code phải được validity/reference kiểm là mã đáng tin** trước khi dùng làm applicability proof. Nếu không, một country sai kiểu/mã phải dẫn tới U cho conditional rule, không N/A.
6. Khi `delivery_mode` vắng/null/sai kiểu, rule required FAIL và chọn nhánh là U. Khi có chuỗi không thuộc COURIER/PICKUP, code báo **FAIL domain** cho `SHIPMENT_DELIVERY_MODE_ALLOWED` và U cho các trường phụ thuộc; không coi chúng N/A.
7. Parent object sai kiểu đang ghi FAIL **structural rule** nhưng không sinh leaf checks; hệ thống tổng hợp phải hiểu leaf **not evaluated due parent failure**, không lấy số leaf result = 0 làm 100% PASS.
8. `NOT_APPLICABLE` ở Java chỉ được tin nếu parser/contract selection và field điều kiện đã được xác thực; không cho một client tự khai `PERSON` để né yêu cầu tax ID nếu nghiệp vụ xác minh là BUSINESS.
9. Code chỉ kiểm **presence/type cơ bản**, chưa thực hiện referential lookup, date-time parsing, uniqueness, sum-of-lines, sign/amount semantics hay downstream sync. Những kiểm đó thuộc DQ rules khác.

### 15.3. Vì sao dùng kết quả theo `jsonPath` thay vì một boolean?

Một invoice có thể có 500 lines. Nếu trả chỉ `false`, reviewer không biết thiếu SKU ở dòng nào hoặc trường hợp parent sai kiểu. `Finding(ruleId,jsonPath,outcome,reasonCode)` cho phép:

- Điều hướng tới phần tử lỗi, ví dụ `$.lines[371].sku`.
- Dùng `ruleId + item_path` làm khóa check instance.
- Theo dõi số item FAIL và số document FAIL tách rời.
- So before/after sửa payload theo đúng `source_revision` và `payload_hash`.
- Liên kết remediation/quarantine với owner của loại document.

Nếu mảng bị reorder, **index trong path thay đổi**, vì vậy còn cần stable `line_id` để đối soát cùng business line giữa revisions. Đừng dùng index làm identity duy nhất cho dòng hóa đơn đã phát hành.

## 16. Gắn kiểm required-field vào batch và stream pipeline

### 16.1. Kiến trúc kiểm soát từ nguồn tới bản công bố

```mermaid
flowchart TD
    A["Expected source manifest + raw document"] --> B{"Parse JSON/XML thành cấu trúc?"}
    B -->|Không| C["PARSE_FAIL + quarantine raw + reason"]
    B -->|Có| D["Validate discriminator/type/version"]
    D -->|Unknown| E["Contract U/FAIL + steward review"]
    D -->|Known| F["Structural paths: object/array/item"]
    F --> G["Conditional required fields by type/version"]
    G --> H["Validity / reference / accuracy / uniqueness"]
    H --> I{"Mandatory gate + coverage đầy đủ?"}
    I -->|FAIL/unknown| J["Quarantine or pending evidence + owner"]
    I -->|Pass| K["Versioned curated output + publish"]
    J --> L["Correct source or transform with version"]
    L --> M["Replay / re-evaluate same expected scope"]
    M --> F
    K --> N["Consumer reconciliation + SLA"]
```

**Không để `documents` JSONB thay thế raw source ledger.** Một payload sai JSON hoàn toàn không tạo row JSONB nhưng vẫn thuộc source expected manifest; nếu chỉ kiểm `dq_doc.documents`, mọi lỗi parse sẽ biến khỏi số liệu.

### 16.2. Các cổng chất lượng độc lập

| Cổng | Điều kiện | Nếu không đạt |
| --- | --- | --- |
| **Arrival** | Expected raw document IDs/partitions đã nhận đủ tại source watermark. | Chưa đủ nguồn → U hoặc completeness FAIL sau deadline/manifest chốt. |
| **Parse** | Raw có thể đọc bằng parser được duyệt, không có duplicate key trái policy. | Parse validity FAIL, quarantine raw bytes/evidence. |
| **Contract selection** | Discriminator type/version hợp lệ, registry/scope đủ. | Unsupported type/version FAIL hoặc U nếu registry chưa sẵn sàng. |
| **Structure** | Các parent objects/arrays đúng kiểu và array cardinality đạt. | FAIL structural, dependent leaf checks có thể bị blocked/U. |
| **Conditional required** | Field áp dụng có giá trị usable trên đúng type/version/condition. | FAIL theo path hoặc U khi condition chưa biết. |
| **Reference/business truth** | ID/code/amount phù hợp source đối chứng đã chốt. | U nếu reference chưa sẵn, FAIL nếu chứng cứ xác minh lỗi. |
| **Publish** | Hard gates đạt, expected checks được accounted, owner/waiver rõ. | Không tự publish bản chưa đủ bằng chứng. |
| **Consumer** | Các đích bắt buộc đã áp đúng revision và đối soát payload. | Replay/rebuild/incident, không coi “event sent” là xong. |

Một document có field đầy đủ vẫn có thể vi phạm **accuracy**, và một report chỉ PASS các field required không được tự gọi “dữ liệu đạt tất cả sáu chiều chất lượng”.

### 16.3. Chọn một revision authoritative khi chạy lại

Giả sử `INV-1002` revision 1 thiếu tax ID, revision 2 bổ sung theo chứng cứ. Cần:

```text
key = (T1, ERP_A, INV-1002)
rev1: tax_id missing; rule FAIL; decision version D1
rev2: tax_id supplied; rule PASS; decision version D2
```

Quy trình:

1. Source owner phê duyệt bản sửa và tăng `source_revision`; raw rev1 được giữ theo retention.
2. Processor nhận rev2 qua event/CDC có stable document key, source sequence và payload hash.
3. Chạy lại **đúng rule_set/schema_version** trên rev2; không lấy PASS/F của rev1 gán cho rev2.
4. Ghi decision ledger append-only D2 `supersedes D1`, current projection upsert theo revision/version đã chứng minh.
5. Gửi outbox revision event; consumer dedup và tránh rev1 ghi đè rev2.
6. Đối soát derived results, invoices/reporting và external effects nếu có.

Nếu source rev2 là correction nhưng payload đi kèm ghi `schema_version=v2`, đó là **thay contract/semantics**, phải pin rule set tương ứng, không chỉ so `tax_id` rồi tự coi mọi thứ đã đúng.

### 16.4. Partial document update và bản vá JSON

Một message có dạng:

```json
{
  "document_id": "INV-1002",
  "revision": 2,
  "patch": {
    "buyer": {"tax_id": "0311112222"}
  }
}
```

Đây là **partial update**, không phải invoice hoàn chỉnh. Nếu chạy required-field rules của invoice trực tiếp trên `patch`, chương trình sẽ báo thiếu hàng chục trường không được gửi vì chúng **không được thay đổi**.

Thiết kế đúng:

1. Nhận diện `message_type=PATCH` và contract của phép cập nhật.
2. Đảm bảo có base document revision, quyền sửa và expected old version.
3. Áp patch với quy tắc merge xác định (chú ý khác biệt giữa xóa field, set null, merge object và replace array).
4. Sau khi dựng **full-state document rev2**, chạy required-field rules trên rev2.
5. Audit diff/old/new, publish rev2 và đánh giá downstream.

**Không tự hiểu JSON Merge Patch, JSON Patch và một object chứa trường `patch` là cùng semantics.** Mỗi giao thức có nghĩa khác nhau cho `null`, array và replace; phải chọn một chuẩn theo source contract và kiểm bằng tests.

### 16.5. Late-arriving nested child

Một producer gửi invoice header trước, dòng hàng qua nguồn khác sau vài phút. Nếu contract nói header là **provisional** cho tới `document_finalized_at`, chạy `lines MIN_ITEMS 1` trên header chưa chốt phải có trạng thái `INSUFFICIENT_DATA/PENDING_SOURCE` ở cổng lifecycle, không tự coi invoice hoàn thiện sai. Khi finalization/manifest đủ và `lines` vẫn rỗng, mới FAIL completeness.

Ngược lại, nếu contract cam kết mỗi `INVOICE_CREATED` là full-state final, thiếu lines có thể FAIL ngay. **Không suy tính “partial hay final” từ thiếu field**: cần message/document lifecycle stage được source chứng minh.

### 16.6. Quarantine phải có đường sửa và tái kiểm

Một entry quarantine nên có:

```yaml
case_id: "DQ-INV-1002-20261210"
tenant_id: "T1"
source_system: "ERP_A"
document_key: "INV-1002"
source_revision: 1
document_type: "INVOICE"
schema_version: "v1"
rule_id: "INVOICE_BUSINESS_VN_TAX_ID"
item_path: "$.buyer.tax_id"
outcome: "FAIL"
reason_code: "MISSING_PATH"
evidence_ref: "restricted-payload-reference"
owner: "invoice-data-steward"
resolution_state: "AWAITING_SOURCE_CORRECTION"
```

Quarantine không đồng nghĩa “đã xử lý”. Khi source rev2 có proof, tạo decision mới; không xóa case rev1 mà không có audit. **Không ghi plaintext tax ID** vào log/queue/quarantine metadata không có kiểm soát.

### 16.7. Khi nào cho phép chấp nhận ngoại lệ?

Một số tài liệu thiếu trường vì ngoại lệ nghiệp vụ hợp lệ, ví dụ trường chỉ bắt buộc ở một khu vực/pháp lý đã được miễn có điều kiện. Không chuyển FAIL thành PASS bằng cách sửa JSON giả:

- Ghi `exception_id`, điều kiện áp dụng, owner/approver, thời điểm hiệu lực, rationale.
- Giữ **rule outcome thực**, lưu **decision waiver** riêng nếu policy cho publish.
- Không áp waiver cho toàn tenant nếu chỉ một document/cohort được phê duyệt.
- Theo dõi waiver coverage và expiry, re-evaluate khi policy hết hiệu lực.

**N/A** dành cho **rule không áp dụng theo contract**; **waiver** là chấp nhận rủi ro/ngoại lệ đối với rule vốn có thể FAIL. Hai điều không giống nhau.

## 17. Những ca biên của dữ liệu phân cấp ngoài ví dụ JSON

### 17.1. XML: namespace và element/attribute

Với XML, hai đường dẫn:

```xml
<Invoice xmlns="urn:example:invoice:v1">
  <Buyer id="B-42">
    <Kind>BUSINESS</Kind>
  </Buyer>
</Invoice>
```

- `Buyer/@id` là **attribute**.
- `Buyer/Kind/text()` là **element content**.
- Namespace mặc định của Invoice/Buyer/Kind phải được xử lý đúng trong XPath (gắn prefix hoặc dùng API namespace-aware).

Một XPath thiếu namespace có thể không match dù element có thật; đó là **lỗi kiểm/selector**, không nhất thiết là missing field của source. Quy tắc khác nhau giữa absent element, empty element `<Kind/>`, `xsi:nil="true"` và whitespace cần được định nghĩa. Khi chuyển XML sang JSON, phải bảo toàn mapping attribute/namespaces và cardinality.

### 17.2. Nested arrays nhiều cấp

Một order có `shipments[].packages[].items[].sku`:

```json
{
  "shipments": [
    {
      "shipment_id": "S-1",
      "packages": [
        {
          "package_id": "PK-1",
          "items": [
            {"sku": "A"},
            {}
          ]
        }
      ]
    }
  ]
}
```

Một lỗi cần đường dẫn `$.shipments[0].packages[0].items[1].sku`. Đánh giá đúng **từng array level**: nếu `packages` rỗng do business policy hợp lệ, không tự tạo item rules cho một danh sách không áp dụng; nếu `items` rỗng nhưng phải có ít nhất một mặt hàng, đó là parent cardinality FAIL. Cần đảm bảo flatten/join không làm nhân chéo số items khi có nhiều arrays độc lập.

### 17.3. Field alias và thay tên giữa phiên bản

`customer_no` ở v1 có thể đổi thành `buyer.id` ở v2. Nếu chỉ kiểm path v2 trên document v1, bạn sẽ báo FAIL sai. Hợp đồng mapping nên có:

```text
type=INVOICE, version=v1 -> $.customer_no
type=INVOICE, version=v2 -> $.buyer.id
```

Nếu cả hai field xuất hiện cùng lúc nhưng giá trị khác, không tự chọn một trường “ưu tiên” tùy ý: kiểm consistency, source priority/effective policy và có evidence. Nếu dùng fallback alias để chấp nhận thiếu trường, phải ghi `ALIAS_RESOLUTION_USED` và loại/version có áp dụng, không âm thầm mở rộng contract.

### 17.4. Trường có tên đúng nhưng sai cấp

`buyer.tax_id` khác `seller.tax_id`. Payload có `seller.tax_id` không làm `buyer.tax_id` PASS. `line_id` của invoice line cũng không thể thay `original_invoice.id` trên credit note. Một JSON path engine phải kiểm **đúng vị trí cấu trúc**, không dùng tìm key đệ quy `$..tax_id` thay cho required path khi hợp đồng không cho.

### 17.5. Trạng thái tài liệu theo vòng đời

`DRAFT` có thể được phép thiếu một số trường; `APPROVED`/`ISSUED` yêu cầu đầy đủ. Nếu `lifecycle_state` là điều kiện thêm:

```text
REQUIRE buyer.id
  IF document_type=INVOICE
  AND lifecycle_state IN (ISSUED, APPROVED)
```

Nếu lifecycle_state không rõ, không tự N/A. Điều kiện ở đây nên được version hóa theo type/version, có producer contract và transition history. Lưu `issued_at` không tự chứng minh tài liệu ở trạng thái ISSUED nếu producer có thể ghi trường trước khi phát hành.

### 17.6. Enum/locale/Unicode

`"BUSINESS"`, `"Business"` và `"DOANH_NGHIEP"` có thể biểu thị cùng ý theo mapping đã duyệt, nhưng không tự chuyển về BUSINESS nếu code set chưa được quản trị. Với identifier Unicode, `strip()` hoặc `BTRIM()` có thể không xử lý mọi dấu cách vô hình; normalize/case-fold cần contract và test, tránh biến hai ID khác nhau thành cùng một.

### 17.7. Trường liên kết có mặt nhưng target vắng

`original_invoice.id="INV-7777"` làm required-value PASS cho CREDIT_NOTE. Nếu hóa đơn gốc không ở registry, **referential integrity** có thể FAIL khi nguồn đủ; nếu target batch chưa đến, đánh U. Không gộp required field và orphan reference thành một kiểu lỗi.

### 17.8. Mảng phần tử trùng hoặc thứ tự đổi

`lines[]` có đủ `line_id` từng phần tử nhưng hai dòng có cùng `line_id` trong một invoice; required-value có thể PASS, **uniqueness FAIL**. Khi producer reorder lines, path index thay đổi nhưng logical line ID giữ nguyên; dữ liệu so sánh trước/sau cần dùng composite key `(invoice, line_id)`, không chỉ index.

### 17.9. Dữ liệu nhạy cảm và khả năng truy vết

Mã số thuế, giấy tờ cá nhân và địa chỉ có thể là dữ liệu nhạy cảm theo chính sách. Giữ `rule_id`, `json_path`, `reason_code`, `source_revision`, `payload_hash`, `evidence_ref`; giới hạn raw value trong hệ được phép. Hash không có salt/key bảo mật có thể bị dò đối với domain nhỏ; không giả định hash là anonymization.

### 17.10. Chứng từ đã khóa hoặc không được sửa trực tiếp

Hóa đơn đã phát hành có thể phải được xử lý bằng chứng từ điều chỉnh/reversal theo nghiệp vụ và pháp luật áp dụng, không tự sửa payload phát hành để qua rule. Hệ DQ cần báo lỗi, liên kết case, bảo toàn nguyên bản và đánh giá bản correction hợp lệ. Kết quả PASS của document sửa mới không xóa lịch sử FAIL trên bản cũ.

## 18. Giám sát chất lượng trường bắt buộc và runbook

### 18.1. Các KPI cần đo với mẫu số rõ ràng

| KPI | Công thức/mẫu số | Mục đích |
| --- | --- | --- |
| `raw_arrival_coverage` | Raw logical documents nhận / expected documents từ source manifest. | Phát hiện source thiếu hoàn toàn. |
| `parseable_share` | JSON/XML parse được / raw documents đã nhận. | Không bỏ những document không tạo row JSONB. |
| `type_classification_coverage` | Type/version nhận diện được / documents đã parse. | Đo khả năng chọn bộ rule. |
| `parent_structure_pass_share` | Parent object/array đạt / parent instances được kỳ vọng. | Bắt cấu trúc sai làm leaf checks bị chặn. |
| `conditional_rule_applicability_coverage` | Rule instances có condition TRUE/FALSE đã chứng minh / instances cần quyết định. | Tránh N/A giả khi điều kiện UNKNOWN. |
| `mandatory_field_presence_share` | PASS required-value / applicable expected checks. | Đo field đủ, tách U/MISSING và N/A. |
| `per_item_required_pass_share` | Item-field checks PASS / item-field checks phải đánh giá. | Đo chất lượng chi tiết mảng. |
| `document_gate_pass_share` | Expected documents được phép công bố / expected documents phải kiểm. | Phản ánh toàn bộ hard gates/coverage. |
| `unknown_rule_share` | Mandatory U + missing result / expected mandatory instances. | Cho biết bao nhiêu kiểm chưa kết luận. |
| `wrong_type_rate` | Field/container có kiểu sai / expected field/container instances. | Phát hiện schema drift. |
| `type_specific_missing_rate` | Documents thiếu một field bắt buộc cụ thể / documents rule áp dụng. | Theo dõi lỗi theo loại/version/cohort. |
| `correction_recheck_coverage` | Affected document revisions đã tái kiểm / expected revisions cần kiểm. | Đảm bảo sau sửa không bỏ sót. |
| `consumer_revision_lag` | Source/current decision revision − consumer applied revision theo logical key. | Đo consistency sau replay. |

Với các KPI trên, phải công khai `grain, cohort, source checkpoint, contract version, rule version, evaluated_at`. Không cộng sample sizes của `buyer.id`, `lines[].sku` và `packages[].tracking_code` như thể tất cả cùng đếm document.

### 18.2. Ví dụ số học về ba mẫu số khác nhau

Giả sử một ngày có **1.200 tài liệu kỳ vọng** từ manifest nguồn:

```text
expected_documents = 1200
received_raw_documents = 1160
parseable_documents = 1120
recognized_type_and_schema = 1100

invoice_business_vn_applicable = 200
tax_id_required_pass = 180
tax_id_required_fail = 15
tax_id_rule_unknown_or_missing = 5
```

Các phép tính:

```text
source_arrival_coverage = 1160/1200 ≈ 96.67%
parse_success_among_received = 1120/1160 ≈ 96.55%
contract_recognition_among_parsed = 1100/1120 ≈ 98.21%
tax_rule_pass_among_applicable = 180/200 = 90%
tax_rule_decision_coverage = (180+15)/200 = 97.5%
```

**Đừng suy rằng toàn bộ 1.200 tài liệu có 90% tax ID hợp lệ.** Chỉ **200** thuộc nhánh BUSINESS/VN đã xác minh, còn một phần tài liệu khác không parse/không phân loại. N/A có proof ở PERSON/những loại khác không nằm trong 200; U/missing phải được công bố, không loại âm thầm. Muốn biết toàn hệ thống hoàn thành xử lý, phải có cả coverage của arrival/parse/contract và kết quả của các rules khác.

### 18.3. Vì sao sau khi sửa tỷ lệ thiếu giảm vẫn chưa chắc chất lượng cải thiện

```text
Before: 100 documents missing field / 1000 expected = 10%
After:   20 documents missing field /  700 received = 2.86%
```

Nếu 300 documents kỳ sau chưa đến, tỷ lệ 2,86% chỉ là trên subset đã nhận. Nếu luật mới cho phép không cần trường đó ở một subtype khác, số lỗi giảm có thể do thay đổi **applicability**, không phải source đã gửi dữ liệu tốt hơn. Cần so cùng type/version/cohort, nguồn đủ, rule definitions ổn định hoặc restatement theo policy. **Không lấy giảm số cảnh báo làm bằng chứng accuracy cải thiện.**

### 18.4. Cảnh báo theo nguyên nhân

| Alert | Tín hiệu | Hướng điều tra |
| --- | --- | --- |
| `DOCUMENT_SOURCE_MISSING` | Manifest kỳ vọng nhưng raw không tới. | Producer, partition, CDC/watermark, source SLA. |
| `PARSE_FAILURE_SPIKE` | Raw tới nhưng parser không đọc được. | Schema drift/encoding/duplicate keys. |
| `UNKNOWN_DOCUMENT_TYPE` | Discriminator không thuộc registry. | Producer contract, taxonomy, registration. |
| `SCHEMA_VERSION_UNSUPPORTED` | Type/version chưa được chấp nhận. | Rollout, compatibility, effective time. |
| `PARENT_STRUCTURE_INVALID` | `buyer` thành string hoặc `lines` thành object. | Producer/transform mapping, branch tests. |
| `CONDITIONAL_APPLICABILITY_UNKNOWN` | `country/buyer.kind` thiếu hoặc sai. | Phục hồi điều kiện, không tự N/A. |
| `REQUIRED_FIELD_FAIL_SPIKE` | Nhiều FAIL cùng rule/path/cohort. | Source defect, batch regression, hard gate/quarantine. |
| `ARRAY_ITEM_MISSING_SPIKE` | Dòng hoặc kiện hàng thiếu trường. | Index/line-ID lineage, producer child ingestion. |
| `EXPECTED_CHECK_MISSING` | Có expected rule nhưng không có result tin cậy. | Validator timeout, pipeline failure, retry. |
| `CORRECTION_NOT_RECHECKED` | Source revision mới nhưng quality run còn dùng hash cũ. | Re-evaluate, stale current projection. |
| `CONSUMER_REVISION_LAG` | Consumer chưa nhận revision đã sửa. | Outbox/inbox/checkpoint, replay và đối soát. |

Một alert tốt cần `tenant/source/type/schema/version/rule/path/error kind, count, denominator, window, evidence_ref, owner, SLA`. Tránh đưa raw tax ID/PII vào báo cáo chung.

### 18.5. Runbook: triage tới đóng vòng phản hồi

**Giai đoạn A — Xác định vấn đề**

1. Xác minh raw có tới đủ theo manifest/partition chưa; đừng điều tra chỉ các JSONB rows còn tồn.
2. Ghi `tenant/source/document_key/source_revision` và `document_type/schema_version`.
3. Phân biệt parse error, wrong root, unsupported contract, parent structural FAIL, leaf missing/null/blank, conditional U, array item FAIL.
4. Xác minh effective policy/version, tính chính xác của discriminator; không đoán type theo nội dung.
5. Xem ảnh hưởng: bao nhiêu expected documents, bao nhiêu children/items, consumers và báo cáo nào đã dùng bản lỗi.

**Giai đoạn B — Chặn lan rộng và sửa**

1. Áp hard gate/quarantine theo severity và khả năng khôi phục, không xóa raw.
2. Chỉ owner nguồn/transform được sửa theo field ownership; lưu approval và version.
3. Nếu là full-state source error, sửa nguồn và phát revision mới có key/idempotency.
4. Nếu là partial patch, dựng lại full-state đúng base version rồi mới validate.
5. Nếu schema/contract mới, version rule và test compatibility; không đổi lịch sử v1 mù.
6. Nếu source child đến muộn, chờ finalization/manifest trước khi coi thiếu thật, theo deadline.

**Giai đoạn C — Hậu kiểm và phát lại**

1. Chạy lại structural và conditional required rules **trên đúng revision**.
2. Kiểm các rule khác của DATA_QUALITY: validity, accuracy, consistency, uniqueness, timeliness, completeness tổng thể.
3. Kiểm expected rule instance count, item paths, P/F/U/N/A, execution missing.
4. Đối soát fixed source với curated/golden snapshots và các output downstream.
5. Ghi decision version mới và outbox; consumer replay idempotent, không ghi đè revision mới bằng cũ.
6. Chỉ đóng quarantine case khi đủ evidence và owner ký, không xóa thất bại lịch sử.

**Giai đoạn D — Ngăn tái diễn**

1. RCA phân biệt source bug, serializer, mapping schema, validation gap hay arrival gap.
2. Thêm contract tests/fixtures cho type/version/conditional unknown/nested arrays.
3. Kiểm khả năng nâng schema/rollout, rollback và source completeness monitoring.
4. Đặt owner, deadline, acceptance criteria và observation window cho prevention action.
5. Giám sát false positives/false negatives dựa reviewer/source evidence độc lập.

### 18.6. Điều kiện đóng một sự cố thiếu trường bắt buộc

Không chỉ đếm `files_written` hoặc `validation_job_success`. Cần xác minh:

- Tập expected documents/partitions đã đầy đủ theo source manifest.
- Những FAIL trong phạm vi được sửa hoặc có waiver/risk acceptance hợp lệ; không sửa outcome thành PASS giả.
- Các rule mandatory còn U/MISSING có owner/deadline hoặc policy rõ, không âm thầm mất khỏi denominator.
- Raw/source/curated/consumer versions được đối soát ở checkpoint tương thích.
- Derived reports/aggregates đã được xây lại nếu affected revision thay đổi kết quả.
- RCA/test/monitoring có tác vụ theo dõi và audit/retention phù hợp.

**Đóng incident không phải xóa quyết định FAIL cũ.** Lưu version, evidence, người phê duyệt và thời điểm; nếu correction mới làm lỗi tái xuất hiện, reopen hoặc liên kết incident mới theo policy.

## 19. Bài thực hành có đáp án

### Bài 1 — Chọn đúng danh sách required fields

Một batch có ba JSON documents: INVOICE, CREDIT_NOTE và SHIPMENT_NOTICE. Một kỹ sư áp tập required `{document_id,issued_at,buyer.id,original_invoice.id,tracking_code}` cho **tất cả**.

**Câu hỏi:** ít nhất ba lỗi thiết kế của phép kiểm đó là gì?

**Đáp án:** (1) `buyer.id` chỉ áp đúng INVOICE trong contract mẫu; (2) `original_invoice.id` chỉ bắt buộc ở CREDIT_NOTE; (3) tracking code chỉ bắt buộc với **từng package** khi SHIPMENT_NOTICE/COURIER; (4) bỏ qua type/version và `buyer.kind/country` nên sẽ báo false positive cho PERSON/PICKUP và bỏ sót invoice items. Phải chọn rule set theo `document_type + schema_version + condition`.

### Bài 2 — Missing, null, blank hay sai kiểu?

Kiểm `buyer.id` trong một INVOICE/v1:

```json
[
  {"buyer": {}},
  {"buyer": {"id": null}},
  {"buyer": {"id": "   "}},
  {"buyer": {"id": 123}},
  {"buyer": {"id": "B-42"}}
]
```

**Đáp án lần lượt:** `MISSING_PATH` → FAIL; `EXPLICIT_NULL` → FAIL; `BLANK_STRING` → FAIL; `WRONG_VALUE_TYPE` → FAIL nếu contract yêu cầu string; `PASS` required-value. Với trường hợp thứ tư, dữ liệu **có giá trị** nhưng sai type, nên cần lý do riêng thay vì gọi missing. Trong thực tế mỗi phần tử của mảng ví dụ là một payload fragment minh họa, không phải toàn invoice đầy đủ.

### Bài 3 — Số 0 và false

`total.amount=0`, `quantity=0` và `is_gift=false`. Một validator chung dùng biểu thức tương tự `if (!value) FAIL_REQUIRED`.

**Đáp án:** sai vì 0 và false là **giá trị đã khai báo**. `total.amount=0` có thể PASS presence rồi kiểm policy về free invoice; `quantity=0` có thể FAIL range/domain; `is_gift=false` vẫn là boolean hợp lệ nếu expected boolean. Dùng existence/type checks thay kiểm truthy/falsy.

### Bài 4 — Mã số thuế của người mua PERSON

`INVOICE/v1` có `country=VN`, `buyer.kind=PERSON`, `buyer.id=B-44` và không có `buyer.tax_id`.

**Đáp án:** `BUYER_ID_REQUIRED=PASS`, `BUYER_TAX_ID_BUSINESS_VN=NOT_APPLICABLE` với evidence cho `PERSON/VN` theo contract minh họa. Không cộng N/A thành FAIL hay tự bắt cá nhân có mã thuế nếu policy không yêu cầu.

### Bài 5 — Điều kiện chưa biết

`INVOICE/v1` thiếu `buyer.kind` và `buyer.tax_id`, còn `country=VN`.

**Đáp án:** `BUYER_KIND_REQUIRED=FAIL` nếu cấu trúc buyer object hợp lệ, còn `BUYER_TAX_ID_BUSINESS_VN=INSUFFICIENT_DATA` vì không thể biết người mua BUSINESS hay PERSON. Không đổi U thành N/A chỉ vì tax ID không xuất hiện.

### Bài 6 — V1/V2 không thể chấm cùng bộ trường

`INV-1001` là INVOICE/v1 không có `seller.id`; `INV-1006` là INVOICE/v2 cũng không có `seller.id`.

**Đáp án:** Rule `INVOICE_V2_SELLER_ID` trên v1 là **N/A theo version**, trên v2 là **FAIL** (hoặc structural parent FAIL + dependent leaf U theo mô hình tách lỗi). Một rule bắt buộc mới không được hồi tố áp cho tài liệu v1 nếu không có migration/restatement policy.

### Bài 7 — CREDIT_NOTE thiếu liên kết gốc

`CN-1003` có `original_invoice={}`, `reason_code="RETURN"`, adjustments có `line_id` và `amount=-250000`.

**Đáp án:** `original_invoice.id` FAIL `MISSING_PATH`; `reason_code` và adjustment amount PASS required-value. Số tiền âm **không tự là missing**. Khi bổ sung ID hóa đơn gốc, cần kiểm referential integrity/authorization/source-of-truth riêng.

### Bài 8 — COURIER và PICKUP

`SHP-1004` COURIER có 2 packages, kiện thứ hai `tracking_code="  "`. `SHP-1005` PICKUP có `pickup_location.id` hợp lệ, không có packages.

**Đáp án:** SHP-1004: `packages MIN_1=PASS`; `tracking_code` tại `$.packages[1].tracking_code` FAIL blank. SHP-1005: pickup location rule PASS; courier package/tracking rule **N/A** theo mode đã xác minh. Không gán “shipment FAIL vì không có packages” cho PICKUP.

### Bài 9 — Mảng trống và item rỗng

So `"lines":[]` với `"lines":[{}]`.

**Đáp án:** `[]` FAIL parent `MIN_ITEMS_1`, không có item để kiểm, **không phải 100% item PASS**. `[{}]` có parent array nonempty PASS, nhưng item 0 thiếu `line_id,sku,quantity` nên từng required item field FAIL. Cần báo số tài liệu và số item errors riêng.

### Bài 10 — Parent sai kiểu

Invoice gửi `"buyer":"B-42"` thay vì object.

**Đáp án:** `BUYER_OBJECT_REQUIRED` FAIL structural. Nếu tách rules, `BUYER_ID_REQUIRED` leaf bị blocked/U vì không thể duyệt object đúng cấu trúc; không đánh N/A vì invoice vẫn phải có buyer ID. Sửa transform/producer để gửi `{"buyer":{"id":"B-42",...}}`, tái kiểm đúng revision.

### Bài 11 — Java validator và path của mảng

Dữ liệu `lines`:

```json
[
  {"line_id":"L1","sku":"A","quantity":1},
  null,
  {"line_id":"L3","quantity":2}
]
```

**Đáp án:** item 0 đủ required; item 1 FAIL structural `$.lines[1]` và dependent leaf not evaluated; item 2 FAIL `$.lines[2].sku`. Java `RequiredDocumentFields` có thể trả `Finding` cho từng lỗi. Không dùng `itemIndex` để định danh cùng dòng qua reorder; dùng `line_id` khi tồn tại và có uniqueness.

### Bài 12 — SQL nested path vắng hay null?

So:

```sql
SELECT
    '{"buyer":{}}'::jsonb
        #> '{buyer,id}' AS absent_path,
    '{"buyer":{"id":null}}'::jsonb
        #> '{buyer,id}' AS json_null_value,
    jsonb_typeof(
        '{"buyer":{"id":null}}'::jsonb
            #> '{buyer,id}'
    ) AS explicit_null_type;
```

**Đáp án:** `absent_path` là **SQL NULL** (path không tồn tại), `json_null_value` là JSONB literal `null` (không phải SQL NULL), `explicit_null_type` trả text `"null"`. Nếu đổi thành `#>>` ở cả hai, đều có thể thành SQL NULL, mất phân biệt. Vì vậy lưu error kind từ `#>`/`jsonb_typeof` trước khi dùng text value.

### Bài 13 — JSON Schema `if` thiếu `required`

Một schema dùng:

```json
{
  "if": {
    "properties": {
      "buyer": {
        "properties": {
          "kind": {"const": "BUSINESS"}
        }
      }
    }
  },
  "then": {
    "properties": {
      "buyer": {"required": ["tax_id"]}
    }
  }
}
```

**Câu hỏi:** Vì sao điều kiện có thể được coi là đúng khi `buyer` hoặc `kind` vắng?

**Đáp án:** Trong JSON Schema, `properties` chỉ kiểm các properties **nếu chúng tồn tại**; thiếu `required` trong `if` có thể khiến điều kiện **đúng rỗng** và kích hoạt `then` sai. Bổ sung `required:["buyer"]` ở object ngoài và `required:["kind"]` trong buyer branch (cùng type checks). Dù schema có thể trả nhiều errors, hệ DQ phải phân biệt condition UNKNOWN với field truly not applicable theo policy.

### Bài 14 — XML namespace

XPath `/Invoice/Buyer/Kind` không match một XML có `xmlns="urn:example:invoice:v1"`, nhưng element hiện hữu.

**Đáp án:** cần namespace-aware XPath, ví dụ đăng ký prefix cho URI rồi dùng path có prefix. **Không kết luận element missing** khi selector sai namespace. Sau đó mới kiểm absent, empty, `xsi:nil` theo contract XML.

### Bài 15 — Mẫu số nguồn và JSONB

Manifest kỳ vọng 1.000 raw documents; nhận 950, trong đó 30 không parse được; còn 920 parseable; 900 được nhận diện type/version; trong 900, tất cả các required-rule đã chạy đều PASS.

**Đáp án:**

```text
source_arrival_coverage = 950/1000 = 95%
parse_success_among_received = 920/950 ≈ 96.84%
contract_recognition_among_parsed = 900/920 ≈ 97.83%
```

Không tuyên bố “100% tài liệu toàn nguồn đạt chất lượng” chỉ vì rules trên 900 parsed/recognized không báo FAIL. Còn 50 tài liệu chưa tới, 30 parse FAIL và 20 chưa nhận diện contract. Cần xác minh các rule thật sự có expected results, không lấy `0 lỗi báo` làm PASS.

### Bài 16 — Bảng rule result thiếu

Một INVOICE/v2 có 8 mandatory rule instances; 5 PASS, 1 FAIL, 1 U và 1 rule worker TIMEOUT nên không có kết quả tin cậy.

**Đáp án:** `expected=8`, `PASS=5`, `FAIL=1`, `INSUFFICIENT_DATA=1`, `MISSING_RESULT=1`. Decision coverage theo P/F là `6/8=75%` nếu cả 8 áp dụng. Hard gate chưa đạt nếu FAIL chưa được xử lý, và U/MISSING cần recheck/owner. Không đổi timeout thành FAIL data quality hoặc N/A để tăng điểm.

### Bài 17 — Partial patch và historical revision

Nguồn phát `document_key=INV-1002`, `revision=2` chỉ chứa `{"patch":{"buyer":{"tax_id":"031..."}}}`. Người lập trình chạy `INVOICE_REQUIRED_FIELDS` trực tiếp trên `patch` và nhận hàng loạt FAIL.

**Đáp án:** sai vì `patch` không phải full-state document. Cần xác định patch protocol, base revision, expected version/CAS, dựng invoice rev2 đầy đủ, chạy lại rules trên rev2; lưu revision/decision history và đối soát consumer. Không lấy PASS của rev1 áp vào rev2 chỉ vì document key giống nhau.

### Bài 18 — Bài tổng hợp triển khai thực tế

Một doanh nghiệp nhận 5.000 documents/ngày. Sau rollout schema mới:

- Một source bắt đầu gửi `INVOICE/v2` nhưng thiếu `seller.id`.
- Một batch `CREDIT_NOTE/v1` gửi `original_invoice.id=null`.
- Hệ WMS gửi `SHIPMENT_NOTICE/COURIER`, 3% packages không có `tracking_code`.
- Một số documents chỉ đến ở dạng header/partial, body hoặc items tới sau.
- Dashboard báo 0 lỗi trên những documents đã qua parser, nhưng raw manifest cho biết còn 400 documents chưa đến.

**Yêu cầu:** đề xuất pipeline, phân loại kết quả, metrics và kế hoạch phòng ngừa.

**Đáp án gợi ý có kiểm chứng:**

1. **Scope:** chốt source manifest theo `tenant/source/type/version/date`, tính expected 5.000 và từng child/item group; không lấy subset parsed làm denominator.
2. **Parser:** giữ raw immutable, parse status/duplicate-key policy; các raw thiếu không biến mất khỏi source coverage.
3. **Contract selection:** kiểm `document_type/schema_version`, registry/effective date, phân loại unsupported pair theo evidence.
4. **Structural rules:** buyer/seller/original_invoice object, arrays lines/adjustments/packages và min-items, item object types.
5. **Conditional required:** v2 seller.id FAIL nếu full document final và field thiếu; credit original ID explicit null FAIL; COURIER tracking từng item FAIL với path chính xác.
6. **Partial lifecycle:** chưa có finalization/manifest thì giữ U/pending đối với fields chưa tới; nếu source cam kết full-state hoặc đã chốt mà thiếu, đánh FAIL.
7. **Evidence:** rule P/F/U/N/A, reason/paths, schema+rule versions, payload hash, execution status và source revision.
8. **Quarantine:** chặn các records hard FAIL theo policy, giữ raw, route owner sửa source/transform, không làm giả required fields.
9. **Recovery:** sau correction, chạy lại trên full-state revision mới; gửi decision/outbox versioned, consumer dedup và đối soát.
10. **Metrics:** source arrival, parse coverage, recognized contract, parent and item completeness, mandatory decision coverage, verified N/A/U/MISSING, consumer revision lag.
11. **RCA:** contract compatibility tests cho v2, fixture CREDIT_NOTE explicit null, COURIER per-item tracking, partial-final lifecycle và source manifest alarms.
12. **Closure:** mọi affected scope đã có outcome/evidence theo policy, các hệ thống nhận đã cập nhật và rủi ro còn lại có owner/approval; không đóng chỉ vì validator exit code = 0.

**Thông điệp chính:** required fields trong dữ liệu phân cấp phải được kiểm **đúng cấu trúc, đúng loại tài liệu, đúng phiên bản và đúng thời điểm dữ liệu đã hoàn chỉnh**. Chỉ khi denominator/lineage và các kết quả không đủ chứng cứ được giữ rõ, điểm chất lượng mới có thể được dùng để quyết định vận hành.

## 20. Checklist trước khi triển khai và ghi nhớ

### 20.1. Thiết kế contract và quy tắc

- [ ] Có source owner và **`document_type` discriminator** được quản trị, không suy loại bằng vài key ngẫu nhiên.
- [ ] Có **`schema_version` và rule-set version**, ngữ nghĩa thời điểm hiệu lực và chính sách tương thích/migration.
- [ ] Quy tắc phân loại rõ trường **luôn bắt buộc**, **bắt buộc theo điều kiện**, **tùy chọn**, và **không áp dụng**.
- [ ] Applicability TRUE/FALSE/UNKNOWN được định nghĩa riêng; UNKNOWN không bị chuyển N/A.
- [ ] Phân biệt absent path, explicit JSON null, empty/blank, wrong type, zero/false và enum không hợp lệ.
- [ ] Parent object/array được kiểm kiểu, min-items và các dependent leaf rules.
- [ ] Mỗi item trong array được kiểm đúng path, index và stable business item ID khi có.
- [ ] Có test với `lines=[]`, `lines=[null]`, item `{}`, wrong parent type và path ở sai cấp.
- [ ] Field alias, version đổi tên, lifecycle state, jurisdiction/country và reference readiness có policy.
- [ ] JSON Schema `if/then` có `required` trong condition đúng chỗ, validator kiểm format khi cần.
- [ ] Raw XML/JSON duplicate keys, namespace/attributes và parser behavior được kiểm trước khi chuẩn hóa nếu áp dụng.

### 20.2. Triển khai SQL/Java và đánh giá chất lượng

- [ ] SQL JSONB kiểm `jsonb_typeof` trước `jsonb_array_elements/jsonb_array_length`.
- [ ] SQL phân biệt `#>` (giữ JSON null) và `#>>` (text) khi phân loại error kind.
- [ ] Mọi type-specific query chạy sau khi **contract selection** đã được xác minh.
- [ ] Java decoder giữ `Map.containsKey` để phân biệt missing và null, không dùng falsy check cho 0/false.
- [ ] Với tiền/decimal, dùng kiểu và precision đúng contract; không dùng boolean presence thay validity.
- [ ] P/F/U/N/A được phân loại theo từng **rule instance** và có evidence/owner.
- [ ] Rule worker timeout hoặc expected result vắng được ghi **`MISSING_RESULT`**, tách khỏi DQ FAIL/U.
- [ ] Không coi empty expected-rules table là 100% PASS nếu catalog/source manifest chưa chốt.
- [ ] Lưu `tenant/source/document_key/revision/payload_hash/rule_id/rule_version/item_path/evaluated_at` để tái lập.
- [ ] Với document có nhiều item FAIL, báo item-instance counts **và** distinct document failures riêng.

### 20.3. Vận hành batch/stream và khắc phục

- [ ] Có **source expected manifest** độc lập với parsed JSONB, nhìn thấy documents không đến/không parse.
- [ ] Phân biệt header/partial patch và full-state finalized document trước required-field checking.
- [ ] Quarantine có reason, path, owner, source revision và đường correction/recheck, không tự xóa raw.
- [ ] Hard gate chỉ bật sau khi đo false positive/negative và có hợp đồng ngoại lệ được duyệt.
- [ ] Source correction tăng revision/version với idempotency; quyết định cũ không bị xóa.
- [ ] Hậu kiểm chạy lại trên full-state revision mới, không tái sử dụng PASS của revision/hash cũ.
- [ ] Consumer áp revision/decision có version guard/inbox; aggregate/reporting liên quan được recompute.
- [ ] Theo dõi source/parse/contract/conditional applicability/field/item/consumer coverage và timeliness.
- [ ] Bằng chứng chứa PII được phân quyền, mã hóa/giới hạn retention theo policy.
- [ ] RCA/test/regression/monitor có owner và deadline; chỉ đóng incident theo evidence/approval.

### 20.4. Ghi nhớ

- **Một trường chỉ bắt buộc khi đúng điều kiện.** `document_type`, `schema_version`, business context và document lifecycle quyết định rule nào áp dụng; không dùng một danh sách field duy nhất cho mọi JSON.
- **Đọc được không đồng nghĩa đầy đủ.** `buyer.id` có thể vắng, `null`, rỗng hoặc sai kiểu; `lines[]` có thể tồn tại nhưng không có phần tử, hoặc có item thiếu SKU. Kiểm structure, value và mỗi item độc lập.
- **`PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` không thay thế nhau.** N/A cần chứng minh rule không áp dụng; U khi condition/reference chưa biết; FAIL khi có chứng cứ vi phạm; worker timeout/không có kết quả là vấn đề execution/collection riêng.
- **Đúng mẫu số quyết định ý nghĩa KPI.** Đếm expected raw documents từ manifest, contracts nhận diện được, conditional rule instances và array items ở đúng grain. Không báo 100% khi source/parent/child hoàn toàn vắng.
- **Sửa tài liệu phải có version và hậu kiểm.** Partial update cần dựng full-state trước; source revision, rule version và decision evidence phải được giữ. Re-run/consumer replay idempotent, không xóa dấu vết bản cũ.
- Với **DATA_QUALITY**, kết hợp profiling, PostgreSQL `jsonb`, Java 17, rule catalog, quarantine, monitoring và runbook để kiểm soát **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu phân cấp, thay vì chỉ xác nhận payload đúng cú pháp JSON.
