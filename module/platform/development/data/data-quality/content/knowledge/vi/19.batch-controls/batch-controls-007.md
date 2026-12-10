# Phát hiện thay đổi cấu trúc và thay đổi ý nghĩa dữ liệu nguồn

Một nguồn đơn hàng vẫn gửi JSON hợp lệ, trường `amount_minor` vẫn là số nguyên, số bản ghi vẫn đủ và pipeline không báo lỗi. Tuy nhiên, sau một lần triển khai, nguồn đổi ý nghĩa của `amount_minor` từ **số tiền ròng dùng cho đối soát** thành **số tiền gộp gồm thuế**. Bộ kiểm tra chỉ quan sát tên trường và kiểu dữ liệu sẽ cho phép lô đi qua, trong khi báo cáo tài chính có thể sai hàng loạt.

Ở một thay đổi khác, nguồn thêm trường `promotion_code` tùy chọn. Cấu trúc dữ liệu đã đổi, nhưng những consumer chỉ đọc các trường cũ có thể tiếp tục hoạt động an toàn nếu hợp đồng cho phép và không phát sinh rủi ro bảo mật. **Không phải mọi thay đổi cấu trúc đều gây lỗi; không phải mọi thay đổi ý nghĩa đều làm cấu trúc đổi.**

Bài **“Phát hiện thay đổi cấu trúc và thay đổi ý nghĩa dữ liệu nguồn”** thuộc chương **Kiểm soát theo lô**, mô-đun **DATA_QUALITY**. Trong mô-đun này, chất lượng dữ liệu được đánh giá qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, thiết kế quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và xây kiểm soát bằng **SQL/PostgreSQL và Java**.

> **Nguyên tắc:** Kiểm tra cấu trúc trả lời **“dữ liệu có thể được hiểu đúng định dạng không?”**. Kiểm tra ngữ nghĩa trả lời **“giá trị này còn có cùng ý nghĩa để consumer sử dụng không?”**. Hai câu hỏi cần **hợp đồng, bằng chứng và cổng kiểm soát riêng**, gắn với cùng snapshot của lô.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **schema drift**, **semantic drift**, **distribution drift**, **data-quality incident** và **thay đổi nghiệp vụ được phê duyệt**.
2. Thiết kế **schema contract** và **semantic contract** có version, mức hạt, phạm vi, thời gian hiệu lực, đơn vị và chủ sở hữu.
3. Phát hiện thêm/xóa/đổi tên trường, đổi kiểu, đổi bắt buộc/tùy chọn, đổi nested path, enum, độ chính xác thập phân và định dạng thời gian.
4. Phát hiện thay đổi ngầm về **định nghĩa tiền, mã trạng thái, đơn vị, múi giờ, business key, NULL, phạm vi quần thể và cách tính metric**.
5. Đánh giá **backward/forward compatibility** theo consumer thay vì mặc định schema mới là tốt hoặc xấu.
6. Thiết lập checkpoint ở **tiếp nhận, vùng tạm và đầu ra**, ưu tiên kiểm tra bất biến nghiệp vụ và đối soát theo khóa.
7. Phân biệt tín hiệu thống kê (tỷ lệ, phân bố, anomaly) với **chứng cứ xác minh ý nghĩa**.
8. Viết PostgreSQL để quản lý schema contract, profile trường của JSON batch, so cấu trúc và đối soát tiền với nguồn chuẩn.
9. Viết Java 17+ để tổng hợp các kiểm tra thành **PASS, READY_WITH_LIMITATIONS, BLOCK và UNKNOWN** mà không tự bỏ qua bằng chứng thiếu.
10. Thiết kế quy trình phê duyệt thay đổi, dual-read/dual-write, canary, replay, restatement, giám sát và bài tập có lời giải.

## 2. Bản chất của các loại thay đổi

| Loại thay đổi | Ví dụ | Thường phát hiện bằng | Kết luận mặc định |
|---|---|---|---|
| **Cấu trúc (*schema drift*)** | `amount_minor` từ number sang string | So schema, type profile | Cần xét tương thích/parser |
| **Cấu trúc** | Thêm `promotion_code` tùy chọn | So field set, field descriptor | Có thể cho phép theo contract |
| **Cấu trúc** | Xóa `currency_code` bắt buộc | Required-field check | Thường BLOCK |
| **Ý nghĩa (*semantic drift*)** | `amount_minor` từ net sang gross | Semantic contract, ledger/reference | Không phát hiện chỉ qua JSON type |
| **Ý nghĩa** | `PAID` trước là đã thanh toán, sau là đã tạo yêu cầu thu | Status taxonomy/effective date | Consumer cũ có thể đọc sai |
| **Ý nghĩa** | `event_at` đổi từ event time UTC sang thời điểm server local | Time contract, cross-check | Có thể sai thứ tự và SLA |
| **Phân bố (*distribution drift*)** | `CASH` giảm từ 60% xuống 20% | Data profiling, TVD, PSI | Tín hiệu, chưa chắc lỗi |
| **Vận hành/source scope** | Mất một partition nhưng các hàng còn lại vẫn đúng schema | Manifest/key reconciliation | Thiếu dữ liệu, không phải schema drift |
| **Thay đổi được duyệt** | Ra mắt phương thức thanh toán mới | Change approval + enum mapping | Cần version, không gọi lỗi tự động |

**Schema drift** là thay đổi về hình dạng/kiểu/khả năng đọc của dữ liệu. **Semantic drift** là thay đổi về ý nghĩa mà consumer gán cho giá trị, công thức, miền, thời gian hoặc tập đối tượng. **Distribution drift** là dịch chuyển thống kê của các quan sát; nó có thể gợi ý semantic drift nhưng **không chứng minh** semantic drift.

### 2.1. Phân biệt “không phát hiện thay đổi” với “không có thay đổi”

Một kiểm tra cấu trúc chỉ thấy:

```json
{
  "event_id": "E101",
  "amount_minor": 110000,
  "currency_code": "VND"
}
```

Nếu hợp đồng chỉ quy định `amount_minor` là JSON number, bản ghi **đúng cấu trúc**. Muốn biết 110.000 là **net**, **gross**, **amount sau chiết khấu**, **amount trước refund** hay **đơn vị nhỏ nhất của tiền tệ nào**, cần semantic contract và chứng cứ độc lập.

### 2.2. Vì sao lỗi ngữ nghĩa nguy hiểm hơn một số lỗi cấu trúc?

Lỗi cấu trúc rõ như mất trường bắt buộc thường làm parser/gate thất bại. Đổi nghĩa của một trường vẫn hợp lệ về kiểu có thể **đi qua mọi bước parse, chuẩn hóa, lưu bảng và dashboard**. Số liệu trở nên sai một cách có hệ thống, khó phát hiện nếu không có:

- định nghĩa business được version hóa;
- kiểm tra bất biến theo nghiệp vụ;
- đối soát với nguồn tham chiếu độc lập;
- hồ sơ phân bố và kiểm tra thay đổi bất ngờ;
- quyết định của domain owner về hiệu lực thay đổi.

Không nên chờ sai tiền xuất hiện trên báo cáo cuối mới lần ra thay đổi ở nguồn.

## 3. Ví dụ xuyên suốt: schema đổi nhẹ, semantics đổi nghiêm trọng

Giả sử nguồn `ORDER_API` có một batch **10.000 đơn**, mỗi đơn có cùng giá trị minh họa:

| Thuộc tính | Hợp đồng v1 | Lô mới sau triển khai |
|---|---|---|
| `event_id` | Chuỗi bắt buộc, unique theo source | Không đổi |
| `amount_minor` | Integer; **tiền net dùng quyết toán** | Integer; **tiền gross gồm thuế** |
| `currency_code` | `VND`, bắt buộc | `VND`, không đổi |
| `status` | `PAID` nghĩa là đã xác nhận thu tiền | Không đổi trong ví dụ |
| `promotion_code` | Chưa tồn tại | Thêm trường nullable/tùy chọn |
| `tax_minor` | Ledger lưu riêng 10.000 VND/đơn | Không được source cung cấp qua `amount_minor` |

Giả định **không refund, phí khác hoặc chiết khấu**, và ledger có thẩm quyền xác nhận cho từng đơn:

```text
net_amount_minor   = 100000 VND
tax_minor          =  10000 VND
gross_amount_minor = 110000 VND
```

Lô cũ chứa `amount_minor=100000`; lô mới chứa `amount_minor=110000`, trong khi consumer Finance **vẫn diễn giải nó là net**. Đây là ví dụ cố ý đơn giản để kiểm tra phép tính; **trong sản xuất không mặc định gross−tax=net** nếu có phí, hoàn tiền, rounding hoặc các thành phần khác.

### 3.1. Hai tín hiệu khác nhau

**Tín hiệu cấu trúc:** trường `promotion_code` mới xuất hiện. Đây là **EXTRA_FIELD**; nó có thể tương thích cho reader chấp nhận trường phụ và có kiểm soát quyền/PII.

**Tín hiệu ngữ nghĩa:** `amount_minor` không đổi tên/kiểu nhưng khác nghĩa. Kiểm tra schema có thể không thấy lỗi, song đối soát theo từng `event_id` với ledger net sẽ báo **10.000 key mismatch** trong tập minh họa.

Tổng tiền:

\[
\begin{aligned}
\mathrm{Net}_{\mathrm{ledger}}
 &=10{,}000\times100{,}000
 =1{,}000{,}000{,}000\ \text{VND},\\
\mathrm{Amount}_{\mathrm{source,new}}
 &=10{,}000\times110{,}000
 =1{,}100{,}000{,}000\ \text{VND}.
\end{aligned}
\]

Chênh lệch **100.000.000 VND**, tương đương **10% so với tổng net của ledger**. Việc thấy tỷ lệ tăng 10% **không đủ để chứng minh nguyên nhân là thuế**: còn có thể do khuyến mãi, population shift, lỗi JOIN hoặc nhiều yếu tố khác. Bằng chứng quyết định là **định nghĩa contract, thông tin release và đối soát theo khóa/đơn vị**.

### 3.2. Kết luận theo consumer

| Consumer | Cần trường nào? | Rủi ro | Quyết định minh họa |
|---|---|---|---|
| **FINANCE_SETTLEMENT** | `amount_minor` là net và đối soát từng đơn | Quyết toán sai | **BLOCK**; chưa được diễn giải amount mới là net |
| **OPS_ORDER_COUNT** | Chỉ `event_id`, `status` và đếm đơn theo cùng định nghĩa | Có thể tiếp tục nếu nguồn đủ, status đúng và không lộ trường sai | **READY_WITH_LIMITATIONS** sau approval + chỉ xuất các trường an toàn |
| **DATA_EXPLORATION** | Có thể dùng schema mới để khảo sát | Cần biết version, hạn chế diễn giải amount | Chỉ sử dụng có gắn nhãn, chưa được báo cáo tiền chính thức |

**Không “nới” hợp đồng Finance để đi qua gate**. Nếu nghiệp vụ thực sự đổi sang gross, phải công bố trường hoặc semantic version mới, điều chỉnh consumer có kiểm thử và giữ định nghĩa net cho các báo cáo cần net.

## 4. Hai hợp đồng: schema contract và semantic contract

### 4.1. Schema contract mô tả hình dạng

Ví dụ:

```yaml
dataset_id: orders
source_system: ORDER_API
schema_version: orders-json-v2
format: json-object
fields:
  event_id:       {type: string, required: true}
  order_id:       {type: string, required: true}
  amount_minor:   {type: integer, required: true}
  currency_code:  {type: string, required: true}
  status:         {type: string, required: true}
  promotion_code: {type: string, required: false}
additional_fields_policy: reviewed-optional-only
```

Schema contract cần mô tả **nested paths**, field names/case, JSON type, parse rule, nullability, độ dài, decimal scale, requiredness, enum và khả năng mở rộng. Trên JSONB, `jsonb_typeof` trả `number` cho cả số nguyên và thập phân; do đó cần thêm **integer/precision validation**, không chỉ type.

### 4.2. Semantic contract mô tả ý nghĩa

```yaml
dataset_id: orders
semantic_version: orders-finance-v1
grain: (tenant_id, source_system, event_id)
event_id_meaning: source-immutable-event-identifier
amount_minor:
  meaning: net_settled_amount
  unit: VND_minor
  currency_source: currency_code
  rounding: exact_integer_minor_units
  tax_policy: tax_excluded
  refund_policy: approved-business-rules
status:
  PAID: funds-captured-and-confirmed
time:
  event_at: business-event-time-UTC
effective_from: 2026-01-01T00:00:00Z
consumer_owner: finance-data-owner
```

Đây là **mẫu nội dung minh họa**, không phải file cấu hình được tạo trong tác vụ này. Các giá trị `meaning` phải khớp với hợp đồng thật của nguồn và consumer.

### 4.3. Những metadata không thể thiếu

1. **Dataset/source/tenant** và quy tắc chọn population.
2. **Grain và business key**: một order, một order line, một sự kiện cập nhật hay một giao dịch tiền?
3. **Schema version** cùng danh sách field và nullability.
4. **Semantic version** và business glossary/định nghĩa tính toán.
5. **Đơn vị/precision/currency**; khoảng thời gian có hiệu lực.
6. **Enum/taxonomy/reference version** và mapping theo thời gian.
7. **Null/default policy**: `NULL`, `0`, `UNKNOWN` có khác nhau?
8. **Bảo mật và purpose**: một trường mới có thể chứa PII; được phép đọc/lưu không?
9. **Compatibility policy** theo từng consumer.
10. **Evidence**: manifest, source release ticket, domain approval và hash của descriptor.
11. **Time semantics**: timezone, event time, processing time, late-data SLA.
12. **Owner, effective date, deprecation và rollback plan**.

Một contract không có định nghĩa nghiệp vụ của trường tiền chưa đủ để chứng minh **đúng nghĩa** dù mọi field đều đúng type.

## 5. Phiên bản và tương thích: thay đổi gì, ai sẽ bị ảnh hưởng?

### 5.1. Backward và forward compatibility

Trong giao tiếp producer/consumer:

- **Backward compatibility (reader mới đọc dữ liệu cũ):** ứng dụng/reader phiên bản mới còn xử lý được dữ liệu đã sản xuất theo contract cũ.
- **Forward compatibility (reader cũ đọc dữ liệu mới):** reader cũ còn xử lý được dữ liệu phiên bản mới.
- **Full compatibility:** cả hai chiều trong phạm vi và giới hạn đã xác định.

Cần nói rõ **reader/writer nào**, format/registry nào và khả năng ignore unknown fields, default/null, validate enum. Thuật ngữ không có ý nghĩa nếu không xác định **chính sách consumer cụ thể**.

### 5.2. Ma trận thay đổi điển hình

| Thay đổi | Có thể tương thích? | Điều kiện quan trọng | Cảnh báo |
|---|---|---|---|
| Thêm trường tùy chọn | Thường có, với reader bỏ qua trường lạ | Không có dữ liệu nhạy cảm lộ ra; default/null rõ | Reader strict có thể vẫn fail |
| Thêm trường bắt buộc | Reader cũ có thể đọc nhưng writer cũ không có | Cần default/migration phù hợp | Không tự tuyên bố backward compatible |
| Xóa trường tùy chọn | Có thể, nếu consumer không dùng | Usage inventory và default đã duyệt | Reader yêu cầu trường sẽ lỗi |
| Xóa trường bắt buộc | Thường breaking | Cần thay consumer/schema | BLOCK nếu không có chuyển đổi |
| `integer→string` | Không tự tương thích | Parser và quy tắc conversion có version | Mất dữ liệu/sai precision |
| `int32→int64` | Tùy format/reader và miền | Reader cũ có xử lý được giá trị lớn? | Có thể overflow |
| Đổi tên field | Breaking nếu không có alias/migration | Dual-read, timeline | Có thể đếm thiếu hoặc gộp sai |
| Enum thêm mã `REFUNDED` | Tùy reader có “unknown enum” | Quy tắc hiệu lực, safe fallback | Không map tùy tiện sang `PAID` |
| Đổi `amount_minor` net→gross | **Breaking về nghĩa** dù cấu trúc giống | Semantic version mới và consumer migration | Điểm schema có thể PASS |
| Đổi timezone/điểm bắt đầu timestamp | **Breaking về nghĩa** | Canonical instant/UTC mapping có approval | Tính trễ, window sai |
| Đổi grain event→order | **Breaking về population/khóa** | Rebuild metric và reconciliation | Duplicate hoặc missing giả |

**Không đánh giá tính tương thích chỉ theo tên field.** Một trường số bị đổi từ “cent” sang “đồng” hay từ “net” sang “gross” là thay đổi hợp đồng dù JSON type vẫn `number`.

### 5.3. Version ngữ nghĩa riêng với schema version

Một lần triển khai có thể:

- Đổi `schema_version` mà **không** đổi nghĩa: thêm `promotion_code` tùy chọn.
- Đổi `semantic_version` mà **không** đổi schema: `amount_minor` từ net sang gross.
- Đổi cả hai: tách `amount_minor` thành `net_amount_minor` và `gross_amount_minor`.
- Không đổi version nào dù dữ liệu đã bị thay nghĩa: **undeclared drift**, cần phát hiện bằng invariants và evidence.

Vì thế, **đối chiếu version chỉ là một tầng kiểm tra**. Nguồn quên tăng version không làm thay đổi biến mất.

## 6. Checkpoint 1 — Tiếp nhận: hình dạng nguồn và manifest

Ở ranh giới đầu tiên, ưu tiên kiểm tra **độ tin cậy của bằng chứng** trước khi phân tích dữ liệu.

### 6.1. Những điều cần biết trước khi parse

```text
batch_id, source_system, tenant_id
expected_unique_events / source manifest
source_snapshot_id, window_start/end
declared_schema_version, declared_semantic_version
content_type, format, encoding, compression
producer_build, deploy_id, release_ticket
source_watermark, manifest_closed, manifest_verified
raw_body_hash / signed checksum, as_of
```

Nếu một field bất ngờ xuất hiện sau deploy, thông tin `producer_build` và `release_ticket` giúp tìm nguyên nhân. Nếu source không cấp manifest, **không tự gọi coverage=100% vì observed=observed**.

### 6.2. Kiểm tra cấp message/file

- JSON/CSV/Avro/Parquet có đọc được không, đúng encoding/version?
- Có mất/trùng column, case-sensitive key hoặc nested path không?
- CSV có header đổi thứ tự, delimiter/quote/escape đổi không?
- JSON có duplicate object keys hoặc trường trùng khác case không?
- Field mới/cũ có cùng tên nhưng khác kiểu, scale hoặc nullability không?
- Schema ID/schema registry và fingerprint của **descriptor có được phê duyệt** không?
- Broker/file retry có sinh **nhiều event ID hoặc payload conflict** không?
- File source có đúng partition/cutoff và snapshot/tenant không?

**Lưu ý PostgreSQL JSONB:** JSONB chuẩn hóa một số chi tiết và không giữ nguyên mọi thông tin của payload gốc (như thứ tự key, cách viết token số và duplicate object keys). Để điều tra parser/schema drift, cần lưu **raw bytes hoặc immutable object storage + hash**; không coi `jsonb` là bản gốc duy nhất đủ cho mọi loại forensic audit.

### 6.3. So fingerprint phải theo định nghĩa ổn định

Một fingerprint tốt cần canonical hóa descriptor:

```text
field path, declared type, required/optional
nullability, precision/scale, nested structure
array item schema, enum constraints
format-specific properties
```

Sắp xếp và chuẩn hóa một cách **có version** trước khi hash. Hash khác là tín hiệu để kiểm tra diff; không chỉ log `hash_mismatch` rồi không biết field nào đổi. Hash giống nhau không chứng minh semantics giống nhau nếu descriptor **không chứa ý nghĩa nghiệp vụ**.

### 6.4. Trạng thái CP1

| Điều kiện | Trạng thái gợi ý |
|---|---|
| Manifest/schema version có chứng cứ, required fields đủ và type hợp lệ | `PASS_RECEIPT_SHAPE` |
| Trường phụ được cho phép xuất hiện, chưa ảnh hưởng reader | `WARN_ADDITIVE_FIELD`, tiếp tục có kiểm soát |
| Mất field bắt buộc hoặc type không chuyển đổi an toàn | `BLOCK_SCHEMA` |
| Producer tuyên bố version không được phê duyệt | `BLOCK_UNAPPROVED_CONTRACT` hoặc `UNKNOWN` theo nguyên nhân |
| Payload không đọc được/identity mâu thuẫn | `BLOCK_RAW_INTEGRITY` |
| Thiếu manifest/schema descriptor, batch chưa chốt | `UNKNOWN_CONTRACT/NOT_FINAL` |

CP1 có thể **PASS shape** trong trường hợp `amount_minor` đổi từ net sang gross; phải tiếp tục qua CP2/CP3.

## 7. Checkpoint 2 — Vùng tạm: kiểm tra hợp đồng và bất biến nghiệp vụ

Vùng tạm là nơi chuyển dữ liệu raw thành typed/canonical values, gắn version và kiểm tra quy tắc.

### 7.1. Parse đúng kiểu và miền

Ví dụ cho `amount_minor`:

- JSON type phải là number (theo contract).
- Giá trị phải là **integer** trong miền được phép; `1.25` không được cast/ngầm truncate thành `1`.
- Đơn vị `VND_minor` được xác nhận; không nhầm với đồng, nghìn đồng hoặc USD cents.
- `NULL` khác `0`; zero có thể hợp lệ tùy loại nghiệp vụ.
- Các ràng buộc amount/tax/discount/refund có công thức và effective date.
- Các mã `status`, `currency_code`, `merchant_type` dùng taxonomy/reference có version.
- Cặp `event_id/order_id` được hiểu đúng grain; một order có nhiều CDC events có thể hợp lệ.

**Parse thành công không đồng nghĩa business invariant đạt.**

### 7.2. Những invariants giúp phát hiện semantic drift

Ví dụ:

| Invariant | Dữ liệu cần | Tín hiệu |
|---|---|---|
| `source_amount_net = ledger_net` theo `event_id, currency` | Ledger có thẩm quyền | Gross/net bị tráo, sai số tiền |
| `status=PAID` chỉ khi có sự kiện capture confirmed | Payment/reference events | Đổi nghĩa trạng thái |
| `event_at` phản ánh UTC instant hợp lệ | Event log/clock reference | Đổi timezone hoặc cách tính |
| `unit_price×quantity ± adjustments = total` | Source components, rule version | Đổi cách diễn giải total |
| `canonical_enum(code, event_at)` đúng duy nhất | SCD/reference mapping | Mã mới hoặc mapping sai |
| `country_code` thuộc danh mục hiệu lực theo business date | Reference master data | Đổi mã/định dạng |
| `event grain` và key uniqueness ổn định | Source IDs/CDC metadata | Đổi population định nghĩa |

**Nguồn tham chiếu phải tương đối độc lập.** Nếu ledger net được tính lại bằng chính `amount_minor` đang nghi sai, hai bên khớp chỉ vì **cùng sai**, không chứng minh semantics đúng.

### 7.3. Phải kiểm tra time-effective reference

Nếu `PAID` đổi nghĩa từ 01/12, event ngày 20/11 và 05/12 có thể cần hai mapping khác nhau. Hãy dùng **event-time/business-effective time** theo contract; không JOIN theo `NOW()` rồi âm thầm sửa toàn bộ lịch sử.

Nếu hai dòng SCD cùng khớp một event, trả `AMBIGUOUS_REFERENCE`, không dùng `LIMIT 1` để chọn tùy ý và nhân số dòng.

### 7.4. Chất lượng của việc đo phải được theo dõi

Một semantic check có thể trả:

- `PASS`: có đủ reference, so theo cùng grain, đơn vị, currency và effective date.
- `FAIL`: xác nhận bất biến sai, biết rõ key/value lệch.
- `UNKNOWN`: reference chưa tới, mapping mơ hồ hoặc chưa đủ chứng cứ.
- `NOT_APPLICABLE`: invariant không áp dụng theo policy được duyệt.

Không tự biến `UNKNOWN` thành `PASS` vì thiếu dữ liệu so sánh. Với Finance, thiếu ledger key cho một giao dịch thường là lý do **chưa được phát hành**, kể cả số tiền tổng trông hợp lý.

## 8. Checkpoint 3 — Đầu ra: reader thực sự nhận nghĩa nào?

Một batch có schema hợp lệ và nhiều phép kiểm tra đạt vẫn có thể sai ở đầu ra nếu:

- Consumer dùng cột `amount_minor` để quyết toán net trong khi nguồn đổi sang gross.
- Bảng phân tích tự động gán `UNKNOWN` vào mã `PAID` vì thiếu enum mới.
- ETL đổi milliseconds thành seconds nhưng tên cột `latency_ms` không đổi.
- Producer thêm field chứa dữ liệu nhạy cảm mà export mới tự chọn `SELECT *`.
- Adapter thực hiện cast/rounding mất phần thập phân, currency hoặc timezone.
- Một JOIN làm nhân bản bản ghi và tiền dù source chỉ gửi một event.

CP3 cần đối soát **đầu ra đúng với hợp đồng consumer**, không chỉ “output giống staging”.

### 8.1. Các loại cổng theo consumer

| Gate | Finance | Ops chỉ đếm đơn |
|---|---|---|
| Đủ source keys và unique event grain | Bắt buộc | Bắt buộc theo ngưỡng được duyệt |
| Đúng schema reader/adapter | Bắt buộc | Bắt buộc |
| `amount_minor` giữ nghĩa net | **Bắt buộc** | Không dùng trường này |
| Mismatch net theo từng key | **0** | Không xuất/không tính amount khi chưa được kiểm |
| `status` giữ nghĩa capture-confirmed | Bắt buộc nếu dùng để chọn tiền | Bắt buộc nếu dùng để đếm PAID |
| Trường mới có PII? | Kiểm permission/classification | Kiểm permission/classification |
| Provisional publication | Thường không cho settlement | Có thể, với owner/disclosure/expiry |

Đối với Ops, **“không dùng amount” phải được thực thi bằng projection/API contract**, không chỉ là ghi chú trên wiki. Nếu dashboard vẫn có nút export toàn bộ bảng, trường sai có thể bị dùng ngầm, nên không được gọi là an toàn.

## 9. Phát hiện ngữ nghĩa sai bằng thống kê: tín hiệu không phải bản án

Khi chưa có ledger đầy đủ, profiling giúp phát hiện sự khác biệt:

- **NULL/missing rate:** trường còn tồn tại nhưng 80% NULL sau deploy.
- **Distinct/top-k/entropy:** mã trạng thái mới, mã cũ biến mất, `UNKNOWN` tăng.
- **Minimum/maximum/percentiles:** amount tăng đều 10%, timestamp lệch giờ, đơn vị bị nhân 100.
- **PSI/TVD/KS:** mức dịch chuyển của phân bố khi so cùng population; định nghĩa và cách xử lý 0-count phải rõ.
- **Ratio invariant:** `gross/net`, `tax/net`, `amount/unit_price` theo nhóm phù hợp.
- **Cross-field consistency:** ví dụ `status=REFUNDED` nhưng `refund_amount_minor=NULL`.
- **Business-key/record-volume drift:** nguồn đổi từ một event/đơn sang nhiều event/đơn.

### 9.1. Phải loại trừ khác biệt về population và mùa vụ

Một đợt khuyến mãi có thể làm median amount tăng. Nếu source đồng thời đổi tenant, kênh bán, mùa vụ hoặc phương thức thanh toán, **phân bố có thể đổi mà ngữ nghĩa không đổi**.

Trước khi kết luận semantic drift, xác minh:

1. Cùng source, tenant, event type, business cohort và grain.
2. Cùng độ dài cửa sổ; batch đã chốt, manifest đủ.
3. Cùng rule/reference versions hoặc được quy đổi theo chính sách.
4. Không bị nhân hoặc mất event vì retry/CDC/JOIN.
5. Không lẫn currency/đơn vị hay múi giờ.
6. Có bằng chứng độc lập: contract, release notes, reference, ledger hoặc đối chiếu thực tế.

### 9.2. Ví dụ biến động +10% không đủ để khẳng định đổi nghĩa

Giả định đơn giản:

```text
Baseline: 10,000 events × 100,000 net = 1,000,000,000
Current:  10,000 events × 110,000 sent = 1,100,000,000

Observed shift = (1,100,000,000 / 1,000,000,000) - 1
               = 10%
```

Các giả thuyết cần điều tra: giá trị gross gồm thuế, tăng giá thực, thay đổi population, mapping currency sai, event bị nhân, hay đơn vị thay đổi. **Chỉ khi xác minh ý nghĩa theo từng khóa và hợp đồng**, mới có căn cứ quyết định lỗi semantic.

### 9.3. Chỉ số cần báo đồng thời

```text
source_snapshot_id, batch_id, baseline_id
expected_rows, observed_unique_rows, missing_rows
raw_field_presence, explicit_null_rate, type_change_count
new_fields, removed_fields, incompatible_fields
status_new_value_share, top_k_shift
amount_median_baseline/current, amount_sum_baseline/current
ledger_matched_keys, ledger_missing_keys
semantic_mismatch_keys, net_amount_difference
schema_version, semantic_version, rule_version
data_contract_version, profiling_as_of, evidence_status
```

**Không công bố “semantic drift = 0” khi chưa có một phép đo semantics đáng tin**. Trường hợp đó là `NOT_MEASURED/UNKNOWN`.

## 10. Hợp đồng batch và phiên bản bất biến

Cần lưu manifest và contract để mỗi phép so sánh có thể tái lập:

```text
dataset_id, source_system, tenant_id
batch_id, source_snapshot_id, business_window
source_manifest_id, expected_unique_rows, watermark
declared_schema_version, declared_semantic_version
approved_contract_version, effective_date_range
schema_descriptor_hash, producer_build, deploy_ticket
rule_version, reference_version, adapter_version
raw_payload_hash, immutable_raw_location
source_of_truth_version, ledger_snapshot_id
evaluated_at, as_of, policy_version
checkpoint_status, reasons, evidence_refs
owner, approval_ref, consumer_impact
```

Version cần được **cố định cho mỗi evaluation**. Nếu source sửa dữ liệu lịch sử, tạo **snapshot/run version mới** thay vì âm thầm tính lại kết quả cũ và ghi đè dấu vết kiểm toán.

### 10.1. Chuyển đổi có kiểm soát

Khi một thay đổi chính đáng được duyệt:

```text
SOURCE v1 → adapter v1 → contract net_v1 → Finance
        \
         \→ SOURCE v2 (gross + optional promotion)
                   │
                   ├→ adapter v2, semantic mapping đã duyệt
                   │       ├→ net_amount_minor → Finance v1
                   │       └→ gross_amount_minor → consumer v2
                   │
                   └→ canary + shadow diff + audit
```

**Không giả định có thể suy net từ gross bằng một phép trừ chung.** Nếu hệ thống có thuế nhiều bậc, refund, rounding, chiết khấu và phí, phải có **rule + field nguồn đủ thành phần + reference + approval** mới được lập adapter.

### 10.2. Không tái dùng tên cột để gắn một ý nghĩa mới

Khuyến nghị khi đã xác minh thay đổi:

- Giữ `net_amount_minor` cho contract net.
- Tạo `gross_amount_minor` cho giá trị gross.
- Gắn `currency_code`, `tax_minor`, amount meaning version và effective date.
- Nếu buộc phải giữ tên chung `amount_minor`, consumer phải chọn contract version cụ thể; không gọi nó là tương thích với nghĩa cũ.
- Dừng hoặc chặn consumer không có adapter được duyệt.
- Giữ migration window, dual-read, số liệu so sánh và rollback.

## 11. PostgreSQL 15+: bảng contract và lô nguồn

Các ví dụ dưới dùng **PostgreSQL 15+** để minh họa cách lưu metadata và đánh giá. Truy vấn SQL là mẫu học tập; trong sản xuất cần bảo đảm source manifest đúng, quyền truy cập, rule approval, snapshot và cơ chế chống ghi đồng thời.

### 11.1. Schema và semantic contract

```sql
CREATE TABLE dq_source_contract (
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    semantic_version TEXT NOT NULL,
    amount_meaning TEXT NOT NULL,
    amount_unit TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        dataset_id, source_system, contract_version
    ),
    CHECK (amount_meaning IN (
        'NET_SETTLED', 'GROSS_ORDER', 'NOT_APPLICABLE'
    )),
    CHECK (BTRIM(approved_by) <> '')
);

CREATE TABLE dq_contract_field (
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    field_name TEXT NOT NULL,
    expected_json_type TEXT NOT NULL,
    is_required BOOLEAN NOT NULL,
    PRIMARY KEY (
        dataset_id, source_system, contract_version, field_name
    ),
    FOREIGN KEY (dataset_id, source_system, contract_version)
        REFERENCES dq_source_contract(
            dataset_id, source_system, contract_version
        ),
    CHECK (expected_json_type IN (
        'string', 'number', 'boolean', 'object', 'array'
    )),
    CHECK (BTRIM(field_name) <> '')
);
```

`expected_json_type` chỉ là **kiểm tra cấu trúc cấp JSON**, chưa định nghĩa integer precision, decimal scale hoặc miền enum. Production nên có nested paths và các constraint chuyên biệt, không thu gọn mọi số thành một loại có thể thay thế nhau.

### 11.2. Manifest và raw snapshot

```sql
CREATE TABLE dq_batch_manifest (
    batch_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    declared_contract_version TEXT NOT NULL,
    declared_semantic_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    raw_snapshot_verified BOOLEAN NOT NULL,
    producer_build TEXT,
    release_ticket TEXT,
    CHECK (window_end > window_start),
    CHECK (expected_unique_events >= 0)
);

CREATE TABLE dq_raw_order_payload (
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL,
    raw_sha256 TEXT NOT NULL,
    PRIMARY KEY (batch_id, event_id),
    CHECK (jsonb_typeof(payload) = 'object'),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(raw_sha256) <> '')
);
```

`dq_raw_order_payload` chứa **một event key đã được deduplicate an toàn**, không phải mọi delivery attempt. Phải có tầng receipt riêng lưu raw bytes/log và kiểm tra duplicate payload trước khi chọn unique events. `raw_sha256` chỉ có nghĩa khi tính từ **raw bytes chuẩn**, lưu ở immutable storage và xác minh thực; DDL không tự xác thực hash.

### 11.3. Nguồn chuẩn độc lập để xác minh ngữ nghĩa

```sql
CREATE TABLE dq_authoritative_net_amount (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_net_minor NUMERIC(24,0) NOT NULL,
    currency_code TEXT NOT NULL,
    ledger_snapshot_id TEXT NOT NULL,
    verified BOOLEAN NOT NULL,
    PRIMARY KEY (batch_id, event_id)
);
```

Đây phải là **chứng cứ độc lập** theo đúng event key/currency, không phải bảng được tính bằng cách copy field đang kiểm tra. Nếu ledger chưa final hoặc cùng bị lỗi logic với nguồn, trạng thái semantic validation phải là `UNKNOWN`.

Một sự kiện hoàn tiền hoặc điều chỉnh cần quy tắc amount khác. Không lấy hợp đồng `NET_SETTLED` chung áp cho tất cả event types mà không tách cohort và business rules.

## 12. SQL: định danh thay đổi cấu trúc từ contract

### 12.1. Fingerprint của descriptor được duyệt

```sql
SELECT
    dataset_id, source_system, contract_version,
    MD5(
        STRING_AGG(
            field_name || ':' || expected_json_type
              || ':' || is_required::TEXT,
            '|' ORDER BY field_name
        )
    ) AS field_descriptor_fingerprint
FROM dq_contract_field
WHERE dataset_id = 'orders'
  AND source_system = 'ORDER_API'
GROUP BY dataset_id, source_system, contract_version;
```

Ví dụ fingerprint này chỉ bao gồm **tên, JSON type và requiredness**. Nó không chứng thực ý nghĩa, nested shape, precision hoặc provenance của dữ liệu; muốn dùng production phải mở rộng descriptor và version hóa thuật toán canonicalization.

**MD5 ở đây là fingerprint tiện so sánh descriptor, không phải bằng chứng bảo mật hay xác thực chữ ký.** Nếu cần kiểm tra integrity chống chỉnh sửa có chủ ý, hãy dùng hash/chữ ký phù hợp với mô hình đe dọa và hệ thống lưu trữ.

### 12.2. Đếm trường có mặt và các JSON type quan sát được

`$1` là `batch_id`. Truy vấn đánh giá **từng field xuất hiện trong raw JSON** rồi so với contract mà manifest khai báo.

```sql
WITH m AS (
    SELECT *
    FROM dq_batch_manifest
    WHERE batch_id = $1
),
raw_rows AS (
    SELECT r.payload
    FROM dq_raw_order_payload AS r
    WHERE r.batch_id = $1
),
n AS (
    SELECT COUNT(*)::BIGINT AS raw_events
    FROM raw_rows
),
observed AS (
    SELECT
        k.field_name,
        COUNT(*)::BIGINT AS present_rows,
        COUNT(*) FILTER (
            WHERE JSONB_TYPEOF(r.payload -> k.field_name) = 'null'
        )::BIGINT AS explicit_json_null_rows,
        ARRAY_AGG(DISTINCT
            JSONB_TYPEOF(r.payload -> k.field_name)
        ) AS observed_types
    FROM raw_rows AS r
    CROSS JOIN LATERAL JSONB_OBJECT_KEYS(
        r.payload
    ) AS k(field_name)
    GROUP BY k.field_name
),
expected AS (
    SELECT
        f.field_name,
        f.expected_json_type,
        f.is_required
    FROM m
    JOIN dq_contract_field AS f
      ON f.dataset_id = m.dataset_id
     AND f.source_system = m.source_system
     AND f.contract_version = m.declared_contract_version
)
SELECT
    COALESCE(e.field_name, o.field_name) AS field_name,
    e.expected_json_type,
    e.is_required,
    COALESCE(o.present_rows, 0) AS present_rows,
    COALESCE(o.explicit_json_null_rows, 0)
        AS explicit_json_null_rows,
    o.observed_types,
    n.raw_events,
    CASE
        WHEN e.field_name IS NULL
            THEN 'EXTRA_FIELD'
        WHEN n.raw_events = 0
            THEN 'UNKNOWN_EMPTY_BATCH'
        WHEN o.field_name IS NULL AND e.is_required
            THEN 'REQUIRED_FIELD_ABSENT'
        WHEN e.is_required
         AND (
            o.present_rows < n.raw_events
            OR o.explicit_json_null_rows > 0
         )
            THEN 'REQUIRED_FIELD_INCOMPLETE'
        WHEN o.field_name IS NOT NULL
         AND NOT (
            o.observed_types
            <@ ARRAY[e.expected_json_type, 'null']::TEXT[]
         )
            THEN 'TYPE_DRIFT'
        ELSE 'COMPATIBLE_SHAPE'
    END AS structure_signal
FROM expected AS e
FULL OUTER JOIN observed AS o
  ON o.field_name = e.field_name
CROSS JOIN n
ORDER BY field_name;
```

**Ý nghĩa:**

- `EXTRA_FIELD`: field có trong raw nhưng **chưa khai báo** trong contract được chọn. Có thể là thay đổi additive hợp lệ sau review, **không tự cho PASS**.
- `REQUIRED_FIELD_ABSENT`: field bắt buộc không xuất hiện ở **bất kỳ raw event nào**.
- `REQUIRED_FIELD_INCOMPLETE`: vắng ở một phần event hoặc có explicit JSON `null`.
- `TYPE_DRIFT`: có giá trị JSON khác type đã công bố.
- `COMPATIBLE_SHAPE`: chỉ đạt **kiểm tra hiện diện/type thô**; không chứng minh ý nghĩa hay schema tương thích của tất cả reader.

**Tại sao biểu thức type cho phép `'null'`?** Field tùy chọn có thể có JSON null. Field bắt buộc bị kiểm tra NULL trước khi tới nhánh type. Nếu hợp đồng có trường **required nhưng nullable**, phải tách `is_required` (key bắt buộc hiện diện) khỏi `is_nullable` (giá trị được phép null). Schema ví dụ dùng quy tắc đơn giản “required là có mặt và non-null”.

### 12.3. Những điều phải kiểm tra thêm ngoài query

1. Manifest khai báo đúng contract đã được **phê duyệt**; nếu không, so với một contract giả sẽ cho kết quả giả.
2. Source có thật sự phát hành schema version đó không? Đối chiếu registry/release manifest.
3. JSONB mất một số chi tiết raw; duplicate keys hoặc định dạng token cần kiểm ở **raw bytes**.
4. Một object nested có thể đổi fields bên trong mà top-level vẫn là `object`; cần schema validator theo nested paths.
5. `number` bao gồm integer và fraction; phải có rule về range, scale, precision và rounding.
6. Một field bị đổi nghĩa nhưng giữ type sẽ không bị query trên phát hiện.
7. Nếu batch chưa chốt, số raw events chưa đầy đủ; chưa được đưa signal thành gate chính thức.
8. Với field bắt buộc nhưng contract không có danh sách field, truy vấn không phát hiện được: **contract coverage là một gate riêng**.

## 13. SQL: kiểm tra numeric domain và thay đổi nghĩa bằng nguồn chuẩn

### 13.1. Parse amount theo kiểu an toàn

Với nguồn quy định `amount_minor` là **số nguyên**, không được lấy `(payload->>'amount_minor')::BIGINT` trên dữ liệu tùy ý rồi để một giá trị lỗi làm sập toàn query. Đoạn sau chỉ cast khi token phù hợp quy tắc minh họa:

```sql
WITH parsed AS (
    SELECT
        batch_id,
        event_id,
        payload ->> 'currency_code' AS currency_code,
        CASE
            WHEN JSONB_TYPEOF(payload -> 'amount_minor')
                    = 'number'
             AND payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN (payload ->> 'amount_minor')::NUMERIC
            ELSE NULL
        END AS amount_minor,
        CASE
            WHEN JSONB_TYPEOF(payload -> 'amount_minor')
                    = 'number'
             AND payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN 'VALID_INTEGER_TOKEN'
            ELSE 'INVALID_AMOUNT_TOKEN'
        END AS amount_parse_status
    FROM dq_raw_order_payload
    WHERE batch_id = $1
)
SELECT
    COUNT(*) AS raw_events,
    COUNT(*) FILTER (
        WHERE amount_parse_status <> 'VALID_INTEGER_TOKEN'
    ) AS invalid_amount_tokens,
    COUNT(*) FILTER (
        WHERE amount_minor < 0
    ) AS negative_amount_values,
    SUM(amount_minor) FILTER (
        WHERE amount_parse_status = 'VALID_INTEGER_TOKEN'
    ) AS sum_of_parseable_amount_minor
FROM parsed;
```

Đây chỉ là **integer-token syntax/range screening** trên dữ liệu `jsonb` minh họa. Số rất lớn có thể được biểu diễn lại khi chuyển JSONB; nguồn thực tế cần contract numeric và parser thống nhất. **`negative_amount` không luôn là lỗi**: refund/adjustment có thể hợp lệ; hãy áp domain rule theo event type.

### 13.2. Đối soát net theo từng event key

`$1` là batch có amount đang bị nghi đổi nghĩa. Chỉ so khi ledger đã được xác minh và cùng phạm vi/currency.

```sql
WITH raw_parsed AS (
    SELECT
        r.batch_id,
        r.event_id,
        r.payload ->> 'currency_code'
            AS received_currency,
        CASE
            WHEN JSONB_TYPEOF(r.payload -> 'amount_minor')
                    = 'number'
             AND r.payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN (r.payload ->> 'amount_minor')::NUMERIC
            ELSE NULL
        END AS received_amount
    FROM dq_raw_order_payload AS r
    WHERE r.batch_id = $1
),
truth AS (
    SELECT *
    FROM dq_authoritative_net_amount
    WHERE batch_id = $1
),
joined AS (
    SELECT
        COALESCE(r.event_id, t.event_id) AS event_id,
        r.event_id AS raw_key,
        t.event_id AS truth_key,
        r.received_currency,
        t.currency_code AS truth_currency,
        r.received_amount,
        t.expected_net_minor,
        t.verified AS truth_verified,
        CASE
            WHEN r.event_id IS NULL THEN 'TRUTH_WITHOUT_RAW'
            WHEN t.event_id IS NULL THEN 'RAW_WITHOUT_TRUTH'
            WHEN t.verified IS DISTINCT FROM TRUE
                THEN 'UNVERIFIED_TRUTH'
            WHEN r.received_amount IS NULL
                THEN 'INVALID_AMOUNT_TOKEN'
            WHEN r.received_currency IS DISTINCT FROM
                 t.currency_code
                THEN 'CURRENCY_MISMATCH'
            WHEN r.received_amount IS DISTINCT FROM
                 t.expected_net_minor
                THEN 'NET_SEMANTIC_MISMATCH'
            ELSE 'MATCH'
        END AS compare_status
    FROM raw_parsed AS r
    FULL OUTER JOIN truth AS t
      ON t.batch_id = r.batch_id
     AND t.event_id = r.event_id
)
SELECT
    COUNT(*) AS union_event_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'MATCH'
    ) AS net_matched_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'NET_SEMANTIC_MISMATCH'
    ) AS net_mismatch_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'TRUTH_WITHOUT_RAW'
    ) AS raw_missing_keys,
    COUNT(*) FILTER (
        WHERE compare_status = 'RAW_WITHOUT_TRUTH'
           OR compare_status = 'UNVERIFIED_TRUTH'
    ) AS unverified_or_missing_reference_keys,
    COUNT(*) FILTER (
        WHERE compare_status IN (
            'INVALID_AMOUNT_TOKEN','CURRENCY_MISMATCH'
        )
    ) AS invalid_or_currency_mismatch_keys,
    SUM(received_amount) FILTER (
        WHERE compare_status IN (
            'MATCH','NET_SEMANTIC_MISMATCH'
        )
    ) AS comparable_received_sum,
    SUM(expected_net_minor) FILTER (
        WHERE compare_status IN (
            'MATCH','NET_SEMANTIC_MISMATCH'
        )
    ) AS comparable_truth_net_sum
FROM joined;
```

**Cách đọc:**

- `NET_SEMANTIC_MISMATCH`: cùng key/currency, có truth được xác minh, amount khác kỳ vọng net.
- `TRUTH_WITHOUT_RAW`: tham chiếu có key mà raw thiếu; có thể là **thiếu nguồn**, cần receipt gate.
- `RAW_WITHOUT_TRUTH`: raw có key nhưng truth không có; là **thiếu chứng cứ**, không tự coi raw đúng.
- `UNVERIFIED_TRUTH`: reference chưa được xác nhận; **UNKNOWN**, không được gắn `MATCH`.
- `CURRENCY_MISMATCH`: chưa so số tiền cho tới khi giải quyết currency/đơn vị.

Với bộ ví dụ `10.000` đơn, nếu ledger đủ và đã xác minh, có thể thấy:

```text
net_mismatch_keys      = 10000
comparable_received_sum= 1100000000
comparable_truth_net_sum=1000000000
difference             = 100000000
```

**Tổng chênh lệch là một triệu chứng; chứng cứ mạnh hơn là 10.000 cặp key có net không khớp.** Nếu hai đơn sai tăng/giảm triệt tiêu nhau, tổng có thể bằng nhau trong khi key mismatch vẫn dương.

### 13.3. “Hai nguồn khớp” chưa chắc đủ

Nếu ledger được build từ chính amount field đã bị đổi nghĩa, độ độc lập của evidence không đạt. Cần kiểm tra:

- Source-of-truth identity, version, timestamp và người chịu trách nhiệm.
- Key mapping và currency thống nhất.
- Ledger đã final, không dùng batch đang kiểm làm đầu vào vòng lặp.
- Không bỏ khóa thiếu khỏi tập so sánh.
- Không tự chuyển NULL thành 0.
- Không dùng cùng mapping sai ở cả hai pipeline rồi gọi là đối soát độc lập.

## 14. SQL: dùng profiling để khoanh vùng thời điểm drift

Nếu có nhiều batch, có thể theo dõi sự thay đổi median, tỷ lệ trường NULL và số loại mã. Truy vấn dưới đây minh họa **median giá trị integer được parse** theo batch, chỉ sau khi kiểm tra đúng scope và thời gian.

```sql
WITH amounts AS (
    SELECT
        r.batch_id,
        CASE
            WHEN JSONB_TYPEOF(r.payload -> 'amount_minor')
                    = 'number'
             AND r.payload ->> 'amount_minor'
                    ~ '^-?[0-9]{1,18}$'
            THEN (r.payload ->> 'amount_minor')::NUMERIC
            ELSE NULL
        END AS amount_minor
    FROM dq_raw_order_payload AS r
),
profile AS (
    SELECT
        batch_id,
        COUNT(*) AS raw_rows,
        COUNT(amount_minor) AS parseable_amount_rows,
        SUM(amount_minor) AS total_amount_minor,
        AVG(amount_minor) AS avg_amount_minor,
        PERCENTILE_DISC(0.5) WITHIN GROUP (
            ORDER BY amount_minor
        ) AS median_observed_amount_minor
    FROM amounts
    GROUP BY batch_id
)
SELECT *
FROM profile
ORDER BY batch_id;
```

`PERCENTILE_DISC(0.5)` chọn **một giá trị quan sát**, giữ precision của `NUMERIC`. Nó khác `PERCENTILE_CONT(0.5)` vốn nội suy cho dữ liệu chẵn. Nếu có giá trị NULL, `PERCENTILE_DISC` bỏ qua chúng trong phép tính percentile; vì vậy cần hiển thị `parseable_amount_rows/raw_rows` đi kèm.

Một cú nhảy median `100000→110000` là **DRIFT_SIGNAL**, không phải `CONFIRMED_SEMANTIC_ERROR`. Phải xét nguồn, mùa vụ, population, promotion, volume, source contract và đối soát độc lập.

### 14.1. Khi cần kết hợp PSI hoặc TVD

Đối với distribution drift, có thể dùng:

\[
TV=\frac12\sum_{v\in V}|p_{\mathrm{baseline}}(v)-
p_{\mathrm{current}}(v)|
\]

với `V` là **hợp các category/nhóm giá trị** và hai phân bố dùng **cùng population/rule**. TVD ở `[0,1]` nhưng chỉ mô tả dịch chuyển. Với số tiền liên tục, phải **định nghĩa bins cố định và version hóa** trước khi so categorical distribution; không tự tạo bins khác nhau mỗi batch rồi gọi TVD có thể so sánh.

Một thay đổi schema như field optional mới cũng có thể làm số category/NULL thay đổi nhưng **không ảnh hưởng meaning của các field cũ**. Ngược lại, semantic drift về net→gross có thể **không tạo category mới** và chỉ thấy trong invariant/ledger.

## 15. SQL: lưu đánh giá thay đổi và gate phát hành

### 15.1. Tạo bảng kết quả theo batch/consumer

```sql
CREATE TABLE dq_batch_change_assessment (
    evaluation_id TEXT NOT NULL,
    batch_id TEXT NOT NULL
        REFERENCES dq_batch_manifest(batch_id),
    consumer_use_case TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    manifest_verified BOOLEAN,
    schema_contract_verified BOOLEAN,
    semantic_contract_verified BOOLEAN,
    access_approved BOOLEAN,
    approved_additive_fields BOOLEAN,
    amount_excluded_from_consumer BOOLEAN,
    scope_reconciled BOOLEAN,
    incompatible_schema_fields BIGINT,
    new_unapproved_fields BIGINT,
    net_mismatch_keys BIGINT,
    unknown_truth_keys BIGINT,
    publisher_key_mismatches BIGINT,
    evidence_ref TEXT,
    PRIMARY KEY (evaluation_id, consumer_use_case),
    CHECK (incompatible_schema_fields IS NULL
        OR incompatible_schema_fields >= 0),
    CHECK (new_unapproved_fields IS NULL
        OR new_unapproved_fields >= 0),
    CHECK (net_mismatch_keys IS NULL
        OR net_mismatch_keys >= 0),
    CHECK (unknown_truth_keys IS NULL
        OR unknown_truth_keys >= 0),
    CHECK (publisher_key_mismatches IS NULL
        OR publisher_key_mismatches >= 0)
);
```

`dq_batch_change_assessment` là **kết quả của các kiểm tra**, không được người vận hành đặt số `0` tùy ý. Mỗi metric phải có truy vấn/source evidence riêng, cùng snapshot/policy/version.

Ví dụ policy:

- `FINANCE_SETTLEMENT` **bắt buộc đối soát net từng key**; chênh một key là hard failure.
- `OPS_ORDER_COUNT` không được xuất amount, chỉ dùng field đã xác minh; semantic amount mismatch có thể được ghi như **limitation**, nếu owner phê duyệt và trường amount thật sự bị loại khỏi mọi output consumer.

Trong production, điều kiện có hiệu lực của policy phải được kiểm tra bằng registry/version/approval riêng, không chỉ dựa vào tên consumer.

### 15.2. Query đánh giá theo policy minh họa

```sql
WITH a AS (
    SELECT
        x.*,
        m.manifest_closed,
        m.manifest_verified AS source_manifest_verified,
        m.raw_snapshot_verified,
        m.source_snapshot_id AS manifest_snapshot_id,
        CASE
            WHEN x.consumer_use_case = 'FINANCE_SETTLEMENT'
                THEN TRUE
            ELSE FALSE
        END AS requires_net_amount,
        CASE
            WHEN x.consumer_use_case = 'OPS_ORDER_COUNT'
                THEN TRUE
            ELSE FALSE
        END AS may_use_limited_projection
    FROM dq_batch_change_assessment AS x
    JOIN dq_batch_manifest AS m
      ON m.batch_id = x.batch_id
    WHERE x.evaluation_id = $1
),
flags AS (
    SELECT
        a.*,
        (
            access_approved IS FALSE
            OR incompatible_schema_fields > 0
            OR new_unapproved_fields > 0
            OR publisher_key_mismatches > 0
            OR scope_reconciled IS FALSE
            OR source_snapshot_id <> manifest_snapshot_id
            OR (
                requires_net_amount
                AND net_mismatch_keys > 0
            )
            OR (
                NOT requires_net_amount
                AND net_mismatch_keys > 0
                AND NOT (
                    may_use_limited_projection
                    AND amount_excluded_from_consumer IS TRUE
                    AND approved_additive_fields IS TRUE
                )
            )
        ) IS TRUE AS known_failure,
        (
            manifest_closed IS DISTINCT FROM TRUE
            OR source_manifest_verified IS DISTINCT FROM TRUE
            OR raw_snapshot_verified IS DISTINCT FROM TRUE
            OR manifest_verified IS DISTINCT FROM TRUE
            OR schema_contract_verified IS DISTINCT FROM TRUE
            OR semantic_contract_verified IS DISTINCT FROM TRUE
            OR access_approved IS NULL
            OR scope_reconciled IS NULL
            OR incompatible_schema_fields IS NULL
            OR new_unapproved_fields IS NULL
            OR publisher_key_mismatches IS NULL
            OR (
                requires_net_amount
                AND (
                    net_mismatch_keys IS NULL
                    OR unknown_truth_keys IS NULL
                    OR unknown_truth_keys > 0
                )
            )
            OR (
                NOT requires_net_amount
                AND net_mismatch_keys IS NULL
            )
            OR evidence_ref IS NULL
            OR BTRIM(evidence_ref) = ''
        ) IS TRUE AS missing_evidence
    FROM a
)
SELECT
    batch_id,
    consumer_use_case,
    policy_version,
    known_failure,
    missing_evidence,
    CASE
        WHEN known_failure THEN 'BLOCK'
        WHEN missing_evidence THEN 'UNKNOWN'
        WHEN net_mismatch_keys > 0
         AND may_use_limited_projection
         AND amount_excluded_from_consumer IS TRUE
            THEN 'READY_WITH_LIMITATIONS'
        WHEN approved_additive_fields IS TRUE
         AND new_unapproved_fields = 0
            THEN 'PASS'
        ELSE 'UNKNOWN'
    END AS gate_decision
FROM flags
ORDER BY consumer_use_case;
```

**Chú ý quan trọng:** Truy vấn này **cố ý minh họa logic gate**, không phải policy engine đủ cho mọi tổ chức. Các boolean `approved_additive_fields`, `semantic_contract_verified`, `amount_excluded_from_consumer` phải đến từ **bằng chứng phê duyệt/adapter/access**, không thể tự đặt TRUE để qua kiểm tra. Những rule không có đủ chứng cứ phải là **UNKNOWN**.

**Không để một policy count-only vô tình mở lại amount field**. Consumer thực thi projection, quyền export và kết quả được ký theo policy đã duyệt. Ngưỡng readiness cũng phải bao gồm **manifest source coverage, timeliness, uniqueness, severity**, không chỉ schema/semantic gates minh họa ở đây.

### 15.3. Một số lỗi cần tránh trong query mẫu

- Nếu `evaluation_id` không có dữ liệu, query trả **0 hàng**: hệ thống gọi phải diễn giải `UNKNOWN_EVALUATION`, không tự PASS.
- Nếu chưa phê duyệt policy version đang dùng, **BLOCK/UNKNOWN** trước khi gọi query.
- Nếu một số field thay đổi ngữ nghĩa khác amount, phải thêm invariants tương ứng; không suy semantic score từ chỉ metric net.
- Nếu data type/precision mới làm parse sai, `incompatible_schema_fields` phải được tính từ **schema validator đầy đủ**, không chỉ JSONB top-level shape.
- Nếu `source_snapshot_id` khác manifest, đây là **lỗi scope/version**; không dùng điểm thống kê thay kiểm tra.
- `READY_WITH_LIMITATIONS` phải có owner, disclosure, expiry, field exclusion và consumer acceptance; SQL chỉ đưa ra **đề xuất**, không tự publish.

## 16. Java 17+: kiểm tra hai lớp contract trước khi quyết định

Đoạn Java không phụ thuộc thư viện JSON cụ thể. Nó nhận **field profile đã được parser tạo và kiểm chứng** thay vì giả định Java tự hiểu mọi JSON/Avro/Parquet; production cần parser/registry tương ứng.

### 16.1. Mô hình metric từ profiler

- `ExpectedField`: JSON type theo contract và tính bắt buộc.
- `ObservedField`: số dòng có field, số JSON null và tập type đã gặp.
- `BatchFacts`: expected/observed unique, manifest, declared semantic version, amount mismatch đã đối soát, source/publisher evidence.
- `ConsumerPolicy`: consumer có dùng net hay chỉ dùng projection không chứa amount.
- `GateResult`: trạng thái cuối + danh sách failure, unknown và limitations.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class SourceChangeGate {
    public enum State {
        PASS, READY_WITH_LIMITATIONS, BLOCK, UNKNOWN
    }

    public record FieldSpec(
        String jsonType, boolean required
    ) {}

    public record FieldProfile(
        long presentRows,
        long explicitNullRows,
        Set<String> observedTypes
    ) {}

    public record Contract(
        String schemaVersion,
        String semanticVersion,
        String amountMeaning,
        Map<String, FieldSpec> fields
    ) {}

    public record ConsumerPolicy(
        String useCase,
        boolean requiresNetAmount,
        boolean allowExtraOptionalFields,
        boolean limitedProjectionApproved,
        boolean excludesAmountField
    ) {}

    public record BatchFacts(
        String batchId,
        String declaredSemanticVersion,
        Long expectedRows,
        Long observedUniqueRows,
        Long conflictingEventIds,
        Long netMismatchKeys,
        Long missingTruthKeys,
        Long publicationMismatchKeys,
        Boolean manifestClosed,
        Boolean manifestVerified,
        Boolean profileVerified,
        Boolean semanticTruthVerified,
        Boolean accessApproved,
        Map<String, FieldProfile> observedFields
    ) {}

    public record GateResult(
        State state,
        BigDecimal receiptCoverage,
        List<String> failures,
        List<String> unknowns,
        List<String> limitations
    ) {}

    private static void missing(
            String code, Object value, List<String> unknowns) {
        if (value == null) unknowns.add(code + "_UNKNOWN");
    }

    private static void nonnegative(
            String code, Long value, List<String> failures) {
        if (value != null && value < 0)
            failures.add(code + "_NEGATIVE");
    }

    public static GateResult evaluate(
            Contract contract,
            ConsumerPolicy policy,
            BatchFacts facts) {
        Objects.requireNonNull(contract);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(facts);
        Objects.requireNonNull(contract.fields());

        List<String> failures = new ArrayList<>();
        List<String> unknowns = new ArrayList<>();
        List<String> limitations = new ArrayList<>();

        missing("EXPECTED_ROWS", facts.expectedRows(), unknowns);
        missing("OBSERVED_ROWS", facts.observedUniqueRows(), unknowns);
        missing("CONFLICTS", facts.conflictingEventIds(), unknowns);
        missing("PUBLICATION_MISMATCH",
                facts.publicationMismatchKeys(), unknowns);
        missing("PROFILE", facts.observedFields(), unknowns);
        missing("DECLARED_SEMANTIC",
                facts.declaredSemanticVersion(), unknowns);

        if (!Boolean.TRUE.equals(facts.manifestClosed()))
            unknowns.add("MANIFEST_NOT_CLOSED");
        if (!Boolean.TRUE.equals(facts.manifestVerified()))
            unknowns.add("MANIFEST_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(facts.profileVerified()))
            unknowns.add("PROFILE_NOT_VERIFIED");
        if (!Boolean.TRUE.equals(facts.accessApproved())) {
            if (Boolean.FALSE.equals(facts.accessApproved()))
                failures.add("ACCESS_DENIED");
            else
                unknowns.add("ACCESS_UNKNOWN");
        }

        nonnegative("EXPECTED", facts.expectedRows(), failures);
        nonnegative("OBSERVED",
                    facts.observedUniqueRows(), failures);
        nonnegative("CONFLICTS",
                    facts.conflictingEventIds(), failures);
        nonnegative("NET_MISMATCH",
                    facts.netMismatchKeys(), failures);
        nonnegative("MISSING_TRUTH",
                    facts.missingTruthKeys(), failures);
        nonnegative("PUBLICATION_MISMATCH",
                    facts.publicationMismatchKeys(), failures);

        BigDecimal coverage = null;
        if (facts.expectedRows() != null
                && facts.expectedRows() == 0)
            unknowns.add("EMPTY_BATCH_REQUIRES_POLICY");

        if (facts.expectedRows() != null
                && facts.expectedRows() > 0
                && facts.observedUniqueRows() != null
                && facts.observedUniqueRows() >= 0) {
            coverage = BigDecimal.valueOf(
                facts.observedUniqueRows()
            ).divide(
                BigDecimal.valueOf(facts.expectedRows()),
                12, RoundingMode.HALF_UP
            );
            // Bài minh họa đòi đủ source event.
            if (facts.observedUniqueRows().longValue()
                    != facts.expectedRows().longValue()) {
                failures.add("SOURCE_COVERAGE_MISMATCH");
            }
        }

        if (facts.conflictingEventIds() != null
                && facts.conflictingEventIds() > 0)
            failures.add("CONFLICTING_EVENT_PAYLOAD");
        if (facts.publicationMismatchKeys() != null
                && facts.publicationMismatchKeys() > 0)
            failures.add("OUTPUT_KEY_VALUE_MISMATCH");

        if (facts.observedFields() != null
                && facts.observedUniqueRows() != null
                && facts.observedUniqueRows() >= 0) {

            for (Map.Entry<String, FieldSpec> e
                    : contract.fields().entrySet()) {
                String name = e.getKey();
                FieldSpec spec = e.getValue();
                FieldProfile profile =
                    facts.observedFields().get(name);

                if (profile == null) {
                    if (spec.required())
                        failures.add(
                            "REQUIRED_FIELD_ABSENT:" + name
                        );
                    continue;
                }
                if (profile.presentRows() < 0
                        || profile.explicitNullRows() < 0
                        || profile.presentRows() >
                           facts.observedUniqueRows()
                        || profile.explicitNullRows() >
                           profile.presentRows()
                        || profile.observedTypes() == null) {
                    failures.add("INVALID_FIELD_PROFILE:" + name);
                    continue;
                }

                if (spec.required()
                        && (profile.presentRows() <
                            facts.observedUniqueRows()
                            || profile.explicitNullRows() > 0)) {
                    failures.add(
                        "REQUIRED_FIELD_INCOMPLETE:" + name
                    );
                }

                for (String type : profile.observedTypes()) {
                    if (!type.equals(spec.jsonType())
                            && !type.equals("null")) {
                        failures.add(
                            "TYPE_DRIFT:" + name + ":" + type
                        );
                    }
                }
            }

            for (String field : facts.observedFields().keySet()) {
                if (!contract.fields().containsKey(field)) {
                    if (policy.allowExtraOptionalFields())
                        limitations.add("REVIEW_EXTRA_FIELD:" + field);
                    else
                        failures.add("UNAPPROVED_EXTRA_FIELD:" + field);
                }
            }
        }

        // Version tự khai báo là bằng chứng, không thay
        // kiểm tra bất biến với ledger độc lập.
        boolean semanticVersionChanged =
            facts.declaredSemanticVersion() != null
            && !facts.declaredSemanticVersion()
                     .equals(contract.semanticVersion());

        boolean semanticMismatchFound =
            facts.netMismatchKeys() != null
            && facts.netMismatchKeys() > 0;

        if (policy.requiresNetAmount()) {
            if (!"NET_SETTLED".equals(contract.amountMeaning()))
                failures.add("CONTRACT_NOT_NET");
            if (semanticVersionChanged)
                failures.add("DECLARED_SEMANTIC_VERSION_CHANGED");
            missing("NET_MISMATCH",
                    facts.netMismatchKeys(), unknowns);
            missing("TRUTH_MISSING",
                    facts.missingTruthKeys(), unknowns);
            if (!Boolean.TRUE.equals(
                    facts.semanticTruthVerified()))
                unknowns.add("NET_TRUTH_NOT_VERIFIED");
            if (semanticMismatchFound)
                failures.add("NET_AMOUNT_MISMATCH");
            if (facts.missingTruthKeys() != null
                    && facts.missingTruthKeys() > 0)
                unknowns.add("TRUTH_COVERAGE_INCOMPLETE");
        } else if (semanticVersionChanged
                   || semanticMismatchFound) {
            if (policy.limitedProjectionApproved()
                    && policy.excludesAmountField()) {
                limitations.add("AMOUNT_SEMANTICS_EXCLUDED");
            } else {
                failures.add("UNCONTROLLED_SEMANTIC_CHANGE");
            }
        }

        if (policy.requiresNetAmount()
                && facts.netMismatchKeys() != null
                && facts.netMismatchKeys() == 0
                && facts.missingTruthKeys() != null
                && facts.missingTruthKeys() == 0
                && Boolean.TRUE.equals(
                    facts.semanticTruthVerified())) {
            // Chỉ báo phần bất biến net đã được đo;
            // không tự suy toàn bộ semantic contract đạt.
        }

        State state;
        if (!failures.isEmpty())
            state = State.BLOCK;
        else if (!unknowns.isEmpty())
            state = State.UNKNOWN;
        else if (!limitations.isEmpty())
            state = State.READY_WITH_LIMITATIONS;
        else
            state = State.PASS;

        return new GateResult(
            state, coverage,
            List.copyOf(failures),
            List.copyOf(unknowns),
            List.copyOf(limitations)
        );
    }

    public static void main(String[] args) {
        Contract expected = new Contract(
            "orders-json-v1", "orders-finance-v1", "NET_SETTLED",
            Map.of(
                "event_id", new FieldSpec("string", true),
                "amount_minor", new FieldSpec("number", true),
                "currency_code", new FieldSpec("string", true),
                "status", new FieldSpec("string", true)
            )
        );

        // Tất cả trường cũ vẫn đúng kiểu/đầy đủ.
        // Có thêm promotion_code nullable; amount bị đổi nghĩa.
        Map<String, FieldProfile> profile = Map.of(
            "event_id",
            new FieldProfile(10000, 0, Set.of("string")),
            "amount_minor",
            new FieldProfile(10000, 0, Set.of("number")),
            "currency_code",
            new FieldProfile(10000, 0, Set.of("string")),
            "status",
            new FieldProfile(10000, 0, Set.of("string")),
            "promotion_code",
            new FieldProfile(
                10000, 2000, Set.of("string", "null")
            )
        );

        // Producer vẫn khai semantic version cũ (drift ngầm).
        // Ledger độc lập xác minh 10,000 amount sai net.
        BatchFacts current = new BatchFacts(
            "batch-D2", "orders-finance-v1",
            10000L, 10000L, 0L, 10000L, 0L, 0L,
            true, true, true, true, true, profile
        );

        ConsumerPolicy finance = new ConsumerPolicy(
            "FINANCE_SETTLEMENT",
            true, true, false, false
        );
        ConsumerPolicy ops = new ConsumerPolicy(
            "OPS_ORDER_COUNT",
            false, true, true, true
        );

        GateResult financeResult =
            evaluate(expected, finance, current);
        GateResult opsResult =
            evaluate(expected, ops, current);

        System.out.println(financeResult.state());
        // BLOCK: NET_AMOUNT_MISMATCH
        System.out.println(opsResult.state());
        // READY_WITH_LIMITATIONS, nếu projection được duyệt
        System.out.println(financeResult.receiptCoverage());
        // 1.000000000000
        System.out.println(opsResult.limitations());
        // REVIEW_EXTRA_FIELD:promotion_code,
        // AMOUNT_SEMANTICS_EXCLUDED
    }
}
```

### 16.2. Những điều Java demo không tự bảo đảm

1. Profiler thực sự phải đọc **raw snapshot bất biến** và xác minh `FieldProfile`. Demo không dùng JSON parser hoặc schema registry.
2. `Set<String> observedTypes` là tổng hợp; với nested paths, enum, precision, integer range, array item types cần **validator riêng**.
3. `netMismatchKeys` phải tính bằng **ledger độc lập** theo key/currency và đã chốt; con số tự khai không phải bằng chứng.
4. `Policy.limitedProjectionApproved=true` phải phản ánh approval có hiệu lực, không phải boolean được source job tự gán.
5. Consumer Ops phải thực sự **loại amount khỏi API, export, derived metric**; nếu không, trạng thái giới hạn không được dùng để phát hành.
6. Code chỉ yêu cầu coverage 100% cho cả hai để tập trung vào schema/semantic; production có thể có ngưỡng khác nhưng phải xét manifest/source severity.
7. Khi expected=0, code trả UNKNOWN; cần policy riêng cho kỳ rỗng hợp lệ có bằng chứng.
8. Không tự kết luận net/gross từ +10%; confirmation vẫn cần business owner/source release/ledger.
9. Không update fact, thực hiện transaction hay ghi audit; executor phải có **version, idempotency, rollback**.

### 16.3. Nhìn vào đầu ra demo

`receiptCoverage=1.0` và mọi field cũ có type đúng. Tuy nhiên:

- Finance **BLOCK** do ledger xác nhận 10.000 key sai nghĩa net.
- Ops có thể **READY_WITH_LIMITATIONS** vì chỉ dùng count/status, và **một adapter được phê duyệt** đã loại amount. Field mới cần review dữ liệu nhạy cảm và schema compatibility.

Nếu `semanticTruthVerified=null/false` và consumer Finance chưa có ledger đủ, phải là **UNKNOWN** dù chưa quan sát mismatch. Nếu `accessApproved=false`, phải **BLOCK** cho cả hai.

## 17. Quy trình thay đổi: detect → classify → approve → migrate

### 17.1. Tại thời điểm phát hiện

1. **Pin batch/snapshot:** không để raw thay đổi trong khi đo.
2. **So manifest:** đủ source, watermark, identity và số event duy nhất.
3. **Diff schema:** tên, path, type, requiredness, null, enum, precision.
4. **Diff semantics:** meaning, unit, timezone, default, grain, mapping, metric calculation.
5. **Profile và so baseline:** có dịch chuyển theo source/cohort/batch?
6. **Chạy bất biến độc lập:** ledger, reference, proof key/amount.
7. **Khoanh blast radius:** trường, consumer, dữ liệu lịch sử và hệ thống bị ảnh hưởng.
8. **Dừng consumer nhạy cảm** nếu xác nhận vi phạm; nếu chưa đủ chứng cứ, không cho phát hành chính thức.
9. **Tạo ticket và owner:** ghi giả thuyết nguyên nhân, evidence và severity.
10. **Lưu tất cả kết quả** dù trạng thái cuối chỉ là một cờ.

### 17.2. Trước khi chấp nhận thay đổi

Cần câu trả lời:

- Đây là **sửa lỗi producer**, **thay đổi nghiệp vụ thật** hay **transform sai**?
- Semantics mới có hiệu lực từ thời điểm nào? Có hồi tố không?
- Consumer nào dùng trực tiếp hoặc gián tiếp field?
- Có thể giữ **song song net/gross** trong migration không?
- Cần adapter/dual-write/dual-read, default hoặc reference mapping nào?
- Sự thay đổi có tạo **PII mới, sai permission hoặc sai retention** không?
- Test nào bắt lỗi trên chính dữ liệu thực đã đóng băng?
- Có thể **rollback** producer và consumer theo cặp version nào?

### 17.3. Triển khai canary/dual-read/dual-write

Một lộ trình an toàn:

```text
Contract v1 đang chạy
       │
       ▼
New schema/semantic proposal + domain approval
       │
       ▼
Shadow parse trên cùng raw snapshot
       ├── old reader / old semantics
       └── new reader / explicit new semantics
       │
       ▼
Diff field-level, key-level, amount, status, latency
       │
       ▼
Canary có scope + monitored gates
       │
       ▼
Dual-write hoặc versioned adapter, không đổi nghĩa cột cũ
       │
       ▼
Consumer migration + proof + owner sign-off
       │
       ▼
Cutover với rollback, monitoring, restatement nếu cần
```

**Không cập nhật baseline thống kê ngay lập tức rồi coi drift đã biến mất.** Cần giữ baseline/contract cũ đủ lâu để phân biệt sự cố thật với migration được chủ động phê duyệt.

### 17.4. Khi nào phải reprocess hoặc backfill?

- Parser cũ đọc sai kiểu/numeric scale nhưng raw còn nguyên: reparse có version, giữ attempt và đối soát.
- Mapping enum/reference cũ sai: replay những khóa bị ảnh hưởng, có effective date.
- Source đã phát hành gross trong cột net từ các batch trước: phải xác định **tập khóa lịch sử**, cách sửa **có chứng cứ** và báo cáo cần restate.
- Thay đổi chỉ ảnh hưởng consumer mới: không tự sửa toàn bộ dữ liệu đã công bố cho consumer cũ nếu không có policy.
- Sửa field khi đã publish: cần **publication version mới**, supersede và consumer notification; không viết đè history.

Một replay thành công kỹ thuật **không có nghĩa downstream đã khôi phục đúng**. Phải đối soát từ raw qua accepted/quarantine tới published, theo business key và các giá trị có nghĩa.

## 18. Bảng trạng thái, quality gate và consumer readiness

### 18.1. Trạng thái khuyến nghị

| Trạng thái | Điều kiện | Hành động |
|---|---|---|
| `PASS` | Contract phê duyệt, schema tương thích và semantic invariants quan trọng đạt, bằng chứng đủ | Có thể tiếp tục theo policy |
| `WARN_REVIEW` | Field phụ mới hoặc statistical drift chưa chứng minh lỗi | Review, giám sát và hạn dùng |
| `BLOCK_SCHEMA` | Field bắt buộc thiếu, kiểu không tương thích, parse mất nghĩa | Quarantine/dừng |
| `BLOCK_SEMANTIC` | Sai nghĩa đã xác nhận bằng evidence độc lập hoặc version breaking chưa được duyệt | Chặn consumer bị ảnh hưởng |
| `BLOCK_SECURITY` | Field mới chứa dữ liệu không được phép hoặc quyền không hợp lệ | Dừng mọi publication trái phép |
| `UNKNOWN_EVIDENCE` | Chưa có manifest, truth, rule version hoặc snapshot final | Không phát hành chính thức |
| `READY_WITH_LIMITATIONS` | Chỉ những trường/mục đích đã kiểm đủ được phép dùng, owner/approval/expiry rõ | Phát hành **projection có giới hạn** |
| `NOT_APPLICABLE` | Kiểm tra không áp dụng theo contract được duyệt | Ghi reason, dùng policy tương ứng |

**Không đánh đồng WARN với ACCEPTED cho mọi consumer.** Một field mới có thể vô hại cho API đọc hẹp nhưng nguy hiểm với downstream dùng `SELECT *` hoặc ETL tự suy schema.

### 18.2. Đánh giá theo ba checkpoint

| Gate | Receipt | Staging | Published |
|---|---|---|---|
| Manifest, source coverage, raw hash | Bắt buộc | Pin snapshot | Đảm bảo không đổi |
| Schema version/type/field set | Diff sơ bộ | Parse + validate sâu | Reader/API compatibility |
| Semantic version/meaning | Check producer claim | Invariant + reference | Consumer-specific meaning |
| Volume, uniqueness | Unique events, retry/conflict | Một decision/event | Fact grain và key lineage |
| Currency/timezone/unit | Metadata + raw values | Canonicalize có version | Đối soát và SLA |
| Security/PII | Source permission | Quarantine/exposure | Export/API field controls |
| Drift/anomaly | Profile sơ bộ | Per-cohort validation | Consumer impact |
| Audit/rollback | Raw evidence | Rule/ref attempt history | Publication version/restatement |

Đặc biệt, **schema fingerprint chỉ là một tín hiệu tại receipt**; không được bỏ semantic check vì fingerprint khớp.

## 19. Giám sát sản xuất và cảnh báo

### 19.1. Bộ metric thiết yếu

| Metric | Định nghĩa | Rủi ro phát hiện |
|---|---|---|
| `unknown_schema_version_count` | Lô khai schema version không phê duyệt | Producer deploy ngoài contract |
| `added_field_count` | Field mới so với approved descriptor | Schema expansion, PII mới |
| `removed_required_field_count` | Field bắt buộc không còn | Parser/consumer break |
| `field_type_mismatch_count` | Field quan sát có type ngoài hợp đồng | Cast/parse sai |
| `required_field_missing_rate` | Missing + explicit null / raw valid rows | Completeness suy giảm |
| `enum_new_value_share` | Dòng có mã mới / dòng đủ điều kiện | Taxonomy drift |
| `amount_median_shift` | Median current so baseline cùng cohort | Cảnh báo scale/meaning |
| `semantic_mismatch_keys` | Key có giá trị khác nguồn chuẩn | Semantic correctness |
| `truth_missing_key_count` | Raw key không có truth đáng tin | Unknown/coverage |
| `source_coverage` | Unique raw / expected manifest | Missing source |
| `event_key_duplicate_conflict` | Event IDs có payload khác nhau | Raw identity lỗi |
| `contract_version_mismatch` | Producer vs approved consumer contract | Chuyển đổi thiếu |
| `unreviewed_semantic_change_count` | Change ticket chưa được phê duyệt | Governance |
| `blocked_consumer_count` | Consumer bị hard gate chặn | Exposure/risk |
| `provisional_expired_count` | Projection hạn chế quá hạn | Dữ liệu sai tiếp tục sử dụng |
| `restate_publication_count` | Bản đã phát hành cần thay thế | Ổn định thay đổi |

Mọi metric cần `dataset, source, tenant, batch_id, snapshot, as_of, rule_version, contract_version` và **denominator** đúng. Không tạo dashboard chỉ có “schema match %” mà không biết population, field mandatory và semantic checks đã thực thi chưa.

### 19.2. Cảnh báo nên ưu tiên theo hậu quả

- **Block ngay:** sai tiền theo key của Finance, lộ dữ liệu nhạy cảm, required field bị xóa, source identity conflict, contract semantic breaking chưa phê duyệt.
- **Investigate sớm:** enum mới ở mức quan trọng, median amount đổi 10% bất thường, NULL rate tăng hoặc volume đổi đột ngột.
- **Thông báo release/migration:** extra optional field được cho phép, taxonomy version mới, adapter mới trong canary.
- **UNKNOWN có hạn xử lý:** thiếu ledger, thiếu manifest hoặc profile chưa chạy; không để trạng thái thiếu evidence biến mất khỏi số liệu KPI.

Ngưỡng cho statistical drift phải được **hiệu chỉnh trên baseline, seasonality, consumer risk và sample size**, không dùng một mức phần trăm mặc định cho mọi trường.

### 19.3. Không tối ưu điểm để giấu semantic drift

Một hệ thống có thể báo:

```text
schema_compatibility_score = 100%
parse_success_rate         = 100%
source_receipt_coverage    = 100%
finance_net_mismatch_keys  = 10000
finance_readiness          = BLOCK
```

Ba chỉ số đầu cao không bù được failure ở invariant quyết toán. **Quality score là tín hiệu, readiness là quyết định có điều kiện theo mục đích.**

## 20. Bài thực hành có đáp án

### 20.1. Bài tập A — Nhận dạng loại drift

Một nguồn thực hiện bốn thay đổi:

1. Thêm `promotion_code` nullable.
2. Xóa `currency_code` bắt buộc.
3. Giữ `amount_minor` là JSON number nhưng đổi net thành gross.
4. Tỷ trọng `EXPRESS` giảm từ 40% xuống 30% do thay đổi nhu cầu thật.

**Yêu cầu:** Phân loại từng thay đổi và nêu kiểm tra phù hợp.

**Đáp án A:**

1. **Schema drift dạng thêm trường**; có thể tương thích nếu reader chấp nhận, kiểm tra security/PII và contract.
2. **Breaking schema drift**; chặn theo required-field rule/reader compatibility.
3. **Semantic drift**; cần semantic contract, ledger theo event key, release evidence, hard gate cho Finance.
4. **Distribution drift/business mix change**; đo theo cohort/baseline, chưa đủ bằng chứng nói dữ liệu sai.

### 20.2. Bài tập B — Đếm chênh lệch amount có cùng kiểu

Lô trước có 10.000 đơn, mỗi đơn net 100.000 VND. Lô mới giữ cùng key/amount type nhưng ghi gross 110.000 VND mỗi đơn; ledger vẫn yêu cầu net 100.000 VND.

**Yêu cầu:**

1. Tính tổng net, tổng raw mới và chênh.
2. Số key mismatch trong tập minh họa.
3. Có được kết luận schema drift làm sai cột tiền không?
4. Nếu chỉ biết tổng tăng 10% thì đã chứng minh đổi net→gross chưa?
5. Consumer nào phải bị chặn?

**Đáp án B:**

1. Net `10000×100000=1.000.000.000` VND; raw mới `10000×110000=1.100.000.000` VND; chênh **100.000.000 VND**.
2. Có **10.000 key mismatch** nếu ledger có đủ từng key, cùng currency và đã xác minh.
3. **Không.** Trường `amount_minor` vẫn cùng tên/type; đây là **semantic drift**.
4. **Chưa.** Tăng 10% là tín hiệu thống kê; cần đối soát và chứng cứ release/định nghĩa.
5. **Finance** phải BLOCK cho tới khi contract/adapter chính xác; consumer chỉ dùng count có thể được xem xét dùng có điều kiện với projection rõ ràng.

### 20.3. Bài tập C — Schema “không đổi” nhưng sai đơn vị

Nguồn giữ `weight` ở dạng number. Tuần trước đơn vị `kg`, tuần này là `g` nhưng không đổi tên hoặc khai semantic version. Một kiện hàng thật nặng **2 kg**.

**Yêu cầu:** Giá trị source tuần trước/tuần này sẽ là bao nhiêu? Nếu consumer vẫn đọc theo kg, hậu quả? Cách phát hiện và xử lý?

**Đáp án C:** Tuần trước nguồn có thể gửi `2`, tuần này gửi `2000`. Nếu consumer coi 2000 là kg thì kết quả sai hệ số **1.000**. Kiểm tra units/effective date trong semantic contract, phân bố min/median, cross-check với cân/logistics source có thẩm quyền, chặn consumer nhạy cảm, thêm field rõ `weight_grams` hoặc adapter version được duyệt. Không chỉ sửa bằng chia 1.000 cho mọi bản ghi nếu nguồn có lẫn đơn vị.

### 20.4. Bài tập D — Tỷ lệ NULL và mẫu số

Một batch có **5.000** raw rows. `order_id` là required. Có **4.950** hàng có field này không null, **30** hàng có explicit JSON null và **20** hàng không có key `order_id`.

**Câu hỏi:** Presence rate, non-null required rate và số vi phạm completeness?

**Đáp án D:**

```text
field key present = 4950 + 30 = 4980
field key absent  = 20

presence rate      = 4980 / 5000 = 99.6%
non-null rate      = 4950 / 5000 = 99.0%
required violations= 30 + 20     = 50
```

`JSONB_TYPEOF(payload->'order_id')` là `'null'` với explicit JSON null và SQL `NULL` với key vắng mặt; phải phân biệt hai trạng thái khi profiling. Không chia `4950/4980` nếu mục tiêu là **độ đầy đủ trên toàn bộ 5.000 raw events**.

### 20.5. Bài tập E — Source version mới nhưng consumer cũ

Source thêm `promotion_code`, không đổi nghĩa các field khác; consumer A bỏ qua unknown JSON fields, consumer B reject mọi field ngoài schema v1.

**Yêu cầu:** Thay đổi có “backward compatible” cho cả hai consumer không? Cần triển khai gì?

**Đáp án E:** **Không thể tuyên bố tương thích cho cả hai.** Consumer A có thể tiếp tục đọc dữ liệu mới (forward compatibility ở chiều reader cũ→writer mới) nếu field mới không gây vấn đề security/semantics. Consumer B sẽ fail strict validation. Cần usage inventory, thử trên raw canary, nâng schema/adapter của B hoặc tạo projection phiên bản cũ. Kiểm tra cả PII/classification của field mới trước khi cho tự động đi qua.

### 20.6. Bài tập F — Truth chưa đủ thì có được PASS không?

Bảng raw có 10.000 event, manifest xác nhận đủ 10.000, schema fingerprint khớp. Ledger net chỉ xác minh được **9.700 keys**, còn **300 keys** chưa có reference và chưa biết amount đúng/sai.

**Yêu cầu:**

1. Có được báo `net_mismatch_keys=0` rồi cho Finance READY không?
2. Trạng thái gì phù hợp?
3. Phép đối soát nào cần thêm?

**Đáp án F:** **Không.** “Chưa thấy mismatch” trên 9.700 keys không có nghĩa 10.000 keys đều đạt. Finance có **`UNKNOWN_TRUTH_COVERAGE`**, chưa cho phát hành chính thức; ghi `truth_missing_keys=300` và từng key bị thiếu. Cần đối soát ledger finality/snapshot, currency, event key set và số amount theo cùng population. Nếu 9.700 keys cũng có mismatch đã xác nhận, trạng thái là **BLOCK** kèm cả unknown reasons.

### 20.7. Bài tập G — Hai lỗi tiền triệt tiêu trong tổng

Ledger net:

```text
E1 = 900000
E2 = 100000
Total = 1000000
```

Raw:

```text
E1 = 100000
E2 = 900000
Total = 1000000
```

**Câu hỏi:** So SUM có tìm thấy lỗi không? Phải so thế nào? Số key mismatch bao nhiêu?

**Đáp án G:** SUM bằng nhau nên **không phát hiện lỗi**. So theo `event_id + currency` sẽ thấy **2 mismatch keys**. Dữ liệu Finance phải **BLOCK** cho tới khi xác minh và sửa đúng. Với batch có nhiều currency, phải so theo từng loại tiền và cùng đơn vị, không cộng VND với USD.

### 20.8. Bài tập H — Thiết kế kế hoạch thay schema và semantic version

Một nguồn thông báo đổi `amount_minor` net→gross và thêm `promotion_code` vào ngày 15/12. Có consumer Finance vẫn cần net và dashboard Ops chỉ cần số đơn.

**Yêu cầu:** Đề xuất ít nhất tám bước phát hành an toàn.

**Đáp án H tham khảo:**

1. Xác nhận định nghĩa cũ/mới, effective date và scope theo tenant/event type.
2. Phê duyệt schema version và semantic version **riêng**, owner và change ticket.
3. Kiểm inventory consumer dùng amount/status/promotion, đặc biệt `SELECT *`.
4. Gắn explicit `gross_amount_minor`, `net_amount_minor`, currency và thành phần tax/discount có chứng cứ.
5. Lưu raw bytes/snapshot/hash và source manifest để tái lập.
6. Shadow compare reader/adapter v1 và v2 trên cùng event keys, so field/value/amount theo key.
7. Canary theo nguồn/tenant, quan sát drift, NULL, type, currency, deadline và source coverage.
8. Chặn Finance cho tới khi adapter net và ledger reconciliation pass; chỉ cho Ops dùng projection đủ kiểm và có approval/expiry nếu cần.
9. Làm dual-read/dual-write trong thời gian chuyển tiếp, không đổi nghĩa cột cũ âm thầm.
10. Kiểm security/PII của field mới, field-level access và export policy.
11. Publish version mới, thông báo consumer, cập nhật tài liệu/taxonomy và rollback.
12. Nếu lịch sử đã sai, replay đúng affected keys, đối soát và restate với audit; không sửa đè báo cáo cũ.

### 20.9. Bài tập I — Lỗi đổi kiểu nằm ẩn trong JSON number

Contract yêu cầu `quantity` là **integer≥0`. Source gửi:

```json
{"event_id":"E7","quantity":1.25}
```

`jsonb_typeof` trả `number` và cấu trúc cấp JSON có thể PASS.

**Câu hỏi:** Vì sao chưa đủ? Cần kiểm tra nào?

**Đáp án I:** JSON number không phân biệt integer/fraction trong kết quả `jsonb_typeof`. `quantity=1.25` vi phạm **integer domain rule**, dù JSON type phù hợp. Cần parse/cast an toàn với precision và scale, range, business rule và chính sách rounding. **Không tự truncate 1.25 thành 1** để cho qua gate; nếu nguồn có đổi từ số lượng nguyên sang đơn vị lẻ hợp lệ, cần semantic version và hợp đồng mới.

## 21. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Chỉ so tên và kiểu field | Bỏ sót net→gross, kg→g, đổi timezone | Semantic contract + invariants |
| Bất cứ schema mới nào cũng BLOCK | Dừng thay đổi optional vô hại | Compatibility policy theo reader |
| Bất cứ field mới nào cũng PASS | PII mới hoặc reader strict bị lỗi | Security review, canary, field projection |
| Tự tin vì JSONB parse thành công | Mất duplicate raw key/precision/meaning | Raw bytes + schema/semantic checks |
| Dựa 100% vào producer-declared version | Undeclared semantic drift lọt qua | Independent truth + cross-field checks |
| Coi median tăng 10% là bằng chứng thuế | Phân loại nhầm thay đổi nghiệp vụ | Cùng cohort + ledger/source evidence |
| Coi sum tiền khớp là đúng hết | Lỗi tăng/giảm theo key triệt tiêu | Key-level reconciliation |
| Tính mismatch trên những key có ledger, bỏ key thiếu | Metric “đẹp” do missing truth | Truth coverage gate và UNKNOWN |
| Lấy latest SCD mapping cho mọi event | Sửa sai lịch sử | Event-time validity + version |
| Tự dùng `SELECT *` khi field mới xuất hiện | Lộ PII/sai field consumer | Explicit projection + access control |
| Đổi column net thành gross cùng tên | Báo cáo cũ hiểu sai dữ liệu | Dual fields, semantic version, migration |
| Update policy cũ để qua gate | Không thể audit quyết định lịch sử | Policy immutable, new version |
| Dùng lỗi parser làm chuẩn hóa không chứng cứ | Chuyển đổi sai dữ liệu | Approved conversion + dry-run |
| Job success ⇒ data ready | Lỗi nghĩa vẫn qua parse/ETL | Checkpoint + consumer readiness |
| Drift baseline cập nhật ngay theo data mới | Sự cố tự biến mất khỏi cảnh báo | Freeze baseline + shadow comparison |
| Replay ghi đè raw/old publication | Mất lịch sử và sai accounting | Versioned raw/replay/restatement |
| UNKNOWN được coi là 0 lỗi | Phát hành thiếu chứng cứ | Separate status, fail-closed cho use case rủi ro |

## 22. Ghi nhớ

**Phát hiện thay đổi cấu trúc và thay đổi ý nghĩa dữ liệu nguồn** cần **hai lớp hợp đồng** và **ba điểm kiểm tra lô**. Ở tiếp nhận, kiểm manifest, schema descriptor, kiểu dữ liệu và raw integrity; tại vùng tạm, kiểm parsing, enum/reference, đơn vị, thời gian, business key và **bất biến ngữ nghĩa có nguồn chứng cứ độc lập**; ở đầu ra, kiểm đúng nghĩa cho **consumer cụ thể**, đối soát tập khóa/giá trị và quyền xuất bản. Một trường có thể **đổi cấu trúc mà vẫn an toàn**, hoặc **giữ nguyên cấu trúc nhưng phá vỡ nghĩa và gây sai lệch nghiêm trọng**. Đừng dùng **schema score, job success hoặc phân bố thống kê** làm bằng chứng thay thế cho semantic correctness. Giữ **raw snapshot, manifest, schema/semantic versions, field profile, ledger/reference evidence, owner, approval, gate decisions và publication versions** để mỗi thay đổi có thể phát hiện, phân loại, kiểm toán, khôi phục và phát hành **đúng mục đích sử dụng**.
