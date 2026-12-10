# Kiểm thử lỗi cấu trúc và thay đổi phiên bản dữ liệu

Một hệ thống nhận sự kiện đơn hàng dưới dạng JSON. Phiên bản 1.0 lưu tiền ở trường `amountVnd`, phiên bản 1.1 thêm một thuộc tính nguồn phát sinh, còn phiên bản 2.0 chuyển số tiền sang `money.amount` và mã khách hàng sang `customer.id`. Dữ liệu của cả ba phiên bản có thể **đúng cú pháp JSON**, nhưng một consumer chỉ hiểu V1 có thể đọc nhầm hoặc đánh mất dữ liệu từ V2. Ngược lại, một schema mới yêu cầu quá nhiều trường cũng có thể từ chối những bản V1 cũ đang hợp lệ.

Bài **“Kiểm thử lỗi cấu trúc và thay đổi phiên bản dữ liệu”** thuộc chương **Kiểm thử chất lượng** trong module **DATA_QUALITY**. Trọng tâm là thiết kế kiểm thử có thể chứng minh **dữ liệu sai bị phát hiện đúng lý do; dữ liệu đúng được chấp nhận; thay đổi contract được phân loại đúng mức tương thích; và pipeline vẫn xử lý an toàn khi có nhiều producer/consumer ở các phiên bản khác nhau**.

Khác với test “parse JSON thành công”, bài thực hành kiểm từ **bytes → cú pháp → version routing → root/field/array type → ràng buộc nghiệp vụ → đối soát số tiền → canonical mapping → quality gate → giám sát sau phát hành**. Ví dụ xuyên suốt gồm **14 raw events**, trong đó **13 parse thành công**, **12 dùng schema version đang hỗ trợ**, **6 PASS**, **6 FAIL contract**, **1 UNSUPPORTED_VERSION** và **1 PARSE_ERROR**. Có kịch bản SQL PostgreSQL và chương trình Java 17 để đối chiếu cùng bộ dữ liệu.

Theo phạm vi **DATA_QUALITY**, đánh giá chất lượng cần xem **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm định dạng. Một bộ kiểm thử chất lượng tốt phải đồng thời đo **độ nhạy phát hiện lỗi, khả năng tránh false rejection, độ phủ rule, tương thích version và độ tin cậy khi phục hồi/backfill**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **syntax test, structural/schema test, domain/semantic test, cross-field test, referential test, migration test** và **compatibility test**.
2. Lập hợp đồng kiểm soát phiên bản: **writer schema, reader schema, canonical schema, version dispatch** và trạng thái **unsupported**.
3. Phân loại thay đổi **additive/optional, required, rename, type change, enum extension, representation change, nesting, cardinality và semantic change**; tránh gọi mọi thay đổi thêm trường là an toàn.
4. Giải thích **backward/forward/full compatibility** dựa trên **người đọc thực tế**, không chỉ tên phiên bản.
5. Xây ma trận thử **old writer → new reader** và **new writer → old reader**, gồm reader nghiêm ngặt hoặc bỏ qua trường lạ.
6. Kiểm **missing, JSON null, SQL NULL, empty array, wrong type, numeric precision, timezone, duplicate object keys** và giới hạn đầu vào.
7. Thiết kế bộ test positive/negative/boundary/mutation theo **rule ID và đường dẫn lỗi**, tránh test chỉ xem “HTTP 400 hay không”.
8. Kiểm **nested arrays** và các ràng buộc `qty>0`, `unitPrice>=0`, `sum(lines)=total`, không ép string thành số khi chưa có normalization policy.
9. Xây fixture xuyên suốt 14 raw events, tính đúng **parse coverage, supported-version share, contract-pass rate và end-to-end publish rate**.
10. Viết truy vấn PostgreSQL lưu raw TEXT, parse an toàn, duyệt mảng đúng type, phát hiện vi phạm và tính KPI theo grain.
11. Viết Java 17 (Jackson) để kiểm version-dispatch và tạo kết quả có rule code ổn định, so sánh với SQL.
12. Kiểm **canonical migration V1/V1.1/V2** để output giữ cùng đơn vị tiền, metadata lineage và semantics.
13. Nhận diện **duplicate event ID, redelivery, correction version, out-of-order/late data** và ảnh hưởng tới kết quả kiểm.
14. Thiết kế **CI/contract gate, consumer-driven contract tests, canary/shadow mode, rollback và revalidation lịch sử**.
15. Theo dõi KPI chất lượng riêng với **validation coverage** và phân tầng theo schema/producer/tenant/cohort.
16. Làm bài tập có lời giải và checklist áp dụng trong dự án SQL/Java thực.

## 2. Sáu lớp kiểm thử không thể thay thế cho nhau

| Lớp | Câu hỏi kiểm thử | Ví dụ lỗi | Kết quả kỳ vọng |
|---|---|---|---|
| **Parse/encoding** | Raw có phải JSON đúng cú pháp/encoding? | Thiếu `}`, UTF-8 lỗi | PARSE_ERROR |
| **Version routing** | Schema này có được reader hỗ trợ? | `schemaVersion=3.0` chưa đăng ký | UNSUPPORTED_VERSION, không ép sang V2 |
| **Structure/type** | Root, object, arrays và field đúng hình dạng? | `items={}`, `amountVnd="100000"` | Contract FAIL tại path |
| **Domain** | Giá trị đúng enum/range/format? | `qty=0`, `status=CANCELLED` ở V1.1 | Contract FAIL |
| **Cross-field** | Các trường nhất quán theo công thức? | Tổng khác \(\sum qty\times price\) | TOTAL_MISMATCH khi đủ tiền đề |
| **Reference/source truth** | Có đúng theo master/ledger/as-of? | SKU không có trong catalog | Reference FAIL/UNKNOWN theo nguồn |

**Accuracy không được suy ra từ schema pass.** Một giá trị giá bán 120.000 VND có thể đúng kiểu, không âm và tổng số học khớp, nhưng vẫn sai so với hóa đơn đã phát hành. Muốn đánh accuracy thực sự phải dùng nguồn thẩm quyền đúng thời điểm.

### 2.1. Test dữ liệu khác test phần mềm thuần túy

Một test hợp đồng cần mô tả ít nhất:

~~~text
case_id
input_bytes_or_fixture_ref
writer_schema_version
consumer_reader_version
expected_parse_outcome
expected_contract_outcome
expected_primary_rule_id
expected_json_path
expected_canonical_fields_if_pass
expected_publish_decision
validation_policy_version
~~~

Nếu chỉ assert “đã nhận HTTP 200” thì dữ liệu sai cấu trúc vẫn có thể lọt vào pipeline. Nếu chỉ assert “có exception” thì validator có thể reject cả dữ liệu hợp lệ; kiểm thử cần có **positive controls và negative controls**.

## 3. Hiểu tương thích theo writer và reader

**Writer** là producer ghi dữ liệu theo một schema cụ thể. **Reader** là consumer/validator đọc dữ liệu. **Compatibility** là thuộc tính của **cặp writer–reader, cấu hình parser và hợp đồng ngữ nghĩa**, không phải một nhãn tốt/xấu độc lập.

| Thuật ngữ | Câu hỏi thực tế | Ví dụ |
|---|---|---|
| **Backward compatible reader** | Reader mới có đọc được dữ liệu writer cũ? | R1.1 đọc payload W1 khi `sourceChannel` là optional |
| **Forward compatible reader** | Reader cũ có đọc được dữ liệu writer mới? | R1 đọc W1.1 nếu bỏ qua extra field và chấp nhận version marker |
| **Full** | Cả hai hướng trên đúng | Additive optional field + reader tolerant + semantics giữ nguyên |
| **Breaking** | Một consumer trong phạm vi cần hỗ trợ không đọc/diễn giải đúng | `amountVnd` đổi thành `money.amount` |
| **Transitive** | Tương thích với **toàn bộ** version còn được hỗ trợ, không chỉ phiên bản gần nhất | R3 kiểm cả W1, W1.1, W2 |

Một thay đổi “không breaking” theo JSON Schema **chưa chắc an toàn trong runtime**: có consumer strict reject unknown properties, consumer luôn so `schemaVersion=="1.0"`, consumer deserialize vào DTO không chấp nhận field mới hoặc consumer diễn giải sai giá trị mặc định.

### 3.1. Những thay đổi thường gặp

| Thay đổi | Có thể tương thích khi nào? | Khi nào breaking? |
|---|---|---|
| Thêm optional `sourceChannel` | Reader cũ ignore extras; reader mới không require | Strict unknown-fields hoặc reader mới ép thành required |
| Thêm required field | Reader mới có fallback hợp lệ cho historical data; hoặc migration | Reader mới reject W1 thiếu field |
| Đổi `amountVnd` từ number sang string | Có adapter/canonicalizer được duyệt, precision bảo toàn | Validator cũ yêu cầu JSON number |
| Đổi `customerId` sang `customer.id` | Reader hỗ trợ song song/adapter | Reader cũ chỉ truy `customerId` |
| `items` sang `lines` | Version dispatcher và mapping rõ | Reader cũ thấy missing array |
| Đổi `unitPriceVnd` sang object amount/currency | Dual read + unit mapping | Reader cũ cast object thành số |
| Thêm enum `CANCELLED` | Reader cũ có unknown-safe fallback **được contract cho phép** | Exhaustive switch/closed enum không biết giá trị |
| Nới nullable | Reader không phụ thuộc nonnull và policy chấp nhận | Null làm crash hoặc mất required truth |
| Đổi timezone/đơn vị tiền | Conversion/version+as-of được chứng minh | Hai bên cùng type string/number nhưng khác nghĩa |
| Đổi ý nghĩa trường mà không đổi schema | **Không thể coi an toàn** chỉ vì cùng type | Semantic drift khó phát hiện nhất |

**Không kết luận “schema có dạng JSON nên tự forward-compatible”.** Mỗi cặp consumer cần contract test thực tế, kể cả default values, unknown fields và cách diễn giải enum.

## 4. Contract của bộ ví dụ: V1, V1.1 và V2

Bộ demo dùng sự kiện đơn hàng `ORDER_EVENT`, source `SALES_API`, tenant `T1`. Mỗi raw record có một **receipt_id riêng** (`r01`–`r14`), khác với **eventId** trong payload. Khi mọi rule PASS, cả ba schema được chuyển sang một **canonical order event** thống nhất.

### 4.1. V1.0: dữ liệu dạng phẳng

~~~json
{
  "eventId": "EVT-001",
  "schemaVersion": "1.0",
  "orderId": "ORD-001",
  "customerId": "C001",
  "items": [
    {"sku": "A", "qty": 2, "unitPriceVnd": 50000}
  ],
  "amountVnd": 100000,
  "eventAt": "2026-12-09T09:00:00+07:00",
  "status": "CREATED"
}
~~~

Contract V1:

- Root là object; các field `eventId, schemaVersion, orderId, customerId, items, amountVnd, eventAt, status` **required và non-null**.
- `eventId` theo `^EVT-[0-9]{3}$`; `orderId` theo `^ORD-[0-9]{3}$`; `customerId` là nonblank string.
- `items` là array có **ít nhất một phần tử**; mỗi phần tử là object có `sku` nonblank, `qty` là JSON number nguyên dương, `unitPriceVnd` là JSON number nguyên không âm.
- `amountVnd` là JSON number nguyên không âm; **không cho phép chuỗi số**.
- `amountVnd = SUM(items[*].qty × items[*].unitPriceVnd)`, tính theo VND chính xác khi đủ tiền đề.
- `eventAt` là datetime ISO có timezone offset dạng giây nguyên trong demo.
- `status` chỉ chấp nhận `CREATED` hoặc `PAID`.
- Extra fields: V1 reader **tolerant** có thể bỏ qua thuộc tính không biết; reader strict có thể reject. Chế độ nào được chọn phải ghi rõ.

### 4.2. V1.1: chỉ thêm optional field

~~~json
{
  "eventId": "EVT-005",
  "schemaVersion": "1.1",
  "orderId": "ORD-005",
  "customerId": "C005",
  "items": [
    {"sku": "C", "qty": 1, "unitPriceVnd": 80000}
  ],
  "amountVnd": 80000,
  "eventAt": "2026-12-09T09:04:00+07:00",
  "status": "PAID",
  "sourceChannel": "WEB"
}
~~~

V1.1 **giữ nguyên mọi field bắt buộc V1 và ý nghĩa tiền VND**, thêm `sourceChannel` **optional** với enum `WEB|APP` khi hiện diện. V1.1 **không** thêm enum status `CANCELLED`; giá trị đó chỉ có trong V2. V1 reader tolerant với marker version 1.x có thể đọc W1.1; V1 reader strict kiểm version đúng bằng `"1.0"` thì **không** tương thích dù field mới là optional.

### 4.3. V2.0: thay đổi cấu trúc rõ ràng

~~~json
{
  "eventId": "EVT-009",
  "schemaVersion": "2.0",
  "orderId": "ORD-009",
  "customer": {"id": "C009"},
  "lines": [
    {
      "sku": "E",
      "quantity": 3,
      "unitPrice": {"amount": 40000, "currency": "VND"}
    }
  ],
  "money": {"amount": 120000, "currency": "VND"},
  "eventAt": "2026-12-09T09:08:00+07:00",
  "status": "CREATED"
}
~~~

V2 bắt buộc `customer` object chứa `id`, `lines` array có ít nhất một line, mỗi line chứa `quantity` positive integer và `unitPrice` object có `amount` nonnegative integer cùng `currency="VND"`. Root `money` cũng có `amount` nonnegative integer/`currency="VND"`. V2 mở rộng status `CREATED|PAID|CANCELLED`, optional `sourceChannel` như V1.1. Phép tổng so:

\[
\mathrm{money.amount}=
\sum_{\ell\in\mathrm{lines}}
\ell.\mathrm{quantity}\times\ell.\mathrm{unitPrice.amount}.
\]

**V2 không trực tiếp tương thích với V1/V1.1 DTO** nếu thiếu adapter: rename, đổi nesting và enum đều có thể breaking. Dữ liệu V1/V1.1 phải được **dispatch theo version**, rồi chuyển sang canonical contract, không tự cast root `money` như root `amountVnd`.

### 4.4. Canonical representation và nguồn gốc

Sau validation, một canonical event có thể mang:

~~~text
source_receipt_id
event_id
writer_schema_version
reader_policy_version
order_id
customer_id
status
amount_vnd
currency_code=VND
item_count
computed_item_total_vnd
event_at
source_channel_optional
canonical_mapping_version
raw_payload_hash
validation_run_id
~~~

Canonicalization cần giữ **đúng số học, đơn vị, thời điểm, sự kiện gốc và version**. Nếu đổi đơn vị từ đồng sang nghìn đồng, số học vẫn có thể “đúng type number” nhưng **accuracy sai gấp 1.000 lần**. Đó là lỗi semantic change mà schema type checker không tự phát hiện.

## 5. Ma trận reader/writer phải là một phần của bài test

Bảng này mô tả **payload hợp lệ đúng contract writer** (không phải các negative fixture ở phần sau):

| Consumer/reader | W1.0 | W1.1 | W2.0 | Điều kiện |
|---|---|---|---|---|
| **R1 tolerant** | PASS | PASS có điều kiện | FAIL | Bỏ extras, cho phép marker 1.x; V2 thay cấu trúc |
| **R1 strict** | PASS | FAIL nếu version/extra bị cấm | FAIL | Exact version, closed schema |
| **R1.1 multi-reader** | PASS | PASS | FAIL | Dispatch 1.0/1.1, optional channel |
| **R2-only** | FAIL | FAIL | PASS | Chỉ hiểu V2 nested |
| **R-multi + canonical adapter** | PASS | PASS | PASS | Có parser/validator/adapter riêng cho từng version |

**R-multi không phải mặc nhiên FULL compatibility của schema:** nó là một **chiến lược runtime nâng cấp** có adapter. Nếu producer gửi dữ liệu phiên bản 3.0 chưa định nghĩa, R-multi phải **UNSUPPORTED_VERSION**, không đoán nó tương đương V2.

### 5.1. Hai loại thay đổi cần đặc biệt cảnh giác

**Thay đổi cú pháp nhưng giữ ý nghĩa:** đổi `amountVnd` → `money.amount`, unit VND không đổi. Adapter có thể bảo toàn số học nếu test mapping đầy đủ.

**Thay đổi ý nghĩa nhưng giữ cú pháp:** giữ field `amount` là number nhưng đổi từ VND sang “nghìn VND”, đổi timezone mặc định hoặc thay định nghĩa `PAID` thành “đã tạo yêu cầu thanh toán”. Kiểm structure có thể vẫn PASS; phải có **semantic contract tests/known-value golden cases** và version hóa rõ.

## 6. Test strategy: từ ví dụ hợp lệ đến lỗi có chủ đích

Một test suite tốt có **positive fixtures**, **negative fixtures**, **boundary values**, **mutation/property-based tests** và **historical replay fixtures**.

| Nhóm | Input | Assertion |
|---|---|---|
| Positive | V1 đủ fields, số tiền khớp | PASS, canonical amount đúng |
| Positive optional | V1.1 có và không có sourceChannel | Cả hai PASS |
| Positive breaking | V2 nested hợp lệ | PASS qua V2 adapter |
| Syntax negative | Raw thiếu ngoặc | PARSE_ERROR, không chạy child rules |
| Unsupported version | `schemaVersion=3.0` | UNSUPPORTED_VERSION, không đoán schema |
| Missing/null | `customerId` absent hoặc JSON null | Required-field FAIL, path chính xác |
| Wrong type | `amountVnd="100000"` | AMOUNT_TYPE_FAIL, không coercion |
| Wrong shape | `items={}` hoặc `lines=null` | ARRAY_REQUIRED, child NOT_EVALUATED |
| Cardinality | `items=[]` | ITEMS_EMPTY, không sum(empty) thành PASS |
| Range | `quantity=0`, `unitPrice=-1` | Domain FAIL |
| Enum | `CANCELLED` trên V1.1 | STATUS_ENUM_FAIL |
| Time | `eventAt` không timezone | EVENT_AT_INVALID |
| Precision | Decimal/huge numeric | Từ chối hoặc xử lý theo contract, không double |
| Cross-field | Tổng lệch 1 VND | TOTAL_MISMATCH |
| Uniqueness | Cùng event ID nhưng payload khác | CONFLICT theo scoped identity |
| Mixed versions | Các events V1/V1.1/V2 cùng một batch | Route đúng, không dùng latest schema cho tất cả |

### 6.1. Dependency graph ngăn cascade lỗi

~~~mermaid
flowchart TD
  A["Raw bytes + receipt ID"] --> B{"Parse JSON được?"}
  B -- "Không" --> C["PARSE_ERROR; child NOT_EVALUATED"]
  B -- "Có" --> D{"Root object và schemaVersion được nhận diện?"}
  D -- "Không" --> E["ROOT/UNSUPPORTED_VERSION"]
  D -- "Có" --> F["Chọn validator đúng V1/V1.1/V2"]
  F --> G["Required fields + nested shape/type"]
  G --> H{"Mọi tiền đề số học hợp lệ?"}
  H -- "Không" --> I["TOTAL_CHECK=NOT_EVALUATED"]
  H -- "Có" --> J["SUM(line amount) == declared amount"]
  I --> K["Rule results + coverage + gate"]
  J --> K
  E --> K
  C --> K
  K --> L["Canonical mapping chỉ cho PASS"]
~~~

Không tạo `TOTAL_MISMATCH` từ một amount là string hoặc một mảng items sai kiểu. Tại đó đã có **kiểu/shape FAIL**, còn total rule **NOT_EVALUATED**. Giảm false findings giúp các báo cáo chất lượng/điều tra đáng tin hơn.

## 7. Bộ dữ liệu cố định: 14 raw events

Mỗi row có `receipt_id`, `raw_payload` và expected outcome. **Receipt_id là khóa nhận raw**, không phải business eventId; dữ liệu demo không cố tình trùng business eventId. Các phiên bản là **writer schema version** nằm trong payload, được reader dispatch đúng contract.

| Receipt | Version | Biến thể nổi bật | Expected outcome |
|---|---|---|---|
| **r01** | 1.0 | V1 chuẩn, 2 × 50.000 = 100.000 | **PASS** |
| **r02** | 1.0 | `amountVnd="100000"` là string | **FAIL_AMOUNT_TYPE** |
| **r03** | 1.0 | `items=[]` | **FAIL_ITEMS_EMPTY** |
| **r04** | 1.0 | V1 chuẩn, 1 × 200.000 | **PASS** |
| **r05** | 1.1 | Optional `sourceChannel="WEB"` | **PASS** |
| **r06** | 1.1 | Omit optional sourceChannel | **PASS** |
| **r07** | 1.1 | `status="CANCELLED"` chỉ có ở V2 | **FAIL_STATUS_ENUM** |
| **r08** | 1.1 | `eventAt` thiếu timezone offset | **FAIL_EVENT_AT** |
| **r09** | 2.0 | V2 nested money, 3 × 40.000 | **PASS** |
| **r10** | 2.0 | `money.amount="120000"` string | **FAIL_MONEY_AMOUNT_TYPE** |
| **r11** | 2.0 | V2 hợp lệ, 1 × 90.000 | **PASS** |
| **r12** | 2.0 | `lines[0].quantity=0` | **FAIL_LINE_QUANTITY** |
| **r13** | **3.0** | Version chưa hỗ trợ, payload giống V2 | **UNSUPPORTED_VERSION** |
| **r14** | Không đọc được | Raw JSON thiếu phần kết | **PARSE_ERROR** |

Mỗi invalid fixture chỉ gây **một lỗi chủ đạo**, để dễ kiểm kết quả và tránh nhiễu do nhiều rule cùng FAIL. Điều này **không có nghĩa** hệ thống thực mỗi document chỉ có một lỗi.

### 7.1. Tổng hợp đúng tập dữ liệu

| Nhóm | Số lượng |
|---|---:|
| Raw arrivals | **14** |
| Parse JSON thành công | **13** |
| Parse error | **1** |
| Parsed nhưng unsupported version | **1** |
| Documents có supported writer version | **12** |
| Supported documents PASS | **6** |
| Supported documents có contract FAIL | **6** |
| Ready-to-publish theo hard gate demo | **6** |

\[
\mathrm{parseSuccessRate}=\frac{13}{14}\times100
=\boxed{92{,}86\%}.
\]

\[
\mathrm{supportedAmongParsed}=\frac{12}{13}\times100
\approx\boxed{92{,}31\%}.
\]

\[
\mathrm{contractPassGivenSupported}=\frac6{12}
=\boxed{50\%}.
\]

\[
\mathrm{endToEndPublishReady}=\frac6{14}\times100
\approx\boxed{42{,}86\%}.
\]

**Mẫu số khác nhau, mục đích khác nhau.** Nếu chỉ báo 50% hoặc 92,31% mà không kèm raw/publish coverage, người xem có thể bỏ qua `UNSUPPORTED_VERSION` và `PARSE_ERROR` đang bị chặn. Trong production, **ready-to-publish còn phụ thuộc reference, dedup, approval và source close**; số 6/14 chỉ phản ánh gates được định nghĩa trong bài.


## 8. PostgreSQL: lưu raw và tạo sáu positive fixtures

Các ví dụ dùng PostgreSQL và **TEMP TABLE** trong **một session**, không tác động production. Raw phải được lưu dưới dạng `TEXT` trước khi parse để không làm mất một sự kiện malformed hoặc làm lỗi cả lần nhập.

~~~sql
CREATE TEMP TABLE dq_contract_raw (
    receipt_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL DEFAULT 'SALES_API',
    tenant_id TEXT NOT NULL DEFAULT 'T1',
    raw_payload TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
      DEFAULT TIMESTAMPTZ '2026-12-10 08:00:00+07'
);
~~~

### 8.1. Sáu sự kiện có chủ đích PASS

Các literal JSON dùng PostgreSQL dollar-quoted string; khoảng trắng giữa delimiter và dấu mở object **không làm thay đổi ý nghĩa JSON**.

~~~sql
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
VALUES
(
 'r01',
 $j$ {
   "eventId":"EVT-001","schemaVersion":"1.0",
   "orderId":"ORD-001","customerId":"C001",
   "items":[
     {"sku":"A","qty":2,"unitPriceVnd":50000}
   ],
   "amountVnd":100000,
   "eventAt":"2026-12-09T09:00:00+07:00",
   "status":"CREATED"
 }$j$
),
(
 'r04',
 $j$ {
   "eventId":"EVT-004","schemaVersion":"1.0",
   "orderId":"ORD-004","customerId":"C004",
   "items":[
     {"sku":"B","qty":1,"unitPriceVnd":200000}
   ],
   "amountVnd":200000,
   "eventAt":"2026-12-09T09:03:00+07:00",
   "status":"PAID"
 }$j$
),
(
 'r05',
 $j$ {
   "eventId":"EVT-005","schemaVersion":"1.1",
   "orderId":"ORD-005","customerId":"C005",
   "items":[
     {"sku":"C","qty":1,"unitPriceVnd":80000}
   ],
   "amountVnd":80000,
   "eventAt":"2026-12-09T09:04:00+07:00",
   "status":"PAID","sourceChannel":"WEB"
 }$j$
),
(
 'r06',
 $j$ {
   "eventId":"EVT-006","schemaVersion":"1.1",
   "orderId":"ORD-006","customerId":"C006",
   "items":[
     {"sku":"D","qty":2,"unitPriceVnd":60000}
   ],
   "amountVnd":120000,
   "eventAt":"2026-12-09T09:05:00+07:00",
   "status":"CREATED"
 }$j$
),
(
 'r09',
 $j$ {
   "eventId":"EVT-009","schemaVersion":"2.0",
   "orderId":"ORD-009","customer":{"id":"C009"},
   "lines":[
      {"sku":"E","quantity":3,
       "unitPrice":{"amount":40000,"currency":"VND"}}
   ],
   "money":{"amount":120000,"currency":"VND"},
   "eventAt":"2026-12-09T09:08:00+07:00",
   "status":"CREATED"
 }$j$
),
(
 'r11',
 $j$ {
   "eventId":"EVT-011","schemaVersion":"2.0",
   "orderId":"ORD-011","customer":{"id":"C011"},
   "lines":[
      {"sku":"F","quantity":1,
       "unitPrice":{"amount":90000,"currency":"VND"}}
   ],
   "money":{"amount":90000,"currency":"VND"},
   "eventAt":"2026-12-09T09:10:00+07:00",
   "status":"PAID","sourceChannel":"APP"
 }$j$
);
~~~

V1, V1.1 và V2 có **hai positive seeds mỗi phiên bản**. Cần giữ bytes/schema version/expected outcome của fixture trong kiểm thử tự động; việc dùng JSONB để sinh bản lỗi ở bước sau chỉ là kỹ thuật tạo **test mutations**, không được dùng để tự sửa raw nguồn thật.


### 8.2. Sáu negative fixtures với mutation đúng một trường

Giữ một positive seed và thay một node giúp kiểm khả năng phát hiện lỗi mà không phải đoán xem **lỗi nào trong nhiều lỗi đã khiến validator reject**.

~~~sql
-- V1: amountVnd từ number sang string.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r02',
       jsonb_set(
         raw_payload::jsonb,
         '{amountVnd}',
         to_jsonb('100000'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r01';

-- V1: items array rỗng, phải FAIL minItems.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r03',
       jsonb_set(
         raw_payload::jsonb,
         '{items}',
         '[]'::jsonb
       )::text
FROM dq_contract_raw WHERE receipt_id='r01';

-- V1.1: CANCELLED chưa nằm trong enum version 1.x.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r07',
       jsonb_set(
         raw_payload::jsonb,
         '{status}',
         to_jsonb('CANCELLED'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r05';

-- V1.1: eventAt thiếu timezone offset.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r08',
       jsonb_set(
         raw_payload::jsonb,
         '{eventAt}',
         to_jsonb('2026-12-09T09:07:00'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r06';

-- V2: money.amount có JSON type string.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r10',
       jsonb_set(
         raw_payload::jsonb,
         '{money,amount}',
         to_jsonb('120000'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r09';

-- V2: line quantity=0, không thỏa positive integer.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r12',
       jsonb_set(
         raw_payload::jsonb,
         '{lines,0,quantity}',
         '0'::jsonb
       )::text
FROM dq_contract_raw WHERE receipt_id='r11';
~~~

Các mutation trên **giữ nguyên eventId** của positive seed trong cùng bộ test. Đó là chủ ý để test cấu trúc từng raw record **độc lập**; **không được hiểu đây là 12 business events duy nhất**. Khi bổ sung bài test uniqueness hay nạp vào production-like canonical store, phải chọn scope/idempotency policy và xử lý collision rõ ràng. Ở bước này, mọi KPI dùng **raw receipt_id**, chưa dùng eventId để deduplicate.

### 8.3. Một unsupported version và một raw malformed

~~~sql
-- r13: chuyển version marker sang 3.0.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
SELECT 'r13',
       jsonb_set(
         raw_payload::jsonb,
         '{schemaVersion}',
         to_jsonb('3.0'::text)
       )::text
FROM dq_contract_raw WHERE receipt_id='r09';

-- r14: giữ nguyên chuỗi JSON chưa đóng để kiểm parser.
INSERT INTO dq_contract_raw (receipt_id,raw_payload)
VALUES (
    'r14',
    '{"eventId":"EVT-014","schemaVersion":"1.0",'
);

SELECT receipt_id,octet_length(raw_payload) AS raw_bytes
FROM dq_contract_raw
ORDER BY receipt_id;
~~~

Bây giờ có **14 raw receipts**, r01–r13 là JSON có thể parse, r14 sai cú pháp. Những bản sinh bằng `jsonb_set` không thể dùng để test raw duplicate-object-key detection vì JSONB đã chuẩn hóa object; cần fixture raw text riêng cho loại lỗi đó.

## 9. PostgreSQL: parse an toàn và route theo schemaVersion

Hàm `try_jsonb` chỉ bắt **SQLSTATE invalid_text_representation** cho bộ demo. Production cần lưu **error class, byte offset, input size, source offset, parser/version** và phân biệt malformed JSON với numeric/encoding/limit errors. Không dùng `WHEN OTHERS THEN NULL` để che lỗi infrastructure thành bad data.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.try_jsonb_contract(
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

CREATE TEMP VIEW dq_contract_parsed AS
SELECT
    r.receipt_id,r.source_system,r.tenant_id,
    r.received_at,r.raw_payload,
    pg_temp.try_jsonb_contract(r.raw_payload) AS doc
FROM dq_contract_raw AS r;

SELECT
    COUNT(*) AS raw_count,
    COUNT(doc) AS parse_success_count,
    COUNT(*) FILTER (WHERE doc IS NULL)
        AS parse_fail_count
FROM dq_contract_parsed;
~~~

Kỳ vọng **14 raw, 13 parse success, 1 parse fail**.

**JSON root `null` có thể parse thành công:** `'null'::jsonb` là giá trị JSONB khác SQL NULL. Root `null` phải nhận **ROOT_OBJECT_REQUIRED**, không bị coi là PARSE_ERROR chỉ vì không có thuộc tính.

### 9.1. Chọn reader trước khi chạm nested nodes

~~~sql
CREATE TEMP VIEW dq_contract_routed AS
SELECT
    p.*,
    CASE
      WHEN jsonb_typeof(doc)='object'
       AND jsonb_typeof(doc->'schemaVersion')='string'
        THEN doc->>'schemaVersion'
      ELSE NULL
    END AS writer_version,
    CASE
      WHEN doc IS NULL THEN 'PARSE_ERROR'
      WHEN jsonb_typeof(doc) IS DISTINCT FROM 'object'
        THEN 'ROOT_OBJECT_REQUIRED'
      WHEN jsonb_typeof(doc->'schemaVersion')
           IS DISTINCT FROM 'string'
        THEN 'SCHEMA_VERSION_REQUIRED'
      WHEN doc->>'schemaVersion'
           NOT IN ('1.0','1.1','2.0')
        THEN 'UNSUPPORTED_VERSION'
      ELSE 'SUPPORTED'
    END AS route_outcome
FROM dq_contract_parsed AS p;

SELECT receipt_id,writer_version,route_outcome
FROM dq_contract_routed
ORDER BY receipt_id;
~~~

Dự kiến r01–r12 là `SUPPORTED`, r13 `UNSUPPORTED_VERSION`, r14 `PARSE_ERROR`. Một event có schema version chưa biết **không được tự ép vào validator V2** chỉ vì V2 là phiên bản gần nhất.

### 9.2. Xử lý unknown version

`UNSUPPORTED_VERSION` nên dẫn tới **quarantine/delay/retry after registry update** có chủ sở hữu; không gọi dữ liệu V3 sai business hoặc mặc nhiên PASS. Nếu schema registry/version endpoint mất kết nối, đó là **validation UNKNOWN do dependency outage**; phân biệt với một version thật sự **không được hỗ trợ** theo manifest của reader đang chạy.


## 10. PostgreSQL: helper kiểm JSON numbers và timezone

Bài chọn **VND số nguyên**. Kiểm `jsonb_typeof` trước numeric cast để một chuỗi `"100000"` không âm thầm chuyển thành 100000. PostgreSQL `NUMERIC` giữ chính xác số thập phân trong phạm vi hỗ trợ, không dùng `double precision` tính tiền.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.positive_json_int(v JSONB)
RETURNS BOOLEAN
LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE n NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(v),'missing')<>'number' THEN
        RETURN FALSE;
    END IF;
    n := v::TEXT::NUMERIC;
    RETURN n>0 AND n=trunc(n);
END
$fn$;

CREATE OR REPLACE FUNCTION pg_temp.nonnegative_json_int(v JSONB)
RETURNS BOOLEAN
LANGUAGE plpgsql IMMUTABLE
AS $fn$
DECLARE n NUMERIC;
BEGIN
    IF COALESCE(jsonb_typeof(v),'missing')<>'number' THEN
        RETURN FALSE;
    END IF;
    n := v::TEXT::NUMERIC;
    RETURN n>=0 AND n=trunc(n);
END
$fn$;
~~~

Cú pháp JSON number `2.0` có **giá trị toán học nguyên** và được helper chấp nhận; nếu producer yêu cầu **lexical integer không dấu thập phân**, đó là một policy khác cần kiểm ở raw/parser level. Một `jsonb` number quá phạm vi PostgreSQL `numeric` có thể lỗi ngay khi parse; production cần phân loại numeric-limit thay vì gom thành lỗi nghiệp vụ.

Hàm timestamp theo contract demo yêu cầu ISO date-time có **timezone offset rõ** và chính xác đến giây:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.valid_offset_at(v JSONB)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $fn$
DECLARE s TEXT;
BEGIN
    IF COALESCE(jsonb_typeof(v),'missing')<>'string' THEN
        RETURN FALSE;
    END IF;
    s := v #>> '{}';
    IF s !~
       '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})$'
    THEN
        RETURN FALSE;
    END IF;
    PERFORM s::TIMESTAMPTZ;
    RETURN TRUE;
EXCEPTION
    WHEN invalid_datetime_format
      OR datetime_field_overflow THEN
        RETURN FALSE;
END
$fn$;
~~~

Đây là **format/validity rule**, không xác minh `eventAt` đúng theo thời điểm kinh doanh hoặc có đến muộn hay không. Schema thực có thể cho fractional seconds, leap-second behavior hoặc định dạng khác; cần version hóa contract và kiểm boundary. Không tự thêm timezone máy chủ cho một string thiếu offset.

## 11. PostgreSQL: ánh xạ node theo từng phiên bản

Khâu này chỉ làm trên các raw đã **route outcome=SUPPORTED**. Ta lấy những node cùng ý nghĩa theo path riêng, nhưng **chưa chuẩn hóa giá trị sai**: nếu V2 có `money.amount` là string, node giữ nguyên JSON string để checker phát hiện.

~~~sql
CREATE TEMP VIEW dq_contract_nodes AS
SELECT
    r.receipt_id,
    r.writer_version,
    r.doc,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->'customerId'
      ELSE r.doc#>'{customer,id}'
    END AS customer_node,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->'items'
      ELSE r.doc->'lines'
    END AS line_array_node,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->'amountVnd'
      ELSE r.doc#>'{money,amount}'
    END AS declared_amount_node,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN TRUE
      ELSE COALESCE(
        jsonb_typeof(r.doc->'money')='object'
        AND jsonb_typeof(r.doc#>'{money,currency}')='string'
        AND r.doc#>>'{money,currency}'='VND',
        FALSE
      )
    END AS money_currency_ok
FROM dq_contract_routed AS r
WHERE r.route_outcome='SUPPORTED';
~~~

### 11.1. Kiểm những trường chung

~~~sql
CREATE TEMP VIEW dq_contract_headers AS
SELECT
    n.*,
    COALESCE(
      jsonb_typeof(doc->'eventId')='string'
      AND (doc->>'eventId') ~ '^EVT-[0-9]{3}$',
      FALSE
    ) AS event_id_ok,
    COALESCE(
      jsonb_typeof(doc->'orderId')='string'
      AND (doc->>'orderId') ~ '^ORD-[0-9]{3}$',
      FALSE
    ) AS order_id_ok,
    COALESCE(
      jsonb_typeof(customer_node)='string'
      AND btrim(customer_node#>>'{}')<>''
      AND (
        writer_version IN ('1.0','1.1')
        OR jsonb_typeof(doc->'customer')='object'
      ),
      FALSE
    ) AS customer_ok,
    COALESCE(
      jsonb_typeof(doc->'status')='string'
      AND (
        (writer_version IN ('1.0','1.1')
         AND (doc->>'status') IN ('CREATED','PAID'))
        OR
        (writer_version='2.0'
         AND (doc->>'status')
             IN ('CREATED','PAID','CANCELLED'))
      ),
      FALSE
    ) AS status_ok,
    pg_temp.valid_offset_at(doc->'eventAt')
      AS event_at_ok,
    COALESCE(
      jsonb_typeof(line_array_node)='array',
      FALSE
    ) AS line_array_ok,
    pg_temp.nonnegative_json_int(declared_amount_node)
      AS declared_amount_ok,
    CASE
      WHEN writer_version='1.0'
        THEN TRUE
      ELSE COALESCE(
        NOT (doc ? 'sourceChannel')
        OR (
          jsonb_typeof(doc->'sourceChannel')='string'
          AND (doc->>'sourceChannel') IN ('WEB','APP')
        ),
        FALSE
      )
    END AS channel_ok
FROM dq_contract_nodes AS n;
~~~

`sourceChannel` có thể bị omit ở V1.1/V2 nhưng **khi có mặt** phải đúng enum và string type. Với V1.0, bộ checker này **không chặn extras** (tương ứng chính sách reader tolerant đã nêu), song **không suy ra mọi reader V1 đều tolerant**. Nếu consumer cũ strict, bổ sung contract test kiểm field lạ.

### 11.2. Duyệt lines/items an toàn và không đánh rơi phần tử lỗi

~~~sql
CREATE TEMP VIEW dq_contract_lines AS
SELECT
    h.receipt_id,
    h.writer_version,
    l.ordinality::INTEGER-1 AS line_index,
    l.line_node,
    CASE
      WHEN h.writer_version IN ('1.0','1.1')
        THEN l.line_node->'qty'
      ELSE l.line_node->'quantity'
    END AS qty_node,
    CASE
      WHEN h.writer_version IN ('1.0','1.1')
        THEN l.line_node->'unitPriceVnd'
      ELSE l.line_node#>'{unitPrice,amount}'
    END AS price_node,
    CASE
      WHEN h.writer_version IN ('1.0','1.1') THEN TRUE
      ELSE COALESCE(
        jsonb_typeof(l.line_node->'unitPrice')='object'
        AND jsonb_typeof(
          l.line_node#>'{unitPrice,currency}'
        )='string'
        AND l.line_node#>>'{unitPrice,currency}'='VND',
        FALSE
      )
    END AS line_currency_ok
FROM dq_contract_headers AS h
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN h.line_array_ok THEN h.line_array_node
      ELSE '[]'::jsonb
    END
) WITH ORDINALITY AS l(line_node,ordinality);
~~~

Khi `items` hoặc `lines` không phải array, view không sinh phần tử; lỗi **ARRAY_REQUIRED** phải được báo ở parent. Khi phần tử là `null`/scalar, vẫn có **một row quan sát**, cho phép báo **LINE_OBJECT_REQUIRED** thay vì bỏ khỏi mẫu số.

### 11.3. Rule per line và tổng tiền có điều kiện

~~~sql
CREATE TEMP VIEW dq_contract_line_checks AS
SELECT
    l.*,
    CASE
      WHEN jsonb_typeof(line_node) IS DISTINCT FROM 'object'
        THEN 'FAIL_LINE_OBJECT'
      WHEN NOT COALESCE(
        jsonb_typeof(line_node->'sku')='string'
        AND btrim(line_node->>'sku')<>'',
        FALSE
      ) THEN 'FAIL_LINE_SKU'
      WHEN NOT pg_temp.positive_json_int(qty_node)
        THEN 'FAIL_LINE_QUANTITY'
      WHEN writer_version='2.0'
       AND jsonb_typeof(line_node->'unitPrice')
           IS DISTINCT FROM 'object'
        THEN 'FAIL_LINE_PRICE_OBJECT'
      WHEN NOT pg_temp.nonnegative_json_int(price_node)
        THEN 'FAIL_LINE_PRICE'
      WHEN NOT line_currency_ok
        THEN 'FAIL_LINE_CURRENCY'
      ELSE 'PASS'
    END AS line_rule,
    CASE
      WHEN pg_temp.positive_json_int(qty_node)
       AND pg_temp.nonnegative_json_int(price_node)
      THEN
        qty_node::TEXT::NUMERIC
        * price_node::TEXT::NUMERIC
      ELSE NULL
    END AS line_total_vnd
FROM dq_contract_lines AS l;
~~~

`CASE` chỉ tính giá khi node có type/range hợp lệ; nó không biến `quantity=0` thành một dòng hợp lệ. Nếu giá có currency khác VND, line phải bị rule **FAIL_LINE_CURRENCY**, ngay cả khi phép nhân số học chạy được. Ràng buộc nghiệp vụ có thêm thuế/chiết khấu cần công thức và formula version mới.

### 11.4. Rollup per receipt, giữ grain tài liệu

~~~sql
CREATE TEMP VIEW dq_contract_line_rollup AS
SELECT
    receipt_id,
    COUNT(*) AS line_count,
    COUNT(*) FILTER (
      WHERE line_rule='PASS'
    ) AS valid_line_count,
    SUM(line_total_vnd) AS computed_total_vnd,
    (
      ARRAY_AGG(line_rule ORDER BY line_index)
      FILTER (WHERE line_rule<>'PASS')
    )[1] AS first_line_failure
FROM dq_contract_line_checks
GROUP BY receipt_id;
~~~

Mỗi receipt có **tối đa một row** trong rollup. Nếu array rỗng, receipt không có row ở rollup; khi LEFT JOIN cần phân biệt **array thật rỗng** với **parent wrong type** qua `line_array_ok` trước. Không áp dụng `COALESCE(SUM(...),0)` để âm thầm biến một phép tổng chưa đủ tiền đề thành 0.


## 12. PostgreSQL: một kết quả cuối theo mỗi raw receipt

Kết quả cần có **đủ 14 rows**, kể cả r13/r14 không thể kiểm child. Quy tắc ưu tiên reason code minh họa là: route → common fields → array shape/cardinality → money fields → item checks → cross-field sum. Nếu có nhiều lỗi độc lập, production nên lưu **tất cả findings**, còn `primary_outcome` chỉ là reason hiển thị chính.

~~~sql
CREATE TEMP VIEW dq_contract_results AS
SELECT
    r.receipt_id,
    r.writer_version,
    r.route_outcome,
    CASE
      WHEN r.route_outcome<>'SUPPORTED'
        THEN r.route_outcome
      WHEN NOT h.event_id_ok
        THEN 'FAIL_EVENT_ID'
      WHEN NOT h.order_id_ok
        THEN 'FAIL_ORDER_ID'
      WHEN NOT h.customer_ok
        THEN 'FAIL_CUSTOMER'
      WHEN NOT h.status_ok
        THEN 'FAIL_STATUS_ENUM'
      WHEN NOT h.event_at_ok
        THEN 'FAIL_EVENT_AT'
      WHEN NOT h.channel_ok
        THEN 'FAIL_SOURCE_CHANNEL'
      WHEN NOT h.line_array_ok
        THEN 'FAIL_ITEMS_ARRAY'
      WHEN COALESCE(s.line_count,0)=0
        THEN 'FAIL_ITEMS_EMPTY'
      WHEN NOT h.money_currency_ok
        THEN 'FAIL_MONEY_CURRENCY'
      WHEN NOT h.declared_amount_ok
        THEN CASE
          WHEN r.writer_version='2.0'
            THEN 'FAIL_MONEY_AMOUNT_TYPE'
          ELSE 'FAIL_AMOUNT_TYPE'
        END
      WHEN COALESCE(s.valid_line_count,0)
           <> COALESCE(s.line_count,0)
        THEN s.first_line_failure
      WHEN s.computed_total_vnd <>
           h.declared_amount_node::TEXT::NUMERIC
        THEN 'FAIL_TOTAL_MISMATCH'
      ELSE 'PASS'
    END AS primary_outcome,
    CASE
      WHEN r.route_outcome='SUPPORTED'
       AND h.line_array_ok
       AND COALESCE(s.line_count,0)>0
       AND COALESCE(s.valid_line_count,0)
           = COALESCE(s.line_count,0)
       AND h.declared_amount_ok
       AND h.money_currency_ok
      THEN TRUE
      ELSE FALSE
    END AS total_rule_evaluable,
    CASE
      WHEN h.line_array_ok
        THEN COALESCE(s.line_count,0)
      ELSE NULL
    END AS observed_lines
FROM dq_contract_routed AS r
LEFT JOIN dq_contract_headers AS h
  ON h.receipt_id=r.receipt_id
LEFT JOIN dq_contract_line_rollup AS s
  ON s.receipt_id=r.receipt_id;
~~~

**Giới hạn của `primary_outcome`:** một bản có thể sai nhiều field; kết quả theo CASE chỉ hiển thị **lỗi ưu tiên đầu tiên**. Các rule khác không được tự hiểu là PASS. Hệ thống thật nên ghi một bảng `rule_evaluations` và `findings` cho tất cả rule được chạy, kể cả các rule **NOT_EVALUATED** vì thiếu tiền đề.

### 12.1. Kết quả có thể tái lập

~~~sql
SELECT
    receipt_id,writer_version,
    route_outcome,primary_outcome,
    total_rule_evaluable,observed_lines
FROM dq_contract_results
ORDER BY receipt_id;
~~~

| receipt_id | writer version | primary_outcome |
|---|---|---|
| r01 | 1.0 | PASS |
| r02 | 1.0 | FAIL_AMOUNT_TYPE |
| r03 | 1.0 | FAIL_ITEMS_EMPTY |
| r04 | 1.0 | PASS |
| r05 | 1.1 | PASS |
| r06 | 1.1 | PASS |
| r07 | 1.1 | FAIL_STATUS_ENUM |
| r08 | 1.1 | FAIL_EVENT_AT |
| r09 | 2.0 | PASS |
| r10 | 2.0 | FAIL_MONEY_AMOUNT_TYPE |
| r11 | 2.0 | PASS |
| r12 | 2.0 | FAIL_LINE_QUANTITY |
| r13 | 3.0 | UNSUPPORTED_VERSION |
| r14 | NULL | PARSE_ERROR |

Các bản `r02` và `r10` có **amount là string** nên phép đối soát tổng **không có tiền đề hợp lệ**, không tạo thêm `FAIL_TOTAL_MISMATCH`. Tương tự `r03` có mảng rỗng; `r12` có quantity=0. Nếu một rule không thể chạy, cần đếm riêng trạng thái **NOT_EVALUATED**, không tính là PASS.

## 13. PostgreSQL: assertions ngăn regression

Đặt expected outcomes vào một bảng test độc lập. Nếu validator thay đổi khiến một case đổi từ PASS sang FAIL hoặc sai rule code, câu truy vấn trả **những cases không khớp**.

~~~sql
CREATE TEMP TABLE dq_contract_expected (
    receipt_id TEXT PRIMARY KEY,
    expected_outcome TEXT NOT NULL
);

INSERT INTO dq_contract_expected
    (receipt_id,expected_outcome)
VALUES
('r01','PASS'),
('r02','FAIL_AMOUNT_TYPE'),
('r03','FAIL_ITEMS_EMPTY'),
('r04','PASS'),
('r05','PASS'),
('r06','PASS'),
('r07','FAIL_STATUS_ENUM'),
('r08','FAIL_EVENT_AT'),
('r09','PASS'),
('r10','FAIL_MONEY_AMOUNT_TYPE'),
('r11','PASS'),
('r12','FAIL_LINE_QUANTITY'),
('r13','UNSUPPORTED_VERSION'),
('r14','PARSE_ERROR');

SELECT
    e.receipt_id,
    e.expected_outcome,
    r.primary_outcome AS actual_outcome
FROM dq_contract_expected AS e
FULL JOIN dq_contract_results AS r
  ON r.receipt_id=e.receipt_id
WHERE e.expected_outcome
      IS DISTINCT FROM r.primary_outcome
ORDER BY e.receipt_id;
~~~

**Kỳ vọng: 0 rows**. Dùng `FULL JOIN` còn giúp phát hiện receipt bị **mất hoặc thêm ngoài bộ golden**. Trong CI thật, cần biến “có row mismatch” thành **test failure**, không chỉ hiển thị bảng mà pipeline vẫn xanh.

Ví dụ fail gate có thể triển khai như sau:

~~~sql
DO $test$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM dq_contract_expected AS e
        FULL JOIN dq_contract_results AS r
          ON r.receipt_id=e.receipt_id
        WHERE e.expected_outcome
              IS DISTINCT FROM r.primary_outcome
    ) THEN
        RAISE EXCEPTION
          'Contract regression: actual != golden outcomes';
    END IF;
END
$test$;
~~~

Đây là **mẫu kiểm thử có thể chạy khi đã chuẩn bị fixture**, không phải khẳng định đã chạy CI trong quá trình viết bài.

### 13.1. Invariant không phụ thuộc mã lỗi cụ thể

Bộ test nên có thêm assertions bất biến:

~~~sql
SELECT
    COUNT(*) AS raw_count,
    COUNT(*) FILTER (
      WHERE route_outcome<>'PARSE_ERROR'
    ) AS parse_success_count,
    COUNT(*) FILTER (
      WHERE route_outcome='SUPPORTED'
    ) AS supported_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS passed_count,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS contract_failed_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='UNSUPPORTED_VERSION'
    ) AS unsupported_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='PARSE_ERROR'
    ) AS parse_failed_count
FROM dq_contract_results;
~~~

Kỳ vọng: **14, 13, 12, 6, 6, 1, 1**.

Đặc biệt, test cần phát hiện **unclassified outcomes** hoặc missing rows. Ví dụ:

~~~sql
SELECT receipt_id,primary_outcome
FROM dq_contract_results
WHERE primary_outcome IS NULL
   OR primary_outcome NOT IN (
     'PASS',
     'FAIL_EVENT_ID',
     'FAIL_ORDER_ID',
     'FAIL_CUSTOMER',
     'FAIL_STATUS_ENUM',
     'FAIL_EVENT_AT',
     'FAIL_SOURCE_CHANNEL',
     'FAIL_ITEMS_ARRAY',
     'FAIL_ITEMS_EMPTY',
     'FAIL_MONEY_CURRENCY',
     'FAIL_AMOUNT_TYPE',
     'FAIL_MONEY_AMOUNT_TYPE',
     'FAIL_LINE_OBJECT',
     'FAIL_LINE_SKU',
     'FAIL_LINE_QUANTITY',
     'FAIL_LINE_PRICE_OBJECT',
     'FAIL_LINE_PRICE',
     'FAIL_LINE_CURRENCY',
     'FAIL_TOTAL_MISMATCH',
     'PARSE_ERROR',
     'ROOT_OBJECT_REQUIRED',
     'SCHEMA_VERSION_REQUIRED',
     'UNSUPPORTED_VERSION'
   );
~~~

Kỳ vọng **0 rows**. Nếu thêm rule ID mới, cập nhật **catalog và test manifest** có version thay vì để dashboard lặng lẽ bỏ nhóm trạng thái mới.

## 14. PostgreSQL: metrics theo đúng mẫu số và version

~~~sql
SELECT
    COUNT(*) AS raw_count,
    COUNT(*) FILTER (
      WHERE route_outcome<>'PARSE_ERROR'
    ) AS parseable_count,
    COUNT(*) FILTER (
      WHERE route_outcome='SUPPORTED'
    ) AS supported_count,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS contract_fail_count,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE route_outcome<>'PARSE_ERROR'
      ) / NULLIF(COUNT(*),0),2
    ) AS parse_success_pct,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE primary_outcome='PASS'
      ) / NULLIF(COUNT(*),0),2
    ) AS end_to_end_ready_pct
FROM dq_contract_results;
~~~

Kết quả **14 raw, 13 parseable, 12 supported, 6 PASS, 6 contract FAIL**, tỷ lệ parse **92,86%** và tỷ lệ ready-to-publish **42,86%** trong scope demo.

~~~sql
SELECT
    writer_version,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE primary_outcome='PASS'
    ) AS passed_rows,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS failed_rows
FROM dq_contract_results
GROUP BY writer_version
ORDER BY writer_version NULLS LAST;
~~~

| writer_version | raw_rows | passed_rows | failed_rows |
|---|---:|---:|---:|
| 1.0 | 4 | 2 | 2 |
| 1.1 | 4 | 2 | 2 |
| 2.0 | 4 | 2 | 2 |
| 3.0 | 1 | 0 | 0 (unsupported riêng) |
| NULL | 1 | 0 | 0 (parse error riêng) |

**Version-specific pass rate** phải tính trên các bản **được reader hỗ trợ và có rule coverage hoàn chỉnh**; không giấu unsupported hoặc parse errors khi báo hiệu suất end-to-end của source.

### 14.1. Metrics cho rule coverage

Một dashboard cần không chỉ biết **số rule FAIL**, mà cả số rule:

- Được đánh giá `EVALUATED`.
- Được chấm PASS.
- Được chấm FAIL.
- Bị `NOT_EVALUATED` vì parent shape/type sai.
- Bị `UNKNOWN` do reference unavailable, timeout hoặc registry outage.
- Không áp dụng `NOT_APPLICABLE` theo version/entity type.

Chẳng hạn total-rule evaluator ở bộ ví dụ chỉ đủ tiền đề tại những receipt có supported schema, array không rỗng, mọi line hợp lệ và amount/currency đúng type. **Không được lấy 6/14 PASS overall làm 6/14 PASS total rule**. Hai lớp kiểm có miền điều kiện và mẫu số khác nhau.


## 15. PostgreSQL: so sánh canonical output giữa V1/V1.1/V2

Một schema migration không hoàn thành chỉ vì parser chấp nhận cả hai hình dạng. Cần chứng minh rằng **cùng một sự kiện nghiệp vụ có ý nghĩa tương đương sau khi chuyển sang canonical representation**.

Sau khi lọc các bản PASS, tạo view canonical:

~~~sql
CREATE TEMP VIEW dq_contract_canonical AS
SELECT
    r.receipt_id,
    r.writer_version,
    r.doc->>'eventId' AS event_id,
    r.doc->>'orderId' AS order_id,
    CASE
      WHEN r.writer_version IN ('1.0','1.1')
        THEN r.doc->>'customerId'
      ELSE r.doc#>>'{customer,id}'
    END AS customer_id,
    h.declared_amount_node::TEXT::NUMERIC
        AS amount_vnd,
    'VND'::TEXT AS currency_code,
    s.line_count AS item_count,
    s.computed_total_vnd,
    (r.doc->>'eventAt')::TIMESTAMPTZ
        AS event_at,
    r.doc->>'status' AS business_status,
    r.doc->>'sourceChannel' AS source_channel
FROM dq_contract_routed AS r
JOIN dq_contract_results AS v
  ON v.receipt_id=r.receipt_id
 AND v.primary_outcome='PASS'
JOIN dq_contract_headers AS h
  ON h.receipt_id=r.receipt_id
JOIN dq_contract_line_rollup AS s
  ON s.receipt_id=r.receipt_id;
~~~

~~~sql
SELECT receipt_id,writer_version,
       customer_id,amount_vnd,
       item_count,computed_total_vnd
FROM dq_contract_canonical
ORDER BY receipt_id;
~~~

| Receipt | Version | Customer | amount_vnd | item_count | computed_total_vnd |
|---|---|---|---:|---:|---:|
| r01 | 1.0 | C001 | 100000 | 1 | 100000 |
| r04 | 1.0 | C004 | 200000 | 1 | 200000 |
| r05 | 1.1 | C005 | 80000 | 1 | 80000 |
| r06 | 1.1 | C006 | 120000 | 1 | 120000 |
| r09 | 2.0 | C009 | 120000 | 1 | 120000 |
| r11 | 2.0 | C011 | 90000 | 1 | 90000 |

Tất cả sáu PASS có `amount_vnd=computed_total_vnd`, đúng **currency VND**. Tổng tiền trên sáu events là **710.000 VND**, nhưng con số này chỉ là phép kiểm fixture; không được coi là tổng doanh thu thực vì cả dữ liệu nguồn và trạng thái business của demo đều giả lập.

~~~sql
SELECT
    COUNT(*) AS canonical_events,
    SUM(amount_vnd) AS declared_sum_vnd,
    SUM(computed_total_vnd) AS calculated_sum_vnd,
    COUNT(*) FILTER (
       WHERE amount_vnd<>computed_total_vnd
    ) AS canonical_mismatches
FROM dq_contract_canonical;
~~~

Kết quả: **6 events, 710000, 710000, 0 mismatches**.

### 15.1. Kiểm tương đương sau migration theo golden business values

Test thêm một sự kiện tương đương về **ý nghĩa**, lưu một bản theo V1 và một bản theo V2:

~~~text
V1: customerId=C100,
    item qty=2 x unitPriceVnd=75000,
    amountVnd=150000

V2: customer.id=C100,
    line quantity=2 x unitPrice.amount=75000,
    money.amount=150000, currency=VND
~~~

Sau canonicalization, hai bản phải giữ `customer_id=C100`, `amount_vnd=150000`, `item_count=1`, `currency=VND`, timestamp và business status tương ứng. **Không dùng cùng business event ID cho cả hai bản trên live pipeline mà không có idempotency/version policy**; cặp chỉ phục vụ migration equivalence test.

### 15.2. Kiểm mutation cross-field mà không đổi population 14 raw

Để kiểm rule TOTAL_MISMATCH trong một **test độc lập**, lấy seed r01 và tạo biến thể `amountVnd=99999` (vẫn JSON number không âm). Đây là một **test case phụ không tính vào bảng 14 raw**.

~~~sql
SELECT
    jsonb_set(
      raw_payload::jsonb,
      '{amountVnd}',
      '99999'::jsonb
    )::TEXT AS cross_field_mutant
FROM dq_contract_raw
WHERE receipt_id='r01';
~~~

Mutant ấy nên bị `FAIL_TOTAL_MISMATCH` vì **2×50000=100000** khác **99999**. Muốn assert thực sự bằng validator SQL, đưa nó vào một **test session/fixture population riêng** hoặc một `WITH`/test harness, không tự chèn vào bảng hiện tại mà vẫn khẳng định raw_count=14.

## 16. Checklist đánh giá compatibility theo hình thức triển khai

| Trạng thái rollout | Điều kiện cần thử | Quyết định |
|---|---|---|
| Chưa có consumer mới | R1 chỉ đọc W1 | Baseline tests V1 |
| Bổ sung W1.1 optional field | R1 tolerant vs R1 strict | Chỉ bật W1.1 khi mọi consumer bắt buộc chịu được |
| Deploy R1.1 trước W1.1 | R1.1 phải đọc lại W1 historical fixtures | Test old payloads trước khi enable producer |
| Chuẩn bị V2 | R-multi có adapter V1/V1.1/V2 | Chạy compatibility matrix và golden canonical tests |
| Dual-write/dual-read | Tránh publish cùng business event hai lần | Idempotency, shadow-read diff, dedup scope |
| Canary V2 | Theo source/tenant/version cohort | Theo dõi parse/contract/canonical mismatch |
| Rollback producer | V1/V1.1 reader vẫn có thể hoạt động | Không xóa adapter cũ trước khi hết replay horizon |
| Revalidate lịch sử | Pin raw schema + rule version + reference snapshot | Không dùng “latest schema” chấm lại mọi raw |
| Registry outage | Không lấy được schema reference | UNKNOWN/retry, fail closed theo policy |
| V3 chưa hỗ trợ | Không có decoder/validator | UNSUPPORTED_VERSION + isolation |

**Không coi khả năng parser chấp nhận version mới là bằng chứng downstream an toàn.** Có thể xảy ra consumer đọc được JSON nhưng gán sai tiền, bỏ field mới quan trọng hoặc tính lại báo cáo theo ngữ nghĩa cũ.


## 17. Java 17: validator nhiều phiên bản và golden regression assertions

**JDK 17 không có sẵn JSON tree parser hoàn chỉnh trong thư viện chuẩn.** Ví dụ sau dùng **Jackson 2.x** để giữ nguyên type JSON, phát hiện **duplicate object keys tại parse time**, kiểm số nguyên bằng `BigInteger` và định tuyến V1/V1.1/V2.

Maven dependency minh họa:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.3</version>
  </dependency>
</dependencies>
~~~

**Không hiểu phiên bản minh họa là yêu cầu đóng băng dependency:** khi dùng thật cần BOM/dependency-lock, nguồn artifact tin cậy, kiểm security advisories và Java/Jackson compatibility theo quy trình của tổ chức.

### 17.1. Mã Java 17

Lưu trong `ContractEvolutionDemo.java` của một Java project có Jackson dependency. Các fixture builders chỉ ghép **chuỗi literal cố định** của test; khi xử lý input thật phải dùng JSON serializer/parser, không ghép chuỗi từ input chưa tin cậy.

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
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class ContractEvolutionDemo {
    static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build()
    );

    static {
        MAPPER.enable(
            DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
    }

    static final Pattern EVENT_ID =
        Pattern.compile("^EVT-[0-9]{3}$");

    static final Pattern ORDER_ID =
        Pattern.compile("^ORD-[0-9]{3}$");

    static final Pattern OFFSET_DATE = Pattern.compile(
        "^[0-9]{4}-[0-9]{2}-[0-9]{2}T" +
        "[0-9]{2}:[0-9]{2}:[0-9]{2}" +
        "(Z|[+-][0-9]{2}:[0-9]{2})$");

    record Case(
        String receiptId, String raw, String expected
    ) {}

    record Canonical(
        String eventId,
        String orderId,
        String customerId,
        BigInteger amountVnd,
        int itemCount,
        String status,
        String eventAt,
        String channel,
        String writerVersion
    ) {}

    record Verdict(
        String receiptId,
        String writerVersion,
        String outcome,
        Canonical canonical
    ) {
        boolean pass() {
            return "PASS".equals(outcome);
        }
    }

    static Verdict reject(
        Case c, String version, String reason
    ) {
        return new Verdict(c.receiptId(),version,reason,null);
    }

    static String stringOrNull(JsonNode node) {
        return node != null && node.isTextual()
            ? node.asText() : null;
    }

    static boolean nonblank(JsonNode node) {
        String s = stringOrNull(node);
        return s != null && !s.isBlank();
    }

    static BigInteger integerOrNull(JsonNode node) {
        if (node == null || !node.isNumber()) {
            return null;
        }

        try {
            return node.decimalValue().toBigIntegerExact();
        } catch (ArithmeticException ex) {
            return null;
        }
    }

    static boolean positive(JsonNode node) {
        BigInteger n = integerOrNull(node);
        return n != null && n.signum()>0;
    }

    static boolean nonnegative(JsonNode node) {
        BigInteger n = integerOrNull(node);
        return n != null && n.signum()>=0;
    }

    static boolean offsetTimestamp(JsonNode node) {
        String s = stringOrNull(node);
        if (s == null || !OFFSET_DATE.matcher(s).matches()) {
            return false;
        }

        try {
            OffsetDateTime.parse(
                s,DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            return true;
        } catch (DateTimeParseException ex) {
            return false;
        }
    }

    static Verdict validate(Case c) {
        JsonNode root;

        try {
            root = MAPPER.readTree(c.raw());
        } catch (JsonProcessingException ex) {
            // Parse syntax hoặc duplicate object field name.
            // Production phân loại hai lỗi này riêng.
            return reject(c,null,"PARSE_ERROR");
        }

        if (root == null || !root.isObject()) {
            return reject(c,null,"ROOT_OBJECT_REQUIRED");
        }

        JsonNode versionNode = root.get("schemaVersion");
        String version = stringOrNull(versionNode);

        if (version == null) {
            return reject(c,null,"SCHEMA_VERSION_REQUIRED");
        }
        if (!Set.of("1.0","1.1","2.0").contains(version)) {
            return reject(c,version,"UNSUPPORTED_VERSION");
        }

        boolean v2 = "2.0".equals(version);
        JsonNode eventId = root.get("eventId");
        JsonNode orderId = root.get("orderId");

        if (!nonblank(eventId)
            || !EVENT_ID.matcher(eventId.asText()).matches()) {
            return reject(c,version,"FAIL_EVENT_ID");
        }
        if (!nonblank(orderId)
            || !ORDER_ID.matcher(orderId.asText()).matches()) {
            return reject(c,version,"FAIL_ORDER_ID");
        }

        JsonNode customer = v2
            ? root.path("customer").path("id")
            : root.get("customerId");

        if (!nonblank(customer)
            || (v2 && !root.path("customer").isObject())) {
            return reject(c,version,"FAIL_CUSTOMER");
        }

        String status = stringOrNull(root.get("status"));
        boolean statusOk = status != null
            && (
                status.equals("CREATED")
                || status.equals("PAID")
                || (v2 && status.equals("CANCELLED"))
            );

        if (!statusOk) {
            return reject(c,version,"FAIL_STATUS_ENUM");
        }

        if (!offsetTimestamp(root.get("eventAt"))) {
            return reject(c,version,"FAIL_EVENT_AT");
        }

        JsonNode channelNode = root.get("sourceChannel");
        if (!"1.0".equals(version)
            && channelNode != null
            && !(channelNode.isTextual()
                 && Set.of("WEB","APP")
                    .contains(channelNode.asText()))) {
            return reject(c,version,"FAIL_SOURCE_CHANNEL");
        }

        JsonNode lines = v2
            ? root.get("lines")
            : root.get("items");

        if (lines == null || !lines.isArray()) {
            return reject(c,version,"FAIL_ITEMS_ARRAY");
        }
        if (lines.isEmpty()) {
            return reject(c,version,"FAIL_ITEMS_EMPTY");
        }

        JsonNode money = root.get("money");

        if (v2 && (money == null || !money.isObject()
                   || !"VND".equals(
                       stringOrNull(money.get("currency"))))) {
            return reject(c,version,"FAIL_MONEY_CURRENCY");
        }

        JsonNode declaredNode = v2
            ? money.get("amount")
            : root.get("amountVnd");

        if (!nonnegative(declaredNode)) {
            return reject(
                c,version,
                v2 ? "FAIL_MONEY_AMOUNT_TYPE"
                   : "FAIL_AMOUNT_TYPE");
        }

        BigInteger calculated = BigInteger.ZERO;

        for (JsonNode line : lines) {
            if (line == null || !line.isObject()) {
                return reject(c,version,"FAIL_LINE_OBJECT");
            }

            if (!nonblank(line.get("sku"))) {
                return reject(c,version,"FAIL_LINE_SKU");
            }

            JsonNode quantity = v2
                ? line.get("quantity")
                : line.get("qty");

            if (!positive(quantity)) {
                return reject(c,version,"FAIL_LINE_QUANTITY");
            }

            JsonNode unitPriceObject = line.get("unitPrice");

            if (v2 && (unitPriceObject == null
                       || !unitPriceObject.isObject())) {
                return reject(
                    c,version,"FAIL_LINE_PRICE_OBJECT");
            }

            JsonNode unitPrice = v2
                ? unitPriceObject.get("amount")
                : line.get("unitPriceVnd");

            if (!nonnegative(unitPrice)) {
                return reject(c,version,"FAIL_LINE_PRICE");
            }

            if (v2 && !"VND".equals(
                    stringOrNull(unitPriceObject.get("currency")))) {
                return reject(c,version,"FAIL_LINE_CURRENCY");
            }

            calculated = calculated.add(
                integerOrNull(quantity).multiply(
                    integerOrNull(unitPrice)));
        }

        BigInteger declared = integerOrNull(declaredNode);

        if (!calculated.equals(declared)) {
            return reject(c,version,"FAIL_TOTAL_MISMATCH");
        }

        Canonical canonical = new Canonical(
            eventId.asText(),
            orderId.asText(),
            customer.asText(),
            declared,
            lines.size(),
            status,
            root.get("eventAt").asText(),
            stringOrNull(channelNode),
            version
        );

        return new Verdict(
            c.receiptId(),version,"PASS",canonical);
    }

    // ---------- Fixtures: chỉ dùng dữ liệu hằng ----------
    static String v1Item(
        String sku,String qtyJson,String priceJson
    ) {
        return "{\"sku\":\"" + sku +
            "\",\"qty\":" + qtyJson +
            ",\"unitPriceVnd\":" + priceJson + "}";
    }

    static String v1(
        String suffix,String version,String itemsJson,
        String amountJson,String at,String status,String extra
    ) {
        return "{\"eventId\":\"EVT-" + suffix +
            "\",\"schemaVersion\":\"" + version +
            "\",\"orderId\":\"ORD-" + suffix +
            "\",\"customerId\":\"C" + suffix +
            "\",\"items\":" + itemsJson +
            ",\"amountVnd\":" + amountJson +
            ",\"eventAt\":\"" + at +
            "\",\"status\":\"" + status + "\"" +
            extra + "}";
    }

    static String v2Line(
        String sku,String quantityJson,String priceJson
    ) {
        return "{\"sku\":\"" + sku +
            "\",\"quantity\":" + quantityJson +
            ",\"unitPrice\":{\"amount\":" + priceJson +
            ",\"currency\":\"VND\"}}";
    }

    static String v2(
        String suffix,String linesJson,String amountJson,
        String at,String status,String extra
    ) {
        return "{\"eventId\":\"EVT-" + suffix +
            "\",\"schemaVersion\":\"2.0\"" +
            ",\"orderId\":\"ORD-" + suffix +
            "\",\"customer\":{\"id\":\"C" + suffix + "\"}" +
            ",\"lines\":" + linesJson +
            ",\"money\":{\"amount\":" + amountJson +
            ",\"currency\":\"VND\"}" +
            ",\"eventAt\":\"" + at +
            "\",\"status\":\"" + status + "\"" +
            extra + "}";
    }

    static List<Case> fixtures() {
        String itemA = v1Item("A","2","50000");

        String r01 = v1(
            "001","1.0","[" + itemA + "]","100000",
            "2026-12-09T09:00:00+07:00","CREATED","");

        String r04 = v1(
            "004","1.0",
            "[" + v1Item("B","1","200000") + "]",
            "200000",
            "2026-12-09T09:03:00+07:00","PAID","");

        String r05 = v1(
            "005","1.1",
            "[" + v1Item("C","1","80000") + "]",
            "80000",
            "2026-12-09T09:04:00+07:00","PAID",
            ",\"sourceChannel\":\"WEB\"");

        String r06 = v1(
            "006","1.1",
            "[" + v1Item("D","2","60000") + "]",
            "120000",
            "2026-12-09T09:05:00+07:00","CREATED","");

        String r09 = v2(
            "009","[" + v2Line("E","3","40000") + "]",
            "120000",
            "2026-12-09T09:08:00+07:00","CREATED","");

        String r11 = v2(
            "011","[" + v2Line("F","1","90000") + "]",
            "90000",
            "2026-12-09T09:10:00+07:00","PAID",
            ",\"sourceChannel\":\"APP\"");

        return List.of(
            new Case("r01",r01,"PASS"),

            new Case(
                "r02",
                r01.replace(
                    "\"amountVnd\":100000",
                    "\"amountVnd\":\"100000\""),
                "FAIL_AMOUNT_TYPE"),

            new Case(
                "r03",
                r01.replace(
                    "\"items\":[" + itemA + "]",
                    "\"items\":[]"),
                "FAIL_ITEMS_EMPTY"),

            new Case("r04",r04,"PASS"),
            new Case("r05",r05,"PASS"),
            new Case("r06",r06,"PASS"),

            new Case(
                "r07",
                r05.replace(
                    "\"status\":\"PAID\"",
                    "\"status\":\"CANCELLED\""),
                "FAIL_STATUS_ENUM"),

            new Case(
                "r08",
                r06.replace(
                    "2026-12-09T09:05:00+07:00",
                    "2026-12-09T09:07:00"),
                "FAIL_EVENT_AT"),

            new Case("r09",r09,"PASS"),

            new Case(
                "r10",
                r09.replace(
                    "\"money\":{\"amount\":120000",
                    "\"money\":{\"amount\":\"120000\""),
                "FAIL_MONEY_AMOUNT_TYPE"),

            new Case("r11",r11,"PASS"),

            new Case(
                "r12",
                r11.replace(
                    "\"quantity\":1",
                    "\"quantity\":0"),
                "FAIL_LINE_QUANTITY"),

            new Case(
                "r13",
                r09.replace(
                    "\"schemaVersion\":\"2.0\"",
                    "\"schemaVersion\":\"3.0\""),
                "UNSUPPORTED_VERSION"),

            new Case(
                "r14",
                "{\"eventId\":\"EVT-014\"," +
                "\"schemaVersion\":\"1.0\",",
                "PARSE_ERROR")
        );
    }

    public static void main(String[] args) {
        int raw = 0, parsed = 0, supported = 0;
        int passed = 0, contractFailed = 0;
        int unsupported = 0, parseFailed = 0;

        List<Canonical> canonical = new ArrayList<>();

        for (Case c : fixtures()) {
            Verdict result = validate(c);
            raw++;

            if (!"PARSE_ERROR".equals(result.outcome())) {
                parsed++;
            }

            if (result.writerVersion() != null
                && Set.of("1.0","1.1","2.0")
                    .contains(result.writerVersion())) {
                supported++;
            }

            if (result.pass()) {
                passed++;
                canonical.add(result.canonical());
            } else if (result.outcome().startsWith("FAIL_")) {
                contractFailed++;
            } else if ("UNSUPPORTED_VERSION".equals(
                           result.outcome())) {
                unsupported++;
            } else if ("PARSE_ERROR".equals(result.outcome())) {
                parseFailed++;
            }

            System.out.println(
                c.receiptId() + "=" + result.outcome());

            if (!c.expected().equals(result.outcome())) {
                throw new AssertionError(
                    c.receiptId() +
                    " expected=" + c.expected() +
                    " actual=" + result.outcome());
            }
        }

        BigInteger totalVnd = canonical.stream()
            .map(Canonical::amountVnd)
            .reduce(BigInteger.ZERO,BigInteger::add);

        if (raw!=14 || parsed!=13 || supported!=12
            || passed!=6 || contractFailed!=6
            || unsupported!=1 || parseFailed!=1
            || !totalVnd.equals(BigInteger.valueOf(710000))) {
            throw new AssertionError(
                "Regression in fixture counts or canonical totals");
        }

        System.out.printf(
            Locale.ROOT,
            "raw=%d parsed=%d supported=%d pass=%d " +
            "contract_fail=%d unsupported=%d parse_fail=%d " +
            "canonical_total_vnd=%s%n",
            raw,parsed,supported,passed,
            contractFailed,unsupported,parseFailed,totalVnd);
    }
}
~~~

### 17.2. Kết quả kỳ vọng

~~~text
r01=PASS
r02=FAIL_AMOUNT_TYPE
r03=FAIL_ITEMS_EMPTY
r04=PASS
r05=PASS
r06=PASS
r07=FAIL_STATUS_ENUM
r08=FAIL_EVENT_AT
r09=PASS
r10=FAIL_MONEY_AMOUNT_TYPE
r11=PASS
r12=FAIL_LINE_QUANTITY
r13=UNSUPPORTED_VERSION
r14=PARSE_ERROR
raw=14 parsed=13 supported=12 pass=6 contract_fail=6 unsupported=1 parse_fail=1 canonical_total_vnd=710000
~~~

Java ở đây kiểm assertion cụ thể cho từng receipt và **ném AssertionError nếu một regression đổi expected outcome**. Phần source fixture trùng eventId giữa seed và mutant theo chủ đích của kiểm thử độc lập; không dùng bộ mutation này làm dữ liệu sạch để kiểm uniqueness toàn hệ thống.

### 17.3. Các giới hạn cần giữ minh bạch

- Chương trình là **mô phỏng single-process**, không có DB state, distributed ID uniqueness hay transaction/stream checkpoint.
- Jackson được cấu hình **strict duplicate-field detection**; bộ test chính chưa có riêng một case duplicate field name, cần thêm negative test cho lỗi đó.
- Khi parser từ chối raw, code minh họa dùng `PARSE_ERROR` chung; production nên phân loại riêng **SYNTAX, DUPLICATE_JSON_KEY, DEPTH_LIMIT, NUMERIC_LIMIT**.
- Các dữ liệu ngoài phạm vi int thông thường vẫn được biểu diễn qua `BigInteger`, nhưng parser/resource limits và precision budget phải được cấu hình theo contract.
- Test dữ liệu đầu vào có thể đúng về schema nhưng **sai accuracy nghiệp vụ**; Java code chưa kết nối customer/product/price reference master.
- Toàn bộ tính tiền ở Java dùng `BigInteger`; chỉ dùng floating-point khi trình bày tỷ lệ KPI nếu cần, không dùng `double` để tính tiền.
- Mã so sánh phiên bản chỉ kiểm writer schema đã hỗ trợ; các **reader/consumer compatibility tests** thực sự còn cần chạy trên DTO/runtime/config của từng consumer.
- Không chạy một schema V2 validator trên raw V1 vì V2 hiện hành mới hơn; dispatcher theo `writerVersion` mới giữ được dữ liệu lịch sử.


## 18. JSON Schema: diễn đạt contract và giới hạn của schema validation

**JSON Schema** mô tả required fields, types, patterns, enum, `minItems`, `minimum` và cấu trúc nested. Nó giúp tự động hóa positive/negative schema tests, nhưng không thay thế kiểm **tổng tiền, external reference, duplicate event IDs hoặc độ đúng theo nguồn**.

### 18.1. Hợp đồng V1.1 theo Draft 2020-12

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderEventV1_1",
  "type": "object",
  "required": [
    "eventId", "schemaVersion", "orderId", "customerId",
    "items", "amountVnd", "eventAt", "status"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^EVT-[0-9]{3}$"
    },
    "schemaVersion": {"const": "1.1"},
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{3}$"
    },
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "qty", "unitPriceVnd"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "qty": {"type": "integer", "minimum": 1},
          "unitPriceVnd": {
            "type": "integer", "minimum": 0
          }
        },
        "additionalProperties": true
      }
    },
    "amountVnd": {
      "type": "integer", "minimum": 0
    },
    "eventAt": {
      "type": "string", "format": "date-time"
    },
    "status": {
      "enum": ["CREATED", "PAID"]
    },
    "sourceChannel": {
      "enum": ["WEB", "APP"]
    }
  },
  "additionalProperties": true
}
~~~

**Lưu ý bắt buộc khi triển khai:**

- `required` chỉ kiểm **tên thuộc tính xuất hiện**, không tự cấm JSON null; phải có `type` đúng hoặc enum không chứa null.
- `minLength:1` chấp nhận chuỗi chứa một dấu cách; nonblank sau trim là **custom rule** nếu hợp đồng yêu cầu.
- `format:"date-time"` có thể chỉ được coi là **annotation** tùy validator/draft/cấu hình. Phải bật format assertion hoặc kiểm timestamp bằng rule riêng.
- Kiểu `integer` của JSON Schema thường dựa trên **giá trị số nguyên theo toán học**; JSON lexical `2.0` có thể được chấp nhận. Nếu producer cấm dạng thập phân lexical, cần kiểm riêng ở raw/parser layer.
- `additionalProperties:true` là lựa chọn schema mở, không bảo đảm một consumer DTO **strict** chịu được field lạ.
- Schema không tự kiểm \(\sum qty\times unitPriceVnd = amountVnd\).
- `uniqueItems` kiểm trùng **toàn bộ phần tử**, không đủ để kiểm duplicate business `lineNo` hay event IDs.
- Parser có thể gộp duplicate object keys trước khi schema validator nhìn thấy. Nếu cần từ chối, bật strict parser trên raw.

### 18.2. V2 có sự khác biệt structural thực sự

Một **trích đoạn** V2:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["schemaVersion", "customer", "lines", "money"],
  "properties": {
    "schemaVersion": {"const": "2.0"},
    "customer": {
      "type": "object",
      "required": ["id"],
      "properties": {
        "id": {"type": "string", "minLength": 1}
      }
    },
    "lines": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "quantity", "unitPrice"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1},
          "unitPrice": {
            "type": "object",
            "required": ["amount", "currency"],
            "properties": {
              "amount": {"type": "integer", "minimum": 0},
              "currency": {"const": "VND"}
            }
          }
        }
      }
    },
    "money": {
      "type": "object",
      "required": ["amount", "currency"],
      "properties": {
        "amount": {"type": "integer", "minimum": 0},
        "currency": {"const": "VND"}
      }
    }
  }
}
~~~

Đây chỉ là **trích đoạn cho các field thay đổi**, chưa định nghĩa đầy đủ `eventId/orderId/eventAt/status/sourceChannel` của contract thực hành. Không dùng nó như một schema production hoàn chỉnh. Cần phối hợp schema version-specific với các common definitions và custom semantic rules.

### 18.3. Registry compatibility không thay consumer-driven contract tests

Ngay cả nếu schema registry chấp nhận V1.1 là một thay đổi backward-compatible, vẫn phải xác minh:

1. Reader có bỏ qua unknown fields không?
2. Reader có chấp nhận marker version 1.1 không hay cố định `"1.0"`?
3. DTO/ORM/SQL projection có phụ thuộc thứ tự field không?
4. Kết quả canonical giữ đúng amount VND, timezone và trạng thái không?
5. Các bản historical V1 có còn được đọc khi consumer nâng cấp không?
6. Các bộ dữ liệu V2 có bị consumer V1 đọc nhầm mà không có lỗi không?

Một schema registry có thể làm **gate tương thích cấu trúc**, nhưng tính đúng đắn cuối cùng cần **reader thực, integration test, business invariants và consumer acceptance**.

## 19. Kiểm thử cấu trúc không chỉ dành cho JSON

| Format | Kiểu thay đổi gây rủi ro | Kiểm thử cần chạy |
|---|---|---|
| JSON/REST/events | Rename, nested type, missing/null, enum mở rộng | Schema + semantics + reader matrix |
| CSV | Đổi thứ tự cột, header, delimiter, escaping | Reader theo tên cột vs theo vị trí |
| SQL tables/views | Add required column, rename/drop, type cast | DB migration + query contract + backfill |
| Avro | Writer/reader schema resolution, defaults/union | Registry mode + actual reader decoding |
| Protobuf | Reuse field number, unknown enum, JSON mapping | Wire/runtime compatibility, reserved numbers |
| Parquet | Optional/repeated nesting, precision/scale, logical types | File schema và physical reader |
| XML/XSD | Namespace, repeated nodes, optional fields | XSD + XPath/semantic tests |
| CDC envelopes | Thay đổi before/after, operation enum | Snapshot/change-event routing và replay |

### 19.1. CSV: đổi thứ tự cột cũng có thể breaking

~~~text
V1:
order_id,amount_vnd,status

V1.1:
order_id,status,amount_vnd,source_channel
~~~

Một reader **dựa vào tên header** có thể map lại vị trí an toàn. Một reader **dựa vào vị trí cột** có thể lấy `status` làm `amount_vnd`. Phải test đúng parser, quote/delimiter, encoding, null sentinel, và các trường hợp data có dấu phẩy/ngoặc kép, không chỉ so column names.

### 19.2. SQL DDL: expand → migrate → contract

Giả sử đổi `amount_vnd` thành `money_amount_vnd`:

1. **Expand:** thêm cột mới nullable, vẫn giữ cột cũ.
2. **Dual compatibility:** reader/writer mới hỗ trợ hai đại diện theo thứ tự ưu tiên có hợp đồng.
3. **Backfill:** chuyển historical data với checkpoint, counts và checksums/tổng tiền.
4. **Shadow compare:** đối chiếu theo business key, timestamp, currency và version.
5. **Deploy consumers:** kiểm mọi query, report, ORM, ETL và downstream consumer đã chuyển sang cột mới.
6. **Contract:** chỉ bỏ cột cũ sau khi hết replay/rollback horizon và có bằng chứng tương thích.

Ngay cả `ALTER TABLE ... ADD COLUMN` cũng có thể phá một consumer dùng `SELECT *` và positional mapping. Một thay đổi “chỉ thêm field” cần test **runtime semantics thực**, không chỉ diff DDL.

### 19.3. Avro, Protobuf, Parquet: đặc điểm riêng

- **Avro:** kiểm writer-reader schema resolution, default values, field/union evolution, và registry compatibility mode. Đừng suy mọi runtime an toàn chỉ từ một dòng báo schema compatible.
- **Protobuf:** giữ field numbers ổn định, reserve các số bỏ đi, test unknown fields/enum trong các language runtime được hỗ trợ. Đổi tên field có thể không đổi wire bytes nhưng vẫn ảnh hưởng JSON mapping hoặc generated code.
- **Parquet:** logical/physical type, decimal precision/scale, nested optional/repeated và partition schema có thể làm query các file nhiều version thất bại dù một file riêng lẻ đọc được.

**Quy tắc kết luận:** tương thích là quan hệ giữa **format + writer + reader + chính sách version + ý nghĩa nghiệp vụ**; không có một luật “additive luôn safe” áp dụng cho mọi định dạng.


## 20. Mutation testing và property-based testing

Golden fixtures cố định giúp phát hiện regression, nhưng cần thêm **boundary/mutation/property-based tests** để kiểm những cấu trúc chưa có trong bộ 14 records.

| Mutation | Kết quả mong đợi | Rule/chiều được bảo vệ |
|---|---|---|
| Bỏ `customerId` ở V1 | FAIL_CUSTOMER | Completeness |
| Đổi `customerId` thành JSON null | FAIL_CUSTOMER | Missing khác null |
| Đổi `amountVnd` từ number sang string | FAIL_AMOUNT_TYPE | Type validity |
| Đổi `items` array thành object | FAIL_ITEMS_ARRAY | Parent shape |
| `items=[]` | FAIL_ITEMS_EMPTY | Cardinality |
| Cho `items=[null]` | FAIL_LINE_OBJECT | Child type |
| `qty=0` hoặc `qty=-1` | FAIL_LINE_QUANTITY | Lower bound |
| `unitPriceVnd=-1` | FAIL_LINE_PRICE | Nonnegative |
| `amountVnd=99999` thay 100000 | FAIL_TOTAL_MISMATCH | Cross-field |
| `sourceChannel=null` ở V1.1 | FAIL_SOURCE_CHANNEL | Optional không có nghĩa nullable |
| `sourceChannel` bị omit ở V1.1 | PASS | Backward optional |
| `status=CANCELLED` ở V1.1 | FAIL_STATUS_ENUM | Closed enum |
| `status=CANCELLED` ở V2 | PASS domain nếu các field khác hợp lệ | Enum widening có policy |
| `eventAt` mất timezone | FAIL_EVENT_AT | Time representation |
| Đổi V1 `customerId` thành `customer.id` nhưng giữ marker V1 | FAIL_CUSTOMER | Rename breaking |
| Thêm object property key trùng tên | Strict parse reject | Duplicate-key ambiguity |
| `schemaVersion=3.0` | UNSUPPORTED_VERSION | Version dispatch |
| Root JSON scalar `42` | ROOT_OBJECT_REQUIRED | Root contract |
| Thay currency VND → USD ở V2 | FAIL_MONEY_CURRENCY hoặc FAIL_LINE_CURRENCY | Unit semantics |
| Unit price dạng số cực lớn | Limit/precision outcome minh bạch | Parser robustness |

### 20.1. Positive controls bắt buộc

Nếu chỉ tạo negative cases, một validator **luôn trả FAIL** vẫn có thể “phát hiện lỗi” 100%. Cần positive controls để bắt **false rejection**:

- V1 đúng với từng trường bắt buộc và tổng tiền đúng.
- V1.1 có `sourceChannel` và V1.1 omit `sourceChannel`: cả hai PASS.
- V2 nested money/customer/lines đúng và tổng khớp.
- `unitPrice=0` với `qty>0` PASS nếu sản phẩm được phép miễn phí.
- Object property order/whitespace thay đổi không làm đổi kết luận.
- Items reorder giữ tổng không đổi nếu nghiệp vụ không có sequencing rule; nếu có, test riêng theo ngữ nghĩa thứ tự.

Mỗi test cần assert **mã rule, JSON path, outcome, evaluation coverage và canonical amount** nếu PASS, không chỉ assert đã nhận HTTP status hay exception.

### 20.2. Generator và shrinkable counterexamples

~~~text
generate_valid_event(writer_version):
  choose exact versioned schema
  generate required ids and proper timestamp
  generate nonempty items or lines
  generate qty positive, price nonnegative
  declared_total := exact_sum(qty * price)
  choose status in version's enum
  return PASS fixture

mutate_one_field(seed,target_rule):
  mutate exactly one property/type/relationship
  preserve other constraints
  expect target rule to fail
  verify no false secondary total finding
~~~

Nếu property-based fuzzer tìm ra một lỗi, **shrink** về payload nhỏ nhất còn tái hiện lỗi, lưu vào golden regression corpus. Giới hạn độ sâu, kích thước document, độ dài string, số phần tử và numeric magnitude của generator để test runner không bị resource exhaustion.

### 20.3. Metamorphic invariants

Những biến đổi **thường không nên** đổi kết quả theo hợp đồng hiện tại: đổi thứ tự property của object, thêm whitespace giữa token JSON, dùng escape tương đương cho ký tự, thêm optional field hợp lệ hoặc chuyển V1 → V2 bằng adapter bảo toàn canonical fields.

Những biến đổi **phải làm đổi** kết quả: bỏ required field, đổi number thành string, đổi timezone sang chuỗi không offset, đổi currency, đổi cấu trúc nested mà không đổi schemaVersion hoặc thêm enum không có trong version.

**Đừng ghi đè positive seed bằng mutant rồi mất chứng cứ.** Ghi seed ID, mutation ID, expected rule/path và policy version; dữ liệu mutation chỉ để kiểm thử và không được trộn với event business thực.


## 21. Ma trận kiểm thử writer–reader và consumer-driven contracts

Chỉ test schema mới nhất có thể làm hỏng **consumer còn cũ** hoặc dữ liệu historical. Cần chạy một **ma trận các writer đang hoạt động/lưu trữ × các reader còn được hỗ trợ**, với kết quả có thể tái lập.

| Test target | Writer fixture | Reader | Expected |
|---|---|---|---|
| Baseline | W1 | R1 tolerant | PASS |
| Optional addition | W1.1 | R1 tolerant | PASS **nếu** reader bỏ qua extra field và cho marker 1.x |
| Strict reader | W1.1 | R1 strict | Reject được dự đoán trước hoặc phải nâng cấp |
| Backward read | W1 | R1.1 multi-reader | PASS |
| Current read | W1.1 | R1.1 multi-reader | PASS |
| Breaking shape | W2 | R1/R1.1-only | Reject rõ ràng, không silent data loss |
| New reader | W2 | R2-only | PASS |
| Historical replay | W1/W1.1 | R-multi | PASS và canonical values preserved |
| Mixed stream | W1, W1.1, W2 | R-multi | Dispatch đúng từng message |
| Unsupported future | W3 | R-multi | UNSUPPORTED_VERSION |
| Malformed raw | Không có writer version hợp lệ | Tất cả | PARSE_ERROR |
| Registry unavailable | Schema reference chưa truy cập được | Contract service | UNKNOWN/degraded, không fake PASS |
| Migration equivalence | V1 và V2 có cùng business values | Canonical adapters | Equal business fields |

### 21.1. Consumer-driven contract

Mỗi consumer quan trọng phải công bố những điều mình thực sự cần:

~~~text
consumer = FINANCIAL_REPORT
supported_writer_versions = [1.0, 1.1]
required_canonical_fields =
  [order_id, amount_vnd, currency_code, event_at]
unknown_field_policy = IGNORE
unknown_enum_policy = REJECT
timestamp_semantics = OFFSET_AWARE
on_unsupported_version = QUARANTINE
~~~

Một consumer khác yêu cầu `sourceChannel` thì cần reader version tương ứng hoặc fallback đã định nghĩa; không được **retroactively** đánh dữ liệu V1 là sai vì field này chưa từng là required trong V1. **Test ma trận phải dựa trên hợp đồng mỗi consumer**, không trộn mọi yêu cầu của consumer mới vào schema lịch sử.

### 21.2. Gating trong CI/CD

Một pipeline kiểm thử theo thứ tự:

1. Kiểm parser, schema, business rules cho **mọi supported writer version**.
2. Golden positive/negative/boundary fixtures, assert **outcome + reason/path**.
3. Consumer DTO/runtime tests với **strict/tolerant** settings thực.
4. Canonical equivalence tests cho tiền, currency, status, timestamp và event IDs.
5. Version routing/unsupported/missing version tests.
6. Reference/source-of-truth tests với snapshot đã pin.
7. DDL/file migration tests nếu có thay đổi physical data model.
8. Historical replay/forward compatibility tests.
9. Numeric overflow, payload size, depth, performance và timeout tests.
10. Idempotency, duplicate delivery, rollback/restore tests.
11. KPI numerator/denominator và schema adoption baselines.
12. Canary/shadow production verification và rollback readiness.

Trong CI, `NOT_RUN`, `UNKNOWN` hoặc **test bị skip vì dependency outage** không được mặc định tính vào PASS; phải có gate policy cho required tests. Nếu sản phẩm yêu cầu reader/writer full compatibility, một failure trong ma trận đã đăng ký có thể **chặn merge**, dù hàng nghìn unit tests khác PASS.

## 22. Chiến lược triển khai: mở rộng trước khi thu hẹp

Một thay đổi V1 → V2 nên tuân theo thứ tự:

~~~mermaid
flowchart TD
  A["Freeze V1 golden fixtures"] --> B["Deploy multi-reader/adapters"]
  B --> C["Replay old payloads + canonical compare"]
  C --> D{"Compatibility matrix PASS?"}
  D -- "Không" --> E["Block rollout"]
  D -- "Có" --> F["Canary W2 by producer/cohort"]
  F --> G["Shadow validate + version KPIs"]
  G --> H{"Error budget/semantic invariants PASS?"}
  H -- "Không" --> I["Rollback/correct + quarantine"]
  H -- "Có" --> J["Scale rollout, keep historical readers"]
  J --> K["Retire old readers after replay horizon"]
~~~

### 22.1. Dual-write và dual-read không được tạo double business effects

Nếu một order event được phát **song song V1 và V2** để đối chiếu:

- Giữ business event ID, writer version và source transaction identity nhất quán.
- Nếu hai representations mang cùng business event, **chỉ một** được gây side effect ở consumer production.
- Shadow topic/sink phải tách khỏi canonical publication, hoặc có **scoped idempotency key**.
- So canonical payload theo business fields và thời gian, không so raw JSON bytes của hai version.
- Không gộp duplicate transport delivery với một bản correction/version mới hợp lệ.
- Lưu event/source offsets, payload hash, version và reconciliation result.
- Chỉ bỏ old representation sau khi consumer migration và replay/rollback window kết thúc.

**Rollback không chỉ là đổi feature flag.** Nếu database đã drop cột V1 hoặc new writer đã thay nghĩa field mà old code không hiểu, rollback app có thể làm sai dữ liệu. Cần rollback **reader, storage schema, queued events, downstream commitments** như một kế hoạch nhất quán.

### 22.2. Historical replay và restatement

Khi chạy lại dữ liệu lịch sử:

~~~text
raw_payload_hash
writer_schema_version
schema_registry_id_or_contract_hash
reader_policy_version
normalization_version
reference_snapshot_id
evaluation_as_of
replay_run_id
canonical_version
publication_generation
idempotency_scope
~~~

Một event V1 đúng theo contract thời điểm cũ **không tự trở thành sai** vì V2 có thêm required fields. Nếu muốn đánh giá lại theo rule mới, tạo **evaluation version mới**, ghi rõ policy và source snapshot. Nếu canonical result/correction ảnh hưởng báo cáo đã phát hành, làm downstream restatement theo phê duyệt; không âm thầm overwrite đánh giá cũ.

## 23. Theo dõi schema drift và chất lượng sau deploy

| KPI | Mẫu số/grain | Ý nghĩa |
|---|---|---|
| **Parse success** | Parseable raw / all raw arrivals | Encoding/syntax integrity |
| **Known version coverage** | Supported version raw / parsed raw | Reader đã biết schema nào |
| **Contract pass conditional** | PASS / supported & fully evaluated | Độ đúng contract trên phần có thể đánh giá |
| **End-to-end readiness** | Publish-ready / all raw arrivals | Dữ liệu nào có thể cung cấp downstream |
| **Unsupported version rate** | UNSUPPORTED / parsed raw | Producer drift/registry mismatch |
| **Schema shape failure** | Structural FAIL / scoped supported | Type/required/cardinality errors |
| **Invalid field path count** | Findings theo JSON path/rule | Truy nguyên path thay đổi |
| **Evaluation coverage** | Rules executed / required rules | Không che validation bị bỏ |
| **Unknown-reference share** | UNKNOWN required rules / applicable rules | Master/registry outage |
| **Canonical discrepancy** | Canonical value mismatches / comparable pairs | Migration semantic errors |
| **Duplicate logical event IDs** | Duplicate groups/count theo namespace | Uniqueness/idempotency |
| **Late event coverage** | Late arrivals reviewed / late arrivals | Timeliness correction |
| **Drift by writer version** | Cohort counters per version | Canary/rollout isolation |
| **Rollback/restore success** | Replay consistent decisions | Recovery correctness |
| **Processing latency** | Parse/validate timings by version | Resource/SLO |

### 23.1. Tử số/mẫu số của bộ demo

\[
\mathrm{parseRate}=\frac{13}{14}
=\boxed{92{,}86\%}.
\]

\[
\mathrm{supportedGivenParse}=\frac{12}{13}
\approx\boxed{92{,}31\%}.
\]

\[
\mathrm{contractPassGivenSupported}=\frac{6}{12}
=\boxed{50\%}.
\]

\[
\mathrm{publishReadyRawRate}=\frac{6}{14}
\approx\boxed{42{,}86\%}.
\]

**Không trộn các tỷ lệ**: 6/12 chỉ phản ánh supported contract checks; 6/14 gồm chi phí thiếu parse/unsupported. Trong dữ liệu thực, các bản `reference UNKNOWN` phải giảm publish readiness nếu là gate bắt buộc, dù structure vẫn PASS.

### 23.2. Cảnh báo có phân tầng, tránh Simpson's paradox

Giả sử V1 pass rate 99% và V2 chỉ 70%; nếu tỷ lệ traffic V2 còn 1%, chỉ số gộp có thể vẫn rất đẹp. Cần báo **theo writer version, producer, tenant, endpoint, business date, canonical mapping version**, kèm số đếm tuyệt đối. Khi traffic chuyển giữa cohorts, tỷ lệ gộp có thể đổi do **thành phần dữ liệu**, không phải bản thân từng producer tốt hơn/xấu đi.

Cảnh báo cần xem sample size và impact:

- **CRITICAL:** canonical amount/currency sai, publish unsupported schema như PASS, duplicate financial effect.
- **HIGH:** lỗi version mới vượt ngưỡng canary, missing mandatory field tăng mạnh, canonical diff có tác động.
- **HIGH:** parse failure/unsupported tăng đột ngột, registry outage làm quá nhiều UNKNOWN.
- **WARNING:** latency tăng, field optional bắt đầu xuất hiện nhiều, tỷ lệ coercion/rewrite tăng.
- **DEGRADED/UNKNOWN:** rule chưa đủ coverage hoặc reference source chưa phản hồi.

Các mức/ngưỡng phải cấu hình theo SLA và rủi ro nghiệp vụ; **không dùng tỷ lệ 50% của bộ dữ liệu kiểm thử làm ngưỡng vận hành thật**.

### 23.3. Performance budget và resource limits

Parser và validator cần giới hạn:

~~~text
max_raw_bytes
max_json_nesting_depth
max_total_nodes
max_items_per_event
max_numeric_digits
max_string_length
max_validation_duration_ms
max_findings_per_event
max_replay_messages_per_run
~~~

Nếu vượt budget, ghi **LIMIT_EXCEEDED hoặc UNKNOWN**, lưu raw an toàn và quarantine; không tự PASS chỉ vì validator bị timeout trước khi thấy lỗi. Với JSON lồng sâu, quy tắc parser limits cần được kiểm trên **raw**, không phải chỉ sau khi dựng `jsonb` và phân bổ bộ nhớ.


## 24. Bài tập thực hành: nâng cấp contract cho một feed thanh toán

Một feed khác gửi **10 raw events** theo cùng ba schema V1, V1.1 và V2. Các nguyên tắc giống bộ ví dụ ở trên, nhưng bộ dữ liệu mới không dùng lại receipt IDs. Những trường không nêu là hợp lệ; các event khác nhau có eventId/orderId riêng, không có duplicate business IDs.

| Raw | Writer version | Dữ liệu/biến thể | Kết luận cần xác định |
|---|---|---|---|
| **C01** | 1.0 | V1 hợp lệ, 1 item qty1 × 100.000, total 100.000 | ? |
| **C02** | 1.0 | `items=[]`, amountVnd=0 | ? |
| **C03** | 1.1 | V1.1 hợp lệ, 1 item qty2 × 100.000, total 200.000; omit sourceChannel | ? |
| **C04** | 1.1 | `sourceChannel=null` | ? |
| **C05** | 1.1 | `status="CANCELLED"` | ? |
| **C06** | 2.0 | Nested money/lines hợp lệ, qty2 × 75.000, money.amount=150.000 | ? |
| **C07** | 2.0 | `money.currency="USD"`, các field khác VND | ? |
| **C08** | 2.0 | `lines[0].quantity="2"` string, total vẫn 150.000 | ? |
| **C09** | **3.0** | JSON parse được, cấu trúc tương tự V2, nhưng reader chưa hỗ trợ | ? |
| **C10** | Unknown | Raw JSON thiếu dấu ngoặc kết thúc | ? |

Giả định người viết sự kiện và consumer đã thống nhất `sourceChannel` optional-but-nonnullable trong V1.1; currency VND cố định; sum check không chạy khi qty sai type. Không có external reference check bắt buộc trong bộ câu hỏi này.

### 24.1. Câu hỏi

1. Phân loại kết quả chính của từng C01–C10 theo mã rule hoặc trạng thái.
2. Có bao nhiêu raw events, bao nhiêu parseable và bao nhiêu parse error?
3. Có bao nhiêu raw parse được nhưng unsupported version?
4. Có bao nhiêu supported events? Có bao nhiêu PASS và FAIL contract?
5. Tính **parse success rate**, nêu đúng mẫu số.
6. Tính **supported-given-parsed rate**.
7. Tính **contract-pass-given-supported rate**.
8. Tính **end-to-end ready-to-publish rate** trên tất cả raw.
9. Tổng tiền của những event PASS sau canonicalization là bao nhiêu VND?
10. Vì sao C02 có `amountVnd=0` mà vẫn FAIL?
11. C03 omit `sourceChannel` khác C04 `sourceChannel=null` ở đâu?
12. C05 có thể được consumer V2 chấp nhận chỉ vì V2 có enum CANCELLED không?
13. Vì sao C08 không được tự đổi `"2"` thành number rồi báo PASS?
14. Có nên ghi thêm `TOTAL_MISMATCH` cho C08 không?
15. C09 nên là `UNSUPPORTED_VERSION` hay `FAIL_LINE_PRICE`? Vì sao?
16. C10 có thể được chấm lỗi `missing customerId` hoặc `items=[]` ngay không?
17. Tính số raw bị chặn publish; phân biệt contract FAIL với parse/unsupported.
18. Một reader V1 strict exact version có chắc chấp nhận C03 không? Giải thích.
19. Viết một SQL query tính PASS count theo writer version và một query tìm raw bị bỏ quên khỏi kết quả validation.
20. Phác thảo test mutation chứng minh `amountVnd=99999` phải bị TOTAL_MISMATCH khi item sum 100000.
21. Đề xuất kiểm tra rằng migration của C01 V1 sang V2 không làm thay đổi amount, customer ID, status và event time.
22. Nếu producer V2 canary làm tăng canonical mismatch từ 0 lên 1% trong khi JSON parse vẫn 100%, nên xử lý ra sao?
23. Nếu source reference master bị outage, một event đúng structure có thể được FINAL PASS về accuracy không?
24. Nêu ít nhất sáu trường hợp cần test backward/forward compatibility.
25. Một event V1 đúng theo schema cũ có tự FAIL khi V2 thêm required `customer` object không?
26. Nếu producer dual-write cùng một business event ở V1 và V2, hai records có được tính là hai business orders không?
27. Nêu ít nhất 12 metadata quan trọng để tái lập đánh giá sau sáu tháng.
28. Viết công thức/định nghĩa ba nhóm kết quả `FAIL`, `UNKNOWN`, `NOT_EVALUATED`.
29. Nêu ít nhất sáu kiểm thử resource/robustness cho parser và nested validation.
30. Thiết kế điều kiện **chặn deploy** khi kết quả compatibility matrix không đạt.

## 25. Đáp án gợi ý và giải thích

### 25.1. Phân loại kết quả từng raw

| Raw | Outcome | Lý do |
|---|---|---|
| C01 | **PASS** | V1 đúng và tổng khớp |
| C02 | **FAIL_ITEMS_EMPTY** | Mảng rỗng, vi phạm `minItems=1` |
| C03 | **PASS** | sourceChannel được phép omit trong V1.1 |
| C04 | **FAIL_SOURCE_CHANNEL** | Property xuất hiện dưới dạng JSON null, không thuộc enum |
| C05 | **FAIL_STATUS_ENUM** | V1.1 chỉ cho CREATED/PAID |
| C06 | **PASS** | V2 nested schema và amount đúng |
| C07 | **FAIL_MONEY_CURRENCY** | Root currency không phải VND |
| C08 | **FAIL_LINE_QUANTITY** | JSON string `"2"` thay vì integer number |
| C09 | **UNSUPPORTED_VERSION** | Reader chưa có contract V3 |
| C10 | **PARSE_ERROR** | Raw malformed, không tạo được JSON tree |

**Câu 2–4.** Có **10 raw**, **9 parseable**, **1 parse error (C10)**; trong 9 parseable có **1 unsupported (C09)**. Có **8 supported** (C01–C08), gồm **3 PASS** (C01, C03, C06) và **5 contract FAIL**.

**Câu 5.** Parse success \(9/10=\boxed{90\%}\) trên **mọi raw arrivals**. Không loại C10 trước khi tính mẫu số.

**Câu 6.** Supported given parsed \(8/9\approx\boxed{88{,}89\%}\). Đây là tỷ lệ sau khi parser hoạt động, không phải tỷ lệ publish.

**Câu 7.** Contract pass among supported \(3/8=\boxed{37{,}5\%}\). C09 không được đưa vào mẫu số này vì reader chưa có validator, không phải được xác nhận contract FAIL.

**Câu 8.** Ready-to-publish trong scope demo \(3/10=\boxed{30\%}\). Số này bao gồm tác động của parse fail, unsupported version và contract FAIL.

**Câu 9.** Tổng canonical amounts cho ba PASS:

\[
100000+200000+150000
=\boxed{450000\ \mathrm{VND}}.
\]

Không tự cộng money values của các bản FAIL để lập tổng doanh thu; giá trị có thể chưa đủ bằng chứng.

**Câu 10.** C02 có `items=[]`, vi phạm **cardinality** dù tổng 0 hợp với quy ước phép cộng trên tập rỗng. Hard gate yêu cầu ít nhất một item; **ALL trên array rỗng không làm một order hợp lệ**.

**Câu 11.** C03 **không có property** sourceChannel, hợp lệ vì optional. C04 **có property** với JSON null, không thuộc enum `WEB|APP`; optional không có nghĩa nullable.

**Câu 12.** Không. **C05 là sự kiện gắn schemaVersion 1.1**, nên phải dùng validator V1.1. V2 mở enum CANCELLED không làm một raw V1.1 tự được chấp nhận hoặc trở thành V2 khi chưa có migration/version event hợp lệ.

**Câu 13.** `"2"` là JSON string; V2 contract yêu cầu JSON integer number. Coercion có thể gây ambiguity và che producer regression. Nếu có normalization policy được phê duyệt, phải giữ raw và transformation version, kiểm lại canonical; không im lặng sửa trong validator.

**Câu 14.** Không. C08 có line quantity sai type nên phép tổng **NOT_EVALUATED** vì thiếu tiền đề. Lỗi có chứng cứ là FAIL_LINE_QUANTITY; không tạo một mismatch thứ hai từ dữ liệu chưa được tính hợp lệ.

**Câu 15.** C09 nên **UNSUPPORTED_VERSION**, vì reader chưa biết contract của V3. Dù payload hiện trông giống V2, không có quyền gọi V3 business PASS/FAIL theo V2. Isolate/quarantine, làm rõ contract hoặc nâng cấp reader.

**Câu 16.** Không. C10 chưa parse được nên không có cấu trúc nested đáng tin. Lỗi là **PARSE_ERROR**, các field rules **NOT_EVALUATED**. Không nhân lỗi “missing child” do parser thất bại.

**Câu 17.** Có **7 raw không ready-to-publish**: 5 contract FAIL, 1 unsupported, 1 parse error. Đây là **blocked raw count=7/10**, khác “5 contract-invalid events”. Không gộp unsupported với chứng cứ business fail.

**Câu 18.** Không chắc. Reader V1 strict có thể reject schemaVersion `1.1` hoặc extra properties ngay cả khi optional. Chỉ reader tolerant với 1.x/version dispatch và semantics phù hợp mới chấp nhận, phải test runtime.

**Câu 19.** Phác thảo:

~~~sql
SELECT
    writer_version,
    COUNT(*) FILTER (WHERE primary_outcome='PASS')
      AS pass_count,
    COUNT(*) FILTER (
      WHERE primary_outcome LIKE 'FAIL_%'
    ) AS contract_fail_count
FROM validation_results
GROUP BY writer_version;

SELECT raw.receipt_id
FROM raw_events AS raw
LEFT JOIN validation_results AS v
  ON v.receipt_id=raw.receipt_id
WHERE v.receipt_id IS NULL;
~~~

Hai query dùng **tên bảng giả định** `validation_results/raw_events`; trong demo có thể thay bằng `dq_contract_results/dq_contract_raw`. Query thứ hai quan trọng để phát hiện raw bị mất khỏi evaluation population khi một JOIN/cast thất bại.

**Câu 20.** Từ một seed V1 với qty2 × price50000 = 100000, đổi `amountVnd` thành JSON number **99999** (không đổi type), kỳ vọng **FAIL_TOTAL_MISMATCH** và chênh **1 VND**. Golden test phải so rule/path, không chỉ “reject”.

**Câu 21.** Tạo cặp payload cùng meaning: V1 `customerId=C100, amountVnd=150000`; V2 `customer.id=C100, money.amount=150000, currency=VND`. Sau canonicalization, so `customer_id, order_id, amount_vnd, currency_code, status, event_at` và số item; chỉ chấp nhận khi tất cả fields cần thiết tương đương.

**Câu 22.** **Chặn mở rộng canary** và điều tra ngay canonical mismatches; có thể rollback hoặc quarantine V2 theo impact. Parse 100% chỉ nói syntax okay, không chứng minh money/status đã được chuyển đúng. So source/tenant/version/snapshot và kiểm downstream có side effect chưa.

**Câu 23.** Nếu accuracy reference là required rule, **không** FINAL PASS chỉ dựa trên schema. Khi master outage, accuracy rule **UNKNOWN** và publication gate theo policy phải giữ lại hoặc yêu cầu risk acceptance. Không đánh sự kiện FAIL_REFERENCE_MISSING khi chưa truy được nguồn.

**Câu 24.** Ví dụ: (1) R1 strict với W1.1; (2) R1 tolerant với W1.1; (3) R1.1 đọc W1 historical; (4) R1.1 đọc W1.1; (5) R1-only nhận W2; (6) R2-only nhận W1; (7) R-multi đọc cả ba; (8) reader unknown V3. Phải xác định `expected PASSED/REJECTED` cho từng cặp.

**Câu 25.** Không. Dữ liệu V1 lịch sử được kiểm theo **contract V1** (hoặc adapter R-multi); V2 required `customer` object không thể dùng để retroactively coi V1 missing nếu chưa định nghĩa một policy revalidation/migration mới.

**Câu 26.** Không. Hai representations của cùng business event cần một idempotency scope và **một business side effect**. Có thể có hai raw deliveries và hai schema validations, nhưng số logical orders phải theo khóa, version và source authority; không đếm hai order.

**Câu 27.** Gợi ý `receipt_id, source_system, tenant_id, source_event_id, source_partition, source_offset, raw_payload_hash, raw_writer_schema_version, schema_registry_id, reader_policy_version, normalization_version, validation_run_id, evaluated_at, business_event_at, reference_snapshot_id, status, reason_code, json_path, canonical_version, publication_generation, supersedes_version, approval, downstream_ack`.

**Câu 28.** `FAIL`: rule thực sự chạy trên input có đủ tiền đề và quan sát được vi phạm. `UNKNOWN`: chưa có đủ external evidence hoặc runtime/registry outage. `NOT_EVALUATED`: rule con không được chạy vì parent không parse, shape sai hoặc dependency precondition FAIL. Không tính UNKNOWN/NOT_EVALUATED vào pass numerator.

**Câu 29.** Ví dụ input bytes cực lớn; array vài triệu elements; nesting depth cực sâu; số có rất nhiều chữ số/exponent; string dài/Unicode edge cases; duplicate object key; malformed escape/encoding; parser timeout; repeated retries làm quá tải quarantine. Mỗi test có expected **LIMIT_EXCEEDED/ERROR CLASS**, resource budget, không được silent PASS.

**Câu 30.** Nếu bất kỳ required row trong compatibility matrix đổi từ PASS thành reject không được duyệt, canonical business value lệch, required test NOT_RUN/UNKNOWN hoặc mutation rule FAIL không bị bắt, **dừng merge/deploy**. Ghi rõ consumer, writer version, schema hash, fixture và reason. Rollout chỉ tiếp tục khi compatibility contract được sửa/duyệt và kiểm lại đủ evidence.


## 26. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách kiểm soát |
|---|---|---|
| Parser không lỗi nghĩa là dữ liệu PASS | Wrong type, null, domain, money mismatch vẫn lọt | Schema + business rule |
| Dùng schema latest cho mọi raw | Historical V1 bị từ chối hoặc V3 bị ép vào V2 | Version dispatch + historical fixtures |
| Chỉ kiểm writer mới với reader mới | Consumer cũ chưa nâng cấp bị hỏng | Full writer–reader matrix |
| Đặt optional field thành required ở reader mới | Old writer không có field bị reject | Backward tests |
| Tự coi additive field luôn safe | Strict parser/DTO có thể reject field mới | Consumer runtime tests |
| Thêm enum mà không test exhaustive switch | Consumer cũ có thể crash/silent default | Enum compatibility assertions |
| Đổi `amount` từ VND sang nghìn VND nhưng type vẫn number | Sai tiền mà schema pass | Semantic golden values + unit policy |
| Lấy JSON string `"2"` làm number 2 | Che producer regression | Type gate, versioned normalization |
| Tính sum khi qty/price invalid | False TOTAL_MISMATCH hoặc query exception | Rule dependency |
| Đánh mảng rỗng là ALL PASS | Vacuous truth | minItems/nonempty guard |
| Gộp JSON missing với JSON null | Wrong reason và completeness metrics | Property existence + type |
| Truyền raw tới JSONB trước khi kiểm duplicate keys | Parser có thể xóa bằng chứng trùng | Raw-preserving strict parser |
| Dùng `DISTINCT eventId` xóa mutant/collision | Mất raw evidence và biến mẫu số | Raw receipt vs logical event grain |
| Dùng `WHEN OTHERS` và gọi mọi lỗi là syntax | Che DB/service/resource failure | Phân loại SQLSTATE/exception |
| Không assert reason/path | Validator luôn reject cũng “đạt” negative tests | Positive + negative + exact outcomes |
| Chỉ kiểm bộ fixture mới | Historical replay regression không thấy | Golden old-version corpus |
| Registry offline mà cho PASS | Không biết schema được kiểm | UNKNOWN/quarantine |
| Bỏ unsupported khỏi dashboard | Tỷ lệ contract pass bị làm đẹp | Coverage + unsupported metrics |
| Lấy `6/12` thay cho `6/14` | Giấu raw chưa validate/publish | Conditional vs end-to-end denominators |
| Dual-write V1/V2 tạo hai business side effects | Trùng order/payment | Idempotency + shadow sink |
| Drop cột/reader cũ ngay sau canary | Rollback/replay vỡ | Expand-migrate-contract |
| Không giới hạn input size/depth | CPU/memory exhaustion | Parser budgets và isolation |
| Ghi PII nguyên văn vào finding log | Rủi ro lộ dữ liệu | Safe reason/path/hash, ACL |
| Ghi đè kết quả lịch sử sau rule update | Không tái lập báo cáo cũ | Versioned evaluation/restatement |
| Không theo dõi số test NOT_RUN | Test suite xanh giả | Required evidence coverage gate |

## 27. Checklist triển khai kiểm thử cấu trúc và schema evolution

- [ ] Xác định **producer, consumer, source, tenant, business entity grain**.
- [ ] Ghi rõ **raw writer version** và **reader/validator policy version**.
- [ ] Có **schema registry hoặc contract manifest** theo version, không chọn latest mù.
- [ ] Phân loại rõ **PARSE_ERROR, ROOT_INVALID, UNSUPPORTED_VERSION, CONTRACT_FAIL, UNKNOWN, NOT_EVALUATED và PASS**.
- [ ] Giữ raw payload/hash và source offset để tái lập dữ liệu lỗi.
- [ ] Phân biệt **required, optional, nullable, missing, JSON null và SQL NULL**.
- [ ] Kiểm **nested object/array shape** trước child rules và numeric casts.
- [ ] Kiểm array cardinality, item type, enum, range và timestamp có timezone.
- [ ] Có positive fixtures trên **tất cả supported versions**.
- [ ] Có negative fixtures: syntax, wrong type, missing, null, empty, out-of-range, bad enum.
- [ ] Có boundary tests `qty=0`, `unitPrice=0`, decimal, numeric limits, timezone.
- [ ] Có mutation/property-based/metamorphic tests và shrinkable regressions.
- [ ] Có business cross-field tests cho đúng **formula/currency/rounding version**.
- [ ] Không báo total mismatch khi **thiếu tiền đề**, ghi NOT_EVALUATED.
- [ ] Có test duplicate raw object keys bằng strict parser.
- [ ] Có test duplicate event IDs, idempotent redelivery và correction version.
- [ ] Có ma trận **old/new writer × old/new reader**, gồm strict/tolerant settings.
- [ ] Có consumer-driven tests cho runtime DTO, schema projection, config và enum.
- [ ] Có canonical equivalence tests cho **amount, currency, status, identity và event time**.
- [ ] Có tests cho **historical replay**, backfill và snapshot/version selection.
- [ ] Có test DB/CSV/Avro/Protobuf/Parquet schema evolution nếu hệ thống sử dụng.
- [ ] Có validation coverage/run status; **NOT_RUN/UNKNOWN không thành PASS**.
- [ ] Có KPI raw parse, supported-version, contract conditional, end-to-end readiness.
- [ ] Phân tích KPI theo **writer version, producer, tenant, business date và cohort**.
- [ ] Có size/depth/element/numeric-digit/time budgets chống resource exhaustion.
- [ ] Có quarantine/retry cho malformed, unsupported và reference outage.
- [ ] Có plan **expand → dual-read → shadow → canary → rollback → retire old**.
- [ ] Dual-write có idempotency, không gây nhân đôi business side effects.
- [ ] Có rollback plan cho storage schema, code, events đang queue và downstream.
- [ ] Có audit: schema hash, raw hash, policy version, golden case ID và result.
- [ ] Có source reference/as-of contract để tách schema correctness khỏi accuracy.
- [ ] Có review/approval cho những thay đổi breaking hoặc semantic changes.
- [ ] Không sửa hoặc xóa historical evaluation không có version.
- [ ] Chỉ công bố quality PASS khi **required rule coverage hoàn chỉnh** theo policy.

## 28. Ghi nhớ

- **Dữ liệu parse được chưa chắc hợp lệ.** Kiểm cấu trúc, kiểu, miền, quan hệ giữa trường và nguồn tham chiếu là các lớp khác nhau.
- **Schema version là hợp đồng giữa writer và reader.** Đổi tên, nesting, type, enum hoặc ngữ nghĩa có thể breaking ngay khi JSON vẫn đúng cú pháp.
- **V1.1 chỉ thêm optional field** có thể tương thích nếu reader chấp nhận marker version và unknown fields; không tự coi an toàn với mọi runtime.
- **V2 chuyển từ amountVnd/items sang money/lines** phải có version dispatch và adapter; không ép dữ liệu V1 qua schema V2.
- **Positive + negative + boundary + mutation + historical replay** cùng cần thiết; chỉ test một hướng dễ bỏ false reject/silent accept.
- **Golden assertions phải kiểm reason/path và canonical values**, không chỉ số exception.
- **Đúng shape không chứng minh accuracy**; dữ liệu tiền và định danh cần reference/ledger đáng tin theo as-of.
- **Khi rule con thiếu tiền đề, kết luận NOT_EVALUATED**, không tạo một mismatch giả cũng không tính PASS.
- Trong bộ mẫu có **14 raw, 13 parseable, 12 supported, 6 PASS, 6 contract FAIL, 1 unsupported và 1 parse error**.
- Tỷ lệ **6/12=50%** là conditional contract pass; tỷ lệ **6/14≈42,86%** là readiness trên toàn raw. Mẫu số là một phần của định nghĩa KPI.
- **Canonicalization phải giữ đơn vị tiền, event time, identity, status và source version**; lỗi semantic có thể nghiêm trọng hơn một lỗi parser.
- **Canary, shadow diff, idempotency và rollback** bảo vệ dữ liệu khi producer/consumer triển khai lệch phiên bản.
- **Unknown version, registry outage, parser limit và missing reference** không được âm thầm biến thành PASS.
- **STEP 4 hoàn thiện nội dung kỹ thuật; Content QA chuyên môn được tiến hành ở bước kiểm riêng**, không thể suy “test fixtures đã mô tả” là code đã được thực thi trong quá trình soạn.

Trong **DATA_QUALITY**, kiểm thử lỗi cấu trúc và thay đổi phiên bản dữ liệu là cách bảo vệ **ý nghĩa nghiệp vụ xuyên suốt vòng đời của schema**, không phải chỉ so hai tập tên trường. Khi pipeline lưu raw có bằng chứng, định tuyến theo writer version, kiểm đầy đủ từng rule, đo coverage minh bạch, đối chiếu canonical semantics và triển khai theo ma trận consumer với khả năng rollback, tổ chức có thể duy trì **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** ngay cả khi dữ liệu và ứng dụng tiếp tục thay đổi.
