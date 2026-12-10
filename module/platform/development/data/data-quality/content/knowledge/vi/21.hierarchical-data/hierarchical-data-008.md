# Xử lý trường mới, trường không nhận diện và nhiều phiên bản

Một pipeline nhận đơn hàng dạng JSON lồng nhau. Hôm qua, mỗi mặt hàng có trường `quantity` là số nguyên. Hôm nay, một nhà sản xuất thêm `customer.contact.email`, một trường hợp khác xuất hiện `customer.contact.national_id` chưa được công bố, và phiên bản kế tiếp cho phép `quantity="1.50"` kèm `unit_code="KG"`. Nếu pipeline **từ chối mọi trường mới**, các thay đổi tương thích sẽ làm ngừng xử lý không cần thiết. Nếu pipeline **bỏ qua mọi trường lạ**, lỗi gõ `quanlity` có thể làm mất số lượng, một trường nhạy cảm có thể bị xuất bản trái phép, hoặc một giá trị sai đơn vị bị cộng vào doanh thu.

Bài **“Xử lý trường mới, trường không nhận diện và nhiều phiên bản”** thuộc chương **Dữ liệu phân cấp**, mô-đun **DATA_QUALITY**. Mục tiêu của mô-đun là đánh giá chất lượng dữ liệu qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng; người học thực hành data profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java**.

Trọng tâm của bài này là **JSON/object lồng nhau và mảng các object**. Các nguyên tắc tương ứng có thể áp dụng cho Avro, Protobuf, XML hoặc Parquet, nhưng mỗi định dạng có quy tắc schema evolution, encoding và compatibility riêng. Nội dung tập trung vào **hợp đồng dữ liệu có phiên bản, chính sách trường chưa nhận diện, chuyển đổi về mô hình chuẩn và bằng chứng kiểm toán**.

> **Nguyên tắc:** **Không kết luận “trường mới là lỗi” và cũng không tự kết luận “trường lạ có thể bỏ qua”.** Trước tiên xác định **phiên bản hợp đồng, đường dẫn đầy đủ, kiểu, ý nghĩa, phân loại bảo mật và consumer**; sau đó quyết định **chấp nhận, giữ làm bằng chứng, xét duyệt hoặc cách ly**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trường **mới được phê duyệt**, trường **không nhận diện**, trường **bắt buộc bị thiếu**, trường **có mặt nhưng NULL** và trường **đúng tên nhưng sai kiểu hoặc sai nghĩa**.
2. Đọc cấu trúc lồng nhau qua đường dẫn như `$.customer.contact.email` và `$.items[*].quantity`; không nhầm path với tên trường cuối.
3. Quản lý đồng thời **schema v1/v2/v3** trong một lô theo **version do nguồn xác nhận**, không đoán version từ các trường có mặt.
4. Đánh giá **backward/forward compatibility** và thời gian hỗ trợ/deprecation theo từng reader và consumer.
5. Áp dụng chính sách `STRICT / PRESERVE_AND_REVIEW / APPROVED_EXTENSION` theo **rủi ro**, tránh bỏ sót typo hoặc PII.
6. Xác định các ràng buộc về **mảng, object, optional/nullable, numeric precision, enum, business key và đơn vị**.
7. Xây **canonical representation** có provenance để so bản ghi khác version theo một hợp đồng nghiệp vụ thống nhất.
8. Dùng **PostgreSQL 15+** đăng ký schema, kiểm kê nested paths, tìm trường không đăng ký, kiểm required/type và đối soát số tiền.
9. Dùng **Java 17+** xác thực object/array theo version, báo reason code và chuyển đổi số lượng bằng `BigDecimal`.
10. Thiết kế checkpoint, metric, release/rollback/replay và các bài tập nhận diện lỗi nhiều phiên bản.

## 2. Từ vựng: những trạng thái dễ bị gộp nhầm

| Tình huống | Định nghĩa | Ví dụ | Phản ứng đúng hướng |
|---|---|---|---|
| **New approved field** | Trường mới đã khai báo trong schema version hợp lệ | v2 thêm `$.customer.contact.email` | Kiểm kiểu, nullability, purpose |
| **Unknown field** | Path có thật trong payload nhưng không nằm trong schema **được chọn cho bản ghi đó** | v2 có `$.customer.contact.national_id` | Giữ path, đánh giá rủi ro, không lộ giá trị |
| **Missing required field** | Contract yêu cầu nhưng key không có | `items[*].quantity` bị viết sai | QUARANTINE; không tự điền 0 |
| **Explicit JSON null** | Key tồn tại, giá trị `null` | `"email": null` | So theo `nullable`; khác missing |
| **Type mismatch** | Key đúng nhưng JSON type khác | v1 `"quantity":"2"` thay vì number | BLOCK hoặc adapter có approval |
| **Semantic mismatch** | Type khớp nhưng ý nghĩa thay | `quantity` từ chiếc sang kg | Semantic version, đơn vị và rule |
| **Unknown schema version** | Producer khai version chưa đăng ký/không hợp lệ | `order-v99` | Không đoán fallback; cách ly |
| **Unknown enum value** | Path được biết, value không nằm trong taxonomy hiệu lực | `status="WAITING_FUNDS"` | Kiểm enum/reference, không coi unknown field |
| **Duplicate field name** | Raw object có cùng key lặp hoặc khác case mơ hồ | Hai key `quantity` trong cùng JSON object | Phát hiện ở raw parser, không tin JSONB đã chuẩn hóa |
| **Unknown nested branch** | Cả một object subtree chưa đăng ký | `$.customer.biometric` | Quarantine/review toàn nhánh; không auto xuất bản |

Một trường không nhận diện **không tự động chứng minh trường đó không hợp lệ về nghiệp vụ**. Nhưng khi chưa biết contract, dữ liệu này **chưa đủ bằng chứng để tự động sử dụng**. Phải tách **đánh giá hình dạng**, **rủi ro dữ liệu** và **quyền công bố**.

### 2.1. Missing khác với null, zero và default

```json
{"quantity": 0}
```

khác:

```json
{"quantity": null}
```

và khác:

```json
{"sku": "P1"}
```

Trong trường hợp cuối, **`quantity` không tồn tại**. Một `COALESCE(quantity,0)` có thể biến lỗi thiếu số lượng thành một dòng doanh thu 0 giả. Chỉ áp default khi contract **cho phép rõ ràng và quy định ý nghĩa** của giá trị được điền. Với trường bắt buộc, cần đo riêng `missing_count` và `explicit_null_count`.

## 3. Ví dụ xuyên suốt: ba phiên bản cùng tồn tại

Giả sử nguồn `ORDER_API` có 5 sự kiện đơn hàng trong batch `B1`. **Grain:** một sự kiện đơn hàng, mỗi sự kiện chứa mảng các line items. Các ví dụ dùng VND minor units là **số nguyên**; phép tính minh họa là `total_minor = Σ(quantity × unit_price_minor − discount_minor)`, **chưa có thuế, phí, refund hoặc rounding phức tạp**.

### 3.1. Schema v1 — số lượng chiếc nguyên

```json
{
  "event_id": "E101",
  "customer": {
    "id": "C101",
    "name": "An"
  },
  "items": [
    {
      "sku": "P01",
      "quantity": 2,
      "unit_price_minor": 50000
    }
  ],
  "total_minor": 100000,
  "currency_code": "VND"
}
```

**Contract `order-v1`:** `quantity` là số nguyên dương đếm **chiếc**, quy về `unit_code="EA"`; chưa có `discount_minor` nên **default bằng 0 là quyết định được contract v1 phê duyệt**, không phải cách tự điền mọi field bị thiếu.

### 3.2. Schema v2 — thêm contact, promotion và discount

```json
{
  "event_id": "E102",
  "customer": {
    "id": "C102",
    "name": "Bình",
    "contact": {
      "email": "example@example.invalid"
    }
  },
  "items": [
    {
      "sku": "P02",
      "quantity": 2,
      "unit_price_minor": 65000,
      "discount_minor": 10000
    }
  ],
  "promotion": {
    "code": "WELCOME"
  },
  "total_minor": 120000,
  "currency_code": "VND"
}
```

**Contract `order-v2`** bổ sung các path tùy chọn `$.customer.contact`, `$.customer.contact.email`, `$.promotion`, `$.promotion.code` và `$.items[*].discount_minor`. Công thức đúng trong ví dụ:

\[
2\times65{,}000-10{,}000=120{,}000.
\]

Thêm trường **không đồng nghĩa được phép dùng hay công bố mọi dữ liệu trong trường**: email là dữ liệu cá nhân, cần data classification, access và retention policy.

### 3.3. Schema v3 — thay đổi biểu diễn và đơn vị số lượng

```json
{
  "event_id": "E103",
  "customer": {"id": "C103"},
  "items": [
    {
      "sku": "P03",
      "quantity": "1.50",
      "unit_code": "KG",
      "unit_price_minor": 80000,
      "discount_minor": 0
    }
  ],
  "total_minor": 120000,
  "currency_code": "VND"
}
```

Ở **`order-v3`**, `quantity` là **chuỗi thập phân có quy tắc tối đa ba chữ số sau dấu chấm**, đi kèm `unit_code` bắt buộc. `unit_price_minor` có nghĩa là **giá trên một unit_code**, ở đây 80.000 VND cho **mỗi kg**.

\[
1.50\ \mathrm{KG}\times80{,}000\
\mathrm{VND/KG}=120{,}000\ \mathrm{VND}.
\]

Đây là thay đổi **cấu trúc và ý nghĩa**. Nếu ép `"1.50"` thành integer `1`, số tiền sẽ sai 40.000. Không sửa bằng `CAST(quantity AS INT)` hoặc giả định mọi bản ghi sau ngày deploy đều là v3.

### 3.4. Hai bản ghi lỗi có chủ đích

**E104** khai v2 nhưng một line thiếu required `quantity` do viết nhầm `quanlity`, và contact có `national_id` chưa được đăng ký:

```json
{
  "event_id": "E104",
  "customer": {
    "id": "C104",
    "contact": {
      "national_id": "REDACTED-EXAMPLE"
    }
  },
  "items": [
    {
      "sku": "P04",
      "quanlity": 1,
      "unit_price_minor": 50000
    }
  ],
  "total_minor": 50000,
  "currency_code": "VND"
}
```

**E105** có payload cùng hình dạng v1 nhưng envelope khai `order-v99` — phiên bản **không được đăng ký**. Chỉ nhìn hình dạng rồi chuyển về v1 là nguy hiểm: v99 có thể thay đổi ý nghĩa tiền, đơn vị, enum hoặc privacy.

Kết quả đúng của bài tập:

| Event | Version trong envelope | Tình trạng | Lý do chính |
|---|---|---|---|
| E101 | order-v1 | ACCEPTED | Chuẩn hóa 2 EA |
| E102 | order-v2 | ACCEPTED | Discount đúng, fields mới đã đăng ký |
| E103 | order-v3 | ACCEPTED | 1.50 KG được xử lý chính xác |
| E104 | order-v2 | QUARANTINED | Missing required quantity, unknown paths và rủi ro PII |
| E105 | order-v99 | QUARANTINED | UNKNOWN_SCHEMA_VERSION |

**3 accepted, 2 quarantined**; tổng `total_minor` của ba accepted là **100.000 + 120.000 + 120.000 = 340.000 VND**. Đây **không phải** phép đối soát doanh thu chính thức; không cộng các đơn đã quarantine vào accepted hay bỏ chúng khỏi nguồn.

## 4. Định danh phiên bản: không đoán từ nội dung payload

Phiên bản nên nằm trong **envelope/metadata được xác minh từ nguồn**, ví dụ:

```text
tenant_id = T1
source_system = ORDER_API
event_id = E103
schema_id = order-v3
semantic_version = order-quantity-unit-v3
source_snapshot_id = source-B1-v1
event_at = 2026-12-10T08:03:00Z
raw_payload_hash = sha256-of-original-bytes
producer_build = checkout-2026-12-10-01
```

Không nên quyết định version theo heuristic:

```text
if payload.items[0].quantity is string:
    assume v3
else:
    assume v1
```

Vì cách này che lỗi: producer v2 gửi sai kiểu chuỗi hoặc một v3 có mảng rỗng sẽ được nhận thành version khác. Quy trình đúng:

1. Xác thực nguồn, tenant, envelope và schema ID.
2. Tra **version registry** được phê duyệt.
3. Kiểm version được phép theo source/effective period và deprecation policy.
4. Parse/validate **bằng validator của chính version đó**.
5. Chuyển sang canonical model bằng adapter đã được kiểm thử.
6. Ghi `source_version, adapter_version, rule_version, provenance` vào output.

### 4.1. Schema version khác semantic version

Một lần triển khai có thể chỉ thêm `promotion.code` mà giữ nguyên ý nghĩa trường cũ: **schema đổi, semantics lõi không đổi**. `order-v3` thay số lượng chiếc thành số lượng có đơn vị: **schema và semantics đều đổi**. Do đó nên lưu:

- `schema_version`: path, type, requiredness, nullability, cấu trúc.
- `semantic_version`: đơn vị, business meaning, công thức, reference và thời gian hiệu lực.
- `adapter_version`: logic chuyển đổi sang canonical.
- `rule_version`: điều kiện hợp lệ và quy tắc chất lượng.

**Schema có thể parse đúng nhưng semantic adapter sai.** Không dùng schema match làm bằng chứng chính xác nghiệp vụ.

## 5. Field path trong cây dữ liệu

Tên `id` xuất hiện trong `$.customer.id` và có thể xuất hiện trong `$.items[*].id`: đó là **hai path khác nhau**. Registry nên dùng **đường dẫn đầy đủ**, không chỉ tên cuối.

| Path | Cấp dữ liệu | Type v1 | Type v2 | Type v3 |
|---|---|---|---|---|
| `$.event_id` | Root | string, required | Tương tự | Tương tự |
| `$.customer` | Root object | object, required | Tương tự | Tương tự |
| `$.customer.id` | Customer | string, required | Tương tự | Tương tự |
| `$.customer.name` | Customer | string, optional | Tương tự | Tương tự |
| `$.customer.contact` | Nested object | Chưa có | object, optional | Tương tự |
| `$.customer.contact.email` | Nested scalar | Chưa có | string, optional | Tương tự |
| `$.items` | Root collection | array, required | Tương tự | Tương tự |
| `$.items[*].sku` | Array element | string, required | Tương tự | Tương tự |
| `$.items[*].quantity` | Array element | number, integer | number, integer | string, decimal |
| `$.items[*].unit_code` | Array element | Chưa có; EA ngầm theo contract | Chưa có; EA ngầm | string, required |
| `$.items[*].unit_price_minor` | Array element | number, integer | Tương tự | Tương tự |
| `$.items[*].discount_minor` | Array element | Chưa có; default 0 | number, optional | number, optional |
| `$.promotion` | Root object | Chưa có | object, optional | Tương tự |
| `$.promotion.code` | Promotion | Chưa có | string, optional | Tương tự |
| `$.total_minor` | Root | number, integer | Tương tự | Tương tự |
| `$.currency_code` | Root | string, required | Tương tự | Tương tự |

Ký hiệu `[*]` là **schema path áp cho từng phần tử**, không có nghĩa được phép gộp mọi phần tử thành một record. Khi kiểm tra, phải giữ **vị trí hoặc line ID**, ví dụ `items[2].quantity`, để báo lỗi chính xác.

### 5.1. Mảng rỗng và phần tử NULL

`"items":[]` có kiểu array đúng, nhưng nếu hợp đồng yêu cầu đơn hàng có ít nhất một line thì vẫn **INVALID_EMPTY_ITEMS**. `"items":[null]` có array đúng nhưng không có object line để kiểm `sku/quantity`.

Vì vậy:

- Kiểm `items` **có mặt**.
- Kiểm JSON type là **array**.
- Kiểm số phần tử trong miền cho phép, ví dụ ít nhất 1.
- Kiểm **từng** phần tử là object.
- Kiểm required paths và type trong **mọi** phần tử.
- Kiểm uniqueness `sku/line_id` nếu nghiệp vụ yêu cầu, không mặc định SKU lặp là lỗi khi line items có thể tách promotion hoặc warehouse.

### 5.2. Dynamic keys phải có hợp đồng khác

Một object `attributes` có key tùy biến có thể dùng **pattern namespace** như `x_vendor_*`, nhưng cần:

- quy tắc tên, độ dài, giới hạn số fields;
- miền value type và JSON depth/size;
- data classification và access;
- schema ID/producer owner;
- hạn sử dụng và version của extension;
- cấm ghi đè reserved field như `event_id` hay `currency_code`.

**“Map tự do” không có nghĩa cho phép mọi nested key được đem thẳng vào bảng fact hoặc API.**

## 6. Chính sách xử lý trường không nhận diện

| Chính sách | Khi nên dùng | Ưu điểm | Rủi ro/điều kiện |
|---|---|---|---|
| **STRICT_REJECT** | Giao dịch tiền, PII, định danh, hệ thống ít biến động | Phát hiện sớm contract violation | Có thể chặn rollout trường mới vô hại |
| **PRESERVE_AND_REVIEW** | Cần duy trì ingestion nhưng chưa cho sử dụng | Không mất raw, có queue để xét duyệt | Phải cô lập quyền và không xuất field lạ |
| **APPROVED_EXTENSION** | Namespace/schema phụ được duyệt | Cho phép mở rộng có kiểm soát | Cần type, length, PII và consumer policy |
| **IGNORE_FOR_PROJECTION** | Reader chỉ dùng tập fields cũ, đã xác minh compatibility | Không làm gián đoạn reader | Vẫn phải **ghi metric, lưu raw và kiểm rủi ro** |
| **QUARANTINE_RECORD** | Unknown liên quan khóa, tiền, field bắt buộc hoặc có nguy cơ nhạy cảm | Bảo vệ downstream | Cần SLA và chủ xử lý để không tồn đọng |

Không dùng `additionalProperties: true` như giấy phép vô điều kiện đưa fields mới vào consumer. Với nguồn bên ngoài hoặc API đa tenant, **default an toàn** là: lưu raw trong vùng hạn chế, **không ánh xạ vào canonical/output khi chưa phê duyệt**, phân loại theo mức rủi ro.

### 6.1. Đừng âm thầm bỏ unknown field

Nếu producer gửi `quanlity` thay `quantity`, một parser bỏ trường lạ rồi điền `quantity=0` sẽ biến bản ghi lỗi thành đơn có tổng 0 hoặc sai số lượng. Phải kiểm **cả hai phía**:

- `UNKNOWN_PATH: $.items[*].quanlity`.
- `MISSING_REQUIRED: $.items[*].quantity`.

Trường mới `contact.national_id` còn có thể chứa dữ liệu cá nhân. Log chỉ nên ghi **path, version, count, reason, hash/reference**, không in trực tiếp giá trị chưa được kiểm soát.

### 6.2. Bốn quyết định tách biệt

1. **Accept ingress:** có lưu raw để truy vết hay không?
2. **Accept schema:** có nhận diện/tương thích với version được khai không?
3. **Accept canonical transformation:** có đủ bằng chứng về kiểu/đơn vị/meaning để chuẩn hóa không?
4. **Publish/use:** consumer có quyền dùng fields cụ thể theo policy không?

**Lưu raw** một bản ghi chưa rõ không đồng nghĩa **accepted vào fact**, và **accepted vào fact** cũng không tự mở quyền xuất mọi trường lạ.

## 7. Ma trận tương thích giữa writer và reader

Trong tài liệu này:

- **Backward compatibility:** reader mới còn đọc được dữ liệu writer cũ.
- **Forward compatibility:** reader cũ còn đọc được dữ liệu writer mới.
- **Full compatibility:** cả hai chiều trong phạm vi contract xác định.

| Thay đổi | Reader cũ có thể đọc writer mới? | Reader mới đọc writer cũ? | Lưu ý |
|---|---|---|---|
| Thêm optional scalar | Có thể, nếu reader bỏ qua field lạ | Thường có | Cần kiểm data exposure |
| Thêm required field vào schema mới | Không đảm bảo | Có thể cần default/migration | Writer cũ không có trường |
| Xóa required field | Thường breaking | Thường breaking nếu không có default | Không tự lấp dữ liệu |
| Đổi `quantity` number→string | Không đảm bảo | Không đảm bảo | Adapter per version |
| Đổi integer→decimal + unit | Breaking về nghĩa | Cần normalize đúng đơn vị | Không cast ngầm |
| Thêm enum value | Tùy reader có unknown enum strategy | Có thể | Không map value mới tùy tiện |
| Đổi `customer.id` thành object | Breaking nested path | Cần adapter version | Không chỉ kiểm top-level |
| Thêm `contact.email` | Có thể compatible | Có thể | PII/security gate |
| Đổi grain item→order | Breaking toàn hệ | Không có compatibility tự động | Rebuild metrics và keys |

**Tương thích là thuộc tính của một cặp producer/consumer cụ thể, không phải nhãn cố định cho toàn dataset.** Một reader strict reject unknown field sẽ khác reader tolerant có projection cố định.

### 7.1. Thời kỳ song song nhiều version

Đừng buộc toàn bộ hệ thống nâng cấp đồng thời:

```text
              Producer v1 ──────────────┐
              Producer v2 ──────────────┼──► Version router
              Producer v3 ──────────────┘       │
                                                ├── validator v1
                                                ├── validator v2
                                                └── validator v3
                                                       │
                                                       ▼
                                           Canonical order vC1
                                                       │
                                           Field-level provenance
                                                       │
                                              Consumer policies
```

Một batch có thể chứa **v1, v2, v3 đồng thời** nếu contract hỗ trợ; mỗi bản ghi phải được kiểm bằng đúng version của nó. Không lấy schema “mới nhất” kiểm toàn batch rồi phán các bản ghi v1 thiếu fields v3 là lỗi.

### 7.2. Deprecation không đồng nghĩa không được đọc lịch sử

Khi v1 ngừng được producer gửi **mới**, replay một sự kiện v1 cũ có thể vẫn cần validator v1. Phải phân biệt:

- `accept_new_event_until`: deadline cho dữ liệu phát sinh mới.
- `historical_read_supported_until`: khả năng đọc/replay lịch sử.
- `effective_from/to`: khoảng semantics áp dụng.
- `producer_approval` và `consumer_migration_status`.

Không xóa validator v1 trước khi hết yêu cầu lưu trữ, kiểm toán và replay lịch sử.

## 8. Ngữ nghĩa và tính chính xác khi chuẩn hóa các version

Một canonical model có thể dùng:

```text
CanonicalOrder {
  tenant_id, source_system, event_id
  source_schema_version
  source_semantic_version
  canonical_schema_version
  event_at, customer_id
  currency_code
  lines: [
    {sku, quantity_decimal, unit_code,
     unit_price_minor_per_unit, discount_minor,
     line_amount_minor}
  ]
  total_minor
  normalization_rule_version
  input_hash, provenance_refs
}
```

**Ví dụ chuẩn hóa:**

| Event | Version | Quantity raw | Unit canonical | Line amount |
|---|---|---|---|---:|
| E101 | v1 | `2` (number) | EA | 100.000 |
| E102 | v2 | `2` (number) | EA | 120.000 |
| E103 | v3 | `"1.50"` (string) | KG | 120.000 |

Không **cộng 2 EA với 1.50 KG** thành một tổng quantity duy nhất. Có thể cộng **line amount** nếu cả ba cùng VND, cùng ý nghĩa tiền, policy thuế/giảm giá và nguồn đã kiểm. Với quantity, cần group theo **unit_code, sku, metric definition** hoặc quy đổi có reference đáng tin.

### 8.1. Kiểm exact money, không làm tròn bí mật

Với tiền ở minor units, nên dùng `NUMERIC`/`BigDecimal`. Nếu `1.25 KG × 1.999 VND/KG = 2.498,75 VND`, cần **rounding rule được phê duyệt** trước khi ghi số tiền nguyên. Không tự cast/truncate thành 2.498 hay làm tròn thành 2.499 mà không có policy.

Trong ví dụ, các phép tính đều cho **nguyên minor units**, nên có thể kiểm exact equality. Khi có thuế, hoàn tiền, discounts phân bổ, tổng theo line chỉ đúng nếu business contract mô tả đầy đủ.

### 8.2. Provenance theo field quan trọng

Một trường canonical như `quantity_decimal` nên biết nó đến từ:

```text
input_path       = $.items[0].quantity
source_version   = order-v3
input_json_type  = string
raw_value_ref    = restricted-raw-event-E103
normalizer       = quantity-decimal-v3
unit_source_path = $.items[0].unit_code
semantic_unit    = KG
output_field     = canonical.lines[0].quantity_decimal
```

Không cần đưa giá trị nhạy cảm vào log. Với chính sách bảo mật, chỉ lưu **reference/hash/mask** cho input nhạy cảm và phân quyền đọc evidence.

## 9. Checkpoint 1 — Tiếp nhận raw và xác minh version

Ở ranh giới ingestion, cần:

1. **Nguồn và tenant:** xác thực producer/namespace, không tin mọi header tự khai.
2. **Event ID và payload hash:** dedup retry cùng identity/hash; cùng ID khác payload là conflict.
3. **Source snapshot/manifest:** expected unique events, partition, event window, watermark, trạng thái final.
4. **Version claim:** schema ID đến từ registry có approval và còn hiệu lực cho event/producer.
5. **Raw integrity:** kích thước, encoding, parser JSON đúng chuẩn và checksum bytes.
6. **Depth/size guard:** giới hạn số tầng lồng nhau, độ dài chuỗi, kích thước mảng và object.
7. **Duplicate JSON object keys:** phát hiện từ raw parser trước khi tạo JSONB.
8. **Access/security:** file có được lưu vào vùng hạn chế phù hợp không?
9. **Traceability:** lưu `event_id, schema_version, raw_ref, hash, producer_build`.

**Không suy phiên bản bằng số trường hoặc thứ tự file**. Khi version không biết, gắn `UNKNOWN_SCHEMA_VERSION` và giữ raw ở khu vực hạn chế theo chính sách; không tự normalize bằng version gần giống.

### 9.1. JSONB không thay thế raw bytes

PostgreSQL `jsonb` chuẩn hóa biểu diễn, không lưu mọi đặc điểm lexical của JSON gốc và có thể làm mất thông tin về **duplicate object keys**. Nếu nguồn gửi:

```json
{"quantity": 1, "quantity": 100}
```

một parser/JSONB có thể chỉ giữ một giá trị. Không thể bảo đảm phát hiện duplicate-key anomaly bằng cách kiểm `jsonb_object_keys` **sau khi đã parse**. Cần cơ chế kiểm tra ở raw parser/ingress, lưu immutable raw bytes (hoặc object reference+checksum) và log reason trước khi chuẩn hóa.

## 10. Checkpoint 2 — Validator theo version và path

Quy trình kiểm từng record:

```text
Envelope+raw
   │
   ├── verify schema version / effective time
   ├── choose version-specific descriptor
   ├── type-check root object
   ├── traverse object/arrays with bounded depth
   │      ├── required vs missing
   │      ├── explicit null vs nullable
   │      ├── registered vs unknown path
   │      └── JSON type / numeric domain
   ├── enforce cross-field and semantic invariants
   ├── check reference/PII/security policy
   ├── normalize to canonical with field provenance
   └── ACCEPTED / QUARANTINED / REVIEW with reason codes
```

### 10.1. Required field phải kiểm ở đúng cha

`$.customer.id` bắt buộc khi `customer` tồn tại và là object; nếu `customer=null` mà chỉ duyệt con, validator có thể không nhìn thấy trường `id` bị thiếu. Vì vậy cần:

- Kiểm `customer` là object và **non-null**.
- Chỉ sau đó duyệt `customer.id`.
- Với `items[*]`, kiểm **mọi phần tử là object** trước khi required-field evaluation.
- Nếu `items` rỗng, kiểm minItems riêng vì không có phần tử nào để bắt lỗi required.

### 10.2. Unknown field không nhất thiết là unknown subtree toàn bộ

Nếu `$.customer.contact` đã được định nghĩa trong v2 và bên trong xuất hiện `$.customer.contact.national_id`, **path cha là hợp lệ, path con chưa nhận diện**. Hệ thống phải ghi đúng `UNKNOWN_PATH: $.customer.contact.national_id`, không gắn cả `customer` là unknown.

Nếu **cả `customer.contact` chưa đăng ký** ở v1, có thể ghi một `UNKNOWN_SUBTREE_ROOT` và không đi sâu thu thập mọi giá trị chưa được phép. Có thể lưu **số key/độ sâu và reference**, tránh log PII không cần thiết.

### 10.3. Ràng buộc liên trường phải theo version

Ví dụ:

- v1/v2: quantity là số nguyên dương, mặc định unit EA theo contract.
- v2/v3: `discount_minor` tùy chọn; nếu **missing** có thể dùng default 0 **được phê duyệt**.
- v3: `quantity` là chuỗi decimal; `unit_code` bắt buộc và phải thuộc taxonomy có hiệu lực.
- Mọi version: `total_minor` phải khớp tổng line theo business rules; currency/sku/event ID đúng reference.
- Không coi `discount_minor=null` tương đương missing nếu contract không cho nullable.

Các rule phải lưu `schema_version, semantic_version, rule_version, effective_at` để có thể tái hiện kết quả lịch sử.

## 11. Checkpoint 3 — Đầu ra theo consumer, không theo mọi field nguồn

Một consumer chỉ dùng thống kê **số đơn** có thể không cần trường `customer.contact.email`. Nhưng việc xuất `SELECT *` từ JSONB sang API có thể làm **email hoặc national_id** lộ ra ngay cả khi consumer “không định dùng”.

Kiểm tra ở publish:

- Adapter chỉ xuất **explicit allowlisted canonical fields**.
- Có quyền dùng dữ liệu theo tenant, purpose và classification.
- Unknown/unsafe paths **không đi vào output** dưới bất kỳ tên alias tự động nào.
- Accepted→fact đối soát theo **event/line grain**.
- Amount/currency/quantity đúng đơn vị; không nhân bản line do JOIN nested arrays.
- Source schema/semantic/canonical versions và publication version được ghi.
- Consumer đã phê duyệt thay đổi schema, projection hoặc deprecation.
- Có lineage/audit để replay và restate khi phát hiện lỗi về sau.

**Một ingestion thành công không đồng nghĩa một publication được phép phát hành.**

## 12. PostgreSQL 15+: hợp đồng và raw event có phiên bản

Các ví dụ dưới dùng **PostgreSQL 15+**. Chúng minh họa kiểm path/JSON type và metric; sản xuất cần bổ sung raw bytes storage, quyền bảo mật, kiểm enum/decimal chi tiết, concurrency, approval, source identity và regression tests.

### 12.1. Manifest và raw table

```sql
CREATE TABLE dq_hier_batch_manifest (
    batch_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    expected_unique_events BIGINT,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    CHECK (
        expected_unique_events IS NULL
        OR expected_unique_events >= 0
    )
);

CREATE TABLE dq_hier_raw_event (
    batch_id TEXT NOT NULL
        REFERENCES dq_hier_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    declared_version TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    raw_sha256 TEXT NOT NULL,
    raw_ref TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    CHECK (jsonb_typeof(payload) = 'object'),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(raw_sha256) <> ''),
    CHECK (BTRIM(raw_ref) <> '')
);
```

Bảng raw ở đây giữ **một event ID sau khi đã dedup an toàn**. Tầng raw delivery log gốc phải lưu các lần retry, xác minh **cùng event ID + hash** trước khi nhập bảng; không dùng `ON CONFLICT DO NOTHING` để che hai payload khác nhau.

### 12.2. Schema registry và từng đường dẫn

```sql
CREATE TABLE dq_hier_schema_version (
    schema_version TEXT PRIMARY KEY,
    semantic_version TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_to TIMESTAMPTZ,
    CHECK (
        approval_status IN (
            'APPROVED','DEPRECATED','REVOKED'
        )
    ),
    CHECK (
        effective_to IS NULL OR effective_to > effective_from
    )
);

CREATE TABLE dq_hier_field_rule (
    schema_version TEXT NOT NULL REFERENCES
        dq_hier_schema_version(schema_version),
    field_path TEXT NOT NULL,
    json_type TEXT NOT NULL,
    is_required BOOLEAN NOT NULL,
    is_nullable BOOLEAN NOT NULL,
    data_class TEXT NOT NULL,
    PRIMARY KEY (schema_version,field_path),
    CHECK (json_type IN (
        'string','number','object','array','boolean'
    )),
    CHECK (data_class IN (
        'BUSINESS','PERSONAL','SENSITIVE'
    ))
);
```

**Chú ý:** đây là registry **mức JSON type/path**. Nó không tự kiểm decimal precision, giá trị enum, required-if, nested arrays, schema migrations hay semantic validity. Những điều đó cần **rule registry/versioned validators** bổ sung. `effective_to` của schema chưa đồng nghĩa deadline **ngừng đọc dữ liệu lịch sử**.

### 12.3. Version được phép dùng cùng lúc

```sql
INSERT INTO dq_hier_schema_version (
    schema_version,semantic_version,approval_status,
    approved_by,effective_from,effective_to
)
VALUES
('order-v1','quantity-each-v1','APPROVED',
 'data-owner','2026-01-01T00:00:00Z',NULL),
('order-v2','quantity-each-v2','APPROVED',
 'data-owner','2026-11-01T00:00:00Z',NULL),
('order-v3','quantity-unit-v3','APPROVED',
 'data-owner','2026-12-01T00:00:00Z',NULL);
```

Một lô nhận ngày 10/12 có thể chứa cả v1, v2, v3 nếu **producer/consumer support policy** cho phép. Khi ngừng chấp nhận dữ liệu mới theo v1, dùng **một chính sách hỗ trợ riêng**, không tự làm mất khả năng đọc raw v1 để audit/replay.

### 12.4. Đăng ký các trường chung và trường theo version

```sql
-- Trường chung cho cả ba version. Quantity được
-- đăng ký riêng vì v3 đổi JSON type và ý nghĩa.
INSERT INTO dq_hier_field_rule (
    schema_version,field_path,json_type,
    is_required,is_nullable,data_class
)
SELECT
    v.schema_version,
    f.field_path,
    f.json_type,
    f.is_required,
    f.is_nullable,
    f.data_class
FROM (
    VALUES ('order-v1'),('order-v2'),('order-v3')
) AS v(schema_version)
CROSS JOIN (
    VALUES
      ('$.event_id','string',TRUE,FALSE,'BUSINESS'),
      ('$.customer','object',TRUE,FALSE,'BUSINESS'),
      ('$.customer.id','string',TRUE,FALSE,'BUSINESS'),
      ('$.customer.name','string',FALSE,TRUE,'PERSONAL'),
      ('$.items','array',TRUE,FALSE,'BUSINESS'),
      ('$.items[*].sku','string',TRUE,FALSE,'BUSINESS'),
      ('$.items[*].unit_price_minor','number',
       TRUE,FALSE,'BUSINESS'),
      ('$.total_minor','number',TRUE,FALSE,'BUSINESS'),
      ('$.currency_code','string',TRUE,FALSE,'BUSINESS')
) AS f(
    field_path,json_type,is_required,
    is_nullable,data_class
);

INSERT INTO dq_hier_field_rule VALUES
('order-v1','$.items[*].quantity',
 'number',TRUE,FALSE,'BUSINESS'),
('order-v2','$.items[*].quantity',
 'number',TRUE,FALSE,'BUSINESS'),
('order-v3','$.items[*].quantity',
 'string',TRUE,FALSE,'BUSINESS'),
('order-v3','$.items[*].unit_code',
 'string',TRUE,FALSE,'BUSINESS');

INSERT INTO dq_hier_field_rule VALUES
('order-v2','$.customer.contact',
 'object',FALSE,TRUE,'PERSONAL'),
('order-v2','$.customer.contact.email',
 'string',FALSE,TRUE,'PERSONAL'),
('order-v2','$.promotion',
 'object',FALSE,TRUE,'BUSINESS'),
('order-v2','$.promotion.code',
 'string',FALSE,TRUE,'BUSINESS'),
('order-v2','$.items[*].discount_minor',
 'number',FALSE,FALSE,'BUSINESS'),
('order-v3','$.customer.contact',
 'object',FALSE,TRUE,'PERSONAL'),
('order-v3','$.customer.contact.email',
 'string',FALSE,TRUE,'PERSONAL'),
('order-v3','$.promotion',
 'object',FALSE,TRUE,'BUSINESS'),
('order-v3','$.promotion.code',
 'string',FALSE,TRUE,'BUSINESS'),
('order-v3','$.items[*].discount_minor',
 'number',FALSE,FALSE,'BUSINESS');
```

Đăng ký `$.customer.contact.email` trong v2/v3 **không tạo quyền công bố email**. Field-level access là cổng riêng. `discount_minor` optional nhưng **không nullable**: missing được phép với default 0 theo semantic rule; explicit null **không** được coi là default.

## 13. PostgreSQL: bộ dữ liệu kiểm thử năm sự kiện

```sql
INSERT INTO dq_hier_batch_manifest VALUES (
    'B1','T1','ORDER_API','source-B1-v1',
    5,TRUE,TRUE
);

INSERT INTO dq_hier_raw_event (
    batch_id,event_id,declared_version,event_at,
    payload,raw_sha256,raw_ref
)
VALUES
(
 'B1','E101','order-v1','2026-12-10T08:01:00Z',
 '{
   "event_id":"E101",
   "customer":{"id":"C101","name":"An"},
   "items":[{"sku":"P01","quantity":2,
             "unit_price_minor":50000}],
   "total_minor":100000,"currency_code":"VND"
 }'::JSONB,
 'h101','restricted://raw/B1/E101'
),
(
 'B1','E102','order-v2','2026-12-10T08:02:00Z',
 '{
   "event_id":"E102",
   "customer":{"id":"C102","name":"Binh",
               "contact":{"email":"example@example.invalid"}},
   "items":[{"sku":"P02","quantity":2,
             "unit_price_minor":65000,
             "discount_minor":10000}],
   "promotion":{"code":"WELCOME"},
   "total_minor":120000,"currency_code":"VND"
 }'::JSONB,
 'h102','restricted://raw/B1/E102'
),
(
 'B1','E103','order-v3','2026-12-10T08:03:00Z',
 '{
   "event_id":"E103",
   "customer":{"id":"C103"},
   "items":[{"sku":"P03","quantity":"1.50",
             "unit_code":"KG","unit_price_minor":80000,
             "discount_minor":0}],
   "total_minor":120000,"currency_code":"VND"
 }'::JSONB,
 'h103','restricted://raw/B1/E103'
),
(
 'B1','E104','order-v2','2026-12-10T08:04:00Z',
 '{
   "event_id":"E104",
   "customer":{"id":"C104",
               "contact":{"national_id":"REDACTED-EXAMPLE"}},
   "items":[{"sku":"P04","quanlity":1,
             "unit_price_minor":50000}],
   "total_minor":50000,"currency_code":"VND"
 }'::JSONB,
 'h104','restricted://raw/B1/E104'
),
(
 'B1','E105','order-v99','2026-12-10T08:05:00Z',
 '{
   "event_id":"E105",
   "customer":{"id":"C105"},
   "items":[{"sku":"P05","quantity":1,
             "unit_price_minor":90000}],
   "total_minor":90000,"currency_code":"VND"
 }'::JSONB,
 'h105','restricted://raw/B1/E105'
);
```

Hash `h101`... và `restricted://raw/...` là **ký hiệu ví dụ**, không phải SHA-256 đã tính hoặc URI truy cập thực tế. Trong sản xuất phải lưu hash của raw bytes được xác minh và reference an toàn, không coi chuỗi placeholder là evidence.

## 14. SQL: phát hiện unknown schema version trước tiên

```sql
SELECT
    r.batch_id,
    r.event_id,
    r.declared_version,
    CASE
        WHEN v.schema_version IS NULL
            THEN 'UNKNOWN_SCHEMA_VERSION'
        WHEN v.approval_status <> 'APPROVED'
            THEN 'SCHEMA_NOT_APPROVED'
        WHEN r.event_at < v.effective_from
          OR (
              v.effective_to IS NOT NULL
              AND r.event_at >= v.effective_to
          )
            THEN 'SCHEMA_OUTSIDE_EFFECTIVE_PERIOD'
        ELSE 'VERSION_OK'
    END AS version_gate
FROM dq_hier_raw_event AS r
LEFT JOIN dq_hier_schema_version AS v
  ON v.schema_version = r.declared_version
WHERE r.batch_id = 'B1'
ORDER BY r.event_id;
```

Với bộ dữ liệu mẫu: E101–E104 `VERSION_OK`; **E105 → UNKNOWN_SCHEMA_VERSION**.

**Không chuyển E105 thành v1 chỉ vì payload của nó có cấu trúc tương tự v1.** Không có contract v99, không biết mã, đơn vị hoặc meaning mới. Nếu producer gửi nhầm header, cần bản sửa hoặc phê duyệt có chứng cứ và run mới; không sửa source evidence âm thầm.

### 14.1. Version conflict cũng là vấn đề identity

Nếu cùng `event_id` xuất hiện trong hai deliveries khai `order-v2` và `order-v3` với payload khác nhau, đừng chọn một version tùy ý. Cần kiểm tra **source event version, payload hash, producer build và authoritative correction**; có thể là payload conflict, không đơn thuần là schema evolution.

## 15. SQL: kiểm kê path lồng nhau và trường chưa đăng ký

Truy vấn dưới **lấy các path root**, các key trực tiếp trong `customer`, `customer.contact` và mọi object trong `items[]`. Cú pháp `[*]` giúp gộp nhiều index vào **một schema path**; số sự kiện bị ảnh hưởng là `COUNT(DISTINCT event_id)`, không phải số lần xuất hiện trường trong mảng.

```sql
WITH src AS (
    SELECT r.*
    FROM dq_hier_raw_event AS r
    JOIN dq_hier_schema_version AS v
      ON v.schema_version = r.declared_version
     AND v.approval_status = 'APPROVED'
     AND r.event_at >= v.effective_from
     AND (
         v.effective_to IS NULL
         OR r.event_at < v.effective_to
     )
    WHERE r.batch_id = 'B1'
),
paths AS (
    SELECT
        r.event_id,
        r.declared_version,
        '$.' || k.key AS field_path
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        r.payload
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.customer.' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'customer')='object'
          THEN r.payload->'customer'
          ELSE '{}'::JSONB
        END
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.customer.contact.' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(
              r.payload #> '{customer,contact}'
          )='object'
          THEN r.payload #> '{customer,contact}'
          ELSE '{}'::JSONB
        END
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.items[*].' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_ARRAY_ELEMENTS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'items')='array'
          THEN r.payload->'items'
          ELSE '[]'::JSONB
        END
    ) AS line(item_json)
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(line.item_json)='object'
          THEN line.item_json
          ELSE '{}'::JSONB
        END
    ) AS k(key)

    UNION ALL

    SELECT
        r.event_id,r.declared_version,
        '$.promotion.' || k.key
    FROM src AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'promotion')='object'
          THEN r.payload->'promotion'
          ELSE '{}'::JSONB
        END
    ) AS k(key)
)
SELECT
    p.declared_version,
    p.field_path,
    COUNT(DISTINCT p.event_id)
        AS affected_unique_events
FROM paths AS p
LEFT JOIN dq_hier_field_rule AS f
  ON f.schema_version = p.declared_version
 AND f.field_path = p.field_path
WHERE f.field_path IS NULL
GROUP BY p.declared_version,p.field_path
ORDER BY p.declared_version,p.field_path;
```

**Kết quả cần phát hiện:**

```text
order-v2 | $.customer.contact.national_id | 1
order-v2 | $.items[*].quanlity          | 1
```

E105 **không đi vào phép kiểm path** vì schema version chưa đăng ký; nó đã bị chặn ở bước 14. Nếu trộn E105 vào thống kê field-lạ, mọi path có thể bị báo unknown giả vì không có descriptor v99.

### 15.1. Giới hạn của path walker mẫu

- Query chỉ duyệt **những nhánh đã định trước**, không phải JSON Schema validator tổng quát cho độ sâu tùy ý.
- Nested keys sâu hơn, mảng trong mảng hoặc dynamic key maps cần một **walker có giới hạn độ sâu và kích thước**.
- Một field đúng path nhưng sai JSON type **không bị query này báo unknown**: phải đo riêng type mismatch.
- Nếu `customer` là string thay vì object, truy vấn bỏ qua các key con; cần **TYPE_MISMATCH** ở path cha.
- Một object array item sai kiểu không có keys để liệt kê, phải có **INVALID_ARRAY_ELEMENT**.
- Không lưu giá trị trường lạ vào bảng metric/log cho mọi người; với PII, chỉ log path/reason và raw reference có phân quyền.

## 16. SQL: kiểm required, nullable và type trên từng item

Để kiểm `$.items[*]`, hãy dùng **WITH ORDINALITY** để định vị phần tử. Ví dụ sau sử dụng registry của đúng `declared_version`, không tự yêu cầu unit_code cho bản ghi v1.

```sql
WITH valid_version AS (
    SELECT r.*
    FROM dq_hier_raw_event AS r
    JOIN dq_hier_schema_version AS v
      ON v.schema_version=r.declared_version
     AND v.approval_status='APPROVED'
    WHERE r.batch_id='B1'
),
items AS (
    SELECT
        r.event_id,
        r.declared_version,
        a.ordinality AS item_index,
        a.item_json
    FROM valid_version AS r
    CROSS JOIN LATERAL JSONB_ARRAY_ELEMENTS(
        CASE
          WHEN JSONB_TYPEOF(r.payload->'items')='array'
          THEN r.payload->'items'
          ELSE '[]'::JSONB
        END
    ) WITH ORDINALITY AS a(item_json,ordinality)
),
checks AS (
    SELECT
        i.event_id,i.declared_version,i.item_index,
        f.field_path,
        f.is_required,f.is_nullable,f.json_type,
        SUBSTR(
            f.field_path,
            LENGTH('$.items[*].') + 1
        ) AS field_name,
        i.item_json
    FROM items AS i
    JOIN dq_hier_field_rule AS f
      ON f.schema_version=i.declared_version
     AND f.field_path LIKE '$.items[*].%'
)
SELECT
    event_id,declared_version,item_index,field_path,
    CASE
        WHEN JSONB_TYPEOF(item_json)<>'object'
            THEN 'INVALID_ARRAY_ELEMENT'
        WHEN NOT (item_json ? field_name)
         AND is_required
            THEN 'MISSING_REQUIRED'
        WHEN NOT (item_json ? field_name)
            THEN 'OPTIONAL_ABSENT'
        WHEN item_json->field_name='null'::JSONB
         AND NOT is_nullable
            THEN 'NULL_NOT_ALLOWED'
        WHEN item_json->field_name='null'::JSONB
            THEN 'NULL_ALLOWED'
        WHEN JSONB_TYPEOF(item_json->field_name)
             <> json_type
            THEN 'TYPE_MISMATCH'
        ELSE 'TYPE_OK'
    END AS field_status
FROM checks
ORDER BY event_id,item_index,field_path;
```

Với ví dụ:

- E101/v1: `quantity` JSON number → `TYPE_OK`, không yêu cầu `unit_code`.
- E102/v2: `discount_minor` được khai báo → `TYPE_OK`.
- E103/v3: `quantity` string và `unit_code` string → `TYPE_OK`.
- E104/v2: `quantity` **MISSING_REQUIRED**, ngoài ra `quanlity` đã bị bắt ở bước 15.

**Lưu ý:** Query này chưa kiểm giá trị `quantity>0`, số nguyên, độ chính xác thập phân, money domain, `items` rỗng, JSON type của container `items` hoặc `customer.id`. Đó là các **rule bắt buộc khác**; `TYPE_OK` không đồng nghĩa bản ghi đã được accepted.

### 16.1. Kiểm riêng root và customer

```sql
SELECT
    event_id,declared_version,
    CASE
      WHEN NOT (payload ? 'customer')
        THEN 'MISSING_CUSTOMER'
      WHEN JSONB_TYPEOF(payload->'customer') <> 'object'
        THEN 'INVALID_CUSTOMER_TYPE'
      WHEN NOT ((payload->'customer') ? 'id')
        THEN 'MISSING_CUSTOMER_ID'
      WHEN JSONB_TYPEOF(payload #> '{customer,id}')
           <> 'string'
        THEN 'INVALID_CUSTOMER_ID_TYPE'
      ELSE 'CUSTOMER_SHAPE_OK'
    END AS customer_check,
    CASE
      WHEN NOT (payload ? 'items')
        THEN 'MISSING_ITEMS'
      WHEN JSONB_TYPEOF(payload->'items') <> 'array'
        THEN 'INVALID_ITEMS_TYPE'
      WHEN JSONB_ARRAY_LENGTH(payload->'items') = 0
        THEN 'EMPTY_ITEMS'
      ELSE 'ITEMS_CONTAINER_OK'
    END AS items_check
FROM dq_hier_raw_event
WHERE batch_id='B1'
ORDER BY event_id;
```

Còn cần kiểm `event_id` trong payload khớp envelope và không rỗng, `total_minor`/currency cùng nghĩa, length bounds, array object elements và security. Nếu `customer.id=""`, JSON type vẫn string nhưng **business rule vẫn fail**.

## 17. SQL: chuẩn hóa số lượng, đơn vị và đối soát tiền

Một query minh họa **chỉ nên chạy sau các schema/semantic/security gates**. Truy vấn cố ý kiểm kiểu/regex trước khi cast; không chuyển `"1.50"` thành integer và không tự điền NULL thành 0.

```sql
WITH src AS (
    SELECT r.*
    FROM dq_hier_raw_event AS r
    JOIN dq_hier_schema_version AS v
      ON v.schema_version=r.declared_version
     AND v.approval_status='APPROVED'
    WHERE r.batch_id='B1'
      AND r.event_id IN ('E101','E102','E103')
),
lines AS (
    SELECT
        r.event_id,r.declared_version,
        r.payload,
        a.ordinality AS item_index,
        a.item_json
    FROM src AS r
    CROSS JOIN LATERAL JSONB_ARRAY_ELEMENTS(
        r.payload->'items'
    ) WITH ORDINALITY AS a(item_json,ordinality)
),
parsed AS (
    SELECT
        event_id,declared_version,item_index,
        CASE
          WHEN declared_version IN ('order-v1','order-v2')
           AND JSONB_TYPEOF(item_json->'quantity')
                = 'number'
           AND item_json->>'quantity'
                ~ '^[1-9][0-9]{0,8}$'
          THEN (item_json->>'quantity')::NUMERIC

          WHEN declared_version='order-v3'
           AND JSONB_TYPEOF(item_json->'quantity')
                = 'string'
           AND item_json->>'quantity'
                ~ '^(0|[1-9][0-9]*)(\.[0-9]{1,3})?$'
          THEN (item_json->>'quantity')::NUMERIC
          ELSE NULL
        END AS quantity_value,

        CASE
          WHEN declared_version IN ('order-v1','order-v2')
          THEN 'EA'
          WHEN declared_version='order-v3'
          THEN item_json->>'unit_code'
          ELSE NULL
        END AS unit_code,

        CASE
          WHEN JSONB_TYPEOF(item_json->'unit_price_minor')
                ='number'
           AND item_json->>'unit_price_minor'
                ~ '^[0-9]{1,18}$'
          THEN (item_json->>'unit_price_minor')::NUMERIC
          ELSE NULL
        END AS unit_price_minor,

        CASE
          WHEN declared_version='order-v1' THEN 0::NUMERIC
          WHEN NOT (item_json ? 'discount_minor')
            THEN 0::NUMERIC
          WHEN JSONB_TYPEOF(item_json->'discount_minor')
                ='number'
           AND item_json->>'discount_minor'
                ~ '^[0-9]{1,18}$'
          THEN (item_json->>'discount_minor')::NUMERIC
          ELSE NULL
        END AS discount_minor
    FROM lines
),
calculated AS (
    SELECT
        *,
        quantity_value*unit_price_minor-discount_minor
            AS line_amount_minor
    FROM parsed
)
SELECT
    event_id,declared_version,
    COUNT(*) AS line_count,
    COUNT(*) FILTER (
        WHERE quantity_value IS NULL
           OR quantity_value <= 0
           OR unit_code IS NULL
           OR unit_price_minor IS NULL
           OR discount_minor IS NULL
           OR line_amount_minor IS NULL
           OR line_amount_minor < 0
           OR line_amount_minor
                <> TRUNC(line_amount_minor)
    ) AS invalid_line_count,
    SUM(line_amount_minor) AS calculated_total_minor
FROM calculated
GROUP BY event_id,declared_version
ORDER BY event_id;
```

Kết quả ba bản ghi hợp lệ:

| Event | Version | Line count | Invalid lines | Calculated total |
|---|---|---:|---:|---:|
| E101 | v1 | 1 | 0 | 100.000 |
| E102 | v2 | 1 | 0 | 120.000 |
| E103 | v3 | 1 | 0 | 120.000 |

**Quan trọng:** trước khi publish, phải so `calculated_total_minor` với `payload.total_minor` theo **cùng currency và contract đã duyệt**; một `SUM` có invalid lines không được gọi PASS dù tình cờ bằng tổng nguồn. Query chưa kiểm `unit_code` có thuộc danh mục hợp lệ (ví dụ KG/EA) và price có đúng đơn vị hay không; thêm taxonomy effective-time gate.

### 17.1. Kiểm decimal domain khác JSON type

`jsonb_typeof` trả `number` cho nhiều biểu diễn số JSON; nó **không xác minh quantity integer**. Trong ví dụ, v1/v2 chỉ chấp nhận numeric token thỏa regex số nguyên dương khi đọc ra text; v3 chỉ nhận **JSON string** dạng decimal với tối đa ba chữ số phần lẻ.

**Hạn chế của JSONB:** cách biểu diễn số gốc có thể thay đổi khi parse. Nếu hợp đồng yêu cầu phân biệt token `2` và `2.0` về mặt lexical, kiểm ở **raw parser** thay vì coi regex trên JSONB là chứng cứ nguyên gốc.

### 17.2. Đối soát tổng theo key, không chỉ tổng toàn batch

```sql
-- Giả sử results là staging đã kiểm schema + normalize
-- với event_id, currency_code, derived_total_minor,
-- declared_version, invalid_line_count.
SELECT
    n.event_id,n.declared_version,
    n.derived_total_minor,
    r.payload->>'total_minor' AS source_total_text,
    CASE
      WHEN n.invalid_line_count > 0
        THEN 'BLOCK_INVALID_LINES'
      WHEN JSONB_TYPEOF(r.payload->'total_minor') <> 'number'
        THEN 'BLOCK_TOTAL_TYPE'
      WHEN r.payload->>'total_minor'
           !~ '^[0-9]{1,18}$'
        THEN 'BLOCK_TOTAL_DOMAIN'
      WHEN n.derived_total_minor
           <> (r.payload->>'total_minor')::NUMERIC
        THEN 'BLOCK_TOTAL_MISMATCH'
      ELSE 'PASS_TOTAL'
    END AS total_gate
FROM dq_hier_normalized_staging AS n
JOIN dq_hier_raw_event AS r
  ON r.batch_id=n.batch_id
 AND r.event_id=n.event_id
WHERE n.batch_id='B1';
```

`dq_hier_normalized_staging` là **bảng staging giả định**, chưa có trong DDL ở mục 12; cần tạo nó từ output của normalizer trước khi chạy query. Chỉ dùng biểu thức cast khi dữ liệu đã được domain check, đặc biệt ở `CASE` này các nhánh `BLOCK...` phải được kiểm thử với input lỗi. Production nên dùng **safe parsing function/validated staging** để tránh lỗi cast trên giá trị ngoài miền.

## 18. Theo dõi chất lượng đa phiên bản bằng SQL

Metric phải phân biệt **bản ghi nguồn**, **field occurrences**, **version cohorts** và **đường dẫn**.

### 18.1. Volume theo phiên bản

```sql
SELECT
    r.declared_version,
    COUNT(*) AS raw_unique_events,
    COUNT(*) FILTER (
      WHERE v.schema_version IS NULL
         OR v.approval_status <> 'APPROVED'
    ) AS unknown_or_unapproved_version_events
FROM dq_hier_raw_event AS r
LEFT JOIN dq_hier_schema_version AS v
  ON v.schema_version=r.declared_version
WHERE r.batch_id='B1'
GROUP BY r.declared_version
ORDER BY r.declared_version;
```

**Kết quả kỳ vọng:**

```text
order-v1  1 event  0 unknown version
order-v2  2 events 0 unknown version
order-v3  1 event  0 unknown version
order-v99 1 event  1 unknown version
```

Nếu một batch cần tất cả event trước hạn, đối soát `expected manifest=5` với `raw unique=5` là **receipt completeness 100%**. Nhưng **accepted=3/quarantine=2** cho thấy mới có 3 event đủ điều kiện sử dụng; không lấy receipt completeness làm accepted-quality.

### 18.2. Unknown path share đúng mẫu số

\[
\text{unknown-path affected event rate}_v =
\frac{\text{unique events version }v\text{ có ≥1 unknown path}}
     {\text{unique events có version }v\text{ được kiểm}}
\]

Trong ví dụ, version v2 có hai events, E102 không có unknown path và E104 có hai unknown paths:

- `unknown path occurrences` của E104 là **2**.
- `affected unique events` là **1**.
- `unknown-path affected event rate` của v2 là **1/2=50%**.

Không nhầm `2 paths / 2 events = 100%` với tỷ lệ record lỗi: một record có thể chứa nhiều unknown paths. Với v99, tỷ lệ unknown path **không có nghĩa** vì không có descriptor; dùng metric **unknown version** riêng.

### 18.3. Các metric tối thiểu

| Metric | Định nghĩa | Giúp phát hiện |
|---|---|---|
| `version_distribution` | Event counts theo schema version | Rollout không đều, version cũ tồn đọng |
| `unknown_schema_version_count` | Event khai version không hợp lệ | Source/header drift |
| `unknown_path_affected_events` | Số event có path chưa đăng ký theo version | Additive drift, typo |
| `unknown_path_occurrences` | Số path appearances trong object/array | Quy mô nhánh mới |
| `required_missing_rate` | Event thiếu field bắt buộc / eligible events | Completeness |
| `explicit_null_rate` | Null được quan sát / eligible field instances | Nullability |
| `type_mismatch_count` | Field instances sai JSON type | Schema correctness |
| `array_element_invalid_count` | Array elements không đúng object/contract | Nested integrity |
| `invalid_quantity_domain_count` | Sai integer/decimal/unit theo version | Validity/accuracy |
| `unknown_enum_value_count` | Mã không có trong taxonomy hiệu lực | Reference consistency |
| `canonical_conversion_failure_count` | Event không thể normalize có chứng cứ | Data utility |
| `total_reconciliation_mismatch` | Event có derived total khác source/ledger | Financial accuracy |
| `sensitive_unknown_path_count` | Path lạ nghi chứa PII/secret | Security gate |
| `quarantine_backlog_age` | Thời gian event lỗi chưa được xử lý | Timeliness |
| `accepted_publication_key_diff` | Keys accepted thiếu/thừa ở fact | Pipeline reconciliation |
| `schema_deprecation_violations` | Producer vẫn gửi version hết hạn cho new data | Governance |

**Không công bố một “schema pass rate” chung mà không có phân chia theo version và rủi ro.** Một version ít dùng có thể chứa toàn bộ lỗi tiền nghiêm trọng nhưng bị trung bình của volume lớn che khuất.

## 19. Java 17+: validator lồng nhau có schema version

Đoạn Java sau **không cần thư viện JSON ngoài**: nó nhận cấu trúc object/list đã được parser chuyển sang `Map<String,Object>`, `List<?>`, `String` và `BigDecimal`. Trong thực tế, phần parser phải **đọc raw an toàn**, phát hiện duplicate JSON keys, giữ evidence và giới hạn độ sâu/size.

Đoạn code minh họa:

- Validator theo **version từ envelope**.
- Duyệt sâu object và array với path `$.items[*].quantity`.
- Không bỏ qua unknown path; báo path, **không log giá trị**.
- Phân biệt missing required, explicit NULL, wrong JSON type.
- Chuyển v1/v2 integer quantity→EA, v3 decimal string→unit_code với `BigDecimal`.
- Kiểm amount theo event; không tự làm tròn minor units.
- Trả các quyết định `ACCEPTED/QUARANTINED` kèm reason codes.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

public final class VersionedHierarchicalDataGate {
    enum Kind { OBJECT, ARRAY, STRING, NUMBER, BOOLEAN }

    record FieldRule(
        Kind kind, boolean required, boolean nullable
    ) {}

    record Schema(
        String version,
        Map<String, FieldRule> rules
    ) {}

    record Envelope(
        String eventId, String declaredVersion
    ) {}

    record Violation(String code, String path) {}

    record CanonicalLine(
        String sku, BigDecimal quantity, String unitCode,
        BigDecimal unitPriceMinor, BigDecimal discountMinor,
        BigDecimal lineAmountMinor
    ) {}

    record CanonicalOrder(
        String eventId, String sourceVersion,
        String currency, BigDecimal totalMinor,
        List<CanonicalLine> lines
    ) {}

    record Decision(
        String status, CanonicalOrder canonical,
        List<Violation> violations
    ) {}

    private static final Pattern DECIMAL_V3 = Pattern.compile(
        "^(0|[1-9][0-9]*)(\\.[0-9]{1,3})?$"
    );

    private static Map<String,Object> obj(Object... entries) {
        if (entries.length % 2 != 0)
            throw new IllegalArgumentException("Odd entries");
        Map<String,Object> m = new LinkedHashMap<>();
        for (int i = 0; i < entries.length; i += 2) {
            m.put((String)entries[i], entries[i + 1]);
        }
        return m;
    }

    private static void add(
            Map<String,FieldRule> r, String path,
            Kind kind, boolean required, boolean nullable) {
        r.put(path, new FieldRule(kind, required, nullable));
    }

    private static Map<String,Schema> schemas() {
        Map<String,Schema> all = new LinkedHashMap<>();

        for (String version : List.of(
                "order-v1","order-v2","order-v3")) {
            Map<String,FieldRule> r = new LinkedHashMap<>();

            add(r, "$.event_id",Kind.STRING,true,false);
            add(r, "$.customer",Kind.OBJECT,true,false);
            add(r, "$.customer.id",Kind.STRING,true,false);
            add(r, "$.customer.name",Kind.STRING,false,true);
            add(r, "$.items",Kind.ARRAY,true,false);
            add(r, "$.items[*].sku",Kind.STRING,true,false);
            add(r, "$.items[*].unit_price_minor",
                Kind.NUMBER,true,false);
            add(r, "$.total_minor",Kind.NUMBER,true,false);
            add(r, "$.currency_code",
                Kind.STRING,true,false);

            add(r, "$.items[*].quantity",
                version.equals("order-v3")
                    ? Kind.STRING : Kind.NUMBER,
                true,false);

            if (!version.equals("order-v1")) {
                add(r, "$.customer.contact",
                    Kind.OBJECT,false,true);
                add(r, "$.customer.contact.email",
                    Kind.STRING,false,true);
                add(r, "$.promotion",
                    Kind.OBJECT,false,true);
                add(r, "$.promotion.code",
                    Kind.STRING,false,true);
                add(r, "$.items[*].discount_minor",
                    Kind.NUMBER,false,false);
            }
            if (version.equals("order-v3")) {
                add(r, "$.items[*].unit_code",
                    Kind.STRING,true,false);
            }
            all.put(version, new Schema(version, Map.copyOf(r)));
        }
        return Map.copyOf(all);
    }

    private static boolean matches(Kind kind, Object value) {
        return switch (kind) {
            case OBJECT -> value instanceof Map<?,?>;
            case ARRAY -> value instanceof List<?>;
            case STRING -> value instanceof String;
            // Không chấp nhận Double/Float dễ mất precision.
            case NUMBER -> value instanceof BigDecimal
                || value instanceof Long
                || value instanceof Integer;
            case BOOLEAN -> value instanceof Boolean;
        };
    }

    private static String parentPath(String path) {
        int index = path.lastIndexOf('.');
        return index < 0 ? "" : path.substring(0,index);
    }

    private static String lastField(String path) {
        return path.substring(path.lastIndexOf('.') + 1);
    }

    private static void scanObject(
            Map<?,?> map, String path, Schema schema,
            List<Violation> errors, int depth) {
        if (depth > 12) {
            errors.add(new Violation("MAX_DEPTH_EXCEEDED",path));
            return;
        }

        for (Map.Entry<String,FieldRule> expected
                : schema.rules().entrySet()) {
            if (!parentPath(expected.getKey()).equals(path)
                    || !expected.getValue().required())
                continue;

            String field = lastField(expected.getKey());
            if (!map.containsKey(field))
                errors.add(new Violation(
                    "MISSING_REQUIRED",expected.getKey()
                ));
        }

        for (Map.Entry<?,?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String name)) {
                errors.add(new Violation(
                    "NON_STRING_OBJECT_KEY",path
                ));
                continue;
            }
            String childPath = path.equals("$")
                ? "$." + name : path + "." + name;
            FieldRule rule = schema.rules().get(childPath);

            if (rule == null) {
                errors.add(new Violation(
                    "UNKNOWN_PATH",childPath
                ));
                // Không duyệt/log giá trị của subtree chưa phép.
                continue;
            }
            Object value = entry.getValue();
            if (value == null) {
                if (!rule.nullable())
                    errors.add(new Violation(
                        "NULL_NOT_ALLOWED",childPath
                    ));
                continue;
            }

            if (!matches(rule.kind(),value)) {
                errors.add(new Violation(
                    "TYPE_MISMATCH",childPath
                ));
                continue;
            }

            if (rule.kind() == Kind.OBJECT) {
                scanObject(
                    (Map<?,?>)value,
                    childPath,schema,errors,depth+1
                );
            } else if (rule.kind() == Kind.ARRAY) {
                List<?> array = (List<?>)value;
                if (array.isEmpty()) {
                    errors.add(new Violation(
                        "EMPTY_ITEMS_OR_ARRAY",childPath
                    ));
                }
                if (array.size() > 1000) {
                    errors.add(new Violation(
                        "ARRAY_TOO_LARGE",childPath
                    ));
                    continue;
                }
                for (int i=0; i<array.size(); i++) {
                    Object item = array.get(i);
                    if (!(item instanceof Map<?,?> itemMap)) {
                        errors.add(new Violation(
                            "INVALID_ARRAY_ELEMENT",
                            childPath + "[" + i + "]"
                        ));
                        continue;
                    }
                    scanObject(
                        itemMap, childPath+"[*]",
                        schema,errors,depth+1
                    );
                }
            }
        }
    }

    private static BigDecimal decimal(Object raw) {
        if (raw instanceof BigDecimal n) return n;
        if (raw instanceof Long n)
            return BigDecimal.valueOf(n);
        if (raw instanceof Integer n)
            return BigDecimal.valueOf(n);
        throw new IllegalArgumentException("Not exact numeric");
    }

    private static BigDecimal wholeMinorUnits(Object raw) {
        BigDecimal n = decimal(raw);
        if (n.signum() < 0
                || n.stripTrailingZeros().scale() > 0)
            throw new IllegalArgumentException(
                "Invalid nonnegative minor units"
            );
        return n;
    }

    private static BigDecimal positiveQuantity(
            String version, Object raw) {
        BigDecimal q;
        if (version.equals("order-v3")) {
            if (!(raw instanceof String text)
                    || !DECIMAL_V3.matcher(text).matches())
                throw new IllegalArgumentException(
                    "Invalid v3 decimal string"
                );
            q = new BigDecimal(text);
        } else {
            q = decimal(raw);
            if (q.stripTrailingZeros().scale() > 0)
                throw new IllegalArgumentException(
                    "v1/v2 quantity must be integer"
                );
        }
        if (q.signum() <= 0)
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        return q;
    }

    public static Decision evaluate(
            Envelope envelope, Map<String,Object> payload,
            Map<String,Schema> registry) {
        Objects.requireNonNull(envelope);
        Objects.requireNonNull(payload);
        Objects.requireNonNull(registry);

        Schema schema = registry.get(
            envelope.declaredVersion()
        );
        if (schema == null) {
            return new Decision(
                "QUARANTINED",null,
                List.of(new Violation(
                    "UNKNOWN_SCHEMA_VERSION","$schema"
                ))
            );
        }

        List<Violation> errors = new ArrayList<>();
        if (!Objects.equals(
                envelope.eventId(), payload.get("event_id"))) {
            errors.add(new Violation(
                "ENVELOPE_PAYLOAD_ID_MISMATCH","$.event_id"
            ));
        }
        scanObject(payload,"$",schema,errors,0);

        if (!errors.isEmpty()) {
            return new Decision(
                "QUARANTINED",null,List.copyOf(errors)
            );
        }

        try {
            String version = schema.version();
            String currency =
                (String)payload.get("currency_code");
            if (!"VND".equals(currency))
                throw new IllegalArgumentException(
                    "Unsupported currency in demo"
                );

            List<?> rawItems = (List<?>)payload.get("items");
            List<CanonicalLine> lines = new ArrayList<>();
            BigDecimal derived = BigDecimal.ZERO;

            for (Object rawItem : rawItems) {
                Map<?,?> item = (Map<?,?>)rawItem;
                String sku = (String)item.get("sku");
                if (sku == null || sku.isBlank())
                    throw new IllegalArgumentException(
                        "Invalid SKU"
                    );

                BigDecimal qty = positiveQuantity(
                    version,item.get("quantity")
                );
                String unit = version.equals("order-v3")
                    ? (String)item.get("unit_code") : "EA";
                if (!("EA".equals(unit) || "KG".equals(unit))
                        || (version.equals("order-v3")
                            && !"KG".equals(unit)
                            && !"EA".equals(unit)))
                    throw new IllegalArgumentException(
                        "Invalid unit code"
                    );

                BigDecimal price = wholeMinorUnits(
                    item.get("unit_price_minor")
                );
                BigDecimal discount = BigDecimal.ZERO;
                if (!version.equals("order-v1")
                        && item.containsKey("discount_minor")) {
                    discount = wholeMinorUnits(
                        item.get("discount_minor")
                    );
                }
                BigDecimal amount = qty.multiply(price)
                    .subtract(discount);
                if (amount.signum() < 0
                        || amount.stripTrailingZeros().scale() > 0)
                    throw new IllegalArgumentException(
                        "Nonintegral or negative line amount"
                    );

                lines.add(new CanonicalLine(
                    sku,qty,unit,price,discount,amount
                ));
                derived = derived.add(amount);
            }

            BigDecimal declared = wholeMinorUnits(
                payload.get("total_minor")
            );
            if (derived.compareTo(declared) != 0)
                throw new IllegalArgumentException(
                    "Total mismatch"
                );

            return new Decision(
                "ACCEPTED",
                new CanonicalOrder(
                    envelope.eventId(),version,currency,
                    declared,List.copyOf(lines)
                ),
                List.of()
            );

        } catch (RuntimeException ex) {
            // Không log raw values/PII từ exception.
            return new Decision(
                "QUARANTINED",null,
                List.of(new Violation(
                    "NORMALIZATION_OR_SEMANTIC_ERROR","$"
                ))
            );
        }
    }

    public static void main(String[] args) {
        Map<String,Schema> registry = schemas();

        Map<String,Object> e101 = obj(
            "event_id","E101",
            "customer",obj("id","C101","name","An"),
            "items",List.of(obj(
                "sku","P01","quantity",new BigDecimal("2"),
                "unit_price_minor",new BigDecimal("50000")
            )),
            "total_minor",new BigDecimal("100000"),
            "currency_code","VND"
        );
        Map<String,Object> e102 = obj(
            "event_id","E102",
            "customer",obj(
                "id","C102",
                "contact",obj(
                    "email","example@example.invalid"
                )
            ),
            "items",List.of(obj(
                "sku","P02","quantity",new BigDecimal("2"),
                "unit_price_minor",new BigDecimal("65000"),
                "discount_minor",new BigDecimal("10000")
            )),
            "promotion",obj("code","WELCOME"),
            "total_minor",new BigDecimal("120000"),
            "currency_code","VND"
        );
        Map<String,Object> e103 = obj(
            "event_id","E103",
            "customer",obj("id","C103"),
            "items",List.of(obj(
                "sku","P03","quantity","1.50",
                "unit_code","KG",
                "unit_price_minor",new BigDecimal("80000"),
                "discount_minor",new BigDecimal("0")
            )),
            "total_minor",new BigDecimal("120000"),
            "currency_code","VND"
        );
        Map<String,Object> e104 = obj(
            "event_id","E104",
            "customer",obj(
                "id","C104",
                "contact",obj(
                    "national_id","REDACTED-EXAMPLE"
                )
            ),
            "items",List.of(obj(
                "sku","P04","quanlity",new BigDecimal("1"),
                "unit_price_minor",new BigDecimal("50000")
            )),
            "total_minor",new BigDecimal("50000"),
            "currency_code","VND"
        );
        Map<String,Object> e105 = obj(
            "event_id","E105",
            "customer",obj("id","C105"),
            "items",List.of(obj(
                "sku","P05","quantity",new BigDecimal("1"),
                "unit_price_minor",new BigDecimal("90000")
            )),
            "total_minor",new BigDecimal("90000"),
            "currency_code","VND"
        );

        List<Decision> decisions = List.of(
            evaluate(new Envelope("E101","order-v1"),
                     e101,registry),
            evaluate(new Envelope("E102","order-v2"),
                     e102,registry),
            evaluate(new Envelope("E103","order-v3"),
                     e103,registry),
            evaluate(new Envelope("E104","order-v2"),
                     e104,registry),
            evaluate(new Envelope("E105","order-v99"),
                     e105,registry)
        );

        for (int i=0; i<decisions.size(); i++) {
            Decision d = decisions.get(i);
            System.out.println(
                "E10"+(i+1)+": "+d.status()+
                " "+d.violations()
            );
        }
        // E101: ACCEPTED []
        // E102: ACCEPTED []
        // E103: ACCEPTED []
        // E104: QUARANTINED [UNKNOWN_PATH, MISSING_REQUIRED,...]
        // E105: QUARANTINED [UNKNOWN_SCHEMA_VERSION]

        BigDecimal acceptedAmount = BigDecimal.ZERO;
        int accepted=0,quarantined=0;
        for (Decision d : decisions) {
            if (d.status().equals("ACCEPTED")) {
                accepted++;
                acceptedAmount = acceptedAmount.add(
                    d.canonical().totalMinor()
                );
            } else quarantined++;
        }
        System.out.println(
            accepted+"/"+quarantined+
            " acceptedTotal="+acceptedAmount
        );
        // 3/2 acceptedTotal=340000
    }
}
```

### 19.1. Những giới hạn phải ghi nhớ khi đưa Java vào sản xuất

1. `Map` đã mất **duplicate JSON keys** nếu parser im lặng ghi đè. Kiểm raw bytes/parser trước khi tạo Map.
2. Registry trong code là **bản minh họa**; thực tế cần approval, effective periods, signature/version, producer namespace và deprecation policy.
3. `scanObject` giới hạn depth nhưng chưa giới hạn **tổng số node/bytes** hoặc chống chuỗi rất dài; cần resource budgets và backpressure.
4. Code chấp nhận `BigDecimal` hoặc integer types; một parser trả `Double` có thể làm mất precision. Cấu hình parser để dùng số chính xác.
5. Domain v3 cho phép `EA` và `KG` về mặt unit syntax, nhưng còn phải kiểm **sku/unit compatibility** và bảng giá theo unit/effective date.
6. Schema check chỉ kiểm type; email có đúng định dạng, mục đích sử dụng và quyền truy cập hay không là kiểm tra khác. Không xuất email chỉ vì schema hợp lệ.
7. `DEFAULT discount=0` chỉ áp khi **optional field thiếu**. Nếu field hiện diện nhưng `NULL`, validator gắn `NULL_NOT_ALLOWED`.
8. Code kiểm tổng theo công thức demo đơn giản. Production phải dùng chính sách tax, fee, refund, pricing/rounding và authority phù hợp.
9. Không có transaction, database unique key, append-only attempts hoặc raw lineage; worker phân tán cần idempotency và monotonic generation.
10. Một quyết định `ACCEPTED` mới chứng minh **gate đã mô phỏng**, chưa tự cấp quyền phát hành cho mọi consumer.

## 20. Quarantine, audit và xử lý lại sau khi registry thay đổi

Một bản ghi chưa xử lý được phải có reason và raw ref, **không bị xóa** hoặc “được chữa” bằng việc bỏ field lạ.

```text
batch_id, tenant, source, event_id
declared_schema_version, semantic_version
raw_payload_hash, restricted_raw_ref
decision=QUARANTINED
reason_codes=[
  UNKNOWN_PATH:$.customer.contact.national_id,
  UNKNOWN_PATH:$.items[*].quanlity,
  MISSING_REQUIRED:$.items[*].quantity
]
rule_version, policy_version, assessed_at
owner, severity, issue_ticket, next_review_at
```

**Không ghi nguyên giá trị national ID vào log/metric không bảo mật.** Một reason code + path + restricted reference thường đủ để định tuyến người xử lý, còn truy cập payload phải theo RBAC/ABAC và mục đích.

### 20.1. Khi nào replay?

- **Trường mới được phê duyệt:** cập nhật schema/semantic version mới và reader/adapter, đánh giá lại **các event bị ảnh hưởng**.
- **Typos từ producer:** nguồn gửi correction có chứng cứ/identity version mới, hoặc có **migration rule riêng được phê duyệt**; không tự đổi `quanlity` thành `quantity` trên toàn lịch sử.
- **Unknown version v99:** yêu cầu producer xác minh/công bố contract; không đoán dựa trên shape.
- **Reference/unit sai:** sửa mapping effective-time, replay đúng scope, kiểm canonical total.
- **Dữ liệu đã công bố sai:** phải **restate với publication version mới**, không ghi đè audit.

### 20.2. Cách replay không tạo trùng bản ghi

1. Pin source snapshot/raw payload hash và affected event keys.
2. Ghi `replay_plan_id, rule/registry version mới, approval, effective period`.
3. Dry-run so old/new decision và canonical values.
4. Append attempt audit có `run_id` mới, không xóa quyết định cũ.
5. Cập nhật current decision theo **generation/version tăng đơn điệu**, chống retry cũ ghi đè.
6. Upsert fact theo **đúng grain business** với idempotency key.
7. Đối soát raw→accepted/quarantine và accepted→published theo key/currency/amount.
8. Nếu consumer đã dùng publication cũ, phát bản sửa có `supersedes` và xác nhận downstream.

**Không replay toàn bộ hệ thống chỉ vì có một path lạ trong vài event**. Trước tiên xác định affected versions, sources, tenants, paths và consumers.

## 21. Chọn policy theo consumer và mức rủi ro

| Điều kiện | Finance/settlement | Dashboard chỉ đếm đơn |
|---|---|---|
| Unknown schema version | **BLOCK** | **BLOCK/UNKNOWN** cho đến khi có contract |
| Missing `items[*].quantity` | **BLOCK** | Không mặc định cho qua; phụ thuộc metric và data trust |
| Unknown `national_id` trong payload | **BLOCK security review** | Không export; review quyền lưu/retention |
| v2 thêm `promotion.code` đã duyệt | Có thể chấp nhận khi không đổi meaning tiền | Có thể chấp nhận |
| v3 quantity decimal/unit | Cần adapter exact và price/total reconciliation | Có thể chỉ dùng event count nếu source/schema validity đủ |
| Unknown field không nhạy cảm được allowlist | Chỉ theo policy version/approval | Có thể `READY_WITH_LIMITATIONS` |
| Accepted↔fact sai tiền/khóa | Hard BLOCK | Hard BLOCK nếu metric sử dụng field bị sai |
| Thiếu manifest/source coverage | UNKNOWN/NOT_READY | Giới hạn theo policy, không tự coi PASS |
| Quarantine chưa xử lý | Cần nguồn đầy đủ/decision policy | Có thể dùng số liệu tạm có disclosure, expiry |

**READY_WITH_LIMITATIONS không phải cách né hard gate**. Nếu consumer không dùng một field, phải chứng minh bằng **projection/access contract** và không để field vô tình xuất hiện qua export, schema inference hoặc `SELECT *`.

### 21.1. PASS, WARN, BLOCK và UNKNOWN

- **PASS:** schema/version được phê duyệt, nested required/type/domain đạt, semantics/reconciliation đạt, đủ evidence.
- **WARN / REVIEW:** trường mới trong extension policy cho phép, có owner và giới hạn; chưa có nghĩa publication chính thức được phép.
- **BLOCK:** unknown sensitive path, missing critical field, unknown version, sai amount/unit/key, payload identity conflict hoặc quyền không hợp lệ.
- **UNKNOWN:** thiếu schema registry/evidence, manifest chưa chốt, reference không đủ hoặc chưa đo một rule bắt buộc.

Nếu **đã biết hard failure** và còn thiếu chứng cứ, status cuối có thể là **BLOCK**, nhưng vẫn lưu các reason `UNKNOWN_*` để điều tra đầy đủ.

## 22. Runbook thay đổi schema nested trong sản xuất

1. **Nhận thông báo/alert:** dataset, producer, tenant, source build, schema version, path mới và thời điểm bắt đầu.
2. **Đóng băng bằng chứng:** immutable raw ref/hash, manifest, sampling theo source/partition, reference versions.
3. **Phân loại thay đổi:** approved additive, typo, type drift, semantic unit drift, unknown sensitive, unknown version, missing required.
4. **Đánh giá tương thích:** reader/writer matrix, consumer field usage, downstream joins, exports và CDC grain.
5. **Kiểm security:** PII/secret/tenant scope; chỉ log metadata, hạn chế quyền raw.
6. **Đo blast radius:** distinct affected events theo version/path/source, không dùng số occurrences thay event count.
7. **Lấy approval:** data producer + domain/data owner + security khi cần; ghi effective date, rollback plan.
8. **Tạo schema version mới:** không chỉnh sửa descriptor cũ để lịch sử “tự đúng”.
9. **Test parser/validator/normalizer:** missing/null/type, nested arrays, decimal, money, unknown path, unknown version.
10. **Canary/dual-read:** chạy v1/v2/v3 trên cùng snapshot, so canonical keys/values và chi phí xử lý.
11. **Phát hành theo scope:** không cho unknown field vào consumer, đồng bộ policy/projection, duy trì historical readers.
12. **Đối soát và theo dõi:** source→raw, raw→decisions, accepted→fact, amounts, drift và quarantine backlog.
13. **Replay/restatement nếu cần:** versioned, idempotent, approval, consumer notification.
14. **Đóng incident:** lưu case, regression evidence, owner và migration/deprecation timeline.

### 22.1. Khi nào phải dừng ngay?

- Một path chưa nhận diện có khả năng chứa **định danh cá nhân, mật khẩu, token hoặc dữ liệu cấm công bố**.
- Trường quan trọng về key/tiền/đơn vị thay kiểu hoặc nghĩa mà không có adapter.
- Producer khai version không đăng ký/đã bị thu hồi.
- Trong object có duplicate keys, parser khác nhau đọc ra giá trị khác.
- Array elements không đúng structure hoặc validation bỏ qua phần tử lỗi.
- Source snapshot/manifest khác với bản dùng để quyết định.
- Cùng event ID có payload/version conflict.
- Fact đã được publish trước khi schema/semantic reconciliation hoàn tất.

## 23. Bài thực hành có đáp án

### 23.1. Bài tập A — Mới hay không nhận diện?

Schema v1 không có `promotion.code`. Schema v2 đã đăng ký `promotion.code` là optional string. Hai bản ghi có **cùng object `promotion: {code:"WELCOME"}`** nhưng envelope lần lượt khai v1 và v2.

**Yêu cầu:** Trạng thái path theo từng bản ghi? Có nên tự đoán v1 thành v2?

**Đáp án A:** Trong v1, `$.promotion` là **unknown subtree**; trong v2, `$.promotion` và `$.promotion.code` là **registered optional fields**, cần kiểm type/security. **Không** tự đổi version từ payload shape; nếu producer khai sai, phải có correction hoặc migration rule được duyệt.

### 23.2. Bài tập B — Missing, explicit null và zero

Một schema yêu cầu `items[*].quantity` là integer dương. Ba line items lần lượt có `{"quantity":0}`, `{"quantity":null}` và `{"quanlity":2}`.

**Đáp án B:**

- `quantity=0`: field **có mặt đúng JSON type** nhưng **DOMAIN_INVALID_QUANTITY** vì phải lớn hơn 0.
- `quantity=null`: **EXPLICIT_NULL / NULL_NOT_ALLOWED**, không phải missing.
- `quanlity=2`: đồng thời **UNKNOWN_PATH:quanlity** và **MISSING_REQUIRED:quantity**. Không tự đặt quantity=0 và không im lặng sửa typo.

### 23.3. Bài tập C — Nhiều phiên bản trong một batch

Batch B1 có 5 events: E101/v1, E102/v2, E103/v3, E104/v2 lỗi, E105/v99. Không có delivery trùng và manifest expected=5.

**Yêu cầu:** Receipt coverage, accepted/quarantine count và tổng accepted theo ví dụ.

**Đáp án C:** Receipt coverage **5/5 = 100%**. **3 accepted** (E101,E102,E103) và **2 quarantined** (E104,E105). Tổng accepted `100000+120000+120000=340000` VND. Việc receipt đủ không biến 2 event lỗi thành dữ liệu đã sẵn sàng sử dụng.

### 23.4. Bài tập D — Giá trị có đơn vị khác nhau

v1 có `quantity=2`, unit mặc định EA; v3 có `quantity="1.50"` và `unit_code="KG"`.

**Yêu cầu:** Có được cộng quantity thành 3.50 để báo “tổng sản phẩm bán” không? Khi nào cộng được tiền?

**Đáp án D:** **Không cộng 2 EA với 1.50 KG** khi chưa có định nghĩa chuyển đổi và cùng metric. Có thể tính tiền từng line bằng `quantity × unit_price_minor_per_unit − discount_minor` rồi cộng **trong cùng currency và semantic contract**, sau khi kiểm rounding, promotion và source truth.

### 23.5. Bài tập E — Tỷ lệ field lạ đúng mẫu số

Trong 200 events v2, 10 events có trường lạ `$.customer.extra`; một trong 10 events còn có thêm hai unknown paths khác. Có tất cả 12 unknown path appearances nếu mỗi path xuất hiện một lần trong ví dụ.

**Yêu cầu:** Tỷ lệ **event bị ảnh hưởng** và số path appearances?

**Đáp án E:** Affected-event rate là **10/200=5%**. Path appearances là **12**, không phải 12 events. Nếu metric theo distinct paths thì phải đếm riêng **số tên path khác nhau**, không lấy occurrences. Một record có thể chứa nhiều lỗi.

### 23.6. Bài tập F — JSONB không phát hiện duplicate keys gốc

Nguồn gửi raw bytes:

```json
{"event_id":"E9","quantity":2,"quantity":200}
```

Sau khi chuyển sang JSONB, truy vấn chỉ thấy một trường `quantity`.

**Đáp án F:** Không thể suy raw không có duplicate key từ JSONB. Phải dùng **raw parser có kiểm duplicate-key policy** và giữ immutable raw bytes/hash để forensic audit. Với key ảnh hưởng tiền/số lượng, sự mơ hồ này là **BLOCK_RAW_INTEGRITY**, không chọn giá trị tùy ý.

### 23.7. Bài tập G — Adapter v3 bị làm tròn sai

Nguồn v3 có `quantity="1.50" KG`, `unit_price_minor=80000`, discount 0. Một adapter ép quantity thành integer 1.

**Yêu cầu:** Kết quả đúng, sai và chênh lệch?

**Đáp án G:** Kết quả đúng **1.50×80000=120000 VND**; adapter sai ghi **1×80000=80000 VND**, thiếu **40.000 VND**. Phải dùng `BigDecimal` và đơn vị có version; kiểm total theo event trước publish.

### 23.8. Bài tập H — Optional khác nullable

v2 khai `discount_minor` optional nhưng **non-nullable**. Hai line:

```json
{"sku":"P1","quantity":1,"unit_price_minor":100000}
```

```json
{"sku":"P2","quantity":1,"unit_price_minor":100000,
 "discount_minor":null}
```

**Đáp án H:** Line đầu **có thể default discount=0** theo policy vì field **không có mặt**. Line hai có field nhưng explicit NULL, vi phạm `NULL_NOT_ALLOWED`; không dùng `COALESCE(null,0)` để che. Nếu nghiệp vụ thực sự muốn NULL mang nghĩa no discount, cần đổi semantic/schema contract và test/version.

### 23.9. Bài tập I — Field mới chứa PII

Một producer hợp lệ thêm `customer.contact.national_id`. Dashboard không dùng trường này nhưng một ETL đang `SELECT *` và export JSON nguyên bản.

**Yêu cầu:** Có thể gắn `IGNORE_UNKNOWN_FIELD` rồi tiếp tục publish không?

**Đáp án I:** **Không.** Unknown path có nguy cơ PII, cần **security classification, quyền lưu/retention, explicit output projection, kiểm mọi export** và phê duyệt schema/version. Có thể lưu raw hạn chế theo contract; không xuất field lạ cho consumer, không log giá trị. `SELECT *` là điểm rò rỉ dù dashboard chỉ hiển thị count.

### 23.10. Bài tập J — Lập kế hoạch rollout v3

Nguồn muốn đưa v3 có quantity decimal-string + unit_code, trong khi 70% producer vẫn gửi v1 và 30% đã gửi v2.

**Yêu cầu:** Đề xuất ít nhất tám bước triển khai để không làm hỏng dữ liệu lịch sử và báo cáo.

**Đáp án J tham khảo:**

1. Phê duyệt v3 schema và **semantic unit version** riêng; ghi effective date.
2. Thống kê inventory producer/readers và fields đã dùng bởi consumer.
3. Đăng ký per-version paths, nullability, enum, units và numeric limits.
4. Giữ v1/v2 validators trong thời gian source hỗn hợp/historical replay.
5. Route bằng envelope schema ID đáng tin, không suy version từ payload.
6. Xây canonical adapter với quantity decimal + unit_code và provenance.
7. Kiểm raw parser duplicate keys, recursion/array size và security.
8. Shadow-run v1/v2/v3 trên cùng snapshot, đo drift theo version/cohort.
9. So derived line amount với source/ledger theo key+currency; kiểm rounding.
10. Canary theo tenant/producer build và giới hạn ảnh hưởng.
11. Thực thi allowlisted projection, không auto-export unknown fields.
12. Theo dõi unknown version/path rate, invalid array, quarantine backlog.
13. Nếu phải backfill, replay có run/version/generation và audit; không ghi đè kết quả cũ.
14. Khi deprecate v1, vẫn bảo toàn historical reader đến hạn retention.

### 23.11. Bài tập K — Bản ghi không nhận diện phiên bản

E105 khai `order-v99`, payload trông hoàn toàn giống v1. Producer đề xuất “tạm dùng validator v1 rồi đo sau”.

**Đáp án K:** **BLOCK/QUARANTINE UNKNOWN_SCHEMA_VERSION**. Hình dạng giống không chứng minh cùng ý nghĩa tiền, status, đơn vị, security hay source policy. Cần contract/approval hoặc producer correction với identity/version evidence. Nếu triển khai adapter tương thích mới, phải version hóa, thử hồi quy và chỉ replay affected keys có phê duyệt.

## 24. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Đoán schema version từ kiểu `quantity` | Che producer gửi sai version | Trust-but-verify envelope/schema registry |
| Mặc định mọi field mới đều lỗi | Chặn thay đổi tùy chọn hợp lệ | Compatibility policy per version |
| Mặc định mọi field lạ được bỏ | Mất typo, rò PII, dữ liệu sai | Unknown-path inventory + risk gate |
| Chỉ kiểm field name cuối | Nhầm `customer.id` và `item.id` | Full nested paths |
| Chỉ kiểm root object | Mất lỗi ở arrays/nested objects | Traversal theo từng phần tử |
| `jsonb_typeof=number` ⇒ integer | Nhận `1.25` sai domain | Numeric scale/range rule |
| Dùng `COALESCE(NULL,0)` cho mọi optional | Che missing/explicit null | Versioned default policy |
| Cast v3 `"1.50"` thành integer | Sai số lượng và tiền | `BigDecimal` + unit |
| Đếm path occurrences thành record lỗi | Metric méo | `COUNT(DISTINCT event_id)` |
| Coi v99 như v1 vì shape giống | Sai semantics/security | Unknown-version hard gate |
| Quên data classification field mới | Export email/national ID | RBAC, projection, redaction |
| Dùng `SELECT *` sau schema expansion | Field lạ lọt downstream | Explicit allowlist |
| Không giới hạn depth/array/size | Resource exhaustion và parser abuse | Bounded walker và payload budgets |
| Xóa raw khi quarantine | Không thể điều tra/replay | Immutable raw + restricted ref |
| Sửa trực tiếp schema v1 đã ban hành | Không tái hiện quyết định cũ | New immutable schema version |
| Dừng toàn hệ khi một path thêm hợp lệ | Mất tính sẵn sàng vô ích | Approved additive change + canary |
| Chỉ báo một tỷ lệ schema PASS chung | Che lỗi version hiếm/rủi ro cao | Per-version/risk metrics |
| Accepted=3/5 mà gọi nguồn thiếu 2 | Nhầm error với missing source | Manifest→raw→decision reconciliation |
| Replay không có idempotency/version | Nhân fact, đảo quyết định | Attempt history + monotonic generation |
| Lấy parser success làm accuracy proof | Giá/đơn vị có thể sai | Business invariant + source truth |

## 25. Ghi nhớ

**Xử lý trường mới, trường không nhận diện và nhiều phiên bản** là bài toán kết hợp **schema evolution, dữ liệu phân cấp, ngữ nghĩa và quyền sử dụng**. Với mỗi bản ghi cần biết **producer/schema version được xác minh**, duyệt **đúng nested path và từng array element**, phân biệt **missing/explicit null/type mismatch/unknown field/unknown version**, kiểm domain và chuẩn hóa theo **semantic adapter có version**. Field mới được phê duyệt có thể tương thích; field lạ chưa rõ không được tự mang vào fact hoặc API, nhất là khi có rủi ro bảo mật. Lưu immutable raw, field provenance, reason codes và versioned decisions; theo dõi chỉ số **theo version, path, source và consumer**, không chỉ một điểm schema chung. Dữ liệu chỉ sẵn sàng khi **receipt đủ bằng chứng, validation đúng version, canonical values đúng đơn vị, accepted↔published đối soát chính xác và quyền công bố đã được phê duyệt**, với khả năng replay/restatement có kiểm toán.
