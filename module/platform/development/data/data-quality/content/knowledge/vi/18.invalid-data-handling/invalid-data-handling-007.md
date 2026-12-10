# Sửa dữ liệu tại nguồn và đồng bộ xuống các hệ thống sử dụng

> **Chương:** Xử lý dữ liệu lỗi  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Xác định đúng nơi có quyền sửa dữ liệu; phân biệt lỗi nguồn, lỗi chuẩn hóa và lỗi bản sao; thiết kế yêu cầu sửa có chứng cứ, phiên bản, phê duyệt và lịch sử; phát thay đổi an toàn qua CDC/transactional outbox; bảo đảm hệ thống nhận áp dụng **idempotent**, đúng thứ tự và có thể đối soát; thực hành PostgreSQL, Java 17, data profiling, xử lý bản ghi lỗi và giám sát tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời.

## 1. Tình huống: sửa một đơn hàng nhưng dashboard vẫn sai

Hệ thống bán hàng có một đơn `O-2048` của tenant `T1`, nguồn `SALES`. Bản ghi nguồn ban đầu có:

```text
order_id: O-2048
source_version: 7
amount_minor: 12500000
currency_code: VND
status: CONFIRMED
```

Trong ví dụ, `amount_minor` là tên trường trong hợp đồng lưu **đơn vị đồng VND**, không mặc định suy từ cách đặt tên. Chứng từ bán hàng đáng tin xác nhận giá trị đúng là **1.250.000 VND**, trong khi nguồn đang lưu **12.500.000 VND**. Đây là lỗi đã được xác minh, có thể gây ảnh hưởng:

| Hệ thống | Đã sử dụng phiên bản nào? | Ảnh hưởng nếu không sửa đúng đường |
| --- | --- | --- |
| `sales.orders` (nguồn có thẩm quyền) | v7 | Dữ liệu gốc sai và có thể tiếp tục phát lỗi. |
| `curated.orders` | v7 | Kho phân tích lưu giá trị cũ. |
| Dashboard doanh thu | Snapshot từ v7 | Báo cáo tổng tiền cao sai. |
| Search index / API cache | v7 | Người dùng tiếp tục nhìn thấy số cũ. |
| Commission mart | v7 | Có thể tính thưởng trên giá trị sai. |
| Hệ thống kế toán | Có thể đã khóa kỳ | Không được tự sửa/xóa bút toán đã chốt. |

Một kỹ sư chạy:

```sql
-- Ví dụ cách chữa triệu chứng sai: KHÔNG dùng làm quy trình chuẩn.
UPDATE curated.orders
SET amount_minor = 1250000
WHERE order_id = 'O-2048';
```

Ngay cả khi bản vá này tạm làm dashboard đẹp hơn, lỗi vẫn nằm ở nguồn. Lần CDC/rebuild tiếp theo có thể đưa **12.500.000 VND** quay lại; một tenant khác cũng có thể có `order_id=O-2048` nên câu lệnh thiếu namespace còn có nguy cơ sửa nhầm.

**Mục tiêu đúng:** xác nhận lỗi và nơi có quyền sửa; ghi quyết định sửa v7→v8 có chứng cứ; giữ lịch sử; phát thay đổi v8; chỉ cho hệ thống nhận áp dụng nếu đúng key/version; tái tính các phép cộng bị ảnh hưởng; cuối cùng đối soát nguồn với mọi nơi bắt buộc phải đồng bộ.

### 1.1. “Đã sửa nguồn” chưa có nghĩa “đã khắc phục sự cố”

Một sửa đổi chỉ hoàn tất khi các điều kiện cần thiết đều đạt:

1. **Nguồn có thẩm quyền** phản ánh đúng dữ liệu hoặc có bút toán/sự kiện điều chỉnh hợp lệ.
2. **Audit** giải thích giá trị trước/sau, bằng chứng, owner, thời điểm, policy và phiên bản.
3. **Thay đổi được phát đi** qua đường đồng bộ có thể replay, không mất do lỗi giữa hai hệ thống.
4. **Consumer quan trọng đã áp đúng bản sửa** và xử lý dữ liệu dẫn xuất, cache, aggregate.
5. **Chỉ số dữ liệu và pipeline** được kiểm lại theo đúng phạm vi, không chỉ nhìn một dòng đã đổi.
6. **Hiệu ứng nghiệp vụ** không thể tự đảo (ví dụ thanh toán, phát hành chứng từ) được owner xử lý riêng.

## 2. Trước khi sửa: phân loại nơi phát sinh sai sót

Không phải sai lệch nhìn thấy ở dashboard đều đòi thay đổi raw/source record. Việc sửa sai chỗ có thể phá bằng chứng hoặc tạo sai sót mới.

| Loại sự cố | Dấu hiệu | Nơi sửa chính | Nơi cần tái tính |
| --- | --- | --- | --- |
| **Nguồn ghi sai sự thật** | Giá trị trong hệ bán hàng không khớp chứng từ đã xác minh. | Hệ nguồn có quyền sửa; nếu bất biến, phát điều chỉnh. | Curated, marts, cache, reports. |
| **Chuẩn hóa/ETL sai** | Raw đúng nhưng phép chuyển đổi sai unit/currency/timezone. | Quy tắc transform/contract/logic có version. | Các output tạo bởi transform lỗi. |
| **JOIN fanout/dedup sai** | Số event đúng nhưng aggregate nhân dòng. | Pipeline build/projection. | Bảng tổng hợp và consumer tương ứng. |
| **Bảng đích thiếu event** | Nguồn đúng, outbox đã phát nhưng consumer trễ/mất checkpoint. | Cơ chế phân phối, inbox, replay/rebuild. | Consumer bị tụt version. |
| **Reference chưa sẵn sàng** | Chưa biết record đúng/sai vì bảng đối chứng chưa chốt. | Chờ/khôi phục reference, đánh giá lại. | Kết quả DQ đang U, không tự sửa record. |
| **Thay đổi nghiệp vụ hợp lệ** | Giá mới hiệu lực đúng ngày; dashboard dùng baseline cũ. | Metadata/policy và baseline nếu cần duyệt. | Chỉ những phép đo/cảnh báo dùng sai định nghĩa. |
| **Lỗi gán danh tính** | Đơn đúng nhưng bị link sang customer/entity khác. | Hệ quản trị identity/link có lineage. | Chỉ số theo khách, phân quyền, marts, cache. |
| **Giao dịch đã ghi sổ** | Chứng từ tài chính sai nhưng ledger bất biến. | Quy trình bút toán điều chỉnh/credit note theo pháp lý. | Báo cáo và materialized views theo kỳ. |

### 2.1. Chất lượng dữ liệu không chỉ là “format đúng”

Một đơn có `amount_minor` là số nguyên hợp lệ vẫn có thể **không chính xác**; một đơn có `customer_id` không rỗng vẫn có thể liên kết sai; một source có dữ liệu mới vẫn có thể thiếu cả partition cũ. Hệ thống DATA_QUALITY cần phân biệt:

- **Completeness:** các record, nhóm và trường kỳ vọng có đủ?
- **Validity:** giá trị nằm trong miền và quy tắc được phép?
- **Accuracy:** có đúng thực tế/nguồn chứng thực?
- **Consistency:** các biểu diễn khác nhau có cùng nghĩa và version?
- **Uniqueness:** có nhiều bản ghi logic trùng do retry/CDC?
- **Timeliness:** sửa đổi có đến đúng hạn và tới đủ consumer không?

Một bản sửa `O-2048` có thể làm accuracy tốt lên ở nguồn nhưng khiến **consistency giữa nguồn và dashboard tạm thời giảm** trong lúc chờ đồng bộ. Cần theo dõi **trạng thái khắc phục theo từng chặng**, không ép mọi chỉ số thành một nhãn duy nhất.

### 2.2. Quy tắc xác định “sai tại nguồn”

Trước khi chạm record gốc, xác minh:

1. **Grain:** mỗi `order_id` là một đơn, một lần giao hay một event? Với event log, có nhiều event của một order là hợp lệ.
2. **Khóa namespace:** `tenant_id + source_system + source_record_id`, thêm version/business key theo contract.
3. **Chủ nguồn:** ai có thẩm quyền xác nhận trường này? Sales, ERP, registry, IoT sensor hay bộ phận vận hành?
4. **Đối chứng:** chứng từ, request đã xác nhận, authoritative reference và hiệu lực thời gian.
5. **Ngữ nghĩa:** `amount_minor` tính gross/net, tiền tệ và đơn vị nào?
6. **Đã chốt nghiệp vụ chưa:** có được cập nhật trạng thái hiện tại, hay bắt buộc ghi sự kiện bù trừ?
7. **Phạm vi sai:** một record, một khoảng version của transform, hay toàn bộ batch?
8. **Consumer bị ảnh hưởng:** kết quả nào có thể được dựng lại và kết quả nào đã tạo hiệu ứng ngoài dữ liệu?

Nếu thiếu chứng cứ, ghi **`INSUFFICIENT_DATA`** cho rule cần nguồn đối chứng; không sửa vì “giá trông lạ”.

## 3. Source of truth: ai được phép thay đổi trường nào?

### 3.1. Một trường có thể có nhiều bản sao, nhưng không nhiều chủ tự do ghi

Sơ đồ:

```mermaid
flowchart TD
    A["Sales/ERP owner: authoritative order data"] --> B["Versioned source record + correction audit"]
    B --> C["Transaction outbox / CDC"]
    C --> D["Event delivery / schema contract"]
    D --> E["Curated orders projection"]
    D --> F["Search/API cache projection"]
    D --> G["Finance / commission integration"]
    E --> H["Reports and aggregates"]
    E --> I["Data quality reconciliation"]
    F --> I
    G --> I
    H --> I
    I --> J["Incident owner / verified correction status"]
```

**Chỉ chủ sở hữu trường có quyền sửa** giá trị authoritative hoặc phát sự kiện điều chỉnh phù hợp. Consumer nhận và tái tạo projection; không nên phát trở lại một sửa đổi tùy tiện làm thay đổi nguồn.

Ví dụ:

| Trường | Nguồn có thẩm quyền giả định | Consumer nên làm gì? |
| --- | --- | --- |
| `order_amount` | ERP/Sales theo trạng thái nghiệp vụ | Nhận source version, đối soát, phản ánh đúng. |
| `customer_legal_id` | Registry/MDM theo scope | Không tự sửa dựa vào tên gần giống. |
| `shipping_status` | Hệ giao vận theo event đã chốt | Cập nhật theo đúng event/version. |
| `normalized_amount_vnd` | Transform + FX policy có version | Sửa transform khi phép đổi sai, giữ raw gốc. |
| `spend_total_by_day` | Data mart tính từ đơn hợp lệ | Recompute/điều chỉnh aggregate khi fact thay đổi. |

**Chủ theo trường quan trọng hơn chủ theo tên bảng.** Một golden record có thể chọn tên từ registry, địa chỉ từ hệ giao hàng và tình trạng tài khoản từ ERP. Sửa một trường ở sai owner có thể bị ghi đè khi đồng bộ nguồn thật.

### 3.2. Khóa và danh tính phải ổn định

Nếu một hệ Sales và một hệ Finance cùng có `order_id='A100'`, chúng không đương nhiên là cùng đơn. Dùng khóa đầy đủ:

```text
(tenant_id, source_system, source_record_id)
```

Nếu source tái sử dụng ID theo năm/đơn vị, bổ sung namespace theo contract. **Không đưa tên khách, địa chỉ, email hoặc timestamp ingest làm identity key thay thế** khi chúng có thể thay đổi.

Khi chính business key thật sự phải đổi, cần chính sách **old key → new key** có version và event type `REKEY`/`IDENTITY_CORRECTION`, cập nhật FK/aliases/dedup; không âm thầm tạo một order mới rồi giữ order cũ như bản sao trùng.

### 3.3. Tách raw, current source state và corrected projection

Ba lớp không nhất thiết cùng một database:

1. **Raw evidence:** payload gốc hoặc bản raw được lưu theo chính sách, có version/hash, bảo toàn lineage.
2. **Source current state:** biểu diễn authoritative hiện hành. Có hệ thống cho sửa trực tiếp kèm audit; hệ khác dùng event-sourced state.
3. **Materialized projections:** bảng phục vụ ứng dụng/báo cáo/search, có `source_version`/checkpoint để biết đang phản ánh phiên bản nào.

Không lấy việc đổi một dòng projection làm bằng chứng raw/source đã được sửa. Cũng không tự sửa payload lịch sử bất biến chỉ để làm cho báo cáo hôm nay khớp.

## 4. Sửa bằng UPDATE hay bằng sự kiện điều chỉnh?

### 4.1. UPDATE có phiên bản và audit

Với **current-state table được phép sửa**, có thể thực hiện:

```text
T1/SALES/O-2048 v7 amount = 12.500.000
        |
        | approved correction DEC-0042
        v
T1/SALES/O-2048 v8 amount = 1.250.000
```

Phải giữ correction record riêng: giá trị trước, sau, nguồn chứng cứ, người duyệt, lý do, version cũ/mới và thời điểm. Consumer dùng `v8` để thay current projection của `v7`. **Không xóa `DEC-0042` khỏi lịch sử**.

### 4.2. Append-only / bút toán bù trừ

Đối với ledger tài chính hoặc hệ thống chỉ cho **sự kiện bất biến**:

```text
Original booked amount: +12.500.000
Approved reversal:      -12.500.000
Corrected entry:         +1.250.000
Current net effect:       +1.250.000
```

Đó là **ví dụ số học**, không phải hướng dẫn tự tạo bút toán kế toán. Mỗi lĩnh vực có quy tắc bù trừ, chứng từ, ngày hiệu lực, kỳ khóa sổ và quyền phê duyệt riêng. Một record source có thể **không thể/không được UPDATE** dù data mart cần hiển thị giá trị đã sửa.

### 4.3. Backdated correction và thời gian hệ thống

Phân biệt ít nhất:

- `event_at`: sự kiện kinh doanh thực xảy ra khi nào.
- `source_updated_at`: nguồn ghi thay đổi khi nào.
- `correction_decided_at`: quyết định sửa được phê duyệt khi nào.
- `effective_at`: bản sửa có hiệu lực nghiệp vụ từ khi nào.
- `published_at`: projection/report phát hành bản sửa khi nào.

Ví dụ hôm nay mới biết số tiền **ngày trước** đã sai. Dashboard current có thể sửa theo version mới; báo cáo đã khóa kỳ cần **restatement** hoặc ghi adjustment theo policy. Một cột `updated_at` không đủ để trả cả hai câu “ngày ấy hệ thống tin gì?” và “giờ ta xác nhận sự thật ngày ấy là gì?”. Khi cần, dùng **bitemporal history** (valid/recorded time) hoặc ledger + snapshots có khả năng replay.

### 4.4. Không tự chữa sai bằng “giá trị đoán”

Một thuật toán thấy đơn 12,5 triệu là outlier và tự chia 10 → có thể sửa đúng trong ví dụ này, nhưng cũng có thể phá một đơn B2B lớn hợp lệ. Detector/heuristic chỉ nên tạo **candidate**; quyết định sửa nguồn cần bằng chứng đủ mạnh hoặc một chính sách tự sửa đã được phê duyệt, kiểm thử theo phạm vi và rollback.

## 5. Kết quả DQ và hành động sửa là hai trục độc lập

### 5.1. Không nhập nhằng trạng thái

| Trục | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| **Quality outcome** | `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE` | Kết luận của **một rule** trên dữ liệu/snapshot. |
| **Correction decision** | `NO_CHANGE`, `APPROVED_CORRECTION`, `PENDING_REVIEW`, `REJECTED_REQUEST` | Có nên sửa và ai phê duyệt? |
| **Source mutation** | `NOT_STARTED`, `APPLIED`, `CONFLICT`, `FAILED` | Thay đổi authoritative đã commit chưa? |
| **Distribution** | `PENDING`, `PUBLISHED`, `RETRYING`, `DEAD_LETTER` | Thông điệp version mới đã được phát chưa? |
| **Consumer application** | `APPLIED`, `DUPLICATE`, `GAP`, `FAILED` | Consumer đã áp chính xác phiên bản nào? |
| **Reconciliation** | `MATCH`, `LAGGING`, `MISMATCH`, `UNDETERMINED` | Nguồn và output có khớp tại mốc so? |

`execution_status=FAILED` của một job không tự chứng minh dữ liệu sai. `correction_status=APPLIED` tại nguồn không tự chứng minh tất cả consumer đã đồng bộ. `consumer_status=LAGGING` có thể là độ trễ hợp đồng còn cho phép, không nhất thiết `FAIL` timeliness cho tới khi quá SLA.

### 5.2. Ma trận P/F/U/N/A trước và sau correction

| Rule | `PASS` | `FAIL` | `INSUFFICIENT_DATA` | `NOT_APPLICABLE` |
| --- | --- | --- | --- | --- |
| `ORDER_AMOUNT_MATCHES_DOCUMENT` | Đã đối soát đúng chứng từ có hiệu lực. | Đối soát xác minh số tiền sai. | Chứng từ chưa đủ hoặc chưa được duyệt. | Loại event không có giá trị tiền theo contract. |
| `SOURCE_CURRENT_KEY_UNIQUE` | Mỗi source key có đúng một current row. | Duplicate current row có chứng cứ. | Chưa biết grain/key hoặc source chưa đủ. | Bảng không phải current-state theo contract. |
| `CONSUMER_SOURCE_VERSION_SYNC` | Cùng source version và payload theo snapshot/chốt. | Đã qua SLA, target vẫn sai/mất theo snapshot đầy đủ. | CDC watermark/inbox hoặc snapshot chưa đủ. | Consumer không nằm trong phạm vi phân phối đã duyệt. |
| `SOURCE_EVENT_DELIVERY_SLA` | Event đến đúng hạn. | Có bằng chứng quá hạn. | Chưa tới hạn/chưa biết expected source. | Không có lịch publish cho loại event đó. |

**Bản sửa nguồn làm accuracy rule chuyển từ FAIL sang PASS** chỉ sau khi rule đối soát **tái kiểm** với chứng từ/version mới. Không tự gán PASS chỉ vì trạng thái ticket là “resolved”.

### 5.3. Khi nào không cần thay đổi?

Nếu đối chứng xác minh đơn 12,5 triệu là giao dịch thật, kết luận nên là `PASS` accuracy hoặc `VERIFIED_LEGITIMATE_OUTLIER`, **không** sửa để “đẹp histogram”. Nếu chứng từ còn mâu thuẫn, đưa vào review/quarantine theo risk policy và giữ `INSUFFICIENT_DATA`, không làm một UPDATE thiếu căn cứ.

## 6. Hồ sơ yêu cầu sửa có thể kiểm toán

Một correction request nên có tối thiểu:

```yaml
correction_request_id: "CR-20261210-0042"
tenant_id: "T1"
source_system: "SALES"
source_record_id: "O-2048"
entity_grain: "ORDER_CURRENT_STATE"
field_path: "amount_minor"
expected_source_version: 7
old_value: 12500000
proposed_value: 1250000
currency_code: "VND"
reason_code: "VERIFIED_AMOUNT_ENTRY_ERROR"
quality_rule_id: "ORDER_AMOUNT_MATCHES_DOCUMENT"
evidence_refs:
  - "approved-order-document-2048-v2"
actor_ref: "sales-data-steward"
approver_ref: "finance-data-owner"
requested_at: "2026-12-10T09:10:00+07:00"
approved_at: "2026-12-10T09:30:00+07:00"
effective_at: "2026-12-09T14:05:00+07:00"
idempotency_key: "T1-SALES-O-2048-CR-0042"
affected_consumers:
  - "curated-orders"
  - "sales-dashboard"
  - "commission-mart"
approval_state: "APPROVED"
```

Đây là **định dạng ví dụ**. Với dữ liệu nhạy cảm, `evidence_refs` nên trỏ tới kho được phân quyền; không sao chép chứng từ hay dữ liệu cá nhân vào log công khai.

### 6.1. Kiểm trước khi phê duyệt

1. Source key đủ namespace, record và phiên bản v7 thực sự tồn tại.
2. Trường được đề xuất thuộc quyền sửa của owner đúng domain.
3. `old_value` khớp giá trị tại phiên bản reviewer đã nhìn thấy.
4. `new_value` có chứng cứ và tuân miền/đơn vị/currency, các hard rules khác.
5. Không có correction đang chạy trên cùng key xung đột.
6. Impact plan nêu consumer, thời gian/kỳ, derived facts, cache, quyền truy cập.
7. Quyết định có `approval`, `policy_version` và quyền thực thi.
8. Có đường rollback/compensation an toàn và cách đối soát.

### 6.2. Tránh ghi đè khi có hai người sửa đồng thời

Giả sử reviewer A duyệt v7→v8 đổi amount; reviewer B cũng đã chuẩn bị v7→v8 đổi status. Nếu B UPDATE không kiểm `source_version`, có thể ghi đè dữ liệu A hoặc phát sự kiện dựa trên state cũ.

Sử dụng **optimistic concurrency**:

```text
expected_version = 7
current_version at commit = 8
=> STALE_CORRECTION_PLAN
=> review lại v8 và tạo quyết định mới nếu vẫn cần
```

Không tự cộng phiên bản rồi áp kế hoạch cũ mà không kiểm dữ liệu hiện tại.

## 7. PostgreSQL: bảng nguồn, nhật ký sửa và transactional outbox

Các bảng sau là **thiết kế học tập độc lập** trong PostgreSQL. Chúng giả định source current-state của đơn hàng được phép sửa amount sau approval; thay đổi phát **full-state after-image** cho consumer. Không chạy trực tiếp trên hệ thống thật nếu chưa có quyền/contract, migration, retention và kế hoạch rollback.

### 7.1. Current state có version theo record

```sql
CREATE SCHEMA IF NOT EXISTS dq_fix;

CREATE TABLE dq_fix.source_orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL
        CHECK (source_version >= 1),
    amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    order_state text NOT NULL,
    updated_at timestamptz NOT NULL,
    last_correction_id uuid,
    PRIMARY KEY (tenant_id, source_system, source_record_id)
);
```

Tại production, bảng này chỉ là một **mô hình current source**: hệ nguồn có thể có schema riêng. Bản ghi cần giữ immutable raw snapshots/source events ở nơi phù hợp; bảng current không thay thế audit.

**Cột `source_version` tăng khi mọi thay đổi có thể ảnh hưởng consumer được commit.** Nó không phải giờ hệ thống, cũng không tự suy ra từ `updated_at` (timestamp có thể trùng hoặc sai timezone).

### 7.2. Correction ledger có chứng cứ và idempotency key

```sql
CREATE TABLE dq_fix.correction_ledger (
    correction_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    idempotency_key text NOT NULL,
    before_version bigint NOT NULL,
    after_version bigint NOT NULL,
    before_amount_minor bigint NOT NULL,
    after_amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    actor_ref text NOT NULL,
    approver_ref text NOT NULL,
    decided_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    effective_at timestamptz NOT NULL,
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (
        tenant_id, source_system, source_record_id, after_version
    ),
    FOREIGN KEY (tenant_id, source_system, source_record_id)
        REFERENCES dq_fix.source_orders(
            tenant_id, source_system, source_record_id
        ),
    CHECK (after_version = before_version + 1),
    CHECK (before_amount_minor <> after_amount_minor)
);
```

`correction_ledger` chứa **quyết định sửa bất biến**, không phải “log lỗi” có thể xóa khi hoàn tất. Ví dụ chỉ lưu amount; trong thực tế còn cần `field_path`, dữ liệu before/after theo JSON có schema version hoặc bảng chi tiết, approved policy, risk tier và impact scope. Không ghi chứng từ nhạy cảm trực tiếp nếu có thể lưu reference phân quyền.

Điểm cần bổ sung để dùng production:

- Phân quyền ghi chỉ **append**, cấu hình trigger/role cấm UPDATE/DELETE trái phép, backup/retention theo chính sách; DDL trên **chưa tự** làm ledger bất biến.
- Kiểm idempotency payload: cùng `idempotency_key` phải đồng nghĩa **cùng yêu cầu**, không chỉ “bất kỳ yêu cầu trước” của tenant.
- Chứng minh `approver_ref` thực sự có quyền; không tin chỉ vì một chuỗi ID khác rỗng.
- Nếu một bản sửa không làm giá trị thay đổi nhưng bổ sung evidence, dùng event **verification/annotation riêng**, không giả tạo thay đổi amount.
- Giá trị hiệu lực ngược quá khứ cần cơ chế bitemporal/restatement; bảng current ở đây chỉ mô tả state sau commit.

### 7.3. Outbox cùng database với nguồn

```sql
CREATE TABLE dq_fix.outbox (
    event_id uuid PRIMARY KEY,
    correction_id uuid NOT NULL UNIQUE
        REFERENCES dq_fix.correction_ledger(correction_id),
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL,
    event_type text NOT NULL
        CHECK (event_type IN ('ORDER_CORRECTED')),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz,
    dispatch_attempts integer NOT NULL DEFAULT 0,
    UNIQUE (
        tenant_id, source_system, source_record_id, source_version
    )
);
```

**Mục tiêu outbox:** nếu UPDATE nguồn và INSERT event cùng một transaction thành công, **cả hai tồn tại**. Relay có thể phát event từ outbox sau commit; nếu relay chết, event còn đó để retry. Không gọi broker trong transaction rồi tin “gửi thành công” nếu database có thể rollback sau đó.

Outbox **không bảo đảm consumer chỉ thấy một lần**: relay có thể gửi rồi chết trước khi ghi `dispatched_at`, khiến event được gửi lại. Consumer cần inbox/dedup và xử lý lặp an toàn.

### 7.4. Transaction sửa nguồn có kiểm version

Ví dụ dùng **bind parameters** `:tenant_id`, `:source_record_id`, `:expected_version`... do ứng dụng truyền qua prepared statement. Đây là **khung transaction cần kiểm số dòng trong ứng dụng/stored procedure**, không phải một script chạy nguyên xi với placeholder.

```sql
BEGIN;

-- (1) Khóa đúng bản ghi nguồn trong cùng transaction.
SELECT
    source_version, amount_minor, currency_code, order_state
FROM dq_fix.source_orders
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
FOR UPDATE;

-- Ứng dụng kiểm:
-- * Có đúng một row.
-- * Nếu idempotency_key đã có trong correction_ledger:
--   kiểm payload giống và trả ALREADY_APPLIED, không sửa tiếp.
-- * source_version = :expected_version.
-- * amount_minor = :expected_old_amount.
-- * Currency/type/scope/evidence/approval/rights hợp lệ.
-- Nếu bất kỳ điều kiện nào không đạt: ROLLBACK.

-- (2) Compare-and-swap, vẫn kiểm version để phòng thủ.
UPDATE dq_fix.source_orders
SET amount_minor = :corrected_amount,
    source_version = source_version + 1,
    updated_at = :recorded_at,
    last_correction_id = :correction_id
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
  AND source_version = :expected_version
  AND amount_minor = :expected_old_amount
RETURNING source_version, amount_minor, currency_code;

-- Ứng dụng PHẢI xác nhận UPDATE đúng 1 row, sau đó kiểm
-- source_version = expected_version + 1.
-- Nếu không đúng: ROLLBACK, không ghi ledger/outbox.

-- (3) Ghi lịch sử quyết định, bất biến sau commit.
INSERT INTO dq_fix.correction_ledger (
    correction_id, tenant_id, source_system, source_record_id,
    idempotency_key, before_version, after_version,
    before_amount_minor, after_amount_minor, currency_code,
    reason_code, evidence_ref, actor_ref, approver_ref,
    decided_at, recorded_at, effective_at
) VALUES (
    :correction_id, :tenant_id, :source_system, :source_record_id,
    :idempotency_key, :expected_version, :expected_version + 1,
    :expected_old_amount, :corrected_amount, :currency_code,
    :reason_code, :evidence_ref, :actor_ref, :approver_ref,
    :decided_at, :recorded_at, :effective_at
);

-- (4) Phát full-state after-image, cùng source_version mới.
INSERT INTO dq_fix.outbox (
    event_id, correction_id, tenant_id, source_system,
    source_record_id, source_version, event_type, payload
) VALUES (
    :event_id, :correction_id, :tenant_id, :source_system,
    :source_record_id, :expected_version + 1,
    'ORDER_CORRECTED',
    jsonb_build_object(
        'event_schema_version', 1,
        'tenant_id', :tenant_id,
        'source_system', :source_system,
        'source_record_id', :source_record_id,
        'source_version', :expected_version + 1,
        'amount_minor', :corrected_amount,
        'currency_code', :currency_code,
        'order_state', :order_state,
        'correction_id', :correction_id,
        'effective_at', :effective_at
    )
);

COMMIT;
```

**Điểm cần đọc kỹ:** `COMMIT` chỉ được phép chạy sau các xác nhận ở bước (1)–(2). Mã ví dụ trong code fence là các statement với **điều kiện do application kiểm**, không chứa thủ tục tự động dừng trước COMMIT; sao chép toàn bộ mà bỏ qua bước kiểm là **không an toàn**. Một implementation production nên đóng gói các precondition trong stored procedure hoặc transaction coordinator có kiểm số hàng, quyền, validation và exception handling.

### 7.5. Idempotency khi request được retry

Một request có thể được gửi lại do HTTP timeout dù transaction đã commit. Quy trình an toàn:

1. Khóa source row và tìm ledger theo `(tenant_id,idempotency_key)`.
2. Nếu đã tồn tại, so **source key, field, old/new value, expected version, evidence/payload digest**; nếu giống và commit thành công → trả `ALREADY_APPLIED` kèm `after_version`. Nếu khác → `IDEMPOTENCY_CONFLICT`, không áp thêm.
3. Nếu chưa có, kiểm source version và phê duyệt, thực hiện transaction.
4. Unique constraint bảo vệ cả khi có race; nếu nhận unique violation, rollback rồi đọc ledger đã commit để phân loại.

Không tự lấy `source_version=8` làm bằng chứng request `CR-0042` đã áp: có thể v8 là thay đổi từ một request khác.

### 7.6. Vì sao không ghi UPDATE nguồn và gửi HTTP ngoài cùng một transaction?

```text
UPDATE source -> COMMIT -> process dies -> HTTP not sent
```

Source đúng nhưng consumer không biết thay đổi. Ngược lại:

```text
HTTP sent -> consumer applied -> source transaction ROLLBACK
```

Consumer có một thay đổi mà nguồn không commit. **Transactional outbox** giải quyết ranh giới trong một database: update authoritative state + outbox atomic; relay và consumers xử lý **at-least-once** có idempotency và đối soát.

## 8. Chọn cơ chế phân phối: CDC, outbox và batch rebuild

| Cơ chế | Phù hợp khi | Điểm cần bảo vệ |
| --- | --- | --- |
| **CDC từ database log** | Muốn đồng bộ insert/update/delete từ nguồn. | Giữ log retention, schema evolution, snapshot consistency, source offsets. |
| **Transactional outbox** | Muốn phát domain event có payload/meaning được kiểm soát. | Ghi cùng transaction, relay retry, ordering per key, event schema version. |
| **Scheduled snapshot/diff** | Consumer không yêu cầu tức thời, có thể định kỳ tải snapshot. | Snapshot version, watermark, manifest và dedup/change detection. |
| **Full rebuild** | Materialized view bị lệch lớn hoặc mất chuỗi event. | Consistent checkpoint, idempotent cutover và đối soát trước phục vụ. |
| **Compensating event** | Event nghiệp vụ đã tạo hiệu ứng không thể UPDATE đơn giản. | Quyền phê duyệt, trace back, kế toán/pháp lý, downstream adjustments. |

### 8.1. CDC là truyền thay đổi, không phải tự xác minh đúng/sai

CDC có thể lặp hoặc giao event chậm; sự kiện `UPDATE` chưa chắc là **correction hợp lệ**, có thể là cập nhật trạng thái thông thường. Consumer không được tự suy “mọi update là sửa lỗi”. Nếu cần audit nghiệp vụ, gắn `correction_id`/decision evidence từ ledger nguồn.

### 8.2. Outbox event nên mang gì?

```json
{
  "event_id": "c0ffee00-0000-4000-8000-000000000042",
  "event_schema_version": 1,
  "event_type": "ORDER_CORRECTED",
  "tenant_id": "T1",
  "source_system": "SALES",
  "source_record_id": "O-2048",
  "source_version": 8,
  "correction_id": "c0ffee00-0000-4000-8000-000000000043",
  "after": {
    "amount_minor": 1250000,
    "currency_code": "VND",
    "order_state": "CONFIRMED"
  },
  "source_recorded_at": "2026-12-10T09:31:00+07:00",
  "effective_at": "2026-12-09T14:05:00+07:00"
}
```

Các UUID là **minh họa cú pháp**, không liên kết với hệ thống thực. Payload trên là **full after-image của các trường consumer cần để dựng projection**. Nếu consumer còn cần trường khác, event contract phải có đủ trường hoặc yêu cầu tải authoritative snapshot theo version.

**Không suy diễn rằng một sự kiện chỉ chứa `amount_minor` là full state**. Nếu payload là delta, phải áp mọi bước theo đúng thứ tự và kiểm version gap; một delta thiếu có thể làm phép cộng sau sai.

### 8.3. Cặp version và event ID giải hai câu hỏi khác nhau

- `event_id`: event delivery đã được xử lý ở consumer nào chưa? Dùng inbox dedup.
- `source_version`: state của logical source record hiện ở phiên bản nào? Dùng so thứ tự và chống event cũ ghi đè event mới.
- `correction_id`: quyết định nghiệp vụ nào tạo bản sửa? Dùng audit/lineage.
- `event_schema_version`: consumer biết cách parse payload không?
- `source_updated_at` và `effective_at`: thời gian recorded/business, không tự thay thế sequence/version.

**Version cần được so trên cùng namespace key**. Không so v8 của `T1/SALES/O-2048` với v8 của `T2/SALES/O-2048` hay v8 của một bảng khác như các sự kiện cùng chuỗi.

### 8.4. Thứ tự: full state có thể bỏ qua version trung gian trong điều kiện nào?

Nếu mỗi event mang **full authoritative after-image** và consumer chỉ duy trì **current state projection**, event v10 tới trước v8/v9 có thể cho phép đưa projection thẳng lên v10 **khi policy cho phép** và payload đầy đủ. Các event cũ sau đó phải bị bỏ, không được ghi đè.

Nhưng nếu consumer cần **tính hiệu ứng từng sự kiện** (cộng tiền, gửi thông báo, audit ledger, phân tích hành vi), không được bỏ qua v8/v9. Khi có `source_version > last_applied_version+1`, phải chuyển sang `GAP/RECONCILE` hoặc rebuild từ snapshot/ledger nhất quán.

Trong ví dụ Java và SQL sau, chúng ta chọn **chế độ strict sequential** để dễ phát hiện mất event; đây là policy ví dụ, không phải bắt buộc với mọi projection.

## 9. PostgreSQL: consumer inbox, projection và kiểm version

### 9.1. Bảng consumer hiện hành

Một consumer khác database lưu bảng:

```sql
CREATE SCHEMA IF NOT EXISTS dq_consumer;

CREATE TABLE dq_consumer.orders_projection (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL CHECK (source_version >= 1),
    amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    order_state text NOT NULL,
    payload_hash text NOT NULL,
    applied_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, source_system, source_record_id)
);

CREATE TABLE dq_consumer.inbox (
    consumer_name text NOT NULL,
    event_id uuid NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL,
    payload_hash text NOT NULL,
    processed_at timestamptz NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

`payload_hash` phải được tính trên **canonical representation đã version hóa**, không trên chuỗi JSON tùy thứ tự key hoặc whitespace. Chọn một cách canonicalize và lưu `hash_algorithm/hash_schema_version` trong contract thực tế để so hash có nghĩa.

### 9.2. Hai trường hợp xử lý đã thành công

**Duplicate đúng nghĩa:** consumer đã áp chính event `event_id`; kiểm inbox payload/hash giống và trả `ALREADY_PROCESSED`, không chạy side effects lần hai.

**Event mới hợp lệ:** key đúng tenant/source, schema được hỗ trợ, `source_version` là phiên bản mong đợi; upsert projection **và** ghi inbox trong **cùng transaction phía consumer**.

Nếu cùng `event_id` nhưng payload hash khác → **ID_COLLISION_OR_PAYLOAD_CONFLICT**, không được “dedup” im lặng. Nếu cùng `source_version` nhưng nội dung khác → **VERSION_CONFLICT**, không tự chọn bản đến sau.

### 9.3. Strict sequential upsert có điều kiện

Giả sử consumer đã có projection v7, nhận event v8. Trong transaction ở **consumer DB**, sau khi xác minh inbox chưa có event, state/schema/tenant đúng và event được phép áp:

```sql
BEGIN;

-- Nếu inbox có event_id: xác minh payload hash và trả
-- ALREADY_PROCESSED. Nếu không: kiểm current projection
-- và version trước khi áp.

SELECT source_version, payload_hash
FROM dq_consumer.orders_projection
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
FOR UPDATE;

-- Ứng dụng/stored procedure xác nhận:
-- * current version = :incoming_version - 1.
-- * Nếu current = incoming và cùng hash: duplicate equivalent.
-- * Nếu current > incoming: stale event, KHÔNG áp ngược.
-- * Nếu current < incoming - 1: GAP -> không ack event.
-- * Nếu thiếu current row: yêu cầu bootstrap/snapshot
--   hoặc xử lý insert ban đầu theo policy riêng.

UPDATE dq_consumer.orders_projection
SET source_version = :incoming_version,
    amount_minor = :amount_minor,
    currency_code = :currency_code,
    order_state = :order_state,
    payload_hash = :payload_hash,
    applied_at = :applied_at
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
  AND source_version = :incoming_version - 1
RETURNING source_version;

-- Phải kiểm đúng 1 row updated trước khi ghi inbox.
-- Nếu không đúng: ROLLBACK và phân loại lại state.

INSERT INTO dq_consumer.inbox (
    consumer_name, event_id, tenant_id,
    source_system, source_record_id, source_version,
    payload_hash, processed_at
) VALUES (
    :consumer_name, :event_id, :tenant_id,
    :source_system, :source_record_id, :incoming_version,
    :payload_hash, :applied_at
);

COMMIT;
```

**Đây là khung giao dịch có các assert ở ứng dụng**, không phải script tự chạy an toàn khi bỏ qua comment. Trong production phải dùng handler/stored procedure thực hiện rollback nếu precondition thất bại. Khi `UPDATE` và inbox commit cùng nhau, relay retry sẽ thấy event đã xử lý. Nếu broker có ack sau DB commit, có thể nhận lặp nhưng không làm thay đổi hai lần.

### 9.4. Consumer nhận event v9 trước v8

```text
Current projection: version 7
Incoming event:     version 9
Expected strict:    version 8

Outcome: GAP_RECONCILE
Action: retry/replay v8, hoặc rebuild từ snapshot có checkpoint
Do not: silently write version 9 if consumer needs every delta
```

Một số full-state projections có thể bỏ qua v8 theo policy `latest-state-wins`, nhưng **không dùng cùng logic** cho hệ thống yêu cầu mọi bút toán/tín hiệu. Phải xác định contract và kiểm điều kiện tương ứng.

### 9.5. Điều kiện publish lại aggregate

Một consumer có thể cập nhật `orders_projection` v8 nhưng `daily_revenue` vẫn dựa v7. Khi đó order projection đúng nhưng dashboard sai. Cần xử lý **derived data**:

- Recompute partition ngày `event_at`/business effective date phù hợp.
- Hoặc tạo adjustment `delta = corrected_amount - old_amount` **một lần**, có event ID/idempotency key; không cộng lại khi retry.
- Ghi `aggregate_version`, source checkpoint, counts/totals đối soát.
- Chỉ chốt báo cáo khi đủ nguồn và policy gate; nếu kỳ đã công bố, ghi correction/restatement.

Đối với phép tổng, delta v7→v8 trong ví dụ là:

```text
1.250.000 - 12.500.000 = -11.250.000 VND
```

Đó là **chênh lệch để tái tính số liệu**, không tự đồng nghĩa một giao dịch kế toán `-11.250.000` đã được phê duyệt.

## 10. PostgreSQL: đối soát nguồn và projection sau sửa

### 10.1. So sánh cùng key và snapshot, không chỉ đếm dòng

Giả sử `dq_fix.source_orders` và `dq_consumer.orders_projection` được truy cập trong cùng môi trường phân tích/đã materialize ở những snapshot có metadata rõ. Nếu hai DB khác nhau, cần xuất **hai snapshot có checkpoint** vào vùng kiểm soát rồi mới JOIN; SQL dưới đây là truy vấn minh họa logic.

```sql
WITH source_state AS (
    SELECT
        tenant_id, source_system, source_record_id,
        source_version, amount_minor,
        currency_code, order_state
    FROM dq_fix.source_orders
    WHERE tenant_id = :tenant_id
),
target_state AS (
    SELECT
        tenant_id, source_system, source_record_id,
        source_version, amount_minor,
        currency_code, order_state
    FROM dq_consumer.orders_projection
    WHERE tenant_id = :tenant_id
),
comparison AS (
    SELECT
        COALESCE(s.tenant_id, t.tenant_id) AS tenant_id,
        COALESCE(s.source_system, t.source_system)
            AS source_system,
        COALESCE(s.source_record_id, t.source_record_id)
            AS source_record_id,
        s.source_version AS expected_version,
        t.source_version AS observed_version,
        CASE
            WHEN s.source_record_id IS NULL THEN 'TARGET_ONLY'
            WHEN t.source_record_id IS NULL THEN 'SOURCE_ONLY'
            WHEN t.source_version < s.source_version
                THEN 'TARGET_BEHIND'
            WHEN t.source_version > s.source_version
                THEN 'TARGET_AHEAD_INVESTIGATE'
            WHEN t.amount_minor IS DISTINCT FROM s.amount_minor
              OR t.currency_code IS DISTINCT FROM s.currency_code
              OR t.order_state IS DISTINCT FROM s.order_state
                THEN 'PAYLOAD_MISMATCH_SAME_VERSION'
            ELSE 'MATCH'
        END AS reconcile_state
    FROM source_state AS s
    FULL OUTER JOIN target_state AS t
      ON t.tenant_id = s.tenant_id
     AND t.source_system = s.source_system
     AND t.source_record_id = s.source_record_id
)
SELECT
    tenant_id, source_system, source_record_id,
    expected_version, observed_version, reconcile_state
FROM comparison
ORDER BY reconcile_state, source_system, source_record_id;
```

**Không kết luận `SOURCE_ONLY` hoặc `TARGET_BEHIND` là sự cố quá SLA** khi outbox event chưa đến deadline hoặc target snapshot có checkpoint cũ. Phải kiểm cả `source_snapshot_version`, `target_applied_checkpoint` và `expected_by`; điều kiện đồng bộ được đánh giá tại một mốc consistent-as-of.

### 10.2. Tóm tắt số lượng mismatch theo trạng thái

```sql
WITH per_key AS (
    -- Dùng CTE 'comparison' từ truy vấn mục 10.1
    SELECT reconcile_state
    FROM comparison
)
SELECT
    reconcile_state,
    COUNT(*) AS logical_record_keys
FROM per_key
GROUP BY reconcile_state
ORDER BY reconcile_state;
```

Đây là **đoạn kết của cùng WITH chain**, không phải query đứng độc lập: CTE `comparison` phải được định nghĩa trong cùng SQL statement như mục 10.1. Không đếm `COUNT(*)` trên bảng outbox rồi nói đó là số logical records; một record có thể có nhiều correction events.

### 10.3. Chỉ so version chưa đủ

Hai bảng cùng `source_version=8` nhưng một bảng lưu `amount_minor=1250000`, bảng kia vẫn `12500000` thì đó là **PAYLOAD_MISMATCH_SAME_VERSION**, nghi có lỗi consumer/parsing, contract hoặc dữ liệu bị thay ngoài luồng.

Một consumer luôn nhận đầy đủ after-image nên có thể so những trường nằm trong event contract; các trường nội bộ khác như `consumer_cache_timestamp` không cần khớp source. Muốn so giá trị transform, dùng **quy tắc xác định** như:

```text
target_amount_vnd = normalize(
    source.amount,
    source.currency,
    approved_rate_set_version
)
```

Không so raw USD trực tiếp với normalized VND rồi đánh `FAIL` nhầm ngữ nghĩa.

### 10.4. Đối soát số lượng còn cần expected manifest

Nếu cả source và target cùng **thiếu một source hoàn toàn**, chúng có thể đối soát nhau thành 100% `MATCH` nhưng vẫn thiếu dữ liệu. Cần manifest/sổ nguồn kỳ vọng độc lập:

```text
expected_sources_by_day
expected_event_ids / source snapshot checkpoints
expected_partitions
expected_record_counts by grain
source_watermark / target_applied_checkpoint
```

**Consistency giữa hai bản sao không chứng minh completeness so với thế giới thật.** Một bản sửa đồng bộ thành công cũng chưa chắc accuracy đúng nếu nguồn đối chứng ban đầu sai.

## 11. Java 17: kiểm trạng thái trước khi áp correction event

Đoạn Java 17 dưới đây là **planner thuần**, không gọi database, không gửi broker và không thực hiện side effects. Nó giả định mỗi event là một **full-state after-image** nhưng consumer chọn **strict sequential versioning** để bảo đảm chuỗi thay đổi không có gap. Executor phải khóa/compare-and-swap state và ghi inbox atomically như mục 9.

```java
import java.util.Objects;
import java.util.UUID;

public final class CorrectionEventPlanner {
    public enum Decision {
        APPLY_NEXT_VERSION,
        ALREADY_PROCESSED,
        ALREADY_EQUIVALENT_STATE,
        IGNORE_STALE,
        GAP_REQUIRES_REPLAY,
        SAME_VERSION_CONFLICT,
        INBOX_EVENT_CONFLICT,
        BOOTSTRAP_REQUIRED,
        INVALID_EVENT
    }

    public record SourceKey(
        String tenantId,
        String sourceSystem,
        String sourceRecordId
    ) {}

    public record CorrectionEvent(
        UUID eventId,
        SourceKey key,
        long sourceVersion,
        int eventSchemaVersion,
        String eventType,
        long amountMinor,
        String currencyCode,
        String orderState,
        String payloadHash
    ) {}

    public record CurrentProjection(
        SourceKey key,
        long lastAppliedVersion,
        String lastPayloadHash
    ) {}

    public record InboxReceipt(
        UUID eventId,
        SourceKey key,
        long sourceVersion,
        String payloadHash
    ) {}

    public record Plan(
        Decision decision,
        String reasonCode,
        long expectedCurrentVersion
    ) {
        public boolean shouldApply() {
            return decision == Decision.APPLY_NEXT_VERSION;
        }
    }

    public static Plan plan(
        CorrectionEvent event,
        CurrentProjection projection,
        InboxReceipt knownInboxReceipt
    ) {
        if (!validEvent(event)) {
            return outcome(
                Decision.INVALID_EVENT, "INVALID_EVENT_CONTRACT", -1
            );
        }

        // Event ID là danh tính delivery/processing, độc lập
        // với source version. Cùng ID mà payload khác phải báo lỗi.
        if (knownInboxReceipt != null) {
            if (Objects.equals(
                    event.eventId(),
                    knownInboxReceipt.eventId())
                    && Objects.equals(
                        event.key(), knownInboxReceipt.key())
                    && event.sourceVersion()
                        == knownInboxReceipt.sourceVersion()
                    && Objects.equals(
                        event.payloadHash(),
                        knownInboxReceipt.payloadHash())) {
                return outcome(
                    Decision.ALREADY_PROCESSED,
                    "IDENTICAL_EVENT_ALREADY_ACKED",
                    projection == null
                        ? -1 : projection.lastAppliedVersion()
                );
            }
            return outcome(
                Decision.INBOX_EVENT_CONFLICT,
                "SAME_EVENT_ID_HAS_DIFFERENT_CONTENT",
                projection == null
                    ? -1 : projection.lastAppliedVersion()
            );
        }

        if (projection == null) {
            return outcome(
                Decision.BOOTSTRAP_REQUIRED,
                "NO_CURRENT_PROJECTION_FOR_CORRECTION",
                -1
            );
        }

        if (!Objects.equals(event.key(), projection.key())
                || projection.lastAppliedVersion() <= 0
                || blank(projection.lastPayloadHash())) {
            return outcome(
                Decision.INVALID_EVENT,
                "PROJECTION_CONTEXT_INVALID",
                projection.lastAppliedVersion()
            );
        }

        long incoming = event.sourceVersion();
        long current = projection.lastAppliedVersion();

        if (incoming < current) {
            return outcome(
                Decision.IGNORE_STALE,
                "OLDER_SOURCE_VERSION",
                current
            );
        }

        if (incoming == current) {
            if (Objects.equals(
                    event.payloadHash(),
                    projection.lastPayloadHash())) {
                return outcome(
                    Decision.ALREADY_EQUIVALENT_STATE,
                    "SAME_VERSION_AND_CANONICAL_HASH",
                    current
                );
            }
            return outcome(
                Decision.SAME_VERSION_CONFLICT,
                "SAME_VERSION_DIFFERENT_PAYLOAD",
                current
            );
        }

        // Nếu current == Long.MAX_VALUE thì không thể tăng
        // phiên bản. Version policy phải xử lý giới hạn này.
        if (current == Long.MAX_VALUE) {
            return outcome(
                Decision.INVALID_EVENT,
                "SOURCE_VERSION_EXHAUSTED",
                current
            );
        }

        if (incoming == current + 1) {
            return outcome(
                Decision.APPLY_NEXT_VERSION,
                "SEQUENTIAL_FULL_STATE_EVENT",
                current
            );
        }
        return outcome(
            Decision.GAP_REQUIRES_REPLAY,
            "MISSING_INTERMEDIATE_SOURCE_VERSION",
            current
        );
    }

    private static boolean validEvent(CorrectionEvent e) {
        return e != null
            && e.eventId() != null
            && e.key() != null
            && !blank(e.key().tenantId())
            && !blank(e.key().sourceSystem())
            && !blank(e.key().sourceRecordId())
            && e.sourceVersion() > 0
            && e.eventSchemaVersion() == 1
            && "ORDER_CORRECTED".equals(e.eventType())
            && !blank(e.currencyCode())
            && !blank(e.orderState())
            && !blank(e.payloadHash());
    }

    private static Plan outcome(
        Decision decision, String reason, long version
    ) {
        return new Plan(decision, reason, version);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }
}
```

### 11.1. Các điều kiện caller phải bảo đảm

- `knownInboxReceipt` phải là kết quả tra **chính `eventId` của event đang xét**, không phải một receipt tùy ý. Nếu record khác ID được trả về, code phân loại conflict; production nên tra theo primary key của inbox.
- `payloadHash` cần được tính từ canonical full-state payload cùng schema version; không chỉ là hash của tên hoặc amount.
- `SourceKey` phải chứa tenant/source đúng quyền và contract; code chỉ kiểm không rỗng, **không xác thực quyền truy cập**.
- Event schema version có thể khác 1 trong tương lai; production dùng registry/decoder có tương thích ngược, không thay mẫu payload tùy ý.
- Một số tiền âm có thể là giao dịch refund hợp lệ; planner không tự cấm âm. Rule validity dựa `event_type`/contract phải được thực hiện trước.
- `shouldApply()=true` **chưa là commit thành công**; executor phải cập nhật projection và inbox trong **cùng transaction**, kiểm lại version dưới lock để tránh race.
- `ALREADY_EQUIVALENT_STATE` (cùng version/hash nhưng event ID mới) cần kiểm chính sách duplicate/replay: không chạy side effects lần hai; có thể ghi receipt audit có kiểm chứng nếu contract cho phép.
- Với full-state current projection, có thể chọn policy “skip gap và lấy version mới nhất”. Planner này **cố ý không làm thế** vì giả định consumer cần phát hiện mọi version bị thiếu.

### 11.2. Ma trận test bắt buộc

| Current | Event | Inbox | Kết quả mong đợi |
| --- | --- | --- | --- |
| v7/hashA | v8/hashB, event mới | Không | `APPLY_NEXT_VERSION`. |
| v8/hashB | v8/hashB | Cùng ID/version/hash | `ALREADY_PROCESSED`. |
| v8/hashB | v8/hashB, event ID khác | Không | `ALREADY_EQUIVALENT_STATE`, không tính lại side effects. |
| v8/hashB | v8/hashX | Không | `SAME_VERSION_CONFLICT`. |
| v8/hashB | v7/hashA | Không | `IGNORE_STALE`. |
| v7/hashA | v9/hashC | Không | `GAP_REQUIRES_REPLAY`. |
| Chưa có projection | Correction v8 | Không | `BOOTSTRAP_REQUIRED`. |
| v7/hashA | Event ID đã thấy nhưng payload khác | Có ID conflict | `INBOX_EVENT_CONFLICT`. |
| v7/hashA | Sai schema version hoặc tenant rỗng | Không | `INVALID_EVENT`. |

**Giữ đúng cùng khóa** `(tenant,source,id)` trong test. Nếu hai tenant cùng dùng `O-2048` mà code join chỉ theo `order_id`, có thể tạo sự cố lộ/sai dữ liệu liên tenant.

### 11.3. Không để retry làm tổng doanh thu bị cộng hai lần

Nếu consumer nhận event v8 hai lần, cập nhật **current projection** từ v7→v8 chỉ một lần. Nếu downstream thay vì recompute lại dựa trên snapshot mà dùng `delta=-11.250.000`, consumer phải ghi idempotency key trong cùng transaction với áp adjustment; không chỉ đánh dấu source version đã nhận.

## 12. Snapshot, backfill và khôi phục khi mất chuỗi sự kiện

### 12.1. Khi nào cần rebuild?

- Consumer bị mất quá nhiều event trong khoảng broker retention.
- Một transform version cũ đã làm sai nhiều partitions.
- Cấu trúc projection/lookup sai hoặc không thể tin `last_source_version`.
- Một schema change khiến các event cũ không đọc được theo decoder hiện tại.
- Sự cố identity/rekey cần dựng lại nhiều liên kết và aggregates.
- Lịch sử điều chỉnh cần áp lại khi restatement các báo cáo đã chốt.

**Rebuild không phải `DELETE all rồi INSERT lại không phiên bản`.** Làm vậy có thể để consumer nhìn thấy bảng rỗng, tạo thiếu dữ liệu trong lúc rebuild và làm mất event chạy song song.

### 12.2. Snapshot + CDC checkpoint

Một chiến lược an toàn:

1. **Chốt snapshot source** tại một consistent position `S` (LSN/offset hoặc snapshot ID tương thích với CDC).
2. Tải snapshot vào **staging projection** có `snapshot_version`/manifest, không ghi đè live ngay.
3. Đối soát grain, row counts, business keys, payload hashes/rules và completeness của snapshot.
4. Phát lại các thay đổi **sau S** vào staging theo thứ tự/idempotency.
5. Chờ staging bắt kịp checkpoint cần publish.
6. Chuyển route/alias sang projection mới **atomically theo cơ chế của hệ thống**, giữ rollback/dual-read nếu phù hợp.
7. Kiểm target consumer applied checkpoint, báo cáo và các bảng dẫn xuất.

### 12.3. Race giữa snapshot và CDC

Nếu lấy snapshot ở thời điểm t1 nhưng khởi chạy CDC từ t2>t1, có thể **mất những thay đổi giữa t1 và t2**. Nếu lấy CDC từ trước t1 mà không dedup, có thể áp hai lần. Phải có một **consistent start position** theo công cụ CDC/database và kiểm offset/watermark, không đoán bằng timestamp máy.

### 12.4. Late, duplicate và out-of-order

| Tình huống | Hậu quả có thể xảy ra | Quy tắc ứng phó |
| --- | --- | --- |
| Event v7 đến sau v8 | Ghi đè bản sửa mới bằng tiền cũ. | Version guard, ignore stale và log. |
| v9 đến trước v8 | Áp thiếu một delta/event. | Gap detection, replay/rebuild hoặc full-state policy rõ. |
| Cùng event ID gửi hai lần | Cộng delta, gửi thông báo hai lần. | Inbox idempotency + side-effect transaction. |
| Event payload sai schema | Đọc nhầm đơn vị/field. | Schema registry, reject/route DLQ, backfill version. |
| Producer không có outbox/CDC | Nguồn đã sửa nhưng target không biết. | Source audit/manifest reconcile và thiết kế lại propagation. |
| Consumer lỗi liên tục | Không tiến checkpoint, backlog tăng. | Retry backoff, owner, dead-letter có re-drive, SLA alert. |

**DLQ không phải nơi “đã giải quyết”.** Một event vào dead-letter cần owner, reason, nguồn gốc, khả năng retry và checkpoint/số record ảnh hưởng. Không tự ack/loại event khỏi kiểm toán chỉ để queue trống.

### 12.5. Idempotent replay không đồng nghĩa business compensation

Replay event đã được áp có thể an toàn cho projection; replay hành động **gửi email, trừ tiền, tạo hóa đơn, gọi API bên ngoài** đòi idempotency riêng và/hoặc quy trình compensation nghiệp vụ. Không tự gửi lại thông báo cho khách chỉ vì rebuild bảng orders.

## 13. Những trường hợp khó khi sửa nguồn

### 13.1. Nhiều nguồn cùng khẳng định đúng

Sales ghi số tiền A, Finance ghi B, chứng từ C chưa đối chiếu; không có một field owner rõ. Đây là **conflicting evidence**, không phải cớ chọn nguồn đến sau cùng.

Hướng xử lý:

1. Xác định trust hierarchy theo **field + tenant + thời điểm hiệu lực**.
2. Đối soát các nguồn có version và chứng từ.
3. Tách nguồn mang **giá trị raw**, nguồn đưa ra **business truth** và hệ tính toán derived metric.
4. Nếu chưa đủ chứng cứ, đánh `INSUFFICIENT_DATA` và review, không ghi đè tự động.
5. Khi xác nhận đúng, ghi correction/compensation ở **chủ có quyền**, cập nhật mappings/consumers và bằng chứng.

### 13.2. Nguồn bất biến và nghĩa vụ pháp lý

Với thanh toán, hóa đơn, kế toán hoặc chứng từ chính thức, dữ liệu đã chốt có thể phải giữ nguyên lịch sử. **Không tùy tiện UPDATE/DELETE** chỉ để làm báo cáo khớp. Cần event điều chỉnh/reversal, approval, hiệu lực/kỳ hạch toán và trách nhiệm nghiệp vụ theo quy định áp dụng.

Nếu report đã được công bố, có thể cần **restatement** hoặc báo cáo chênh lệch chứ không đơn giản refresh một bảng không giải thích.

### 13.3. Sửa sai khóa định danh

Ví dụ nguồn từng ghi `customer_id=C-10` nhưng chứng cứ xác nhận `C-20`. Sửa một cột ở nguồn có thể ảnh hưởng:

- Foreign keys, orders theo khách, lịch sử tài khoản.
- Quyền truy cập và isolation: người của C-10 có thể đã thấy dữ liệu C-20.
- Dữ liệu tổng hợp chi tiêu, features, tìm kiếm và các join.
- Cache và alias cũ.

Đây là incident rủi ro cao: cần owner identity, lineage trước/sau, kiểm cross-tenant, danh sách consumer, versioned correction và rà soát quyền. **Không tự chuyển các fact lịch sử sang người khác** nếu thực tế là hai sự kiện/khách khác nhau.

### 13.4. Xóa/ẩn dữ liệu và quyền riêng tư

Một yêu cầu xóa dữ liệu cá nhân không giống sửa giá trị amount. Nó có thể đòi **delete/tombstone propagation**, hạn lưu và scope các bản sao, backup, search caches, logs theo chính sách/quy định. Không sao chép PII từ nguồn sang audit log không được kiểm soát; khi cần lưu bằng chứng sửa, cân nhắc mã hóa, tokenization, evidence reference và retention giới hạn.

Một consumer không được “resurrect” dữ liệu đã xóa bằng cách áp lại snapshot cũ. Tombstone cần version/ordering policy và kiểm downstream erasure. Tuy nhiên không tự hủy ledger có nghĩa vụ lưu trữ pháp lý nếu không có chính sách rõ.

### 13.5. Dữ liệu đến muộn nhưng không sai

Một event giao hàng xảy ra hôm qua nhưng hôm nay mới đến có thể là **late arrival**, không phải “source wrong”. Nếu `event_at` đúng và ingest trễ do network, xử lý timeliness/backfill, không tự sửa `event_at=NOW()` để che trễ. Aggregate theo ngày kinh doanh có thể cần recompute kỳ hôm qua và đánh dấu báo cáo được restate.

### 13.6. Source sửa đúng nhưng transform vẫn lỗi

Giả sử amount v8 đúng tại Sales, nhưng transform ở curated vẫn nhân 10. Lặp lại correction v9 tại nguồn sẽ **không sửa nguyên nhân**; sửa transform, tăng `transformation_version`, backfill đúng phạm vi rồi đối soát. Một hệ thống có thể đồng thời có **source correction và transform fix** nhưng phải ghi hai thay đổi độc lập.

### 13.7. Cách ly và phát lại có điều kiện

Trong lúc source chưa được sửa, những records đã xác minh `FAIL` có thể được cách ly ở tầng curated theo risk policy; raw vẫn được giữ phục vụ điều tra. Sau bản sửa:

- Đối soát source version/evidence.
- Revalidate record theo các quality rules cần thiết.
- Phát lại event/record theo idempotent key và version mới.
- Kiểm aggregate/consumer checkpoints.
- Đóng quarantine case bằng **resolution decision mới**, không xóa vết cũ.

**Quarantine không đồng nghĩa sửa xong**; release chỉ khi các điều kiện cụ thể của destination đã được kiểm.

## 14. Đo độ trễ đồng bộ và xác nhận hoàn tất

### 14.1. Không chỉ đo relay đã gửi bao nhiêu message

Tỷ lệ broker publish 100% không chứng minh consumer đã áp đúng nội dung. Một correction có thể qua chuỗi:

```text
source_transaction_committed
    -> outbox_ready
    -> event_dispatched
    -> consumer_inbox_received
    -> projection_applied
    -> derived_aggregate_rebuilt
    -> downstream_reconciled
    -> incident_resolved
```

Mỗi chặng cần `event_id/source_version`, trạng thái, timestamp và checkpoint để điều tra độ trễ. Nếu event đã dispatch nhưng chưa có consumer checkpoint, không gọi “đồng bộ thành công” chỉ từ `dispatched_at`.

### 14.2. Độ trễ khác freshness

| Chỉ số | Công thức/đơn vị | Điều cần lưu ý |
| --- | --- | --- |
| `source_to_dispatch_latency` | `dispatched_at - source_recorded_at` (giây). | Đồng hồ/source timestamp phải đáng tin. |
| `dispatch_to_apply_latency` | `consumer_applied_at - dispatched_at`. | Phân biệt queue lag, retry/backoff. |
| `source_to_reconciled_latency` | `reconciled_at - source_recorded_at`. | Phản ánh end-to-end hơn publish latency. |
| `pending_corrections` | Số decision chưa đạt tiêu chí đóng. | Một decision có thể có nhiều consumer. |
| `consumer_version_lag` | `source_version - applied_source_version` theo key. | Chỉ so version cùng namespace; version lag không phải giây. |
| `reconciliation_match_share` | Logical keys MATCH / keys cần đối soát. | Mẫu số phải dựa scope/manifest; không chỉ keys cùng tồn tại. |
| `correction_completion_coverage` | Required consumers đã đối soát / required consumers của correction. | Có consumer N/A phải có evidence. |
| `retry_duplicate_share` | Duplicate event deliveries / total deliveries. | Không tương đương duplicate business records. |
| `replay_failure_rate` | Lần replay thất bại / lần replay có thể tính. | Theo consumer/key/version, tránh đếm lại cùng lỗi. |
| `time_to_confirm_truth` | Từ khi phát hiện đến khi có bằng chứng accuracy. | Tách với thời gian sửa nguồn. |

### 14.3. Không chọn mẫu số theo số consumer báo thành công

Giả sử bản sửa cần đến **5 consumer**, trong đó 3 đã xác nhận, 1 đang trễ, 1 không có callback:

```text
required_consumers = 5
verified_applied_and_reconciled = 3
correction_completion_coverage = 3/5 = 60%
```

Không lấy 3/3 = 100% chỉ vì hai consumer còn lại không xuất hiện trong bảng results. Tập required consumers phải xuất phát từ **impact/dependency manifest** độc lập. Nếu một consumer không áp dụng theo contract, phải có bằng chứng `NOT_APPLICABLE`; không tự loại vì không phản hồi.

### 14.4. Thời hạn khác nhau theo đích

Một search cache có SLA 2 phút, một dashboard cập nhật theo batch 30 phút, một báo cáo tài chính cần phê duyệt trước publish. Đánh giá timeliness/consistency theo **deadline và policy riêng của từng consumer**, không yêu cầu mọi dịch vụ commit cùng một thời điểm bất khả thi.

Nếu event chậm trước SLA: có thể trạng thái `PENDING_WITHIN_SLA`, kết luận consistency end-to-end còn U. Khi quá SLA và đủ chứng cứ expected delivery: có thể `FAIL` timeliness; không tự gán `FAIL` accuracy của đơn đã sửa.

## 15. Runbook khắc phục lỗi từ đầu đến cuối

```mermaid
flowchart TD
    A["DQ signal / business discrepancy"] --> B["Identify source key + data contract"]
    B --> C["Read authoritative evidence + current version"]
    C --> D{"Error confirmed and correction authorized?"}
    D -->|No / uncertain| E["INSUFFICIENT_DATA + reviewer + recheck"]
    D -->|Yes| F{"Where is defect?"}
    F -->|Source value| G["Approval + CAS source correction transaction"]
    F -->|Transform/projection| H["Fix versioned transform + backfill"]
    F -->|Immutable business event| I["Approved compensating event"]
    G --> J["Audit + outbox / CDC"]
    H --> J
    I --> J
    J --> K["Per-consumer inbox + version guards"]
    K --> L["Rebuild derived outputs and caches"]
    L --> M["Reconcile source/target + manifest + SLA"]
    M --> N{"All required consumers done?"}
    N -->|No| O["Retry / gap recovery / owner escalation"]
    O --> K
    N -->|Yes| P["Re-evaluate DQ + close incident with evidence"]
```

### 15.1. Triage

1. Lấy `dataset/tenant/source/id/grain`; không điều tra bằng tên hiển thị mơ hồ.
2. Xác định rule DQ nào FAIL và evidence; phân biệt anomaly, U, N/A, execution error.
3. Kiểm source vs raw vs transform vs projection. Đánh giá blast radius: record, batch, tenant, kỳ.
4. Khóa/giảm rủi ro xuất bản sai ở destination nhạy cảm theo policy, không xóa dữ liệu nguồn.
5. Chỉ ra owner, approver, SLA, source reference và consumers.

### 15.2. Thực thi correction

1. Tạo correction request versioned, gắn expected source version và old/new values.
2. Xác minh quyền, evidence, hard rules; phê duyệt theo độ rủi ro.
3. Chốt transaction nguồn: CAS UPDATE hoặc compensating event, ledger + outbox atomic.
4. Phát CDC/outbox; consumer dedup và apply theo version/schema.
5. Rebuild materialized tables/aggregates theo đúng kỳ dữ liệu.

### 15.3. Kiểm và đóng

1. Đối soát source current với consumer projections ở checkpoint phù hợp.
2. Đối soát expected source/partitions để không bỏ sót source vắng.
3. Chạy lại validity/accuracy/consistency/uniqueness và SLA trên phạm vi bị ảnh hưởng.
4. Xác minh báo cáo/consumer quan trọng áp đúng correction version; ghi mismatches còn tồn.
5. Xử lý riêng business actions không thể tự đảo, theo owner và phê duyệt.
6. Ghi incident root cause, timeline, số affected records, outcome/decision versions, biện pháp phòng tái phát.

**Tiêu chí đóng không phải “đã gửi event”.** Phải có bằng chứng đủ rằng nguồn, các consumer cần thiết và các báo cáo chịu ảnh hưởng đã đạt điều kiện khắc phục được định nghĩa trước.

## 16. Chính sách an toàn, quyền sửa và chống tái phát

### 16.1. Phân quyền theo field, scope và môi trường

Quyền “được sửa dữ liệu” không nên chỉ là quyền UPDATE một bảng. Một yêu cầu hợp lệ có thể cần:

- `tenant_id` và `source_system` thuộc phạm vi người dùng/ứng dụng.
- `field_path` nằm trong danh mục có thể sửa; không tự ý thay customer/legal identity hoặc audit fields.
- Phê duyệt hai người khi ảnh hưởng tới giá trị tiền lớn, nhận dạng pháp lý hoặc quyền truy cập.
- Kiểm `expected_source_version` và `expected_old_value` để không ghi đè thay đổi mới.
- Chứng cứ đáng tin phù hợp với hiệu lực thời gian; không chỉ ảnh chụp không thể kiểm.
- `reason_code` rõ ràng, có `owner`, `correlation_id` và audit.
- Tách quyền **đề xuất**, **phê duyệt**, **thực thi**, **xác nhận khắc phục** khi rủi ro cao.

Hệ thống nên mặc định từ chối yêu cầu thiếu quyền hoặc thông tin, thay vì cố “cứ sửa trước rồi bổ sung chứng từ sau”.

### 16.2. Bảo vệ dữ liệu nhạy cảm trong audit và event

Audit phải đủ thông tin để truy xuất, nhưng không có nghĩa log được phép chứa toàn bộ PII, địa chỉ, thẻ thanh toán hoặc giấy tờ. Cân nhắc:

1. Chỉ lưu `source_key`, `version`, `field_path`, `reason_code` và `evidence_ref` trong audit chung nếu đã đủ truy xuất; giữ bản before/after tại kho có phân quyền.
2. Mã hóa dữ liệu nhạy cảm, phân quyền theo vai trò, log truy cập evidence.
3. Sử dụng token/surrogate khi phát event; không rò rỉ thông tin qua DLQ hoặc error message.
4. Áp retention và delete/tombstone policy đúng nghĩa vụ.
5. Kiểm khả năng truy vết tác động tới các bản sao mà không phải sao chép toàn bộ nội dung gốc.

### 16.3. Không cập nhật “tất cả consumer” bằng một script chung

Một lệnh SQL chạy qua nhiều hệ thống thường:

- Không có transaction xuyên toàn bộ các database.
- Có thể sửa thiếu một hệ thống nhưng vẫn báo thành công.
- Không biết consumer đang ở version nào.
- Bỏ qua business rules của từng destination.
- Không có inbox/dedup và có thể tạo side effects lặp.

Thiết kế tốt ưu tiên **sự kiện có version và consumer contract**, hoặc cơ chế rebuild/reconciliation có kiểm soát. Mỗi consumer phải có tiêu chí riêng để xác nhận đã xử lý.

### 16.4. Chống vòng lặp đồng bộ

Nếu A phát sửa đến B, B phản ánh update ngược về A, A lại phát event mới, pipeline có thể lặp vô hạn. Nên có:

- `source_of_truth` hoặc `owner_system` trong data contract.
- `correlation_id / causation_id` để liên kết chuỗi sự kiện.
- Consumer chỉ phát **domain event do mình có quyền làm chủ**, không echo mọi projection update.
- Quy tắc chống cập nhật theo version/hash không thay đổi nội dung.
- Thiết kế nguồn nào được phép override trường nào rõ ràng.

Nếu hai nguồn có quyền cập nhật cùng thuộc tính, cần **conflict-resolution policy** được duyệt: source priority, effective-time semantics, manual review hoặc CRDT nếu thật sự phù hợp; không lấy `last-write-wins` ngẫu nhiên theo thời điểm nhận.

### 16.5. Canary và kiểm tra sau triển khai

Khi sửa lỗi biến đổi ảnh hưởng 2 triệu đơn:

1. Dựng tập scope/partitions, xác định số đơn kỳ vọng và giá trị sai.
2. Chạy dry-run/backfill staging, so trước/sau; đối soát bằng oracle/chứng từ.
3. Canary một nhóm/partition với owner xác nhận, không dùng chỉ một record may mắn.
4. Theo dõi mismatch, duplicate, source/target version lag và aggregate totals.
5. Reprocess phần còn lại với checkpoint, idempotency và khả năng dừng/khôi phục.
6. Chỉ mở luồng publish hoặc restate chính thức khi đạt điều kiện kiểm.

“Rollback code” **không tự hoàn tác dữ liệu đã biến đổi**. Cần có kế hoạch phục hồi dữ liệu/projection theo version, và phân biệt phục hồi kỹ thuật với sửa nghiệp vụ.

## 17. Kiểm toán vận hành bằng SQL và các chỉ số DQ

### 17.1. Outbox chưa dispatch: theo dõi công việc còn tồn

```sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS pending_events,
    MIN(created_at) AS oldest_pending_created_at,
    MAX(dispatch_attempts) AS max_dispatch_attempts
FROM dq_fix.outbox
WHERE dispatched_at IS NULL
GROUP BY tenant_id, source_system
ORDER BY oldest_pending_created_at NULLS LAST;
```

Một event chưa dispatch có thể vẫn còn trong retry window; chỉ gọi vi phạm timeliness khi so với deadline của **đúng destination/SLA**. `dispatch_attempts` nhiều không chứng minh event đã đến consumer.

### 17.2. Kiểm sự kiện cùng khóa nhưng source version không tăng đúng

Trong schema ví dụ, mỗi correction source record phải tăng phiên bản 1:

```sql
SELECT
    correction_id,
    tenant_id,
    source_system,
    source_record_id,
    before_version,
    after_version
FROM dq_fix.correction_ledger
WHERE after_version <> before_version + 1;
```

DDL có `CHECK` nên dữ liệu mới đúng constraint không thể vi phạm điều kiện này. Nhưng nếu database đã từng nhập dữ liệu lịch sử khi constraints chưa enforce, kiểm profiling vẫn hữu ích. **Không dùng mỗi query này để chứng minh không thiếu một correction event**: cần so lịch sử source versions, outbox và event manifests.

### 17.3. Kiểm ledger có outbox tương ứng

```sql
SELECT
    c.correction_id,
    c.tenant_id,
    c.source_system,
    c.source_record_id,
    c.after_version
FROM dq_fix.correction_ledger AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_fix.outbox AS o
    WHERE o.correction_id = c.correction_id
      AND o.tenant_id = c.tenant_id
      AND o.source_system = c.source_system
      AND o.source_record_id = c.source_record_id
      AND o.source_version = c.after_version
);
```

Nếu production yêu cầu **mỗi correction có một outbox event**, bản ghi trả về là ứng viên vi phạm contract. Với một hệ outbox phát **nhiều event per correction** theo consumer, cần sửa quy tắc tương ứng; không áp mô hình một-một sai cho hệ thống nhiều destination.

### 17.4. Kiểm hàng nhận bị nhân trùng do retry

```sql
-- Primary key (consumer_name, event_id) trong inbox đã chặn
-- các hàng trùng còn tồn tại theo khóa đó.
SELECT
    consumer_name,
    event_id,
    COUNT(*) AS inbox_rows
FROM dq_consumer.inbox
GROUP BY consumer_name, event_id
HAVING COUNT(*) > 1;
```

Truy vấn không kiểm `event_id` bị **tái sử dụng với payload khác trước khi ghi inbox**; cần log conflict/failed attempts riêng. Nó cũng không kiểm lặp **business event** được gửi bằng hai event IDs khác nhau; phải dùng domain idempotency key/source version và kiểm full-state hash.

### 17.5. Dữ liệu đối soát giữa source và consumer không được tính trên snapshot lệch

Nếu source chụp lúc 10:05 còn consumer xuất lúc 10:00, target có thể còn v7 khi source đã v8 một cách hoàn toàn bình thường. Do đó lưu:

```text
source_snapshot_id
source_high_watermark / outbox_event_checkpoint
consumer_applied_checkpoint
source_as_of
consumer_as_of
reconciliation_evaluated_at
consumer_expected_by
```

Chỉ khi điều kiện đồng bộ theo contract có thể đánh giá, mới gắn `PASS`/`FAIL`. Trước đó dùng `INSUFFICIENT_DATA` và hẹn recheck. **Không làm đẹp số liệu bằng cách bỏ các consumer chưa report**.

### 17.6. KPI của một đợt sửa nguồn

Giả sử incident có **200 record** cần correction, 180 record nguồn đã được sửa có chứng cứ, 20 chờ review; trong 180 record đã sửa, 150 record có tất cả required consumers reconciled.

```text
confirmed_source_correction_coverage
  = 180 / 200 = 90%

full_downstream_reconciliation_share_of_corrected
  = 150 / 180 ≈ 83,33%

end_to_end_completion_share_of_all_required_records
  = 150 / 200 = 75%
```

**Điều kiện:** mẫu số 200 là tập record cần sửa đã xác định bằng evidence/impact manifest; số 150 có **tất cả consumer bắt buộc** được đối soát. Đây là ba mẫu số khác nhau. Không dùng 180/180 để nói đã khắc phục toàn bộ, cũng không tính 20 record chờ review là đã FAIL accuracy nếu chưa xác minh.

### 17.7. Báo sai khi sửa và bỏ sót lỗi

Không chỉ đo số sửa thành công. Một pipeline tự sửa quá mạnh có thể **sửa nhầm dữ liệu đúng**. Để đánh giá:

| | Truth xác minh là dữ liệu nguồn sai | Truth xác minh là dữ liệu nguồn đúng |
| --- | ---: | ---: |
| Chính sách đề xuất sửa | TP | FP – **false correction**, rất nguy hiểm. |
| Chính sách không đề xuất sửa | FN – lỗi bị bỏ sót | TN |

```text
precision_of_correction_proposals = TP/(TP+FP)
recall_of_confirmed_source_errors = TP/(TP+FN)
false_correction_rate_among_reviewed = FP/(TP+FP)
```

Truth phải đến từ chứng từ/reviewer độc lập, **không lấy chính quyết định sửa làm nhãn đúng**. Cần review cả mẫu không được đề xuất sửa để ước lượng FN; báo coverage, rủi ro selection bias và chi phí business impact theo cohort. Tỷ lệ correction lớn có thể phản ánh lỗi nguồn tăng hoặc hệ thống phát hiện tốt hơn; không tự suy chất lượng cải thiện chỉ từ số “đã sửa”.

## 18. Bài thực hành có đáp án

### Bài 1 — Sửa ở đâu?

Ba tình huống:

1. Raw order ghi 12.500.000 VND; chứng từ xác minh đúng 1.250.000 VND.
2. Raw order ghi đúng 1.250.000 VND; curated nhân thêm 10.
3. Source và curated đều v8 đúng; dashboard cache vẫn hiển thị v7.

**Đáp án:** (1) sửa tại **nguồn có thẩm quyền** hoặc phát compensating event tùy contract, rồi đồng bộ; (2) sửa transform/normalization, backfill output, **không sửa số tiền nguồn**; (3) sửa đường cập nhật/cache/rebuild consumer, không tạo source version mới không cần thiết.

### Bài 2 — Phát hiện lỗi khi câu SQL thiếu tenant

Một kỹ sư muốn:

```sql
-- KHÔNG dùng:
UPDATE dq_fix.source_orders
SET amount_minor = 1250000
WHERE source_record_id = 'O-2048';
```

**Đáp án:** nó có thể sửa cùng ID ở nhiều tenant/source và không kiểm source version. Cần key `(tenant_id,source_system,source_record_id)`, `expected_version`, expected old value, evidence, approval, transaction ledger + outbox. Sau UPDATE kiểm đúng 1 row, nếu không phải rollback.

### Bài 3 — Hai reviewer đồng thời

A duyệt sửa v7→v8. Trước khi B áp plan v7, A đã commit v8. B có thể chạy plan cũ v7→v8 không?

**Đáp án:** Không. B phải thấy `STALE_CORRECTION_PLAN` và kiểm lại v8; nếu cần sửa tiếp thì tạo proposal mới/approval phù hợp. Không ghi đè A bằng last-write-wins.

### Bài 4 — Cùng request bị gửi lại

API timeout sau khi transaction sửa v7→v8 đã commit. Client retry cùng `idempotency_key`.

**Đáp án:** tra correction ledger theo key, kiểm request payload/evidence/version giống; trả `ALREADY_APPLIED` kèm v8, không sửa nguồn sang v9. Nếu cùng key nhưng nội dung khác, trả `IDEMPOTENCY_CONFLICT`.

### Bài 5 — Sự cố dual write

Ứng dụng `UPDATE source` rồi `COMMIT` nhưng chết trước khi gửi HTTP cho consumer.

**Đáp án:** source đúng, consumer không nhận. Dùng outbox/CDC: commit nguồn **và** event record trong cùng database transaction; relay có thể gửi lặp, consumer xử lý idempotent. Không tự khẳng định “exactly once end-to-end” chỉ vì broker có chế độ dedup.

### Bài 6 — Event v9 tới trước v8

Consumer current v7 nhận event v9 rồi v8. Nếu consumer dùng **delta events** hoặc contract strict sequential:

**Đáp án:** v9 cần `GAP_REQUIRES_REPLAY`; lấy v8 hoặc dựng lại từ snapshot/checkpoint trước khi tiếp tục. Không áp v9 rồi áp v8 vì v8 sẽ đưa trạng thái trở lại cũ. Với full-state current projection, có thể cho phép bỏ gap **nếu policy** chứng minh không cần các phiên bản trung gian và đã kiểm đầy đủ.

### Bài 7 — Sự kiện trùng và tính doanh thu

Event correction v8 có `delta=-11.250.000` được broker gửi hai lần. Projection current đã là v8.

**Đáp án:** không cộng delta hai lần. Inbox phải chặn duplicate event ID và idempotency side effect; aggregate có thể được **recompute từ current-state snapshot** hoặc ghi adjustment keyed bởi correction/event ID trong cùng transaction.

### Bài 8 — Phiên bản giống nhưng tiền khác

Source và consumer đều ghi `source_version=8`; source amount 1.250.000, target amount 12.500.000.

**Đáp án:** `PAYLOAD_MISMATCH_SAME_VERSION`, không `MATCH`. Kiểm hash/schema/normalization/consumer writer và sửa projection; không tăng source version chỉ để “đẩy lại” khi source đã đúng.

### Bài 9 — Consumer thiếu callback

Một correction cần 5 consumer, chỉ 3 đã đối soát; 1 đang retry, 1 không gửi checkpoint.

```text
completion_coverage = 3/5 = 60%
```

**Đáp án:** chưa đóng incident end-to-end. Hai consumer không có xác nhận vẫn thuộc mẫu số. Kiểm deadline từng đích; nếu chưa đến hạn, trạng thái có thể là `INSUFFICIENT_DATA/PENDING`, không tự gán `FAIL`. Nếu quá SLA có chứng cứ, rule timeliness liên quan có thể FAIL.

### Bài 10 — Business ledger bất biến

Một hóa đơn/ledger đã khóa kỳ ghi số tiền sai nhưng hệ thống cấm UPDATE lịch sử.

**Đáp án:** dùng quy trình correction/credit note/reversal đã phê duyệt theo nghiệp vụ và nghĩa vụ pháp lý; lưu link tới chứng từ gốc, hiệu lực và audit. Data mart cần restatement/aggregate adjustment có version, không xóa bút toán cũ tùy tiện.

### Bài 11 — Snapshot và CDC

Một job rebuild lấy snapshot tại `offset=1000` nhưng consumer chỉ đọc event từ `offset=1100`.

**Đáp án:** có nguy cơ mất thay đổi ở `1001..1099`. Phải dùng snapshot và CDC consistent position; replay sau offset chốt với dedup/version guards. Reconcile staging trước khi atomically cut over sang projection mới.

### Bài 12 — Source accuracy và completeness

Source và target đều có 950 order IDs và mọi key khớp, nhưng manifest nguồn độc lập kỳ vọng 1.000 IDs.

**Đáp án:** source-target consistency trên 950 keys có thể PASS, nhưng completeness so manifest là **FAIL** nếu kỳ đã chốt và expected đáng tin; không tuyên bố 100% dữ liệu đầy đủ chỉ từ hai bản sao giống nhau.

### Bài 13 — Đánh giá đúng trạng thái chất lượng

| Tình huống | Kết quả/ý nghĩa |
| --- | --- |
| Chứng từ xác nhận source amount sai | `FAIL` accuracy rule của source record. |
| Chứng từ chưa tới, amount trông lạ | `INSUFFICIENT_DATA`; có thể ALERT/QUARANTINE theo policy. |
| Rule order amount áp lên event heartbeat | `NOT_APPLICABLE` có chứng cứ scope. |
| Job kiểm customer reference bị timeout | `execution_status=FAILED/TIMEOUT`; không gán quality FAIL bừa. |
| Source sửa v8 nhưng consumer còn v7 trước hạn | `PENDING_WITHIN_SLA`; chờ/recheck, chưa kết luận vi phạm thời hạn. |
| Consumer còn v7 sau hạn, outbox v8 đã commit và delivery expected đủ | Có thể `FAIL` timeliness/consistency rule theo policy. |
| Correction đã commit nhưng rule accuracy chưa chạy lại | Không tự kết luận `PASS`; cần re-evaluate trên v8. |

### Bài 14 — Java planner

Dùng `CorrectionEventPlanner` để xây test:

1. v7 nhận v8 đúng key/schema → `APPLY_NEXT_VERSION`.
2. v8 nhận lại cùng event ID/hash → `ALREADY_PROCESSED`.
3. v8 nhận event mới cùng version nhưng hash khác → `SAME_VERSION_CONFLICT`.
4. v8 nhận event v7 → `IGNORE_STALE`.
5. v7 nhận v9 → `GAP_REQUIRES_REPLAY`.
6. Projection chưa tồn tại nhưng correction v8 đến → `BOOTSTRAP_REQUIRED`.
7. Event ID giống nhưng nội dung khác → `INBOX_EVENT_CONFLICT`.
8. Tenant của event khác tenant projection → `INVALID_EVENT`.

**Nhớ:** planner trả kế hoạch, không phải kết quả commit. Executor phải kiểm lại version và ghi projection/inbox trong transaction.

### Bài 15 — Phác thảo incident plan

Nguồn Sales có 200 đơn bị sai scale; 180 đã có chứng từ và được sửa, 20 đang review. 150/180 bản sửa đã được mọi consumer cần thiết đối soát.

**Đáp án:**

```text
source_correction_coverage = 180/200 = 90%
reconciled_share_of_corrected = 150/180 ≈ 83,33%
full_completion_share_of_all = 150/200 = 75%
```

Runbook phải ghi 20 U/chờ review, 30 bản sửa chưa hoàn tất downstream, các consumer versions/checkpoints, SLA, owner và kế hoạch recheck. **Không đóng incident chỉ vì 180 dòng nguồn đã đúng.**

## 19. Checklist trước khi xác nhận khắc phục

**Xác định sự thật và phạm vi**

- [ ] Có `source-of-truth`/field owner và nguồn chứng cứ có hiệu lực.
- [ ] Xác định đúng key `tenant + source + record`, grain và source version.
- [ ] Phân biệt lỗi source, transform, projection, reference chưa đủ và business exception.
- [ ] Có scope/impact manifest: records, partitions, consumers, kỳ đã xuất bản.
- [ ] Không dùng anomaly score thay evidence để sửa dữ liệu.

**Thực hiện sửa an toàn**

- [ ] Có correction request, expected version/old value, actor, approver, reason.
- [ ] Transaction nguồn kiểm concurrency, ghi audit + outbox/CDC theo contract.
- [ ] Idempotency key không lặp mutation; collision khác payload bị chặn.
- [ ] Bản raw và lịch sử chứng cứ được bảo toàn theo retention/ACL.
- [ ] Với ledger bất biến, dùng business compensation chứ không sửa/xóa lịch sử không được phép.
- [ ] Có chính sách cho backdated corrections, rekey và tombstone/erasure khi áp dụng.

**Đồng bộ và đối soát**

- [ ] Event schema/version, per-key ordering và source namespace rõ ràng.
- [ ] Consumer có inbox/dedup và version guards; side effects idempotent.
- [ ] Có cách xử lý event cũ, duplicate, missing gap, DLQ và replay.
- [ ] Derived aggregates, search/cache và reports được tính lại đúng scope.
- [ ] Snapshot/CDC start position nhất quán nếu rebuild.
- [ ] Tất cả consumer bắt buộc được so tại checkpoint phù hợp.
- [ ] Manifest và arrival coverage được kiểm; nguồn vắng không biến khỏi mẫu số.
- [ ] DQ rules được chạy lại; source accuracy PASS không mặc định consumer consistency PASS.
- [ ] Có owner/SLA cho pending correction, retry, unknown evidence và failure.
- [ ] Có correction/restatement cho output đã công bố hoặc business action đã phát sinh.

## 20. Ghi nhớ

- **Sửa tại nơi có thẩm quyền, không vá tùy tiện bản sao.** Nếu raw đúng nhưng ETL sai, sửa transform và rebuild; nếu source sai thật, dùng source correction có chứng cứ hoặc sự kiện bù trừ. Không lạm dụng việc sửa dữ liệu để “làm mượt” biểu đồ bất thường.
- **Source mutation, audit và outbox phải thống nhất.** Kiểm expected version/old value; lưu before/after, owner, approval, idempotency key và decision version; commit thay đổi nguồn và thông báo trong cùng transaction khi khả thi.
- **Đồng bộ là bài toán at-least-once với chống lặp, version và checkpoint.** Consumer cần inbox, idempotency, schema validation, per-key ordering hoặc gap recovery phù hợp; bản sửa chưa hoàn tất nếu derived aggregates/cache/report vẫn sai.
- **Đối soát đúng snapshot và expected manifest.** Một consumer tụt version trước SLA khác với mismatch đã xác minh sau SLA; hai bản sao cùng sai không chứng minh accuracy, hai bản sao cùng thiếu không chứng minh completeness.
- **Tách chất lượng với trạng thái vận hành.** Dùng `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` theo từng rule có evidence, tách khỏi `APPLIED/RETRYING/GAP/RECONCILED`; báo coverage và số record còn chưa xử lý.
- Với **DATA_QUALITY**, kết hợp data profiling, quy tắc SQL, Java 17, CDC/outbox, điều tra sai lệch và giám sát pipeline để cải thiện **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** một cách có thể kiểm toán, khôi phục và kiểm chứng end-to-end.
