# Giữ dữ liệu gốc và truy vết từng phép biến đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **dữ liệu gốc (raw)** cần được giữ dưới dạng có thể xác minh, thay vì ghi đè khi trim, chuẩn hóa Unicode, đổi đơn vị, ánh xạ mã hoặc suy diễn giá trị.
2. Phân biệt **nguồn gốc dữ liệu (provenance)**, **lineage**, **nhật ký biến đổi (transformation audit)** và **lịch sử phiên bản bản ghi**; biết mỗi loại trả lời câu hỏi nào.
3. Thiết kế luồng **raw → parsed → canonical → published** có khóa nhận diện, quy tắc, phiên bản mã và bằng chứng **trước/sau** cho từng phép biến đổi.
4. Xử lý đúng các trường hợp một-đến-một, nhiều-đến-một, một-đến-nhiều, dữ liệu đến muộn, chạy lại và thay đổi quy tắc mà không làm mất liên hệ với đầu vào.
5. Hiện thực mô hình lưu giữ và truy vấn bằng **PostgreSQL**, ví dụ biến đổi có kết quả kiểm toán bằng **Java 17+**, đồng thời kiểm soát tính quyết định, idempotency và khả năng tái hiện.
6. Xây dựng chỉ số theo dõi độ bao phủ truy vết, tỷ lệ bản ghi bị thay đổi, lỗi biến đổi, xung đột khóa chuẩn hóa và chính sách bảo mật, lưu giữ, xóa dữ liệu đúng yêu cầu.

**Bối cảnh:** Đây là bài thuộc chương **Chuẩn hóa dữ liệu** trong module **DATA_QUALITY**. Module đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp data profiling, thiết kế quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Trong bài này, trọng tâm không chỉ là tạo ra một giá trị “đẹp” sau chuẩn hóa, mà còn là **giải thích được giá trị đó hình thành như thế nào và khôi phục được bối cảnh trước biến đổi**.

## 1. Tình huống: dữ liệu nhìn đúng sau làm sạch nhưng không còn chứng cứ

Một hệ thống bán hàng nhận tệp CSV từ đối tác. Dòng đầu vào minh họa:

```text
source_file = orders_2026-12-09.csv
source_line = 218
raw_order_id = " 00123 "
raw_currency = "VND"
raw_amount = "1.250.000"
raw_status = "paid "
raw_created_at = "09/12/2026 23:58"
```

Một job làm sạch chạy các phép:

```text
1. order_id: TRIM -> "00123"
2. order_id: CAST INTEGER -> 123
3. amount: bỏ dấu "." -> "1250000" -> NUMERIC 1250000
4. status: TRIM + UPPER -> "PAID"
5. created_at: parse ngày giờ rồi gắn UTC -> 2026-12-09T23:58:00Z
```

Kết quả có vẻ tiện dụng, nhưng ít nhất **ba phép có thể làm sai nghiệp vụ**:

- `order_id="00123"` là **mã định danh**, có thể khác `"123"`. Cast sang số làm mất số 0 đầu và có nguy cơ nối nhầm giao dịch.
- `amount="1.250.000"` có thể là cách viết một triệu hai trăm năm mươi nghìn theo một locale nhất định, nhưng cũng cần có **hợp đồng phân cách thập phân/nhóm**. Chỉ “xóa mọi dấu chấm” không đủ an toàn cho toàn bộ nguồn.
- `created_at` không chứa offset hoặc IANA timezone; coi giờ địa phương của đối tác là **UTC** có thể làm sai thời điểm thật tới nhiều giờ. Nếu quy tắc nguồn xác nhận múi giờ `Asia/Ho_Chi_Minh`, instant đúng cho `23:58 +07` là `16:58Z`, **không phải `23:58Z`**.

Nếu job **ghi đè raw**, về sau người điều tra chỉ còn `order_id=123`, `amount=1250000`, `created_at=23:58Z`. Họ không biết:

- File và dòng nguồn nào đã sinh ra giá trị?
- Giá trị ban đầu là bao nhiêu, có dấu cách/ký tự vô hình hay không?
- Quy tắc và phiên bản nào đã áp dụng?
- Đầu vào được giải mã thế nào, có gặp lỗi parse hay không?
- Dữ liệu đang nhìn là bản chạy đầu tiên hay bản đã sửa/hồi tố?
- Có thể chạy lại chính xác bằng quy tắc thời điểm đó hay không?

**Nguyên tắc:** Chuẩn hóa nên tạo **bản dẫn xuất có bằng chứng**, không thay thế lịch sử nguồn bằng một kết quả không thể giải thích.

### 1.1. Cùng một raw có thể sinh hai canonical khác nhau

Giả sử sau khi điều tra, chủ sở hữu dữ liệu thay chính sách mã đơn:

| Thành phần | Phiên bản A | Phiên bản B |
| --- | --- | --- |
| `raw_order_id` | `" 00123 "` | `" 00123 "` |
| Chính sách | Trim, rồi cast sang số | Chỉ trim ASCII SPACE đầu/cuối |
| Kết quả | `"123"` | `"00123"` |
| Nhận xét | Có nguy cơ mất định danh | Giữ số 0 đầu |

Nếu chỉ lưu kết quả “mới nhất”, ta không thể giải thích vì sao khóa join, chỉ số uniqueness hoặc các báo cáo kỳ trước thay đổi. Nếu lưu **raw, policy version, transformation run, output version và liên kết giữa chúng**, ta có thể phân tích tác động v1–v2 và tạo báo cáo điều chỉnh đúng cách.

## 2. Bốn khái niệm dễ bị đánh đồng

| Khái niệm | Trả lời câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Raw preservation** | Đầu vào gốc thực sự là gì? | Raw artifact, byte digest, dòng CSV, payload/snapshot |
| **Data provenance** | Giá trị đến từ ai/đâu, lúc nào, theo cơ chế nào? | `source_system`, `source_event_id`, file/offset, source commit ID |
| **Data lineage** | Dữ liệu đi qua các bước và liên kết nguồn–đích nào? | `input_record_version_id → transformation → output_record_version_id` |
| **Transformation audit** | Phép biến đổi nào, trước/sau thế nào, ai/chương trình nào thực hiện? | `rule_id`, `code_version`, `field_path`, `before/after`, reason |
| **Version history** | Ở lần chạy/snapshot khác, kết quả đã thay đổi ra sao? | `run_id`, `snapshot_id`, `as_of`, `supersedes` |

Một dòng chỉ có `source_system='CRM'` **chưa phải lineage đầy đủ**. Một log chỉ có `old_value` và `new_value` nhưng thiếu ID của bản ghi/phiên bản **chưa đủ để truy hồi chuỗi biến đổi**. Một hash khớp chỉ chứng minh **bằng chứng có cùng biểu diễn** trong một phạm vi thuật toán, **không chứng minh giá trị đúng thực tế**.

### 2.1. “Giữ raw” có nhiều mức

1. **Raw bytes/artifact:** bản tệp, message hoặc block byte nhận được, kèm metadata encoding, kích thước, checksum; phù hợp khi cần chứng minh input trước decoder.
2. **Parsed raw record:** bản ghi được parser trích từ artifact; giữ nguyên giá trị ký tự như nguồn sau khi giải mã đã xác nhận, kèm `source_locator`.
3. **Normalized/canonical record:** bản dẫn xuất theo các quy tắc được phê duyệt.
4. **Published record:** bản có thể được downstream sử dụng, có thể đã lọc, hợp nhất hoặc aggregate theo grain khác.

Hai mức raw **không thay thế nhau**. Khi giải mã UTF-8 sai hoặc parser CSV xử lý escape không đúng, bản `parsed raw` đã có thể mất thông tin so với bytes nguồn. Nếu nhu cầu kiểm toán bao gồm lỗi parser, cần raw artifact hoặc cơ chế lưu chứng cứ tương đương với điều kiện bảo mật thích hợp.

### 2.2. Giữ raw không đồng nghĩa giữ mãi mãi

Trong phạm vi thời hạn được phép, raw nên **bất biến, có version và không bị cập nhật ngầm**. Tuy nhiên, không thể đặt nguyên tắc “raw vĩnh viễn không được xóa” cao hơn quy định bảo vệ dữ liệu cá nhân, retention, hợp đồng hoặc yêu cầu xóa hợp lệ.

- Xác định **thời hạn lưu**, chủ sở hữu dữ liệu, quyền truy cập và cơ sở pháp lý/chính sách.
- Có thể cần **xóa có kiểm soát** raw, bản dẫn xuất, index, backup và evidence liên quan theo quy trình áp dụng.
- Lưu **metadata kiểm toán tối thiểu còn được phép giữ**: đối tượng từng được xử lý, mã tác vụ/xóa, thời điểm, lý do và trạng thái; không giữ giá trị cá nhân trái yêu cầu xóa.
- Hash của email/số điện thoại/mã định danh không đương nhiên là dữ liệu vô danh: với miền nhỏ, kẻ khác vẫn có thể đoán đầu vào. Cần đánh giá rủi ro và phân quyền.

**Bất biến trong thời gian lưu** là cam kết về cách sửa dữ liệu (tạo bản mới và audit), không phải quyền giữ mọi dữ liệu vô thời hạn.

## 3. Dòng đời từ raw đến dữ liệu phục vụ

```mermaid
flowchart TD
    A["Source file / event / snapshot"] --> B["Raw artifact + source locator + digest"]
    B --> C["Decode / parse + evidence"]
    C --> D["Parsed raw record version"]
    D --> E["Rule: trim / Unicode / date / numeric / mapping"]
    E --> F{"Kết quả kiểm tra"}
    F -->|"ACCEPT / NORMALIZED"| G["Canonical record version"]
    F -->|"REVIEW / REJECT / ERROR"| H["Quarantine + reason + restricted evidence"]
    G --> I["Uniqueness / completeness / reference checks"]
    I -->|"Đạt"| J["Published dataset snapshot"]
    I -->|"Cần xử lý"| H
    E --> K["Transformation events + input/output links"]
    G --> K
    J --> K
    H --> K
    K --> L["Lineage query / metric / audit / replay"]
```

**Không nhất thiết mọi hệ thống có đúng bốn database riêng.** Các lớp là **ranh giới logic**; có thể hiện thực bằng object storage, bảng versioned, log sự kiện và kho kết quả. Quan trọng là xác định **đầu vào, đầu ra và bản ghi chứng cứ** của mỗi phép.

### 3.1. Các khóa nhận diện nên tách nhau

| Khóa | Định danh | Ví dụ | Vì sao cần? |
| --- | --- | --- | --- |
| `source_artifact_id` | Tệp/message/batch nguồn đã nhận | `file-20261209-v1` | Cố định đầu vào byte hoặc snapshot |
| `source_locator` | Vị trí bản ghi trong artifact | `file=...;record=218` | Tìm đúng bản ghi kể cả thiếu ID nghiệp vụ |
| `source_event_id` | Sự kiện logic do producer phát, nếu có | `event-8192` | Nhận ra retry/delivery nhiều lần |
| `business_key` | Thực thể nghiệp vụ trong namespace | `tenant=A;order=00123` | Join và rule uniqueness theo grain |
| `raw_record_version_id` | Phiên bản parsed raw bất biến | `rawrec-001-v1` | Không đánh đồng nhiều lần ingest/sửa |
| `transform_event_id` | Một phép biến đổi được ghi nhận | `txevent-00017` | Mỗi bước có thể giải thích |
| `canonical_record_version_id` | Bản chuẩn hóa đầu ra | `canonrec-001-v2` | Giữ lịch sử khi policy thay đổi |
| `run_id` / `attempt_id` | Một lần chạy logic và một lần thử thực thi | `run-20261210` / `try-02` | Chống đếm lặp khi retry |
| `dataset_snapshot_id` | Tập bản ghi được công bố cố định | `orders-dwh-20261210-v2` | Tái hiện phép đo tại một thời điểm |

**Lưu ý:** `source_locator` có thể thay đổi khi tệp được nén lại hoặc sắp xếp lại. Nếu cần chứng cứ lâu dài, kết hợp **artifact ID + byte/record offset + parser version** và thông tin phát hành từ nguồn. Nếu source gốc không có event ID ổn định, không giả vờ đã có: hãy dùng ID bản giao/record version và phân loại khả năng dedup có giới hạn.

### 3.2. Identity và version không phải một

Một đơn `order_id=00123` là cùng **thực thể nghiệp vụ** qua nhiều snapshot, nhưng có thể có các **phiên bản trạng thái**:

```text
Raw v1:  status = "PAID"
Raw v2:  status = "REFUNDED"
Canonical v1: status = PAID       -- từ Raw v1
Canonical v2: status = REFUNDED   -- từ Raw v2
```

Đó không mặc định là “hai bản ghi trùng cần xóa”. Trong bảng **current state** cần một bản hiện hành trên khóa; trong **history/event log** các version là dữ liệu hợp lệ. Để tái hiện, lưu **cả source event version, ngày hiệu lực và recorded time nếu cần**, không chỉ khóa đơn và `updated_at` mới nhất.

## 4. Hợp đồng biến đổi cần đầy đủ những gì?

Không nên định nghĩa rule bằng câu chung “làm sạch chuỗi” hoặc “đổi tiền cho chuẩn”. Một **transformation contract** tối thiểu:

| Thành phần | Câu hỏi | Minh họa |
| --- | --- | --- |
| `transform_id` / `rule_id` | Biến đổi nào? | `DQ.ORDER.ID_TRIM_ASCII` |
| `transform_version` | Logic phiên bản nào? | `1.0.0` |
| `input_dataset`, `input_schema_version` | Nhận loại dữ liệu nào? | `orders_raw` v3 |
| `input_field_path` / `output_field_path` | Đụng tới thuộc tính nào? | `$.order_id` |
| `applicability` | Khi nào được thực hiện? | Chỉ đơn đối tác xác nhận whitespace biên là nhiễu |
| `operation` | Phép cụ thể là gì? | Trim **U+0020** ở hai đầu, giữ leading zero |
| `normalization_policy_version` | Bộ quy tắc canonical nào? | `ORDER_ID_POLICY_V2` |
| `null/error_policy` | Input null, parse lỗi, ký tự lạ thì sao? | `MISSING_INPUT`/`REVIEW`/`REJECT` |
| `output_type` và `unit` | Kiểu dữ liệu đầu ra? | `TEXT`; không cast sang integer |
| `dependencies` | Cần danh mục/mapping nào? | `status-map-v4`, `currency-meta-v2` |
| `runtime_fingerprint` | Môi trường tính có ảnh hưởng gì? | Code commit, JDK/Unicode/tzdb/locale version |
| `approver`, `effective_from` | Ai duyệt, từ khi nào? | Data owner, mốc áp dụng |
| `evidence_policy` | Lưu trước/sau và dữ liệu nhạy cảm ra sao? | Field diff không lộ PII, restricted refs |

Ví dụ cấu hình **minh họa**, không phải một định dạng engine bắt buộc:

```yaml
transform_id: DQ.ORDER.ID_TRIM_ASCII
transform_version: "2.0.0"
field: order_id
input_type: TEXT
output_type: TEXT
applicability:
  source_system: partner-vn-a
operation:
  type: trim_edges
  codepoints: ["U+0020"]
  preserve_leading_zeros: true
outcome_on_missing_input: MISSING_INPUT
outcome_on_unapproved_character: REVIEW
collision_policy: QUARANTINE_GROUP
raw_preservation: restricted_artifact_and_record_version
owner: order-domain
```

**Phiên bản quy tắc** khác **phiên bản mã triển khai**. Hai engine PostgreSQL và Java có thể cùng tuyên bố `ORDER_ID_POLICY_V2` nhưng khác cách xử lý Unicode; cần test parity, code fingerprint và log engine để phát hiện bất đồng.

### 4.1. Một phép biến đổi nên là hàm có kết quả giải thích được

Thay vì:

```text
String clean(String x)
```

hãy tư duy:

```text
TransformResult apply(
    RawFieldValue input,
    ApprovedPolicy policy,
    EvaluationContext context
)

TransformResult:
    outcome
    canonical_candidate
    reason_codes
    value_changed
    input_version_id
    output_version_id
    transformation_event_id
    evidence_reference
```

Các trạng thái hữu ích:

| Outcome | Ý nghĩa | Được publish? |
| --- | --- | --- |
| `UNCHANGED` | Dữ liệu đủ điều kiện, canonical bằng raw theo phép so được định nghĩa | Có, nếu các rule khác đạt |
| `NORMALIZED` | Biến đổi được phê duyệt, đầu ra khác raw | Có, sau kiểm tra va chạm và chất lượng |
| `MISSING_INPUT` | Trường chưa có, không thể biến đổi | Tùy contract; thường không cho khóa bắt buộc |
| `REVIEW` | Có tình huống mơ hồ/rủi ro, chưa thể chọn đầu ra | Không publish canonical như giá trị đã xác nhận |
| `REJECT` | Vi phạm rõ ràng hoặc không biểu diễn được | Cách ly theo chính sách |
| `ERROR` | Engine/thư viện/parser thất bại | Không coi là lỗi nghiệp vụ đã xác minh |
| `NOT_APPLICABLE` | Quy tắc không áp dụng với loại nguồn/trường | Không tính là PASS của rule này |

Một bản ghi có thể `NORMALIZED` ở trường trạng thái nhưng `REVIEW` ở mã định danh. **Quy tắc publish cấp bản ghi** phải biết trường nào bắt buộc và có thể sử dụng được, không chỉ nhìn một outcome bất kỳ.

### 4.2. “Không đổi giá trị” vẫn có thể là một sự kiện quan trọng

Nếu một bước đã chạy và trả `UNCHANGED`, điều đó khác “bước chưa chạy”. Chỉ lưu event khi thay đổi sẽ khiến:

- Không chứng minh được một rule đã đánh giá toàn bộ tập dữ liệu.
- Không phân biệt PASS với ERROR/timeout không có output.
- Không đo được coverage và ảnh hưởng khi đổi version.

Tùy chi phí, có thể lưu **manifest cấp batch với count/checksum** cho tất cả `UNCHANGED` và **chi tiết cấp dòng** cho thay đổi/lỗi, nhưng thiết kế phải vẫn truy hồi được **những bản ghi nào đã đi qua bước**, với độ chắc chắn phù hợp. Không suy diễn từ “không có log lỗi” thành “mọi bản ghi đã được chuẩn hóa thành công”.

## 5. Truy vết **từng phép**: transformation event và lineage graph

Giả sử một dòng đơn chạy qua bốn bước:

```text
raw order:
  order_id  = " 00123 "
  amount    = "1.250.000"
  status    = "paid "
  created_at= "09/12/2026 23:58"

T1: trim ASCII edges(order_id)        -> "00123"
T2: locale-aware parse(amount)        -> 1250000 VND
T3: trim+map status(status)            -> "PAID"
T4: parse datetime using Asia/Ho_Chi_Minh
                                       -> 2026-12-09T16:58:00Z
```

**Kết quả sau bốn bước** chỉ là một phần câu chuyện. Lineage cần cho phép truy hồi T4, T3, T2, T1, phiên bản policy của mỗi bước, và **giá trị đầu vào của từng bước**.

Một event cấp phép biến đổi có thể gồm:

```json
{
  "transform_event_id": "tr-20261210-001-004",
  "run_id": "normalize-orders-20261210-a",
  "attempt_id": "attempt-01",
  "rule_id": "DQ.ORDER.CREATED_AT_LOCAL_TO_INSTANT",
  "transform_version": "1.1.0",
  "input_record_version_id": "rec-candidate-001-step3",
  "output_record_version_id": "rec-canonical-001-v1",
  "field_path": "$.created_at",
  "operation": "PARSE_LOCAL_DATETIME_AND_RESOLVE_ZONE",
  "input_value": "09/12/2026 23:58",
  "output_value": "2026-12-09T16:58:00Z",
  "input_format": "dd/MM/yyyy HH:mm",
  "business_zone": "Asia/Ho_Chi_Minh",
  "outcome": "NORMALIZED",
  "reason_code": "PARSED_WITH_APPROVED_SOURCE_ZONE",
  "source_artifact_id": "partner-vn-a-20261209-v1",
  "source_locator": "record:218",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:02:00Z",
  "code_version": "git:approved-commit-id",
  "normalization_policy_version": "DATETIME_PARTNER_V3"
}
```

Trong hệ thống thật, nếu giá trị là PII/secret, không đưa trực tiếp `input_value`/`output_value` vào log chung. Có thể thay bằng **`input_value_ref` và `output_value_ref`** trỏ tới kho bằng chứng có phân quyền và lưu thông tin chẩn đoán tối thiểu.

### 5.1. Lineage là một đồ thị, không chỉ là một cột `previous_id`

```mermaid
flowchart LR
    A["Raw file F1 / record 218"] --> B["Parsed raw R1"]
    B --> T1["T1: trim order_id"]
    T1 --> C1["Intermediate C1"]
    C1 --> T2["T2: parse amount"]
    T2 --> C2["Intermediate C2"]
    C2 --> T3["T3: map status"]
    T3 --> C3["Intermediate C3"]
    C3 --> T4["T4: parse datetime"]
    T4 --> O["Canonical O1"]
    O --> P["Published snapshot S1"]
    B --> E["Source evidence refs"]
    T1 --> L["Transformation event log"]
    T2 --> L
    T3 --> L
    T4 --> L
```

Khi **một dòng nguồn được tách thành nhiều dòng**, lineage là **một-đến-nhiều**. Khi **nhiều dòng được gộp thành một tổng**, lineage là **nhiều-đến-một**. Một cột `source_record_id` duy nhất không đủ trong các trường hợp đó.

### 5.2. Truy vết gộp/ghép/aggregate

Giả sử kho tổng hợp đơn hàng theo ngày:

```text
source_order_lines:
  order=O-1, line=1, amount=100000
  order=O-1, line=2, amount=200000

published_order_total:
  order=O-1, total=300000
```

Output `total=300000` phụ thuộc **cả hai dòng nguồn** và **quy tắc SUM**. Lineage phải chứa **hai quan hệ input→output** và ID bước tổng hợp, hoặc manifest thể hiện tập đầy đủ của input IDs.

Nếu output chỉ lưu `source_line_id=1`, kiểm toán sẽ bỏ sót line 2. Nếu output chỉ lưu `source_dataset='order_lines'`, chỉ biết tên bảng nhưng không chứng minh được dòng nào đóng góp vào tổng.

Ở quy mô lớn không nhất thiết lưu từng ID trong một JSON duy nhất: có thể lưu **edge table** hoặc manifest tập nguồn ở storage có phân quyền, cùng `input_count`, `input_set_digest` và `input_set_ref` để truy hồi. Digest của tập nguồn cần quy định thứ tự, encoding, phương pháp canonical hóa và thuật toán; không coi hash là nguồn sự thật.

### 5.3. Bằng chứng “field changed” khác “record version changed”

Một phép có thể đổi **metadata** mà không đổi giá trị field (ví dụ chỉ bổ sung nguồn gốc và policy version). Ngược lại, một update đổi `status` nhưng không đổi `order_id`. Hãy phân biệt:

- **`value_changed`:** giá trị field trước/sau khác nhau theo phép so và canonicalization được định nghĩa.
- **`record_version_changed`:** output có record version mới, có thể do một field khác hoặc metadata thay đổi.
- **`business_state_changed`:** ý nghĩa nghiệp vụ thay đổi, ví dụ PAID → REFUNDED.
- **`policy_recalculated`:** chạy lại cùng raw với phiên bản quy tắc mới, có thể output vẫn giống.

Không gộp tất cả thành một cờ `updated=true`; khi cần điều tra “ai đã đổi số tiền?” sẽ khó xác định bước nào thật sự chịu trách nhiệm.

## 6. Thời gian và phiên bản: điều kiện để tái hiện

Một phép biến đổi có thể phụ thuộc nhiều đồng hồ:

| Thời điểm | Dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| `event_at` | Sự kiện thuộc kỳ nghiệp vụ nào | Đơn tạo ngày 09/12 |
| `source_committed_at` | Nguồn chốt thay đổi lúc nào | Commit của hệ thống đối tác |
| `ingested_at` | Kho nhận dữ liệu lúc nào | Pipeline nhận file ngày 10/12 |
| `valid_from`/`valid_to` | Danh mục/mapping có hiệu lực khi nào | Mã trạng thái thay nghĩa từ 01/12 |
| `recorded_from`/`recorded_to` | Lúc hệ thống biết phiên bản mapping đó | Một correction có thể được ghi nhận trễ |
| `as_of` | Tại mốc kiểm tra, được quyền dùng những phiên bản nào | Báo cáo chốt lúc 12:00 ngày 10/12 |
| `evaluated_at` | Engine đã chạy kiểm tra lúc nào | 12:02 ngày 10/12 |

Khi chuẩn hóa theo **bảng tham chiếu có hiệu lực**, ví dụ mã trạng thái đối tác thành mã nội bộ, cần cả:

```text
event_at thuộc [valid_from, valid_to)
as_of thuộc [recorded_from, recorded_to)
```

Khoảng nửa mở `[start,end)` tránh chồng lấn ranh giới. Khi một mốc `to` là `NULL` theo hợp đồng, có thể hiểu là không có giới hạn trên. Một ID tham chiếu trùng nhiều phiên bản tại cùng `event_at`/`as_of` phải tạo outcome **`AMBIGUOUS_REFERENCE`**, không chọn `MAX(updated_at)` mà không có căn cứ.

### 6.1. Tại sao `as_of` không đủ khi bảng bị ghi đè?

Nếu bảng mapping chỉ giữ **giá trị hiện tại** và bị `UPDATE` trực tiếp, lưu `as_of='2026-12-10T05:00:00Z'` trong result **không giúp chạy lại đúng giá trị đã đọc ngày 10/12**. Cần bảng/version history, snapshot bất biến hoặc log CDC cho reference, đồng thời giữ ID phiên bản mapping đã áp dụng.

Nếu một nguồn công bố dữ liệu **sau cutoff** nhưng ghi `event_at` cũ, report tại cutoff trước không được dùng dữ liệu mới để giả vờ đã có. Khi backfill, tạo **run hoặc revision mới** và giữ lịch sử kết luận cũ.

### 6.2. Replay và idempotency

Một scheduler retry có thể chạy cùng `run_id` nhiều lần. Nếu mỗi attempt lại thêm cùng `transform_event` như một bản ghi lỗi mới, dashboard sẽ đếm sai.

Chiến lược:

1. Phân biệt **logical run** và **execution attempt**.
2. Dùng **`event_id` ổn định** cho một biến đổi logic nếu thao tác được đánh giá lại cùng input version, rule version, field/path và bước; attempt ID ghi ở metadata thực thi.
3. Tạo ràng buộc duy nhất phù hợp hoặc upsert an toàn theo event identity **chỉ khi payload không mâu thuẫn**.
4. Nếu hai attempt trả output khác nhau với **cùng key logic**, đánh dấu `NON_DETERMINISTIC_REPLAY`/conflict và điều tra; **không overwrite một kết quả để che sự khác biệt**.
5. Khi chủ đích đánh giá lại với rule/source version mới, tạo **event/run/version mới**; không dùng cùng ID để giả lập lần chạy cũ.

Idempotency không có nghĩa “mỗi ID nghiệp vụ chỉ có một hàng cho mọi thời đại”: một đơn có nhiều nguồn event/phiên bản hợp lệ. Phải định nghĩa đúng grain của **transform event**, **input record version** và **business entity**.

## 7. Tái hiện được một kết quả cần nhiều hơn code và raw

Một yêu cầu kiểm toán thường là:

> “Tại sao báo cáo hôm 10/12 ghi số tiền này, trong khi hôm nay báo cáo đã khác?”

Cần đủ **bộ phụ thuộc tái hiện**:

```text
raw artifact / record version
    + parser / decoder config
    + schema version
    + ordered transformation plan
    + rule/policy version and parameters
    + code build/dependency fingerprint
    + reference snapshot(s) or as-of versions
    + locale/timezone/tzdb/Unicode behavior where applicable
    + cutoff and business scope
    + selected run/attempt and publication snapshot
    = reproducibility context
```

Nếu một bước sử dụng tỷ giá “mới nhất” lấy từ API hoặc `now()` mà không ghi **giá trị đã dùng, phiên bản, thời điểm và nguồn**, phép chạy lại có thể khác dù raw và code y hệt.

Các nguồn không quyết định khác:

- Dùng `LIMIT 1` mà không `ORDER BY` khi chọn bản tham chiếu.
- Dựa vào thứ tự duyệt `HashMap`/file không được đảm bảo.
- Sử dụng rounding mặc định khác nhau giữa PostgreSQL và Java.
- So chuỗi phụ thuộc collation/locale hoặc Unicode runtime version.
- Tạo bản ghép/tổng từ tập input chưa được chốt, có late event.
- Tính hash JSON trên serialization không canonical (thứ tự field, biểu diễn số, null).

**Mục tiêu thực tế:** Có thể chạy lại **trong phạm vi retention và các dependency đã được lưu**, so sánh output digest và giải thích sai khác. Đối với hệ thống ngoài kiểm soát hoặc dữ liệu đã xóa đúng chính sách, cần ghi rõ **giới hạn tái hiện**, không tuyên bố sẽ tái hiện toàn bộ vô thời hạn.

### 7.1. Digest không chứng minh tính chính xác

`SHA-256(raw_bytes)` hoặc fingerprint của row có thể giúp phát hiện nội dung bị đổi so với lúc ghi. Nhưng:

- Hash khớp **không chứng minh dữ liệu nguồn đúng nghiệp vụ**.
- Hash khác có thể do **serialization** khác, dù giá trị logic như nhau.
- Hash của PII vẫn có thể là dữ liệu cần bảo vệ; không được mặc định public.
- Thuật toán và canonicalization phải ghi rõ; không dùng `hash()` mặc định của runtime làm bằng chứng lâu dài.
- Nếu cần xác minh nguồn phát một artifact, checksum đơn lẻ không xác thực danh tính nguồn. Cần kênh tin cậy, chữ ký số hoặc cơ chế xác minh phù hợp.

## 8. Mô hình evidence: từ record tới từng bước thay đổi

Một thiết kế có thể dùng ba lớp:

| Lớp | Đơn vị | Thuộc tính cần giữ |
| --- | --- | --- |
| **Source artifact / raw record** | Một tệp, message, hoặc record version | Source ID, locator, raw ref, byte digest, parser config, ingest metadata |
| **Transformation run/event** | Một phép được đánh giá trên field hoặc record | Rule/version, input refs, output refs, outcome, reason, code/runtime, time |
| **Published snapshot / lineage edge** | Output version hoặc liên kết input–output | Dataset/snapshot, grain, evidence, parent edges, approval/revision |

Ví dụ hợp đồng lưu **một event chuẩn hóa field**:

```json
{
  "transform_event_id": "txe-000218-order-id-v2",
  "run_id": "orders-vn-20261210-v2",
  "attempt_id": "attempt-01",
  "source_artifact_id": "partner-a-file-20261209-v1",
  "source_locator": "record:218",
  "input_record_version_id": "raw-order-218-v1",
  "output_record_version_id": "canon-order-218-v2",
  "rule_id": "DQ.ORDER.ID_TRIM_ASCII",
  "transform_version": "2.0.0",
  "field_path": "$.order_id",
  "outcome": "NORMALIZED",
  "reason_code": "TRIMMED_APPROVED_EDGE_SPACES",
  "value_changed": true,
  "raw_value_ref": "restricted:raw-order-218-id",
  "canonical_value": "00123",
  "policy_version": "ORDER_ID_POLICY_V2",
  "code_fingerprint": "sha256:approved-build-fingerprint",
  "source_snapshot_id": "partner-a-20261209-final",
  "dataset_snapshot_id": "orders-20261210-published-v2",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:02:00Z"
}
```

Ở đây `code_fingerprint` và `canonical_value` chỉ để minh họa cấu trúc; thực tế dùng **digest thật của artifact/version được lưu**. Với PII hoặc khóa nhạy cảm, đưa `canonical_value` vào kho hạn chế thay vì gửi thẳng tới dashboard.

### 8.1. Metadata không đủ nếu không có đường dẫn chứng cứ

`source_artifact_id` phải resolve được tới artifact/version cụ thể trong quyền truy cập được cho phép. `raw_value_ref` cần có cơ chế tra hoặc xác nhận tồn tại; nếu object bị dọn theo retention, đánh dấu `EVIDENCE_EXPIRED` chứ không để link chết mà báo “đã xác minh”.

Khi một rule phụ thuộc bản danh mục, nên ghi **`reference_snapshot_id` hoặc `reference_record_version_id`** cùng `rule_version`. Chỉ lưu tên `country_codes` trong event không chỉ ra phiên bản nào đã được dùng.

### 8.2. Phân biệt output trống và không được phép publish

Một thao tác có thể trả chuỗi rỗng `""` hợp lệ về mặt kỹ thuật nhưng **không đạt completeness** của mã đơn; cũng có thể trả `null` vì **không có đầu vào**, hoặc **không có output được phê duyệt** do `REVIEW`. Nếu chỉ lưu một cột `canonical_value=NULL` thì ba trường hợp bị trộn.

Nên ghi rõ:

```text
outcome = NORMALIZED / MISSING_INPUT / REVIEW / REJECT / ERROR
candidate_value = nullable
publishable_value_ref = nullable
reason_code = ...
evaluation_completed = true/false
```

Ví dụ: `raw_order_id="   "` → trim thành `""` (candidate). Nếu khóa yêu cầu không rỗng, bước chuẩn hóa có thể `NORMALIZED`, nhưng bước completeness tiếp theo `FAIL`; bản ghi không được publish như có mã hợp lệ. Nếu phép chuẩn hóa chưa đủ ngữ cảnh, `REVIEW` nên chặn publish ngay cả khi candidate tính được.

## 9. PostgreSQL: lưu raw, kết quả và cạnh lineage

Các câu SQL dưới đây là **thiết kế tham khảo**, không phải lệnh triển khai trực tiếp lên một hệ thống đang vận hành. PostgreSQL lưu **metadata/parsed values**; raw bytes dung lượng lớn có thể đặt ở object storage **có version, kiểm soát quyền và retention**, tham chiếu bằng `artifact_uri`/`object_version`. Cần chọn kiểu dữ liệu và chỉ mục phù hợp với quy mô thực tế.

### 9.1. Sơ đồ bảng minh họa

```sql
-- PostgreSQL: schema minh họa, chỉ chạy trong môi trường thử nghiệm.
CREATE TABLE raw_artifacts (
    artifact_id         TEXT PRIMARY KEY,
    source_system       TEXT NOT NULL,
    artifact_uri        TEXT NOT NULL,
    object_version      TEXT NOT NULL,
    content_sha256_hex  TEXT NOT NULL,
    content_byte_size   BIGINT NOT NULL CHECK (content_byte_size >= 0),
    original_encoding   TEXT,
    captured_at         TIMESTAMPTZ NOT NULL,
    retention_class     TEXT NOT NULL,
    evidence_state      TEXT NOT NULL,
    UNIQUE (artifact_uri, object_version)
);

CREATE TABLE raw_record_versions (
    raw_version_id      TEXT PRIMARY KEY,
    artifact_id         TEXT NOT NULL REFERENCES raw_artifacts(artifact_id),
    source_record_locator TEXT NOT NULL,
    source_event_id     TEXT,
    source_event_version TEXT,
    tenant_id           TEXT,
    business_order_id   TEXT,
    parsed_payload      JSONB,       -- chỉ nếu policy cho phép giữ
    parser_version      TEXT NOT NULL,
    ingested_at         TIMESTAMPTZ NOT NULL,
    source_committed_at TIMESTAMPTZ,
    UNIQUE (artifact_id, source_record_locator, parser_version)
);

CREATE TABLE transformation_runs (
    run_id              TEXT PRIMARY KEY,
    source_snapshot_id  TEXT NOT NULL,
    output_snapshot_id  TEXT,
    as_of               TIMESTAMPTZ NOT NULL,
    transform_plan_version TEXT NOT NULL,
    code_fingerprint    TEXT NOT NULL,
    reference_manifest_id TEXT,
    run_status          TEXT NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    finished_at         TIMESTAMPTZ
);

CREATE TABLE record_versions (
    record_version_id   TEXT PRIMARY KEY,
    dataset_name        TEXT NOT NULL,
    snapshot_id         TEXT NOT NULL,
    source_record_ref   TEXT,
    payload_ref         TEXT NOT NULL,
    version_created_at  TIMESTAMPTZ NOT NULL,
    publish_state       TEXT NOT NULL
);

CREATE TABLE transformation_events (
    transform_event_id  TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL REFERENCES transformation_runs(run_id),
    input_record_version_id  TEXT NOT NULL,
    output_record_version_id TEXT,
    step_number         INTEGER NOT NULL CHECK (step_number > 0),
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    field_path          TEXT NOT NULL,
    operation_code      TEXT NOT NULL,
    outcome             TEXT NOT NULL,
    reason_code         TEXT,
    value_changed       BOOLEAN,
    before_value_ref    TEXT,
    after_value_ref     TEXT,
    evidence_ref        TEXT,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    UNIQUE (run_id, input_record_version_id,
            step_number, field_path, rule_version)
);

CREATE TABLE lineage_edges (
    transform_event_id  TEXT NOT NULL
        REFERENCES transformation_events(transform_event_id),
    input_record_version_id  TEXT NOT NULL,
    output_record_version_id TEXT NOT NULL,
    relation_type       TEXT NOT NULL,
    PRIMARY KEY (
        transform_event_id,
        input_record_version_id,
        output_record_version_id
    )
);
```

**Diễn giải về khóa và giới hạn:**

- `raw_record_versions` gắn mỗi bản parsed raw với **artifact cụ thể**, locator và parser version. Nếu một parser phiên bản khác sinh cấu trúc khác từ cùng bytes, tạo phiên bản parsed mới; không ghi đè bản cũ.
- `record_versions` là **các bản đầu ra bất biến**. Trong hệ thống thật, `payload_ref` có thể trỏ tới bảng dữ liệu, object hoặc bộ cột versioned; phải kiểm tra quyền và khả năng resolve.
- `transformation_events` định danh một lần đánh giá **một bước/field**. Unique key ví dụ chỉ phù hợp khi `run_id` thực sự là một logical evaluation và thứ tự bước ổn định. Hệ thống có branch/loop hoặc nhiều attempt kết quả khác nhau cần mô hình phức tạp hơn.
- `lineage_edges` cho phép nhiều `input_record_version_id` cùng đóng góp vào một output; không ép quan hệ nhiều–một thành một cột `source_id`.
- Hai cột `input_record_version_id`/`output_record_version_id` của event có thể là ID của parsed raw/intermediate/canonical. Trong thiết kế production nên thống nhất **registry chung cho mọi record version**, bổ sung foreign keys và kiểm tra tính nhất quán giữa event và edges. Ví dụ này chưa ép foreign key cho raw/intermediate nằm ở nhiều kho.
- `content_sha256_hex` là fingerprint theo **bytes chính xác của object version**, không chứng minh người gửi có thẩm quyền hay nội dung nghiệp vụ chính xác. Kiểm tra độ dài/định dạng digest và xác minh object/version ở tầng lưu trữ.
- Cần kiểm soát **insert-only hoặc append-version** bằng quyền ứng dụng, thao tác cập nhật trạng thái có audit và bảo vệ kho dữ liệu. Schema đơn thuần **không tự bảo đảm bất biến** nếu tài khoản có quyền UPDATE/DELETE trực tiếp.

### 9.2. Ghi kết quả theo run/attempt để tránh đếm lặp

Giả sử bản ghi `raw-order-218-v1` đi qua bước trim rồi parse số tiền. Nếu job retry, không nên tạo nhiều bản logic khác nhau chỉ vì `attempt-01` và `attempt-02` cùng chạy một bước.

Một cơ chế ghi `event` phù hợp:

```sql
-- Ví dụ: một transform_event_id logic ổn định đã được cấp từ job.
INSERT INTO transformation_events (
    transform_event_id,
    run_id,
    input_record_version_id,
    output_record_version_id,
    step_number,
    rule_id,
    rule_version,
    field_path,
    operation_code,
    outcome,
    reason_code,
    value_changed,
    before_value_ref,
    after_value_ref,
    evidence_ref,
    evaluated_at
) VALUES (
    'orders-v2:raw-order-218-v1:step-01',
    'orders-vn-20261210-v2',
    'raw-order-218-v1',
    'order-218-after-step1-v2',
    1,
    'DQ.ORDER.ID_TRIM_ASCII',
    '2.0.0',
    '$.order_id',
    'TRIM_ASCII_SPACE_AT_EDGES',
    'NORMALIZED',
    'APPROVED_EDGE_SPACE_REMOVED',
    true,
    'restricted:raw-218-order-id',
    'restricted:canonical-218-order-id-v2',
    'restricted:event-218-step1-v2',
    TIMESTAMPTZ '2026-12-10 12:02:00+07'
);
```

Trong production, bước ghi cần:

1. **Cùng transaction** (hoặc cơ chế outbox/commit protocol có hồi phục) cho event, edges và output version có liên quan, để không có kết quả “mồ côi”.
2. Kiểm tra `transform_event_id` đã tồn tại chưa; nếu tồn tại và payload nhất quán thì retry là **idempotent**, nếu payload khác phải báo **CONFLICTING_REPLAY**, không tự `ON CONFLICT DO UPDATE` che sai khác.
3. Ghi `execution_attempt_id` và status kỹ thuật riêng nếu cần quan sát retry, tránh cộng attempts vào chỉ số lỗi logic.
4. Không dùng timestamp `evaluated_at` làm bộ phận duy nhất của ID logic, vì retry lúc khác sẽ tạo event khác và phình số lỗi.

### 9.3. Đo số dòng gốc chưa có kết quả xử lý

Giả sử có một `run_id` đã biết trước, và mỗi raw record cần ít nhất một transform event cho rule `DQ.ORDER.ID_TRIM_ASCII`. Truy vấn dùng `LEFT JOIN` để phát hiện dòng **không có evidence**:

```sql
WITH raw_scope AS (
    SELECT r.raw_version_id, r.artifact_id
    FROM raw_record_versions AS r
    WHERE r.artifact_id = 'partner-a-file-20261209-v1'
),
status AS (
    SELECT
        r.raw_version_id,
        r.artifact_id,
        COUNT(e.transform_event_id) AS matching_step_events
    FROM raw_scope AS r
    LEFT JOIN transformation_events AS e
      ON e.run_id = 'orders-vn-20261210-v2'
     AND e.rule_id = 'DQ.ORDER.ID_TRIM_ASCII'
     AND e.rule_version = '2.0.0'
     AND e.input_record_version_id = r.raw_version_id
    GROUP BY r.raw_version_id, r.artifact_id
)
SELECT
    COUNT(*) AS expected_raw_records,
    COUNT(*) FILTER (
        WHERE matching_step_events = 0
    ) AS missing_evaluation_evidence,
    COUNT(*) FILTER (
        WHERE matching_step_events = 1
    ) AS exactly_one_evaluation,
    COUNT(*) FILTER (
        WHERE matching_step_events > 1
    ) AS unexpected_multiple_evaluations
FROM status;
```

**Giới hạn quan trọng:** Truy vấn giả định bước 1 nhận **trực tiếp `raw_version_id`**. Với bước 2, input là **intermediate version**, phải truy ngược lineage hoặc dùng bảng liên kết raw→run để tính coverage, không gắn tất cả bước với raw ID một cách giả tạo.

Nếu `raw_scope` rỗng, số đếm bằng 0 nhưng **không có nghĩa 100% đạt coverage**; cần kiểm tra manifest nguồn kỳ có thực sự kỳ vọng 0 dòng hay quá trình ingest bị thiếu. Nếu job ở trạng thái `ERROR`, không có event lỗi không đồng nghĩa thành công.

### 9.4. Ghi cạnh lineage nhiều-đến-một

Hai dòng đơn hàng đóng góp vào một tổng:

```sql
INSERT INTO lineage_edges (
    transform_event_id,
    input_record_version_id,
    output_record_version_id,
    relation_type
) VALUES
(
    'aggregate-order-O1-v1', 'line-O1-1-v1',
    'order-O1-total-v1', 'AGGREGATE_INPUT'
),
(
    'aggregate-order-O1-v1', 'line-O1-2-v1',
    'order-O1-total-v1', 'AGGREGATE_INPUT'
);
```

Ví dụ này giả định `aggregate-order-O1-v1` đã được ghi hợp lệ trong `transformation_events`. Không thể thực thi `INSERT` edges trước khi có parent event. Bảng edges chỉ biểu diễn **quan hệ đóng góp**, còn số tiền và công thức cộng thuộc event rule và snapshot đầu vào. Nếu một nguồn bị thay sau này, output version `order-O1-total-v1` vẫn phải trỏ về **đúng hai phiên bản cũ**, không tự chuyển cạnh sang version mới.

### 9.5. Truy ngược tổ tiên của một output

Một truy vấn đệ quy có thể hiển thị record versions góp phần tạo `order-O1-total-v1`:

```sql
WITH RECURSIVE ancestors (
    record_version_id, depth, visited_path
) AS (
    SELECT
        'order-O1-total-v1'::text AS record_version_id,
        0 AS depth,
        ARRAY['order-O1-total-v1']::text[] AS visited_path
    UNION ALL
    SELECT
        e.input_record_version_id,
        a.depth + 1,
        a.visited_path || e.input_record_version_id
    FROM ancestors AS a
    JOIN lineage_edges AS e
      ON e.output_record_version_id = a.record_version_id
    WHERE a.depth < 20
      AND NOT e.input_record_version_id = ANY(a.visited_path)
)
SELECT record_version_id, MIN(depth) AS closest_depth
FROM ancestors
GROUP BY record_version_id
ORDER BY closest_depth, record_version_id;
```

**Đây là truy vấn khám phá**, giới hạn độ sâu 20 để tránh runaway traversal. Nó chưa hiển thị event/rule trên mỗi cạnh hoặc kiểm tra mọi đường đi khi có nhiều nhánh; với kiểm toán sâu, join thêm `transformation_events` và lưu manifest traversal có version. Một đồ thị lineage đúng theo contract nên **không có chu trình biến đổi tạo phụ thuộc ngược thời gian**; cơ chế kiểm tra cycle riêng vẫn cần có, không được dựa vào giới hạn 20 như một cách chứng minh đồ thị hợp lệ.

### 9.6. Tìm những cạnh/event thiếu bằng chứng đầu vào hoặc đầu ra

Khi mọi record version đã được đăng ký trong `record_versions`, có thể kiểm tra:

```sql
SELECT
    e.transform_event_id,
    e.input_record_version_id,
    e.output_record_version_id,
    CASE
        WHEN i.record_version_id IS NULL
            THEN 'MISSING_REGISTERED_INPUT'
        WHEN o.record_version_id IS NULL
            THEN 'MISSING_REGISTERED_OUTPUT'
        ELSE 'OK'
    END AS lineage_integrity_outcome
FROM lineage_edges AS e
LEFT JOIN record_versions AS i
  ON i.record_version_id = e.input_record_version_id
LEFT JOIN record_versions AS o
  ON o.record_version_id = e.output_record_version_id
WHERE i.record_version_id IS NULL
   OR o.record_version_id IS NULL;
```

Truy vấn chỉ hợp lệ nếu **cả raw và intermediate versions** đều đã được ghi trong registry chung. Trong schema tham khảo mục 9.1, `raw_record_versions` là bảng riêng nên **không thể** chạy truy vấn này rồi mặc định những raw version vắng trong `record_versions` là lỗi. Hoặc hợp nhất registry, hoặc union các loại ID có quy tắc và khai báo scope. **Một kiểm tra integrity sai mô hình có thể tạo hàng loạt báo lỗi giả.**

## 10. PostgreSQL: theo dõi từng phép biến đổi và so phiên bản chính sách

### 10.1. Tạo dữ liệu thử và ghi diff theo field

Giả sử chủ sở hữu xác nhận mã đơn thuộc namespace đối tác A và **chỉ được trim ASCII SPACE** ở hai đầu; mã vẫn là chuỗi, giữ số 0 đầu. Dùng CTE để tính **candidate**, tránh `UPDATE` raw:

```sql
WITH raw_input (
    raw_version_id, source_system, raw_order_id, raw_status
) AS (
    VALUES
        ('r1', 'partner-a', ' 00123 ', 'paid '),
        ('r2', 'partner-a', '00123',   'PAID'),
        ('r3', 'partner-a', ' 00456 ', 'waiting '),
        ('r4', 'partner-a', NULL,     'paid ')
),
step1 AS (
    SELECT
        *,
        CASE
            WHEN raw_order_id IS NULL
                THEN NULL
            ELSE btrim(raw_order_id, ' ')
        END AS canonical_order_id
    FROM raw_input
),
evaluated AS (
    SELECT
        raw_version_id, source_system,
        raw_order_id, canonical_order_id,
        CASE
            WHEN raw_order_id IS NULL
                THEN 'MISSING_INPUT'
            WHEN canonical_order_id = ''
                THEN 'REVIEW'
            WHEN raw_order_id IS DISTINCT FROM canonical_order_id
                THEN 'NORMALIZED'
            ELSE 'UNCHANGED'
        END AS outcome
    FROM step1
)
SELECT
    raw_version_id,
    raw_order_id,
    canonical_order_id AS candidate_value,
    outcome,
    raw_order_id IS DISTINCT FROM canonical_order_id
        AS candidate_differs_from_raw,
    'DQ.ORDER.ID_TRIM_ASCII' AS rule_id,
    '2.0.0' AS rule_version
FROM evaluated
ORDER BY raw_version_id;
```

**Diễn giải kết quả:**

- `r1`: `" 00123 "` thành `"00123"`, `NORMALIZED`.
- `r2`: `"00123"` giữ nguyên, `UNCHANGED`.
- `r3`: `" 00456 "` thành `"00456"`.
- `r4`: `NULL` là `MISSING_INPUT`, không tự thay bằng chuỗi rỗng.

`candidate_differs_from_raw` là một **cờ phát hiện thay đổi** theo phép so SQL, không tự có nghĩa được phép publish. Ở nhánh `r4`, cờ `IS DISTINCT FROM` trả `false` vì cả hai null, nhưng outcome **không phải UNCHANGED**. Việc phân loại phải ưu tiên **thiếu đầu vào/không đủ điều kiện** trước khi so giá trị.

### 10.2. Kiểm tra canonical-key collision sau chuẩn hóa

Hai raw ID khác biểu diễn có thể thành một canonical ID. Truy vấn này cố ý **không** xóa dòng và giữ các record refs:

```sql
WITH raw_input(raw_version_id, tenant_id, raw_order_id) AS (
    VALUES
        ('r1', 'A', ' 00123 '),
        ('r2', 'A', '00123'),
        ('r3', 'A', '00456'),
        ('r4', 'B', '00123'),
        ('r5', 'A', NULL)
),
eligible AS (
    SELECT
        raw_version_id, tenant_id, raw_order_id,
        btrim(raw_order_id, ' ') AS canonical_order_id
    FROM raw_input
    WHERE tenant_id IS NOT NULL
      AND raw_order_id IS NOT NULL
      AND btrim(raw_order_id, ' ') <> ''
),
groups AS (
    SELECT
        tenant_id, canonical_order_id,
        COUNT(*) AS row_count,
        COUNT(DISTINCT raw_order_id) AS raw_variant_count,
        ARRAY_AGG(raw_version_id ORDER BY raw_version_id)
            AS evidence_raw_version_ids
    FROM eligible
    GROUP BY tenant_id, canonical_order_id
)
SELECT *,
    CASE
        WHEN row_count > 1 AND raw_variant_count > 1
            THEN 'CANONICAL_COLLISION_DIFFERENT_RAW'
        WHEN row_count > 1
            THEN 'DUPLICATE_CANONICAL_ID'
        ELSE 'NO_COLLISION_OBSERVED'
    END AS collision_outcome
FROM groups
ORDER BY tenant_id, canonical_order_id;
```

**Giới hạn:** Cùng canonical `00123` trong tenant A và B **không tự là trùng** nếu khóa định danh có tenant. Trong tenant A, việc hai raw khác nhau cho một canonical có thể là replay hoặc hai đối tượng bị gộp nhầm; cần nguồn có thẩm quyền. `COUNT(DISTINCT raw_order_id)` bỏ qua `NULL`, vì thế nhóm `eligible` tách dữ liệu thiếu khóa. Không kết luận “có thể loại bản ghi dư” khi chưa biết grain và lịch sử event.

### 10.3. So hai policy trên **cùng raw snapshot**

Một cách kiểm tra tác động v1–v2 là chạy cả hai dạng **chỉ đọc** trên cùng tập raw:

```sql
WITH raw_input(raw_version_id, raw_order_id) AS (
    VALUES
        ('r1', ' 00123 '),
        ('r2', '00123'),
        ('r3', ' 00042 '),
        ('r4', '  ')
),
shadow AS (
    SELECT
        raw_version_id,
        raw_order_id,
        -- V1 lỗi nghiệp vụ giả định: cast sang bigint, làm mất số 0 đầu.
        CASE
            WHEN btrim(raw_order_id, ' ') ~ '^[0-9]+$'
                THEN btrim(raw_order_id, ' ')::bigint::text
            ELSE NULL
        END AS candidate_v1,
        -- V2 được duyệt: chỉ trim ASCII SPACE.
        btrim(raw_order_id, ' ') AS candidate_v2
    FROM raw_input
)
SELECT
    raw_version_id,
    raw_order_id,
    candidate_v1,
    candidate_v2,
    candidate_v1 IS DISTINCT FROM candidate_v2
        AS changed_between_policies
FROM shadow
ORDER BY raw_version_id;
```

**Đây là mô phỏng v1 sai**, không phải khuyến nghị ép ID sang số. Khi dữ liệu thực chứa chuỗi số lớn hơn miền `bigint`, cast có thể gây lỗi; nếu shadow cần chịu được dữ liệu tùy ý, dùng engine có validate kích thước/miền và trả `ERROR/REVIEW` thay vì cast mù. Ví dụ muốn làm rõ tại sao việc đổi policy **phải đánh giá trên raw cùng phiên bản**. Nếu dùng kết quả v1 (đã mất số 0) làm input của v2, không thể khôi phục chính xác `00123` từ `123`.

## 11. Java 17+: một phép chuẩn hóa có chuỗi bằng chứng

Ví dụ sau minh họa ba phép biến đổi có phiên bản: trim ID, map trạng thái ASCII và parse số tiền VND theo mẫu đã phê duyệt. Để ngắn gọn, mọi output đều dùng **chuỗi**; số tiền được xử lý bằng `BigDecimal`, không dùng `double`. Java ghi **event cho mỗi bước**, kể cả `UNCHANGED`, và không cho publish nếu một bước `REVIEW` hoặc `MISSING_INPUT` ở trường bắt buộc.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public class TracedOrderStandardizer {
    enum Outcome {
        UNCHANGED, NORMALIZED, MISSING_INPUT, REVIEW
    }

    record RawOrder(
        String rawVersionId,
        String tenantId,
        String orderId,
        String status,
        String amountText
    ) {}

    record StepEvent(
        String eventId,
        String inputVersionId,
        String outputVersionId,
        String ruleId,
        String ruleVersion,
        String fieldPath,
        Outcome outcome,
        String reasonCode,
        String beforeValue,
        String afterValue
    ) {}

    record Output(
        String rawVersionId,
        String finalVersionId,
        String canonicalOrderId,
        String canonicalStatus,
        BigDecimal amountVnd,
        boolean publishable,
        List<StepEvent> events
    ) {}

    // Chỉ trim U+0020 theo contract mã đơn của ví dụ.
    static String trimAsciiSpace(String value) {
        if (value == null) return null;
        int begin = 0;
        int end = value.length();
        while (begin < end && value.charAt(begin) == ' ') begin++;
        while (end > begin && value.charAt(end - 1) == ' ') end--;
        return value.substring(begin, end);
    }

    static boolean safeOrderId(String value) {
        return value != null
            && value.matches("[A-Za-z0-9-]+");
    }

    static String mapStatus(String rawStatus) {
        if (rawStatus == null) return null;
        String candidate =
            trimAsciiSpace(rawStatus).toUpperCase(Locale.ROOT);
        return Set.of("PAID", "PENDING", "REFUNDED")
            .contains(candidate) ? candidate : null;
    }

    static BigDecimal parseVnd(String rawAmount) {
        if (rawAmount == null) return null;
        String value = trimAsciiSpace(rawAmount);
        // Contract đối tác: dấu chấm chỉ là nhóm ba chữ số.
        if (!value.matches(
            "(?:[0-9]+|[0-9]{1,3}(?:\\.[0-9]{3})+)"
        )) {
            return null;
        }
        return new BigDecimal(value.replace(".", ""));
    }

    static Outcome decide(
        String before, String candidate, boolean accepted
    ) {
        if (before == null) return Outcome.MISSING_INPUT;
        if (!accepted) return Outcome.REVIEW;
        return Objects.equals(before, candidate)
            ? Outcome.UNCHANGED : Outcome.NORMALIZED;
    }

    static Output transform(RawOrder raw, String runId) {
        Objects.requireNonNull(raw);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(raw.rawVersionId());

        List<StepEvent> steps = new ArrayList<>();
        String previousVersion = raw.rawVersionId();
        String id = trimAsciiSpace(raw.orderId());
        Outcome idOutcome = decide(
            raw.orderId(), id, safeOrderId(id)
        );
        String v1 = runId + ":" + raw.rawVersionId() + ":step1";
        steps.add(new StepEvent(
            v1, previousVersion, v1,
            "DQ.ORDER.ID_TRIM_ASCII", "2.0.0",
            "$.order_id", idOutcome,
            idOutcome == Outcome.REVIEW
                ? "UNAPPROVED_ID_CHARACTER"
                : "ID_TRIM_CHECK",
            raw.orderId(), id
        ));

        String status = mapStatus(raw.status());
        Outcome statusOutcome = decide(
            raw.status(), status, status != null
        );
        String v2 = runId + ":" + raw.rawVersionId() + ":step2";
        steps.add(new StepEvent(
            v2, v1, v2,
            "DQ.ORDER.STATUS_MAP", "1.0.0",
            "$.status", statusOutcome,
            statusOutcome == Outcome.REVIEW
                ? "UNKNOWN_STATUS"
                : "APPROVED_ASCII_STATUS_MAPPING",
            raw.status(), status
        ));

        BigDecimal amount = parseVnd(raw.amountText());
        String amountCandidate =
            amount == null ? null : amount.toPlainString();
        Outcome amountOutcome = decide(
            raw.amountText(), amountCandidate, amount != null
        );
        String v3 = runId + ":" + raw.rawVersionId() + ":step3";
        steps.add(new StepEvent(
            v3, v2, v3,
            "DQ.ORDER.VND_AMOUNT_PARSE", "3.0.0",
            "$.amount", amountOutcome,
            amountOutcome == Outcome.REVIEW
                ? "INVALID_APPROVED_AMOUNT_FORMAT"
                : "VND_NUMERIC_NORMALIZATION",
            raw.amountText(), amountCandidate
        ));

        boolean publishable = steps.stream()
            .noneMatch(s -> s.outcome() == Outcome.MISSING_INPUT
                || s.outcome() == Outcome.REVIEW);
        return new Output(
            raw.rawVersionId(), v3,
            publishable ? id : null,
            publishable ? status : null,
            publishable ? amount : null,
            publishable, List.copyOf(steps)
        );
    }

    public static void main(String[] args) {
        RawOrder raw = new RawOrder(
            "raw-order-218-v1", "A",
            " 00123 ", "paid ", "1.250.000"
        );
        Output out = transform(raw, "normalize-orders-v2");
        System.out.println(out.publishable()); // true
        System.out.println(out.canonicalOrderId()); // 00123
        System.out.println(out.canonicalStatus()); // PAID
        System.out.println(out.amountVnd()); // 1250000
        for (StepEvent event : out.events()) {
            System.out.println(
                event.ruleId() + " " + event.outcome()
                + " " + event.inputVersionId()
                + " -> " + event.outputVersionId()
            );
        }
        // Mỗi step có input/output version và kết quả riêng.
        // Production: trước/sau là restricted refs nếu nhạy cảm.
    }
}
```

### 11.1. Đọc mã ví dụ đúng phạm vi

- `trimAsciiSpace` **chỉ** loại `U+0020` ở hai đầu. Nó không tự xóa NBSP, ZWSP, tab hoặc ký tự định dạng vô hình trong ID. Các ký tự đó khiến `safeOrderId` không đạt, trả `REVIEW`.
- `safeOrderId` là whitelist **minh họa** cho một nguồn. Không tự áp dụng cho mã đối tác có dấu gạch dưới, Unicode hợp lệ hoặc yêu cầu khác.
- `mapStatus` chỉ ánh xạ những mã ASCII đã cho phép. Trong sản phẩm thật có thể cần versioned lookup theo đối tác, trạng thái nguồn và thời gian hiệu lực.
- `parseVnd` dùng regex cho số nguyên không âm và dấu chấm nhóm nghìn theo contract, sau đó `BigDecimal`. Nó **không** nhận số âm, dấu phẩy thập phân hoặc ký hiệu tiền khác; nếu nghiệp vụ cho phép refund âm, cần chính sách khác. Regex cho phép dạng chuỗi số nguyên liên tục hoặc nhóm ba chữ số chuẩn, không cho dấu chấm lộn xộn.
- `beforeValue`/`afterValue` được đưa vào event để người học nhìn rõ. **Trong production**, thay các trường này bằng restricted refs hoặc redacted evidence, nhất là khi trường chứa dữ liệu cá nhân, số tài khoản hay token.
- Các ID `v1,v2,v3` là minh họa **các node version logic**, không có nghĩa code đang thực sự persist từng intermediate payload. Muốn truy vết/replay từng bước, cần lưu output của mỗi node hoặc công thức/đầu vào đủ để khôi phục nó và kết nối edge trong kho lineage.
- Bước parse ngày giờ cần một phép biến đổi riêng có **format, source timezone, offset policy và tzdb version**. Nếu chuỗi thiếu zone và chưa có hợp đồng nguồn, kết quả nên `REVIEW`, không tự coi giờ địa phương là UTC.
- Mã chỉ xử lý một `RawOrder`; với dữ liệu lớn phải streaming/partition, giới hạn bộ nhớ, ghi evidence idempotent và kiểm soát transaction.

### 11.2. Dữ liệu đến từ cùng run nhưng kết quả khác là tín hiệu lỗi

Giả sử cùng `rawVersionId`, `runId`, rule và tham chiếu, phép `parseVnd` trong attempt 1 cho `1250000` nhưng attempt 2 cho `1250`. Nếu các dependency thực sự giống nhau, đây là **bất nhất thực thi** cần xử lý:

```text
logical_key = (run_id, raw_version_id, step_number, rule_version)
attempt_01.output = 1250000
attempt_02.output = 1250
=> NON_DETERMINISTIC_REPLAY / IMPLEMENTATION_CONFLICT
```

Không giải quyết bằng cách lấy output của attempt chạy sau. Cần kiểm tra locale, parser, config, reference version, code build và cách lấy snapshot. Nếu hai attempt thực sự dùng dependency khác, logical key đang thiếu thành phần — phải sửa **định nghĩa run/lineage**, không che việc kết quả khác nhau.

## 12. Chỉ số DATA_QUALITY cho độ bao phủ truy vết và biến đổi

Để biết hệ thống có thực sự kiểm soát được chuẩn hóa hay không, cần quan sát **cả kết quả và khả năng giải thích kết quả**. Một pipeline có tất cả canonical values không null vẫn có thể không audit được nếu thiếu input version hoặc transform event.

| Chỉ số | Định nghĩa | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| `expected_input_records` | Số raw record thuộc manifest/snapshot đã chốt | Không biết thiếu bao nhiêu bản nguồn |
| `evaluated_input_records` | Số raw record có kết quả đánh giá logic hiệu lực của rule | Không đo được coverage của rule |
| `changed_records` | Số raw record có ít nhất một phép biến đổi giá trị được duyệt | Không biết phạm vi dữ liệu bị sửa |
| `changed_field_events` | Số lần biến đổi một field có `value_changed=true` | Một dòng có thể đổi nhiều trường; không phải số dòng |
| `review_records` | Số record có ít nhất một kết quả `REVIEW` cần xử lý | Dữ liệu mơ hồ có thể lọt publish |
| `reject_records` | Số record bị từ chối theo policy | Cần biết nguyên nhân và mức ảnh hưởng |
| `evaluation_error_records` | Số record có lỗi kỹ thuật lúc đánh giá | Không được coi như PASS hay lỗi nghiệp vụ xác định |
| `lineage_complete_outputs` | Số output có đường truy vết tới tập input kỳ vọng và đầy đủ manifest | Không tái hiện được một số output |
| `unresolved_input_refs` | Số tham chiếu nguồn không thể resolve trong retention đang hiệu lực | Bằng chứng có thể bị mất/thất lạc |
| `canonical_collision_groups` | Số nhóm khóa chuẩn hóa có nhiều ứng viên theo grain | Nguy cơ sai tính duy nhất/khóa ngoại |
| `non_deterministic_replay_count` | Số logical operations có output khác trên dependency giống nhau | Đe dọa khả năng tái hiện |
| `policy_version_distribution` | Phân bố record theo transform policy version | Dễ trộn nhiều chính sách trong cùng dashboard |
| `quarantine_backlog_age` | Số lượng và tuổi hồ sơ chưa được owner xử lý | Mất SLA xử lý vấn đề |

### 12.1. Công thức phải công bố mẫu số

Giả sử có `N` raw records thuộc một manifest đã chốt, `V` records đã được rule đánh giá có kết luận, `C` records có ít nhất một field đổi giá trị, `Q` records có review/reject và `O` published output versions. Các chỉ số ví dụ:

\[
\text{Evaluation coverage}=\frac{V}{N},\quad N>0.
\]

\[
\text{Changed-input share}=\frac{C}{V},\quad V>0.
\]

\[
\text{Review/reject share}=\frac{Q}{V},\quad V>0.
\]

\[
\text{Lineage-complete published share}
=\frac{O_{\mathrm{lineage\ complete}}}{O},
\quad O>0.
\]

**Giới hạn:** Chỉ số `changed-input share` không đếm “số phép thay đổi”. Một raw record bị đổi bốn trường vẫn chỉ đóng góp **1 record** vào `C`. Ngược lại, `changed_field_events` sẽ ghi **4 bước**; không được cộng 4 để kết luận có bốn raw record bị sửa.

Nếu `N=0`, cần kiểm tra manifest để phân biệt kỳ rỗng hợp lệ và nguồn chưa sẵn sàng. Không tự công bố `evaluation_coverage=100%` khi không có đầu vào.

Nếu một phép có `ERROR` hoặc `NOT_APPLICABLE`, hợp đồng phải quyết định chúng có tính vào `V` hay không. Một cách rõ ràng:

- `V` chỉ gồm `UNCHANGED`, `NORMALIZED`, `REVIEW`, `REJECT`, `MISSING_INPUT` trên những raw record rule **cần đánh giá**.
- `ERROR` được báo riêng `evaluation_error_records`; `NOT_APPLICABLE` nằm ngoài `eligible`.
- Các bước `REVIEW` không được coi là “đã hoàn thành chuẩn hóa có thể publish” dù đã có một kết luận kỹ thuật.

### 12.2. Tình huống mẫu số và mức ảnh hưởng

Một batch có **1.000 raw records đã chốt**. Rule ID chuẩn hóa phải áp dụng cho 950 record; 50 record từ nguồn khác không thuộc phạm vi. Trong 950 record:

- 800 `UNCHANGED`.
- 100 `NORMALIZED`.
- 30 `REVIEW`.
- 15 `MISSING_INPUT`.
- 5 `ERROR`.

Theo ví dụ này:

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| Input scope | `1000` | 1.000 |
| Applicable input | `1000 - 50` | 950 |
| Có kết luận không phải lỗi kỹ thuật | `800+100+30+15` | 945 |
| Evaluation coverage trên applicable | `945/950` | Khoảng 99,47% |
| Changed share trên tập có kết luận | `100/945` | Khoảng 10,58% |
| Review share trên tập có kết luận | `30/945` | Khoảng 3,17% |
| Missing input trong applicable | `15/950` | Khoảng 1,58% |
| Execution error | `5/950` | Khoảng 0,53% |
| Not applicable | `50/1000` | 5% |

Không được nói “100/1000=10% bản ghi lỗi”, vì `NORMALIZED` là **thay đổi đã duyệt**, không tự là lỗi, còn `REVIEW/MISSING_INPUT/ERROR` có ngữ nghĩa khác nhau. Cũng không dùng số output published thay cho số raw expected nếu một bước có **fan-out** hoặc **aggregate**, vì grain đã khác.

### 12.3. SQL tổng hợp kết quả rule, tách outcome và mẫu số

Giả sử `transformation_events` có đúng một outcome hiệu lực cho từng bước logic ở `run_id`; tính số **bản ghi input khác nhau** ở cấp rule:

```sql
WITH per_input AS (
    SELECT
        run_id,
        rule_id,
        rule_version,
        input_record_version_id,
        BOOL_OR(outcome = 'NORMALIZED') AS has_normalization,
        BOOL_OR(outcome = 'REVIEW') AS needs_review,
        BOOL_OR(outcome = 'REJECT') AS rejected,
        BOOL_OR(outcome = 'ERROR') AS has_engine_error,
        BOOL_OR(outcome = 'MISSING_INPUT') AS input_missing,
        BOOL_OR(outcome IN (
            'UNCHANGED', 'NORMALIZED', 'REVIEW',
            'REJECT', 'MISSING_INPUT'
        )) AS has_business_evaluation
    FROM transformation_events
    WHERE run_id = 'orders-vn-20261210-v2'
    GROUP BY run_id, rule_id, rule_version,
             input_record_version_id
)
SELECT
    rule_id,
    rule_version,
    COUNT(*) AS observed_input_versions,
    COUNT(*) FILTER (
        WHERE has_business_evaluation
    ) AS evaluated_input_versions,
    COUNT(*) FILTER (
        WHERE has_normalization
    ) AS changed_input_versions,
    COUNT(*) FILTER (
        WHERE needs_review
    ) AS review_input_versions,
    COUNT(*) FILTER (
        WHERE rejected
    ) AS rejected_input_versions,
    COUNT(*) FILTER (
        WHERE has_engine_error
    ) AS error_input_versions,
    COUNT(*) FILTER (
        WHERE input_missing
    ) AS missing_input_versions
FROM per_input
GROUP BY rule_id, rule_version
ORDER BY rule_id, rule_version;
```

**Cẩn trọng khi đọc SQL:**

- Query nhóm theo **input version của bước**, có thể là **intermediate**, không tự động là raw record gốc. Nếu cần `changed_records` qua nhiều bước, truy về raw ancestor hoặc dùng bảng mapping input-to-raw theo contract.
- Các cờ `BOOL_OR` **không loại trừ nhau** khi cùng input version được đánh giá nhiều field/outcome. `review_input_versions` + `changed_input_versions` có thể lớn hơn `observed_input_versions`; không cộng các reason/flag counts thành tổng bản ghi lỗi.
- `observed_input_versions` chỉ gồm những gì có event; nó **không đo được input chưa có event**. Mẫu số `expected` phải lấy từ manifest và raw registry đã chốt, như truy vấn 9.3.
- `run_status` phải `FINALIZED` hoặc tương đương trước khi công bố metrics kiểm toán. Job `RUNNING`, `FAILED` hoặc trả lỗi giữa chừng có thể chưa ghi đủ events.
- Các event từ **attempt thất bại** cần được tách hoặc đánh dấu revision được chọn; câu SQL giả định đã có một phiên bản hiệu lực duy nhất.

## 13. Chất lượng của chính hệ thống truy vết

Lineage và audit cũng là **dữ liệu** và cần được kiểm tra bằng các chiều DQ:

| Chiều chất lượng | Rule kiểm tra hệ thống truy vết |
| --- | --- |
| **Completeness** | Mỗi output published có đủ input lineage refs theo contract; mỗi run có manifest và code/rule versions |
| **Validity** | Outcome thuộc danh mục, timestamp parse được, hash có đúng định dạng, refs có cấu trúc hợp lệ |
| **Accuracy** | Trích xuất/so raw bytes với artifact được phép và chứng cứ nguồn; không suy accuracy chỉ từ hash |
| **Consistency** | Event/edges/output version nhất quán; before của bước sau tương ứng output của bước trước khi policy yêu cầu |
| **Uniqueness** | Không có hai event hiệu lực với cùng logical event key nhưng payload mâu thuẫn |
| **Timeliness** | Audit event/manifest được ghi kịp trước khi publish hoặc trước deadline kiểm toán |

Ví dụ một output `order-218-v2` có bản canonical đã publish nhưng chưa có `transformation_events` vì job ghi event sau trong một hệ khác. Dù dữ liệu đầu ra có vẻ đúng, **audit coverage chưa đạt**. Cần transactional pattern, outbox hoặc đồng bộ trạng thái publish chỉ khi evidence đã commit.

### 13.1. Bảo đảm before/after không đứt đoạn

Với chuỗi ba bước:

```text
Raw R0 --T1--> R1 --T2--> R2 --T3--> R3
```

Các điều kiện kiểm tra:

1. `T1.output_record_version_id == T2.input_record_version_id`.
2. `T2.output_record_version_id == T3.input_record_version_id`.
3. Mỗi version tồn tại và có payload/evidence resolve được theo quyền.
4. Các sự kiện cùng run sử dụng plan/reference versions phù hợp.
5. Bước được phép đổi field nào thì chỉ đổi những field trong contract; các field khác không bị sửa ngầm, trừ metadata/version được cho phép.
6. Không có một output version được khai báo thuộc **hai lịch sử biến đổi xung đột** mà không có cơ chế merge/version hợp lệ.

Đối với bước aggregate từ nhiều input, không đòi một đường thẳng như ví dụ; dùng DAG với **tất cả cạnh đóng góp cần thiết**.

### 13.2. Idempotence và khả năng chạy lại

Ba khẳng định dễ bị nhầm:

- **Transformation idempotence:** `normalize(normalize(x)) = normalize(x)` trong cùng policy đối với các loại giá trị được chấp nhận. Không phải mọi phép biến đổi nghiệp vụ đều idempotent; ví dụ ghi cộng số tiền lên bảng mỗi lần chạy là hành vi cần phòng ngừa.
- **Ingestion idempotency:** retry cùng source event không nhân thêm thực thể/dòng published ngoài mong đợi.
- **Audit write idempotency:** retry ghi lại event/evidence không nhân đôi các kết quả logic hoặc che xung đột.

Các vấn đề này cần **ba bộ test riêng**. Một hàm trim idempotent không đảm bảo consumer không tạo hai bản ghi khi đọc lại cùng message.

## 14. Quản trị dữ liệu nhạy cảm, retention và quyền truy vết

Giữ trước/sau quá chi tiết có thể làm **tăng rủi ro riêng tư**:

- Một kết quả chuẩn hóa tên người có thể khiến raw full name xuất hiện ở **bảng gốc, staging, event log, log debug và dashboard** cùng lúc.
- Field diff có thể chứa số điện thoại, email, địa chỉ hoặc token trước khi che.
- Raw CSV có thể chứa dữ liệu nằm ngoài schema nghiệp vụ nhưng vẫn bị giữ trong artifact.
- `source_locator` và `business_key` đôi khi đủ để suy ra danh tính dù không lưu tên.

Chính sách nên:

1. **Phân loại trường** theo mức nhạy cảm và mục đích xử lý.
2. Lưu raw/evidence ở vùng **được mã hóa, phân quyền theo vai trò/tenant, có audit truy cập**.
3. Dùng `evidence_ref` trong chỉ số/alert thay cho payload thô; chỉ hiển thị **field path, reason code, code point, delta hoặc dữ liệu đã mask** khi phù hợp.
4. Xác định retention cho **raw, canonical, event, index, cache, backup và downstream copies**. Không tự coi bản sao kiểm toán nằm ngoài yêu cầu xóa.
5. Với yêu cầu xóa hợp lệ, có quy trình **truyền yêu cầu xóa/giới hạn lưu** qua lineage, ghi metadata trạng thái và bằng chứng xử lý còn được phép giữ.
6. Nếu dùng digest/HMAC, có chính sách khóa, rotation và truy cập; **hash không phải bằng chứng danh tính và không tự động ẩn danh**.
7. Không ghi password/token đầy đủ vào `before_value`/`after_value` hay user-facing exception.
8. Có kiểm tra quyền đối với **truy vấn lineage ngược**: khả năng tìm ngược raw từ output cũng có thể tiết lộ dữ liệu nhạy cảm.

### 14.1. Khi retention hết hạn, phải báo đúng khả năng chứng minh

Giả sử raw bytes đã được xóa hợp lệ sau thời gian lưu, còn transformation event được phép giữ metadata. Khi đó:

```text
raw_evidence_state = EXPIRED_BY_RETENTION
transformation_event_state = AVAILABLE
output_version_state = AVAILABLE
replay_capability = LIMITED
```

Không hiển thị nút “xem raw đầy đủ” nếu object không còn, hoặc báo rằng có thể tái hiện chính xác khi thiếu dependency. Hãy phân biệt:

- **Đã có lineage metadata**: biết đường đi/phiên bản.
- **Còn evidence để xác minh**: có thể mở bản nguồn, được phân quyền.
- **Còn đủ để replay**: có raw và các dependency cần thiết, code/runtime phù hợp.

Một số hệ thống cần giữ hồ sơ kiểm toán trong thời gian dài hơn payload; cách tổ chức phải theo **chính sách đã được duyệt**, không tự quyết định giữ bản raw vĩnh viễn.

## 15. Quy trình vận hành khi phát hiện vấn đề biến đổi

```mermaid
flowchart TD
    A["Raw snapshot / artifact + manifest"] --> B["Evaluate ordered rules"]
    B --> C["Transformation events + lineage edges"]
    C --> D["Metrics: outcomes, coverage, collisions"]
    D --> E{"Kết quả có an toàn để publish?"}
    E -->|"PASS/approved"| F["Publish canonical snapshot"]
    E -->|"REVIEW/REJECT"| G["Quarantine theo field/record"]
    E -->|"ERROR/no evidence"| H["Fail/retry run; không báo PASS"]
    F --> I["Downstream quality checks"]
    G --> J["Owner tra raw và policy version"]
    H --> J
    I -->|"Sai do rule cũ"| J
    J --> K["Phê duyệt correction / policy mới"]
    K --> L["Shadow run trên raw snapshot cố định"]
    L --> M["Kiểm collision, lineage, compare v1/v2"]
    M --> N["Publish version mới + báo revision"]
    N --> O["Giữ kết quả cũ và liên kết remediation"]
```

### 15.1. Không tự ghi đè khi sửa sai

Giả sử bản published cũ đã cast `"00123"` thành `"123"`. Khi phát hiện:

1. **Khoanh vùng:** tìm những raw records từng đi qua rule phiên bản lỗi bằng lineage và run metadata.
2. **Xác minh:** chủ sở hữu khóa đơn xác nhận policy đúng phải giữ leading zero.
3. **Shadow run:** chạy rule mới trên **raw record versions gốc**, không dùng output `"123"` làm input.
4. **Kiểm tra ảnh hưởng:** số canonical IDs thay đổi, trùng khóa, orphan FK, báo cáo doanh thu và join downstream.
5. **Công bố:** tạo canonical snapshot mới, gắn `supersedes_snapshot_id` và revision reason.
6. **Đối soát:** bảo đảm số lượng nguồn/đích, lineage, completeness/uniqueness và các rule liên quan đạt theo hợp đồng.
7. **Thông báo downstream:** những báo cáo đã chốt bị ảnh hưởng cần có bản điều chỉnh; không sửa số liệu kỳ trước âm thầm.
8. **Giữ audit:** sự kiện `NORMALIZED` của bản lỗi vẫn là **bằng chứng đã xảy ra**, được liên kết với correction và trạng thái khắc phục.

### 15.2. Cảnh báo cần thông tin để hành động

Ví dụ một alert hữu ích:

> `DQ.ORDER.ID_TRIM_ASCII` v2 — snapshot đối tác A ngày 09/12, 20.000 raw records kỳ vọng; 19.950 đã được đánh giá; 100 `NORMALIZED`, 35 `REVIEW`, 5 `ERROR`; có 3 nhóm canonical collision. Chưa publish 40 bản ghi không an toàn; owner cần xác minh source refs trong kho giới hạn truy cập.

Đây là **số liệu minh họa**, không phải threshold chung. Alert phải kèm `as_of`, `source_snapshot_id`, `rule_version`, `run_status`, mẫu số, owner, severity và links evidence có phân quyền. Không đính kèm toàn bộ file raw của khách hàng trong thông báo.

## 16. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| `UPDATE` raw trực tiếp khi làm sạch | Mất bằng chứng gốc, không rollback | Lưu raw version bất biến, tạo canonical dẫn xuất |
| Chỉ lưu `last_modified_at` | Không biết phép nào, trước/sau ra sao | Transformation events và rule/version |
| Chỉ ghi log khi giá trị thay đổi | Không đo được rule coverage | Event/manifest cả `UNCHANGED` hoặc bằng chứng coverage tương đương |
| Lưu `source_system` nhưng không có locator | Không tìm lại bản ghi cụ thể | Artifact ID, record locator, parser version |
| Dùng mã nghiệp vụ làm row version ID | Nhiều phiên bản hợp lệ bị ghi đè | Tách business key và record version |
| Mỗi output chỉ có một `source_id` | Bỏ input khi aggregate/merge | Edge table, manifest tập input |
| Cast ID sang số để “chuẩn hóa” | Mất leading zero, sai JOIN | Giữ kiểu TEXT nếu định danh là chuỗi |
| Dùng `now()`/tỷ giá hiện tại khi replay | Kết quả run cũ không tái hiện | Ghi as-of và reference version |
| Không ghi parser/schema version | Cùng raw bytes có thể parse khác | Artifact + parser/version + test |
| Dùng hash thay cho giá trị thực tế | Không biết nguồn đúng và không mở được raw | Digest hỗ trợ integrity, cần evidence nguồn |
| Hash dữ liệu PII rồi coi là vô danh | Có thể suy đoán từ miền nhỏ | Phân loại/hạn chế truy cập và chính sách |
| Retry thêm sự kiện logic giống nhau | Dashboard đếm lỗi nhiều lần | Idempotency key + attempt separation |
| Retry khác output nhưng upsert tùy tiện | Che lỗi nondeterminism | So payload/dependency, báo conflict |
| Trộn số transform events với số raw records | Một dòng đổi nhiều field bị đếm lặp | Chỉ số ở grain riêng, dùng distinct đúng scope |
| Dùng output đã mất thông tin làm raw cho v2 | Không khôi phục định danh gốc | Reprocess từ bản raw thực sự |
| Không lưu mapping/source snapshot | So lịch sử với rule hiện tại gây sai | Version/bitemporal reference theo as-of |
| Quarantine rồi bỏ khỏi mẫu số | Làm đẹp tỷ lệ chất lượng giả | Báo đủ target, eligible, review/error, coverage |
| Không quản lý retention/evidence | Lộ dữ liệu hoặc link chết | Retention, access control, evidence state |
| Tuyên bố có thể replay mọi thứ vĩnh viễn | Mâu thuẫn với dữ liệu đã xóa/dependency mất | Báo mức độ replay capability thực |

## 17. Bài tập thực hành

### 17.1. Tình huống đầu vào

Một pipeline nhận bốn bản ghi từ đối tác A, tất cả trong cùng snapshot nguồn đã chốt. Quy tắc chuẩn hóa hiện tại `ORDER_ID_POLICY_V2` chỉ trim ASCII SPACE ở hai đầu ID, giữ số 0 đầu. Trạng thái `paid` được ánh xạ thành `PAID` theo danh mục đã duyệt.

| Raw version | Raw order ID | Raw status | Raw amount | Ghi chú |
| --- | --- | --- | --- | --- |
| R1 | `" 00123 "` | `"paid "` | `"1.250.000"` | Đúng mẫu parse của đối tác |
| R2 | `"00123"` | `"PAID"` | `"1250000"` | Có thể trùng thực thể với R1 |
| R3 | `" 00456 "` | `"waiting "` | `"500.000"` | Trạng thái chưa được map |
| R4 | `NULL` | `"paid "` | `"100.000"` | Thiếu ID bắt buộc |

Giả định dấu chấm là phân nhóm ba chữ số theo hợp đồng, loại tiền là VND nguyên; không có chứng cứ cho phép gộp R1/R2 làm một giao dịch nếu chỉ nhìn ID. Mỗi raw có `artifact_id`, `source_locator` và `raw_version_id` riêng.

### 17.2. Câu hỏi

1. Với R1, liệt kê từng bước cần chạy và ghi **trước/sau, rule ID/version, outcome, input/output version refs**.
2. Nếu rule v1 cast ID thành số, R1 sẽ thành `"123"`. Vì sao v2 **không được** lấy `"123"` làm input để cố khôi phục `"00123"`?
3. Với R3, có nên tự đổi `waiting` thành `PENDING` vì chúng “có vẻ giống nghĩa”? Outcome nào phù hợp khi chưa có mapping có thẩm quyền?
4. Với R4, cờ `value_changed` của ID có thể là false, nhưng vì sao vẫn phải trả `MISSING_INPUT` thay vì `UNCHANGED`?
5. R1 và R2 cùng canonical order ID `00123`. Đây là **canonical-key collision**, **duplicate business entity**, hay chỉ là ứng viên cần điều tra? Cần thêm dữ kiện gì?
6. Nếu hai dòng hàng `L1=100000`, `L2=200000` đóng góp tổng `300000`, lineage output cần bao nhiêu input edges? Khi một dòng bị sửa, làm sao biết output nào cần tính lại?
7. Run A và run B dùng cùng raw, cùng rule version nhưng B cập nhật một bảng mapping mới. Hai run cần lưu khác biệt dependency nào để có thể tái hiện?
8. Với 950 record áp dụng rule, có 800 UNCHANGED, 100 NORMALIZED, 30 REVIEW, 15 MISSING_INPUT và 5 ERROR. Tính evaluation coverage và changed share trên tập có kết luận.
9. Nêu sự khác biệt giữa số `changed_records` và `changed_field_events` nếu 10 raw records có tổng 27 phép field thay đổi.
10. Sau khi v2 được duyệt, bạn nên **UPDATE trực tiếp bản canonical v1** hay tạo snapshot/version mới? Cách công bố lịch sử và liên hệ correction?
11. Tại sao `SHA-256(raw_bytes)` không chứng minh `amount_vnd` đúng thực tế? Muốn đánh giá accuracy cần thêm nguồn nào?
12. Nếu raw artifact đã hết retention hợp lệ nhưng event metadata được phép lưu, hệ thống nên trình bày **lineage** và **khả năng replay** thế nào?
13. Một job retry 3 lần và ghi trùng một transform event. Có thể chỉ dùng `COUNT(*)` để báo “3 lỗi” không? Thiết kế identity/attempt thế nào?
14. Hãy viết truy vấn SQL tìm những raw versions **chưa có** event ID trim ở run hiện hành, sau đó phân biệt kỳ rỗng hợp lệ với job không chạy.
15. Tạo test case cho `NFC`, dấu cách Unicode, ID có leading zero, timestamp thiếu zone, input null, ref mapping mơ hồ, collision và one-to-many output.

### 17.3. Đáp án định hướng

- **R1:** trim ID `" 00123 " → "00123"`, trạng thái `"paid " → "PAID"`, amount `"1.250.000" → 1250000` VND. Mỗi bước có event/rule và version; giá trị intermediate được giữ hoặc truy hồi được.
- **R2:** ID `"00123"` không đổi; status `PAID` không đổi; amount chuỗi `1250000` được parse sang số và phải ghi kiểu/đơn vị đúng.
- **R3:** ID có thể trim; `waiting` chưa có mapping được duyệt → `REVIEW/UNKNOWN_STATUS`, **không** tự suy ra `PENDING`; không publish canonical record khi trường bắt buộc chưa xác minh.
- **R4:** ID null → `MISSING_INPUT`. Việc null→null không tạo thay đổi không có nghĩa rule đã đạt.
- **R1/R2:** cùng canonical ID là **ứng viên xung đột định danh** trong cùng tenant/snapshot; cần kiểm tra grain, event ID, version nguồn, retry, chứng từ/manifest trước khi merge hoặc bỏ dòng.
- **Aggregate:** output có **hai edges** từ L1 và L2, cùng transform/event tổng hợp. Khi L1 đổi version, truy vấn tác động theo lineage để xác định những output dựa trên bản L1 cũ.
- **Run/version:** lưu mapping/reference snapshot hoặc valid/recorded version; cùng code mà khác reference có thể cho output khác, đây không phải tự động là nondeterminism nếu hợp đồng run cho phép dependency khác.
- **Chỉ số:** `(800+100+30+15)/950=945/950≈99,47%` evaluation coverage trên applicable; `100/945≈10,58%` changed share trên tập có kết luận. `5` ERROR phải được báo riêng.
- **Dòng với field events:** 10 raw records thay đổi nhưng có 27 field changes → `changed_records=10` và `changed_field_events=27`, không cộng chồng grain.
- **Correction:** giữ raw và kết quả v1, chạy v2 tạo snapshot/version mới, lưu `supersedes` và liên kết remediation, kiểm tra mọi downstream join/uniqueness trước publish.
- **Digest và accuracy:** digest chỉ hỗ trợ xác minh raw bytes không đổi; để chứng minh đúng số tiền, cần chứng từ, ledger hoặc nguồn chuẩn có thẩm quyền và đúng ngữ nghĩa/thời điểm.
- **Retention:** metadata có thể còn nhưng raw đã hết hạn → có thể biết đường biến đổi, **không hứa replay đầy đủ**; bảo đảm tuân thủ quy trình xóa.

## Checklist triển khai

- [ ] Xác định **grain, business key và record version ID** khác nhau; không dùng `row_id`/`ingest_at` để thay khóa nghiệp vụ.
- [ ] Ghi raw artifact/version, source locator, parser/decoder config và evidence state trước khi chuẩn hóa.
- [ ] Không ghi đè raw bằng `TRIM`, `CAST`, `UPPER` hoặc mapping mới.
- [ ] Phê duyệt rule theo field và nguồn; ghi `rule_id`, `rule_version`, policy, tham chiếu và ngữ cảnh thời gian.
- [ ] Biến đổi trả kết quả giải thích được, phân biệt `UNCHANGED/NORMALIZED/MISSING_INPUT/REVIEW/REJECT/ERROR/NOT_APPLICABLE`.
- [ ] Giữ mối nối input→transform→output cho **mỗi bước**; dùng DAG/edge table khi nhiều-đến-một hoặc một-đến-nhiều.
- [ ] Lưu `as_of`, source/reference snapshot, code/runtime build và các dependency có thể ảnh hưởng kết quả.
- [ ] Tách logical run và execution attempt; kiểm soát idempotency và nondeterminism khi retry.
- [ ] Không công bố output nếu thiếu evidence bắt buộc hoặc có trạng thái REVIEW/ERROR quan trọng.
- [ ] Đo raw expected, rule coverage, changed records, field events, review/error và lineage-complete published outputs với mẫu số rõ.
- [ ] Kiểm tra canonical-key collision, uniqueness và referential integrity trước khi merge hoặc thay khóa.
- [ ] Giữ `before/after` hoặc restricted evidence refs có thể resolve; không log payload nhạy cảm ở nơi công khai.
- [ ] Kiểm tra tính bất biến trong thời gian lưu, quyền truy cập, retention và khả năng thực hiện xóa dữ liệu hợp lệ.
- [ ] Khi thay policy, shadow-run trên **cùng raw snapshot**, so kết quả/metric v1–v2 và kiểm thử parity SQL–Java.
- [ ] Công bố snapshot mới có `supersedes` và lịch sử remediation, không lặng lẽ sửa báo cáo đã chốt.
- [ ] Không coi checksum/hash, chuỗi đã chuẩn hóa hay việc hai nguồn khớp là bằng chứng tự động về accuracy.
- [ ] Kiểm tra audit coverage và giới hạn khả năng replay khi evidence đã hết hạn hoặc bị xóa đúng chính sách.

## Ghi nhớ

**Giữ dữ liệu gốc và truy vết từng phép biến đổi** là điều kiện để chuẩn hóa dữ liệu một cách có trách nhiệm: dữ liệu raw có **nguồn, phiên bản và bằng chứng**; mỗi phép biến đổi có **đầu vào, đầu ra, quy tắc, version, lý do, kết quả và dấu thời gian**; dữ liệu công bố có **đường lineage quay lại các input thực sự đóng góp**. Từ đó mới có thể phát hiện việc chuẩn hóa làm mất số 0 của ID, parse nhầm thời gian, gộp khóa không có căn cứ hay chạy lại sai phiên bản tham chiếu. Trong module **DATA_QUALITY**, SQL và Java giúp thực thi, còn **mẫu số đo minh bạch, kiểm toán được, giới hạn quyền truy cập, retention phù hợp và lịch sử sửa đổi không bị che giấu** giúp dữ liệu thực sự đáng tin để sử dụng và phục hồi.


