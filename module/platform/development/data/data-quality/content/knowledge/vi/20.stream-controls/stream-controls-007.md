# Đối chiếu với dữ liệu tham chiếu thay đổi trong quá trình xử lý

> **Chương:** Kiểm soát luồng  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Kiểm soát chất lượng của sự kiện streaming khi danh mục, trạng thái khách hàng, tỷ giá, chính sách hoặc nguồn đối soát thay đổi trong lúc sự kiện đang được xử lý. Người học phân biệt event time, processing time, thời gian hiệu lực và thời gian ghi nhận tham chiếu; xây temporal/as-of join có version, watermark và readiness; phân loại PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE; khắc phục cập nhật CDC lệch thứ tự, sửa hồi tố, replay và cập nhật downstream; thực hành SQL PostgreSQL, Java 17 và giám sát pipeline có bằng chứng.

## 1. Tình huống: cùng một giao dịch nhưng kết quả kiểm thay đổi

Hệ thống `orders` nhận sự kiện bán hàng liên tục. Muốn xác minh khách hàng có thuộc trạng thái cho phép giao dịch tại thời điểm đặt hàng, hệ thống tham chiếu danh mục `customer_status` do bộ phận quản trị khách hàng cập nhật.

Ví dụ, tại tenant `T1`:

| Thời điểm | Dữ liệu phát sinh |
| --- | --- |
| 09:00 | Khách `C-42` đang `ACTIVE` theo registry có hiệu lực. |
| 10:00 | Đơn `O-100` phát sinh, `event_at=10:00`. |
| 10:05 | Registry chuyển `C-42` thành `BLOCKED`, **có hiệu lực từ 10:05**. |
| 10:07 | Đơn `O-100` mới đến stream processor vì network trễ. |
| 10:09 | Một đơn khác `O-101` phát sinh lúc 10:06 nhưng cũng mới đến. |

Nếu processor tra **giá trị mới nhất tại 10:07** cho cả hai đơn, nó sẽ đánh `O-100` không hợp lệ dù tại **10:00** khách còn ACTIVE. Nếu processor chỉ giữ snapshot 09:00, nó có thể bỏ sót `O-101` phát sinh sau 10:05 khi khách đã BLOCKED.

**Đối chiếu chất lượng dữ liệu trong stream phải trả lời rõ: “đúng theo trạng thái tham chiếu nào, có hiệu lực khi nào, được hệ thống biết vào thời điểm nào và đã đủ chứng cứ để kết luận chưa?”**

### 1.1. Tách sự kiện nghiệp vụ và lần xử lý

```text
Order O-100:
  tenant_id            = T1
  source_system        = SALES_A
  order_id             = O-100
  customer_id          = C-42
  event_at             = 2026-12-10 10:00 +07
  ingested_at          = 2026-12-10 10:07 +07

Reference customer C-42:
  ACTIVE valid_from    = 2026-12-10 09:00 +07
  ACTIVE valid_to      = 2026-12-10 10:05 +07
  BLOCKED valid_from   = 2026-12-10 10:05 +07
```

Nếu hợp đồng yêu cầu kiểm **quyền giao dịch tại `event_at`**, `O-100` có thể PASS trạng thái khách hàng; `O-101` tại 10:06 có thể FAIL. Nếu kiểm **quyền thanh toán tại thời điểm authorization thực tế**, business time đúng có thể là `authorization_at` chứ không phải `event_at`. Không tự dùng một trường thời gian cho mọi rule.

### 1.2. Vì sao chỉ JOIN theo mã là chưa đủ?

```sql
-- Anti-pattern cho rule lịch sử theo event time:
SELECT o.order_id, c.customer_status
FROM orders_stream_materialized AS o
LEFT JOIN customer_current AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id;
```

Truy vấn này cho biết `customer_current` **lúc truy vấn**; nó không cho biết trạng thái **khi sự kiện xảy ra**. Nếu rule có ngữ nghĩa lịch sử, kết quả sẽ thay đổi theo lần truy vấn ngay cả khi sự kiện không đổi. `orders_stream_materialized` và `customer_current` ở đây chỉ là tên minh họa; các bảng thực hành được định nghĩa ở phần sau.

### 1.3. Sáu chiều DQ liên quan

- **Đầy đủ:** nguồn tham chiếu và các partitions/key-ranges có được cập nhật đủ tới mốc cần kiểm không?
- **Hợp lệ:** mã khách, miền trạng thái và effective-date có tuân contract không?
- **Chính xác:** trạng thái có khớp nguồn có thẩm quyền, đúng thời điểm và scope không?
- **Nhất quán:** stream, reference CDC, materialized state và output có dùng cùng version/ý nghĩa không?
- **Duy nhất:** một logical reference key/timestamp có nhiều bản cập nhật xung đột do replay hay dữ liệu lỗi không?
- **Kịp thời:** reference CDC và quyết định chất lượng có tới trước hạn SLA, đặc biệt khi có sự kiện muộn không?

Một mã khách hàng `C-42` hợp lệ về format **chưa chứng minh** khách được giao dịch; một source event tới đúng thời gian cũng **chưa chứng minh** bảng tham chiếu đã chốt.

## 2. Xác định chính xác “tham chiếu thay đổi” là gì

### 2.1. Những loại tham chiếu phổ biến

| Dữ liệu tham chiếu | Loại thay đổi | Rule chất lượng có thể cần |
| --- | --- | --- |
| Trạng thái khách hàng | ACTIVE → BLOCKED với hiệu lực T | Giao dịch có hợp lệ tại thời điểm ủy quyền? |
| Danh mục mã sản phẩm | Mã được thêm, ngừng sử dụng, đổi nhóm | Mã có nằm trong tập được phép theo ngày bán? |
| Tỷ giá hối đoái | Rate thay đổi theo ngày, cặp tiền, loại rate | Phép đổi tiền có dùng đúng cặp/ngày/version? |
| Chính sách VAT/tax | Rule có hiệu lực theo vùng và thời điểm | Số thuế có đúng chính sách lúc lập chứng từ? |
| Mapping entity/MDM | Merge/split customer, sửa alias | Sự kiện được gắn đúng entity tại thời điểm áp dụng? |
| Hạn mức giao dịch | Thay đổi liên tục, có source sequence | Ngưỡng được áp theo lúc nào và với snapshot nào? |
| Danh sách cấm/allow list | Bổ sung/xóa, có yêu cầu thời gian phản ứng | Kiểm theo event time, authorization time hay current time? |
| Lịch giao hàng/holiday | Bản lịch sửa cho kỳ tương lai hoặc hồi tố | Timeliness SLA có dùng calendar version phù hợp? |

**Không phải tất cả reference đều có cùng temporal semantics.** Rule “khách ACTIVE lúc đặt đơn” khác rule “tại lúc thực hiện payout khách vẫn được phép nhận tiền”. Chính sách phải chọn đúng business time trước khi chọn JOIN.

### 2.2. Các mô hình thời gian

| Loại thời gian | Ví dụ | Câu hỏi nó trả lời |
| --- | --- | --- |
| `event_at` | 10:00 | Sự kiện xảy ra khi nào theo nguồn? |
| `processing_at` | 10:07 | Processor thực sự xử lý lúc nào? |
| `ingested_at` | 10:07 | Message tới hệ ingest khi nào? |
| `valid_from` / `valid_to` | 10:05 → 11:30 | Giá trị reference có hiệu lực nghiệp vụ ở khoảng nào? |
| `reference_recorded_at` | 10:08 | Khi nào hệ có thẩm quyền ghi nhận bản thay đổi? |
| `reference_cdc_seen_at` | 10:09 | Khi nào processor nhận bản thay đổi từ CDC? |
| `evaluated_at` | 10:10 | Khi nào phép DQ đưa ra kết luận? |
| `decision_published_at` | 10:11 | Khi nào downstream nhìn thấy quyết định? |

**Không lấy processing time làm event time mặc định** để né xử lý late events. Cũng không dùng `reference_recorded_at` thay `valid_from` khi bản sửa được ghi muộn nhưng hiệu lực từ trước.

### 2.3. Hai câu hỏi không tương đương: historical truth và known-at-the-time

**Câu A — “Giá trị theo hiệu lực nghiệp vụ là gì?”** Ở event time 10:00, dùng phiên bản reference có `valid_from <= 10:00 < valid_to`.

**Câu B — “Lúc processor quyết định, nó đã biết điều gì?”** Tại `recorded_cutoff=10:07`, chỉ dùng những reference versions **đã ghi nhận/được snapshot xác minh tới mốc đó**.

Nếu registry lúc 11:00 gửi **correction hồi tố** rằng `C-42` thực ra đã BLOCKED từ 09:30, câu A theo sự thật hiện được xác minh có thể đổi, còn câu B giải thích tại sao hệ đã quyết định PASS lúc 10:07. Cần cả hai để audit và sửa downstream. Đây là ý tưởng **bitemporal**: business-valid time và system/recorded time.

### 2.4. Định nghĩa rule trước khi code

Một rule kiểm trạng thái khách hàng nên nêu:

```yaml
rule_id: CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME
rule_version: "v3"
subject_key: ["tenant_id", "source_system", "order_id"]
reference_key: ["tenant_id", "customer_id"]
reference_source: "CUSTOMER_REGISTRY"
time_basis: "event_at"
reference_interval: "[valid_from, valid_to)"
allowed_statuses: ["ACTIVE"]
required_reference_readiness: true
on_missing_reference_before_ready: "INSUFFICIENT_DATA"
on_no_valid_reference_after_verified_ready: "FAIL"
on_overlapping_valid_versions: "INSUFFICIENT_DATA_AND_ALERT"
on_reference_retroactive_correction: "RE_EVALUATE_AND_RETRACT"
```

Đây là **policy minh họa**, không phải một chuẩn bắt buộc. Không dùng rule này để quyết định authorization tài chính nếu hợp đồng quy định kiểm theo `authorization_at` hoặc trạng thái **current** với biện pháp chặn tức thời; những hệ high-risk cần gate và nghiệp vụ riêng.

## 3. Khóa, namespace và grain của tham chiếu

### 3.1. Join key đúng ngữ cảnh

Trạng thái `C-42` ở tenant T1 có thể khác C-42 ở tenant T2. Khóa tham chiếu cơ bản:

```text
(tenant_id, customer_id, valid_from, reference_version)
```

Khóa business lookup cho một event:

```text
tenant_id = event.tenant_id
customer_id = event.customer_id
valid_from <= business_as_of < valid_to
reference_snapshot/cutoff = verified evaluation context
```

Với tỷ giá, khóa còn cần `base_currency + quote_currency + rate_type + market/source + valid_date`. Với mã sản phẩm, có thể cần `catalog_id + locale/channel`. Không tham chiếu chỉ bằng tên hiển thị hoặc một trường ID mà source tái sử dụng nhiều namespace.

### 3.2. Current state, version history và CDC log không cùng grain

- `customer_current`: một dòng mỗi customer namespace, phục vụ latest-state queries.
- `customer_history`: nhiều **khoảng hiệu lực** cho một customer, mỗi khoảng chứa một business state.
- `customer_cdc`: nhiều sự kiện sửa đổi/delivery, có thể trùng do broker retry hoặc có corrections hồi tố.

Rule temporal join trên lịch sử không được chạy `UNIQUE(customer_id)` rồi xóa các trạng thái khác nhau: **nhiều phiên bản lịch sử hợp lệ không phải duplicate**. Ngược lại, hai phiên bản cùng tenant/customer, cùng khoảng thời gian và cùng snapshot nhưng status mâu thuẫn là **ambiguity** cần phát hiện.

### 3.3. Chiến lược phiên bản reference

Tối thiểu một reference change event nên có:

```json
{
  "change_event_id": "ref-cdc-000042",
  "reference_source": "CUSTOMER_REGISTRY",
  "tenant_id": "T1",
  "customer_id": "C-42",
  "source_sequence": 42,
  "reference_version": "v12",
  "status": "BLOCKED",
  "valid_from": "2026-12-10T10:05:00+07:00",
  "valid_to": null,
  "recorded_at": "2026-12-10T10:08:00+07:00",
  "schema_version": "customer-status-v3"
}
```

**`source_sequence` chỉ có nghĩa tăng đơn điệu trong namespace mà producer cam kết.** Nếu consumer nhận changes từ nhiều shards/sources, không so các sequence tùy ý như một chuỗi toàn cục. `valid_to=null` có thể nghĩa “còn hiệu lực đến vô hạn” trong policy; không được suy là missing-data lỗi nếu contract cho phép.

## 4. Kiểu JOIN và hệ quả về chất lượng dữ liệu

### 4.1. Lookup theo giá trị mới nhất

```text
event arrives -> query latest reference state -> evaluate
```

Ưu điểm: đơn giản, có thể phù hợp kiểm quyền **ngay tại thời điểm quyết định**. Nhược điểm: replay cùng một event lúc khác có thể cho kết quả khác; audit khó tái tạo nếu không lưu `reference_version`. **Không dùng latest-state join cho rule yêu cầu business as-of mà không có giải thích.**

### 4.2. As-of/temporal join theo business time

```text
event.business_as_of = 10:00
reference ACTIVE    = [09:00, 10:05)
reference BLOCKED   = [10:05, +infinity)
=> event matches ACTIVE
```

Yêu cầu lịch sử các phiên bản/interval đủ và không mâu thuẫn. Nếu source gởi reference change 10:05 đến trễ sau khi event đã được kiểm, hệ thống cần **retrospective correction/re-evaluation** theo policy.

### 4.3. Snapshot-consistent lookup

Processor dùng `reference_snapshot_id=S12` bất biến cho một run/window/checkpoint. Ưu điểm là tái lập quyết định, hiệu năng ổn định. Nhược điểm là dữ liệu **mới hơn snapshot** có thể chưa được áp; phải biết time coverage của S12, cơ chế chuyển snapshot và xử lý reference updates ảnh hưởng event đã xem.

### 4.4. Temporal table join / stream-table join / stream-stream join

| Mô hình | Chọn version | Cẩn trọng |
| --- | --- | --- |
| Latest-state stream→table | Trạng thái table tại thời điểm xử lý | Không phù hợp historic as-of nếu ref đổi. |
| Event-time temporal join | Version có hiệu lực hoặc version được hệ stream lưu theo event-time semantics | Yêu cầu lịch sử và watermark/correct ordering; kiểm docs engine. |
| Interval join hai streams | Events/reference changes theo cửa sổ/event-time và state | Không tự tương đương SCD2/history lookup; cần dựng effective intervals. |
| Versioned snapshot lookup | Reference snapshot pinned trước khi evaluate | Snapshot phải chốt, đầy đủ và có provenance. |

Đừng mặc định mọi engine có cùng cách thực thi. Ví dụ `Kafka Streams KTable` thông thường phản ánh **latest update theo thứ tự xử lý trong topology**, không tự là point-in-time historic lookup. Tính năng `Flink SQL temporal join` phụ thuộc phiên bản/connector, event-time attributes, versioned table và watermarks; phải kiểm API/runtime tương ứng trước khi triển khai. SQL PostgreSQL trong bài là mô hình **kiểm chứng temporal semantics**, không thay cho việc cấu hình streaming engine.

## 5. Bốn kết quả DQ và tình huống “tham chiếu chưa đến”

### 5.1. Kết quả chất lượng của một phép đối chiếu

| Outcome | Khi nào? | Ví dụ |
| --- | --- | --- |
| `PASS` | Có đúng một reference version thích hợp, reference đủ, rule cho phép trạng thái. | `O-100` tại 10:00 khớp ACTIVE. |
| `FAIL` | Có evidence tin dùng xác minh vi phạm sau khi reference scope đã đủ. | `O-101` tại 10:06 khớp BLOCKED, rule cấm giao dịch. |
| `INSUFFICIENT_DATA` | Chưa đủ reference readiness, version conflict, source watermark hoặc ngữ nghĩa hiệu lực để quyết định. | CDC tham chiếu còn thiếu đoạn 10:00–10:10. |
| `NOT_APPLICABLE` | Rule không có nghĩa cho loại sự kiện/scope và đã có chứng cứ applicability. | `HEARTBEAT` không phải đơn đặt hàng. |

**MISSING_RESULT** là trạng thái tầng thu thập khi một phép kiểm **đáng lẽ chạy** nhưng không có kết quả tin dùng (job timeout, không ghi output). Không lẫn với `INSUFFICIENT_DATA`: U là một kết quả đã được rule engine xác định và giải thích lý do thiếu bằng chứng.

### 5.2. Missing reference row chưa chắc là FAIL

Một `LEFT JOIN` trả `NULL` có thể do:

1. Khách hàng thực sự không có trong registry dù snapshot đã đầy đủ → `FAIL` referential integrity.
2. Registry CDC chưa tới key-range/snapshot cần thiết → `INSUFFICIENT_DATA`.
3. Event `customer_id` đang `NULL`, contract bắt buộc → có thể `FAIL` completeness, không kết luận reference absent.
4. Rule thực sự không áp dụng cho event type đã được xác minh → `NOT_APPLICABLE`.
5. Một trạng thái hợp lệ nằm trong shard/tenant khác, join key bị thiếu → lỗi thiết kế rule, không tự coi khách hàng không tồn tại.
6. Reference interval có gap do bug/correction → cần kiểm reference completeness/temporal validity, có thể U cho đến khi reference được chứng minh hoàn chỉnh.

### 5.3. Readiness phải được chứng minh độc lập

Một partition reference cần ít nhất:

- `reference_source + tenant/key-range` thuộc phạm vi đánh giá.
- Thông tin **snapshot/CDC checkpoint** và source sequence đã áp dụng.
- `reference_watermark` hay một hình thức completeness proof phù hợp.
- Chứng cứ nguồn tham chiếu có thẩm quyền đã chốt dữ liệu cho khoảng cần kiểm.
- `reference_schema_version`, hiệu lực và quyền tin dùng.

**MAX(reference.updated_at)** không chứng minh mọi customer/key-range đều đầy đủ: một khách hàng mới cập nhật có thể che hàng nghìn khách khác bị mất CDC. Watermark tự nó cũng chỉ đáng tin theo **cam kết của producer/connector** và chính sách late corrections; cần manifest, expected CDC offsets/key coverage hoặc reconciliation tương ứng.

### 5.4. Trường hợp có nhiều phiên bản cùng khớp

Nếu hai records của `C-42` cùng hiệu lực tại 10:00 mà trạng thái khác nhau, chọn `ORDER BY updated_at DESC LIMIT 1` có thể che lỗi. Nên:

1. Phát hiện overlap/inconsistent reference intervals.
2. Phân loại reference integrity FAIL trên tập tham chiếu.
3. Đặt event-level lookup thành `INSUFFICIENT_DATA` hoặc hold theo policy cho tới khi nguồn sửa.
4. Không tự merge/remove lịch sử có giá trị pháp lý.

**Tham chiếu mâu thuẫn không biến event thành dữ liệu sai chắc chắn.** Cần phân biệt data-plane truth với chất lượng của chính lookup service.

## 6. Event-time, watermark và điều kiện kết luận an toàn

### 6.1. Watermark không phải “đồng hồ đã tới”

Trong xử lý stream theo event time, watermark biểu thị tiến độ mà một nguồn/engine **dự kiến** các sự kiện có event timestamp nhỏ hơn ngưỡng đã phần lớn đến. Ý nghĩa chặt chẽ phụ thuộc connector, partition, cơ chế truyền và chính sách late events. Watermark không phải bảo đảm tuyệt đối rằng không bao giờ có sửa hồi tố; một CDC source vẫn có thể phát correction cho ngày cũ.

Hai tiến độ độc lập cần theo dõi:

```text
W_order      = watermark của luồng order events
W_reference  = watermark/verified-coverage của reference changes

order event_at = 10:00
W_order       = 10:15
W_reference   = 09:55
=> order stream đã tiến, reference chưa chứng minh đủ tới 10:00.
```

Nếu chỉ dựa `W_order` mà kết luận khách không tồn tại, hệ thống tạo **false referential FAIL**. Cần kiểm readiness tham chiếu đúng key-range và business time trước khi đưa quyết định cuối.

### 6.2. Khi nào có thể dùng reference watermark?

Một rule có thể yêu cầu:

```text
reference_source = CUSTOMER_REGISTRY
tenant_id = T1
required_business_time = 2026-12-10T10:00+07:00
verified_reference_coverage_until >= required_business_time
reference_key_range_is_complete = true
reference_schema_is_compatible = true
```

Điều này **chỉ đủ theo contract của nguồn**: reference producer phải thực sự chứng nhận các changes có hiệu lực trước cutoff đã được truyền và kiểm. Nếu producer cho phép sửa hồi tố **sau cutoff**, còn cần chính sách correction/retraction để xử lý kết quả trước đó.

### 6.3. Hai cửa sổ trễ khác nhau

| Loại trễ | Ví dụ | Cách ứng phó |
| --- | --- | --- |
| **Event lateness** | Order 10:00 chỉ đến 10:07 | Tra theo 10:00; có thể vượt event watermark và vào late-data path. |
| **Reference update lateness** | BLOCKED hiệu lực 10:05 nhưng CDC đến 10:12 | Buffer/hold events bị ảnh hưởng hoặc provisional result có correction plan. |
| **Retroactive reference correction** | 11:00 registry sửa BLOCKED hiệu lực từ 09:30 | Re-evaluate các event lịch sử trong impact range; retract/upsert. |
| **Reprocessing lateness** | Replay một order cũ vào ngày hôm sau | Giữ event-time semantics, pinned version/cutoff và provenance. |
| **Consumer lateness** | Output đã update nhưng mart chưa áp correction | Theo dõi applied checkpoint và SLA riêng, không sửa event source đang đúng. |

Một `allowed_lateness=15m` là **ngưỡng policy**, không có nghĩa mọi tham chiếu chắc chắn hoàn chỉnh sau 15 phút. Cần đo distribution lag, cam kết nguồn và cảnh báo vượt ngưỡng.

### 6.4. Join buffer và pending state

Khi order 10:00 đến nhưng reference coverage mới 09:55, một lựa chọn an toàn là ghi:

```text
evaluation_state    = PENDING_REFERENCE
quality_outcome     = INSUFFICIENT_DATA
reason_code         = REFERENCE_COVERAGE_BEHIND_EVENT_TIME
required_ref_time   = 10:00
reference_watermark = 09:55
retry_after         = reference-ready-trigger
```

Sự kiện có thể được giữ trong **durable pending store** gắn key, event ID, event timestamp, source version và deadline. Không chỉ buffer trong RAM rồi mất khi restart. Khi readiness được chứng minh, scheduler đánh giá lại theo **cùng event payload** và một **reference snapshot/version được định danh**, ghi transition có audit.

### 6.5. Chưa sẵn sàng ≠ dữ liệu FAIL; quá hạn vẫn có thể tạo vi phạm SLA

Nếu hết thời gian chờ mà reference chưa tới:

- Rule business accuracy/referential integrity vẫn có thể `INSUFFICIENT_DATA`.
- Rule **reference delivery timeliness** có thể `FAIL` khi đã vượt SLA và đủ bằng chứng mốc đến hạn.
- Publish gate theo risk policy có thể **HOLD/BLOCK** output.
- Escalate owner nguồn tham chiếu, không tự điền trạng thái mặc định `ACTIVE` hoặc `NOT_APPLICABLE`.

Đừng gộp “hết timeout chờ” thành “reference key không tồn tại”; chúng là hai sự kiện khác nhau.

### 6.6. Quy tắc chốt quyết định

Một decision có thể là **provisional** khi thiếu reference hoặc còn correction horizon. Nếu downstream chấp nhận cập nhật bù:

```text
PROVISIONAL -> FINAL_AS_OF_CUTOFF -> REVISED_BY_CORRECTION
```

Nếu downstream không có khả năng retract hay sửa, phải chờ đủ reference/finality hoặc yêu cầu manual approval. Không gửi một kết luận “chắc chắn hợp lệ” vào hệ thống gây **side effect không thể đảo** khi policy còn cho phép reference hồi tố mà không có đường compensation.

## 7. CDC tham chiếu: mất thứ tự, trùng, gap và conflict

### 7.1. Cần nhận biết “thay đổi” theo source, không theo thứ tự network

Một luồng CDC có thể chứa:

```text
ref event E12: customer C-42, seq=12, valid_from=10:05 BLOCKED
ref event E11: customer C-42, seq=11, valid_from=09:00 ACTIVE
```

Broker có thể giao E12 trước E11 nếu thay partition, replay hoặc kịch bản khôi phục. Không lấy “message đến sau” làm version mới hơn. Dùng **source sequence/transaction position** được producer cam kết trong đúng namespace, xử lý snapshot bootstrap, gap và duplicate.

### 7.2. Source sequence và valid_from có thể không cùng thứ tự

Một correction mới với `source_sequence=20` có thể sửa dữ liệu **có hiệu lực từ ngày trước**. Ngược lại, hai thay đổi được ghi theo sequence 20, 21 có thể có `valid_from` không tăng. Vì vậy:

- `source_sequence` dùng để áp **đúng lịch sử ghi nhận/CDC**.
- `valid_from/valid_to` dùng để xác định **trạng thái nghiệp vụ theo thời gian**.
- `recorded_at/recorded_cutoff` dùng để giải thích **lúc đó biết điều gì**.

Không sắp xếp lịch sử tham chiếu chỉ theo `valid_from` rồi giả vờ đó cũng là thứ tự event delivery.

### 7.3. Dedup CDC nhưng không mất những thay đổi hợp lệ

Một consumer reference nên có:

- `change_event_id` hoặc `(source_partition,source_offset)` cho inbox idempotency.
- `reference_key` đầy đủ tenant/namespace.
- `source_sequence`, `schema_version` và canonical payload hash.
- Bằng chứng snapshot bootstrap và last-applied offset.
- Trạng thái `PENDING_GAP` cho sequence vượt mong đợi.

| Trường hợp | Xử lý |
| --- | --- |
| Nhận lại cùng `change_event_id`, payload giống | Idempotent duplicate; không áp hai lần. |
| Cùng `change_event_id` nhưng payload khác | Conflict, quarantine/alert; không tự chọn bản sau. |
| Seq nhỏ hơn checkpoint đã xác minh | Stale delivery; không lùi state, vẫn có thể lưu audit. |
| Seq = expected next | Apply update, ghi inbox/checkpoint atomic. |
| Seq lớn hơn expected next | Gap; replay từ log/snapshot, không bỏ đoạn chưa nhận. |
| Seq hợp lệ nhưng các intervals chồng nhau mâu thuẫn | Reference DQ FAIL/ambiguity; không quyết định event tùy tiện. |

Source sequence có thể chỉ tăng theo **partition** chứ không theo customer. Nếu vậy checkpoint/gap detection phải dùng `source_partition + offset`; không yêu cầu mỗi customer có dãy 1,2,3 liên tiếp khi không được producer cam kết.

### 7.4. Bootstrap snapshot cùng CDC checkpoint

Khi state reference bị mất:

1. Chụp snapshot lịch sử/reference table tại một **consistent CDC position S**.
2. Load snapshot vào staging được version hóa, kiểm số lượng key và validity intervals.
3. Bắt đầu áp CDC từ **sau S** (hoặc từ S với dedup theo contract).
4. Đối soát reference manifest, key ranges và source positions.
5. Chuyển active reference snapshot bằng CAS/epoch hoặc atomic namespace switch.
6. Đánh giá lại những events đang pending và những decisions chịu corrections.

Nếu snapshot lấy ở offset 1000 nhưng replay bắt đầu từ 1100, có thể **mất các thay đổi 1001–1099**. Nếu replay từ trước S mà không idempotent, các updates có thể bị áp hai lần. Timestamp `ingested_at` của hệ tiêu thụ không phải substitute tin cậy cho CDC position.

### 7.5. Delete/tombstone và khoảng không có reference

Một `DELETE` của reference có thể là:

- Customer thật sự bị xóa và rule sẽ không còn reference có hiệu lực.
- Record soft-deleted nhưng lịch sử cần giữ để kiểm các orders trước đó.
- Tombstone compaction của log, không tự đồng nghĩa “khách chưa bao giờ tồn tại”.
- Yêu cầu erasure về quyền riêng tư, phải áp retention/projection policy.

Không xóa lịch sử `customer_history` cần cho as-of join chỉ vì `customer_current` nhận tombstone; cân nhắc hợp đồng lưu trữ, quyền truy cập và luật áp dụng. Nếu không thể giữ dữ liệu cá nhân, cần cơ chế proof/reference surrogate phù hợp thay vì phục hồi dữ liệu đã bị xóa trái chính sách.

## 8. Cập nhật hồi tố: phải đánh giá lại những sự kiện nào?

### 8.1. Reference correction có thể thay kết luận đã công bố

Giả sử tại 10:07, registry snapshot `R10` cho biết:

```text
C-42 ACTIVE effective [09:00, 10:05)
C-42 BLOCKED effective [10:05, +infinity)
O-100 event_at=10:00 -> PASS (as-of R10)
```

Đến 11:00, owner phát hiện thông tin trước đó sai: `BLOCKED` thực tế **có hiệu lực từ 09:30**. Một reference snapshot mới `R11` thay lịch sử:

```text
C-42 ACTIVE effective [09:00, 09:30)
C-42 BLOCKED effective [09:30, +infinity)
O-100 event_at=10:00 -> FAIL (as-of R11)
```

Đây không phải lý do **xóa** PASS cũ: PASS theo R10 giải thích quyết định ở 10:07, còn FAIL theo R11 là quyết định được xác minh mới. Lưu cả hai cùng `rule_version`, `reference_snapshot_id`, `decision_version` và `reason_code`.

### 8.2. Tính impact interval từ vùng thay đổi

Để biết event nào cần đánh giá lại, xác định **khoảng thời gian mà kết quả lookup có thể khác nhau** giữa hai bản reference. Với ví dụ trên là:

```text
Reference key: (T1, C-42)
Old status boundary: 10:05
New status boundary: 09:30
Impact interval: [09:30, 10:05)
```

Re-evaluate các events có `tenant_id=T1`, `customer_id=C-42`, `event_at ∈ [09:30,10:05)`. Nếu reference sửa tiền tố/suffix khác, impact interval có thể là hợp/hợp nhất các khoảng; không mặc định chỉ “những event đến trong 15 phút vừa qua”.

Một correction có thể thay **giá trị của toàn bộ khoảng** mà không thay endpoints (ví dụ đổi status của [09:00,10:05)); khi đó impact interval là **toàn khoảng đó**, không chỉ chênh lệch ranh giới.

### 8.3. Chiến lược re-evaluate

1. Ghi reference correction có `old_snapshot, new_snapshot, valid_time_affected_range`.
2. Tra `event index` theo reference key và business time để lấy affected event IDs.
3. Chạy lại rule trên **cùng immutable event payload** cùng chính sách hoặc policy mới đã được duyệt.
4. Sinh `decision_version` mới; so trước/sau để biết event đổi `PASS→FAIL`, `FAIL→PASS`, vẫn như cũ hay U.
5. Phát **revision/upsert/retraction** tới những consumer hỗ trợ; cập nhật aggregates idempotent.
6. Reconcile required consumers theo checkpoint/version và xử lý sự kiện nghiệp vụ không thể đảo.
7. Giám sát backlog, re-evaluation coverage, SLA và các case U/FAIL còn mở.

**Không thể luôn “thu hồi giao dịch” chỉ bằng data retraction**: một order đã giao, thanh toán đã chạy hoặc thông báo đã gửi cần quy trình nghiệp vụ/compensation có owner. Chất lượng dữ liệu và hiệu ứng thực tế là hai tầng khác nhau.

### 8.4. Upsert, retract và append-only audit

Một mô hình output có thể có:

```json
{
  "event_id": "O-100",
  "dq_rule_id": "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME",
  "decision_version": 2,
  "previous_decision_version": 1,
  "quality_outcome": "FAIL",
  "reference_snapshot_id": "R11",
  "evaluated_as_of": "2026-12-10T10:00:00+07:00",
  "revision_reason": "RETROACTIVE_REFERENCE_CORRECTION"
}
```

Một **current decision projection** có thể UPSERT theo `(tenant, source, event_id, rule_id)` và `decision_version` tăng; một **decision history** append-only giữ cả version 1 và 2. Event phát ra có `decision_event_id` để consumer dedup. Không đếm quyết định v1 và v2 như **hai đơn hàng** khác nhau.

### 8.5. Nếu cửa sổ lưu state đã hết

Một reference correction hồi tố 90 ngày có thể vượt stream state retention 7 ngày. Không được im lặng bỏ correction rồi khẳng định chất lượng cuối cùng. Cần:

- Tìm dữ liệu event lịch sử trong immutable source/archive theo retention có quyền.
- Tạo **backfill/reconciliation plan** theo affected keys/time, versioned reference.
- Rebuild các output phụ thuộc (daily, rolling, monthly, features).
- Đối soát counts và consumer checkpoints, chốt audit.
- Nếu không thể tái tạo vì dữ liệu đã bị xóa hợp lệ, ghi **không đủ khả năng kiểm chứng**, scope/rủi ro và business policy; không bịa PASS.

## 9. Thiết kế pipeline kiểm reference động có thể khôi phục

### 9.1. Kiến trúc khuyến nghị

```mermaid
flowchart TD
    A["Orders/event stream"] --> E["Event validator + stable identity"]
    B["Reference authoritative source"] --> C["Snapshot + CDC + version validation"]
    C --> D["Versioned temporal reference state"]
    D --> F["Event-time as-of lookup"]
    E --> F
    B --> G["Reference completeness manifest / coverage"]
    G --> H{"Reference ready for event as-of?"}
    F --> H
    H -->|No/ambiguous| I["U + durable pending store + owner/recheck"]
    H -->|Yes| J["DQ PASS/FAIL/N/A with evidence"]
    I --> K["Retry when ref snapshot/cutoff advances"]
    K --> F
    J --> L["Versioned decision ledger + outbox"]
    L --> M["Idempotent consumer projections"]
    C --> N["Retroactive reference change detector"]
    N --> O["Impact range + event index + re-evaluate"]
    O --> F
    M --> P["Consumer/version reconciliation + SLA"]
```

Mỗi mũi tên là một **điều kiện dữ liệu** cần đo: nhận reference message không chứng minh state đã commit; sinh decision không chứng minh consumer đã áp; consumer ACK không chứng minh aggregate/payload đã khớp.

### 9.2. State tối thiểu cho event pending

```yaml
evaluation_key:
  tenant_id: "T1"
  source_system: "SALES_A"
  event_id: "O-100"
  rule_id: "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME"
event_at: "2026-12-10T10:00:00+07:00"
event_payload_ref: "immutable-orders-event-100-v1"
required_reference_key: "T1:C-42"
required_reference_as_of: "2026-12-10T10:00:00+07:00"
reference_snapshot_attempted: "R10"
reference_coverage_until: "2026-12-10T09:55:00+07:00"
quality_outcome: "INSUFFICIENT_DATA"
reason_code: "REFERENCE_NOT_READY"
retry_trigger: "REFERENCE_COVERAGE_ADVANCED"
business_deadline: "2026-12-10T10:15:00+07:00"
attempt_count: 1
```

Lưu **stable event key** và reference scope để retry không tạo một logical order mới. Khi reference đổi, không cần nhân bản toàn bộ payload nhạy cảm vào pending store nếu có durable reference/permission; ghi `event_payload_ref` bảo vệ theo ACL và retention.

### 9.3. Ba hình thức output với semantics khác nhau

| Output | Ví dụ | Quy tắc cần ghi |
| --- | --- | --- |
| **Provisional status** | U vì reference chưa chốt | Không hiển thị là PASS; tiêu chí hold/release rõ. |
| **Current verified decision** | PASS/FAIL được duyệt theo R11 | Upsert với decision version, idempotency. |
| **Append-only decision history** | R10 PASS → R11 FAIL | Không xóa lịch sử, ghi lineage/actor/snapshot. |

Đừng dùng `INSERT` append mọi bản đánh giá vào “current results” rồi tính `COUNT(*)`: một order sẽ bị đếm nhiều lần vì retry/correction. Khi tính tỷ lệ lỗi, phải lấy **một authoritative decision version mỗi event+rule** theo phạm vi.

### 9.4. Retention và quyền sửa tham chiếu

Nếu một nguồn tham chiếu chỉ cung cấp `current state` nhưng không lịch sử và không cho pin snapshot, **không thể tái lập as-of join lịch sử chỉ bằng lookup API hiện tại**. Có thể:

- Yêu cầu owner phát lịch sử CDC và effective dates.
- Chụp các snapshots bất biến đủ thường xuyên, với known limitations.
- Giới hạn rule thành latest-at-processing-time và **ghi rõ semantics**, không giả vờ đó là as-of.
- Chỉ đánh U khi yêu cầu as-of nhưng evidence lịch sử không tồn tại; không tự dự đoán quá khứ từ trạng thái hiện tại.

Snapshot retention phải cân bằng audit, backfill horizon và chính sách quyền riêng tư/pháp lý; không lưu PII vô hạn chỉ vì muốn replay.

## 10. PostgreSQL: mô hình sự kiện và lịch sử tham chiếu có version

Các ví dụ SQL dùng **PostgreSQL** với schema riêng `dq_stream`, giả định policy: mỗi event `ORDER_CREATED` được kiểm trạng thái khách tại `event_at` trên **một reference snapshot đã chốt**, còn event không phải order có thể N/A. Lược đồ sau mang tính thực hành độc lập, không yêu cầu streaming framework cụ thể. Dấu `:snapshot_id`, `:tenant_id`, `:rule_version` là **bind parameters** do ứng dụng cung cấp; không copy chạy nguyên xi trong psql khi chưa thay thế.

### 10.1. Sự kiện nguồn với identity ổn định

```sql
CREATE SCHEMA IF NOT EXISTS dq_stream;

CREATE TABLE dq_stream.order_events (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL CHECK (event_version >= 1),
    event_type text,
    customer_id text,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    source_sequence bigint,
    PRIMARY KEY (
        tenant_id, source_system, event_id, event_version
    )
);
```

Một logical event có thể có nhiều `event_version` nếu producer **định nghĩa correction of event payload**. Broker retry **cùng event_version** không được tạo một logical event mới. `payload_hash` chỉ có ích khi có canonicalization và schema version; lưu thêm hash algorithm/schema version ở production.

### 10.2. Chứng cứ về snapshot tham chiếu đã được chốt

```sql
CREATE TABLE dq_stream.reference_snapshots (
    snapshot_id text NOT NULL,
    reference_source text NOT NULL,
    tenant_id text NOT NULL,
    source_checkpoint text NOT NULL,
    complete_through timestamptz,
    full_keyspace_verified boolean NOT NULL DEFAULT false,
    history_intervals_verified boolean NOT NULL DEFAULT false,
    snapshot_sealed boolean NOT NULL DEFAULT false,
    schema_version text NOT NULL,
    recorded_cutoff timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (snapshot_id, tenant_id)
);
```

Ở ví dụ, `full_keyspace_verified` nghĩa là **mọi customer key trong tenant** được registry bao phủ; với dataset lớn phải chia theo source/shard/key-range và lưu readiness theo **phạm vi hẹp tương ứng**. Không đặt boolean true từ `MAX(updated_at)`. `complete_through` cho biết độ bao phủ thời gian **được xác minh**, không phải thời điểm máy tính hiện tại; correction hồi tố về sau vẫn có thể sinh một **snapshot mới**.

### 10.3. SCD2 intervals bên trong một snapshot bất biến

```sql
CREATE TABLE dq_stream.customer_status_history (
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    reference_row_version text NOT NULL,
    customer_status text NOT NULL CHECK (
        customer_status IN (
            'ACTIVE','BLOCKED','SUSPENDED','CLOSED'
        )
    ),
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    reference_recorded_at timestamptz NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        snapshot_id, tenant_id, customer_id,
        reference_row_version
    ),
    FOREIGN KEY (snapshot_id, tenant_id)
        REFERENCES dq_stream.reference_snapshots(
            snapshot_id, tenant_id
        ),
    CHECK (
        valid_to IS NULL OR valid_to > valid_from
    )
);

CREATE INDEX ref_customer_interval_lookup
ON dq_stream.customer_status_history (
    snapshot_id, tenant_id, customer_id, valid_from
);
```

Mỗi snapshot lưu **lịch sử hiệu lực được biết/duyệt tại recorded cutoff của snapshot**; snapshot cũ không được UPDATE khi correction hồi tố xuất hiện. Nguồn có thể cung cấp bitemporal records với `system_from/system_to`, nhưng cách đóng gói immutable snapshot ở đây cũng cho phép truy vấn “lúc đó đã biết gì” bằng `snapshot_id`. Đây không phải lược đồ bitemporal đầy đủ cho mọi production use case.

### 10.4. Tạo dữ liệu thực hành

```sql
INSERT INTO dq_stream.reference_snapshots (
    snapshot_id, reference_source, tenant_id,
    source_checkpoint, complete_through,
    full_keyspace_verified, history_intervals_verified,
    snapshot_sealed, schema_version, recorded_cutoff
) VALUES
(
    'R10','CUSTOMER_REGISTRY','T1','ref-offset-1000',
    '2026-12-10 10:15:00+07',
    true,true,true,'customer-v3',
    '2026-12-10 10:30:00+07'
),
(
    'R11','CUSTOMER_REGISTRY','T1','ref-offset-1100',
    '2026-12-10 11:15:00+07',
    true,true,true,'customer-v3',
    '2026-12-10 11:30:00+07'
);

INSERT INTO dq_stream.customer_status_history (
    snapshot_id, tenant_id, customer_id,
    reference_row_version, customer_status,
    valid_from, valid_to,
    reference_recorded_at, evidence_ref
) VALUES
(
    'R10','T1','C-42','r10-v1','ACTIVE',
    '2026-12-10 09:00:00+07',
    '2026-12-10 10:05:00+07',
    '2026-12-10 09:00:00+07','registry-proof-r10-a'
),
(
    'R10','T1','C-42','r10-v2','BLOCKED',
    '2026-12-10 10:05:00+07',
    NULL,
    '2026-12-10 10:08:00+07','registry-proof-r10-b'
),
(
    'R11','T1','C-42','r11-v1','ACTIVE',
    '2026-12-10 09:00:00+07',
    '2026-12-10 09:30:00+07',
    '2026-12-10 11:00:00+07','correction-proof-r11-a'
),
(
    'R11','T1','C-42','r11-v2','BLOCKED',
    '2026-12-10 09:30:00+07',
    NULL,
    '2026-12-10 11:00:00+07','correction-proof-r11-b'
);

INSERT INTO dq_stream.order_events (
    tenant_id, source_system, event_id, event_version,
    event_type, customer_id, event_at, ingested_at,
    payload_hash, source_sequence
) VALUES
(
    'T1','SALES_A','O-100',1,'ORDER_CREATED','C-42',
    '2026-12-10 10:00:00+07',
    '2026-12-10 10:07:00+07','order-hash-100',100
),
(
    'T1','SALES_A','O-101',1,'ORDER_CREATED','C-42',
    '2026-12-10 10:06:00+07',
    '2026-12-10 10:09:00+07','order-hash-101',101
);
```

**Ví dụ giả định:** `R10` được chốt lúc 10:30; `R11` chứa correction lúc 11:00 và được chốt 11:30. Mọi so sánh “R10 vs R11” sau đây mô phỏng đánh giá trên hai mốc lịch sử, **không** nói processor thực sự đã dùng R10 lúc 10:07 (snapshot R10 chưa tồn tại ở mốc đó). Nếu đánh giá lúc 10:07, phải sử dụng snapshot/known-at cutoff tương ứng thật sự có sẵn lúc ấy. Cần tránh biến một bộ dữ liệu minh họa thành lời khẳng định sai về thứ tự availability.

### 10.5. Reference intervals có chồng lấn hay không?

```sql
SELECT
    a.snapshot_id,
    a.tenant_id,
    a.customer_id,
    a.reference_row_version AS left_version,
    b.reference_row_version AS right_version,
    a.valid_from AS left_from,
    b.valid_from AS right_from
FROM dq_stream.customer_status_history AS a
JOIN dq_stream.customer_status_history AS b
  ON b.snapshot_id = a.snapshot_id
 AND b.tenant_id = a.tenant_id
 AND b.customer_id = a.customer_id
 AND b.reference_row_version > a.reference_row_version
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz
 )
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz
 )
WHERE a.snapshot_id = :snapshot_id;
```

Truy vấn so cặp phiên bản trong **cùng snapshot** và cùng customer. Nếu có overlap, nó báo **reference integrity candidate**; một số hệ có legitimate simultaneous statuses ở **nhiều loại role**, khi đó grain phải thêm `status_type` chứ không tự coi mọi overlap là lỗi.

### 10.6. SQL constraint giúp nhưng không tự chứng minh completeness

`PRIMARY KEY` ngăn duplicate row version; `CHECK(valid_to>valid_from)` ngăn interval âm; **chúng không ngăn mọi overlap giữa hai rows**. Có thể dùng PostgreSQL `EXCLUDE USING gist` với extension `btree_gist` và range type để chặn overlap theo key nếu quyền/mô hình cho phép, hoặc validator như trên. Dù không overlap, vẫn có thể có **gap** hoặc **thiếu toàn bộ customer**; phải kiểm manifest/closed-world coverage độc lập.

## 11. PostgreSQL: temporal as-of join với kiểm readiness

### 11.1. JOIN phải giữ những event không tìm được reference

SQL sau trả mỗi order event một kết quả và **đếm số phiên bản reference khớp**, thay vì `LIMIT 1` tùy tiện. Nó dùng `R10` hoặc `R11` qua bind `:snapshot_id`.

```sql
WITH orders AS (
    SELECT *
    FROM dq_stream.order_events
    WHERE tenant_id = :tenant_id
      AND event_type = 'ORDER_CREATED'
),
as_of_lookup AS (
    SELECT
        o.tenant_id,
        o.source_system,
        o.event_id,
        o.event_version,
        o.customer_id,
        o.event_at,
        s.snapshot_id,
        s.complete_through,
        s.source_checkpoint,
        s.full_keyspace_verified,
        s.history_intervals_verified,
        s.snapshot_sealed,
        matches.reference_matches,
        matches.active_matches,
        matches.blocked_matches,
        matches.reference_versions,
        CASE
            WHEN o.customer_id IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN s.snapshot_id IS NULL
              OR s.snapshot_sealed IS DISTINCT FROM TRUE
              OR s.full_keyspace_verified IS DISTINCT FROM TRUE
              OR s.history_intervals_verified IS DISTINCT FROM TRUE
              OR s.complete_through IS NULL
              OR s.complete_through < o.event_at
                THEN 'INSUFFICIENT_DATA'
            WHEN matches.reference_matches > 1
                THEN 'INSUFFICIENT_DATA'
            WHEN matches.reference_matches = 0
                THEN 'FAIL'
            WHEN matches.active_matches = 1
                THEN 'PASS'
            ELSE 'FAIL'
        END AS quality_outcome,
        CASE
            WHEN o.customer_id IS NULL
                THEN 'CUSTOMER_ID_REQUIRED_FIELD_MISSING'
            WHEN s.snapshot_id IS NULL
              OR s.snapshot_sealed IS DISTINCT FROM TRUE
              OR s.full_keyspace_verified IS DISTINCT FROM TRUE
              OR s.history_intervals_verified IS DISTINCT FROM TRUE
              OR s.complete_through IS NULL
              OR s.complete_through < o.event_at
                THEN 'REFERENCE_NOT_READY'
            WHEN matches.reference_matches > 1
                THEN 'REFERENCE_INTERVAL_AMBIGUOUS'
            WHEN matches.reference_matches = 0
                THEN 'REFERENCE_KEY_ABSENT_AT_EVENT_TIME'
            WHEN matches.active_matches = 1
                THEN 'ACTIVE_AT_EVENT_TIME'
            ELSE 'NOT_ACTIVE_AT_EVENT_TIME'
        END AS reason_code
    FROM orders AS o
    LEFT JOIN dq_stream.reference_snapshots AS s
      ON s.snapshot_id = :snapshot_id
     AND s.tenant_id = o.tenant_id
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*)::bigint AS reference_matches,
            COUNT(*) FILTER (
                WHERE h.customer_status = 'ACTIVE'
            )::bigint AS active_matches,
            COUNT(*) FILTER (
                WHERE h.customer_status <> 'ACTIVE'
            )::bigint AS blocked_matches,
            STRING_AGG(
                h.reference_row_version, ',' ORDER BY h.valid_from
            ) AS reference_versions
        FROM dq_stream.customer_status_history AS h
        WHERE h.snapshot_id = s.snapshot_id
          AND h.tenant_id = o.tenant_id
          AND h.customer_id = o.customer_id
          AND h.valid_from <= o.event_at
          AND (
              h.valid_to IS NULL OR o.event_at < h.valid_to
          )
    ) AS matches ON TRUE
)
SELECT
    event_id,
    event_at,
    snapshot_id,
    source_checkpoint,
    reference_versions,
    reference_matches,
    quality_outcome,
    reason_code
FROM as_of_lookup
ORDER BY event_at, event_id;
```

### 11.2. Kết quả kỳ vọng với hai snapshots

Với tham số `:tenant_id='T1'`:

| Event | `event_at` | Trạng thái theo `R10` | Outcome theo `R10` | Trạng thái theo `R11` | Outcome theo `R11` |
| --- | --- | --- | --- | --- | --- |
| `O-100` | 10:00 | ACTIVE | **PASS** | BLOCKED | **FAIL** |
| `O-101` | 10:06 | BLOCKED | **FAIL** | BLOCKED | **FAIL** |

Đây là đúng hành vi của **lựa chọn reference snapshot có version** theo `event_at`. Một event có thể có quyết định khác sau correction mà không thay event payload. Không gọi sự khác nhau đó là “random stream inconsistency”; đó là **reference revision có lịch sử** cần phản hồi xuống consumer.

### 11.3. Vì sao thiếu customer_id được đặt U ở rule lookup?

Một event `ORDER_CREATED` có `customer_id=NULL` vi phạm rule **completeness của field** nếu contract bắt buộc. Tuy nhiên phép `CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME` **không thể biết reference row nào để tra**, nên có thể ghi U với reason cụ thể. Hệ thống cần chạy cả hai rule:

```text
REQUIRED_CUSTOMER_ID: FAIL
CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME:
  INSUFFICIENT_DATA (cannot resolve lookup key)
```

Một implementation khác có thể chọn combined rule FAIL khi thiếu key, nhưng phải nêu rõ semantics và không nhầm “khách không tồn tại” với “không có khóa để tra”.

### 11.4. Tình huống reference key chưa có nhưng nguồn đã chốt

Nếu snapshot đã `sealed=true`, `full_keyspace_verified=true` và `complete_through>=event_at`, mà `reference_matches=0`, rule **referential existence** có thể FAIL có chứng cứ. Nếu dữ liệu source vẫn đang tiếp tục đến hoặc snapshot coverage không tin cậy, **không** FAIL chỉ từ `LEFT JOIN NULL`.

### 11.5. Chính sách khi snapshot có interval gap

Một customer tồn tại nhưng không có version cho [09:30,10:05). Nếu policy yêu cầu trạng thái luôn được định nghĩa trong toàn bộ lifecycle, gap có thể là **reference completeness/integrity FAIL**. Với event rơi vào gap, event-level rule có thể U vì không thể xác minh sự thật, hoặc FAIL referential coverage nếu contract khẳng định gap nghĩa là “không active”. Cần policy riêng; query minh họa coi **no valid version sau reference readiness = FAIL**, nhưng **không phải mọi domain đều có closed-world semantics đó**.

### 11.6. Đối chiếu theo key set với dữ liệu tham chiếu

Đối với hệ khách hàng có manifest expected keys, có thể kiểm một snapshot có đủ khách/đơn vị doanh nghiệp trước khi bắt đầu lookup:

```sql
-- Example: expected_ref_keys là snapshot độc lập có
-- (snapshot_id, tenant_id, customer_id).
SELECT
    m.snapshot_id,
    m.tenant_id,
    m.customer_id
FROM expected_ref_keys AS m
WHERE m.snapshot_id = :snapshot_id
  AND NOT EXISTS (
      SELECT 1
      FROM dq_stream.customer_status_history AS h
      WHERE h.snapshot_id = m.snapshot_id
        AND h.tenant_id = m.tenant_id
        AND h.customer_id = m.customer_id
  );
```

`expected_ref_keys` chỉ là **tên bảng minh họa cho manifest độc lập**, không được tạo trong DDL ở mục 10. Nếu chưa có manifest keys, dùng nguồn checkpoint/coverage đáng tin tương đương; **không tự tạo expected keys từ chính `customer_status_history`**, vì missing reference sẽ vô hình.

## 12. PostgreSQL: quyết định có version và xử lý correction

### 12.1. Ledger quyết định và current projection

```sql
CREATE TABLE dq_stream.evaluation_ledger (
    evaluation_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    decision_version bigint NOT NULL CHECK (decision_version >= 1),
    reference_snapshot_id text,
    quality_outcome text NOT NULL CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text,
    evaluated_at timestamptz NOT NULL,
    supersedes_evaluation_id uuid,
    UNIQUE (
        tenant_id, source_system, event_id, event_version,
        rule_id, decision_version
    ),
    FOREIGN KEY (
        tenant_id, source_system, event_id, event_version
    ) REFERENCES dq_stream.order_events (
        tenant_id, source_system, event_id, event_version
    )
);

CREATE TABLE dq_stream.evaluation_current (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    rule_id text NOT NULL,
    decision_version bigint NOT NULL,
    evaluation_id uuid NOT NULL
        REFERENCES dq_stream.evaluation_ledger(evaluation_id),
    quality_outcome text NOT NULL,
    reference_snapshot_id text,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, event_id, event_version, rule_id
    )
);
```

**Ledger append-only** là ràng buộc vận hành/phân quyền cần thêm, không tự có chỉ nhờ DDL. `evaluation_current` là view/materialization của **quyết định authoritative mới nhất**; current phải không bị message cũ ghi ngược. Rule evidence gồm `reference_snapshot_id`, `reference_row_version`, reference checkpoint, event payload hash, rule version và source readiness nên được lưu trong audit metadata bổ sung, không chỉ reason string.

### 12.2. Outbox revision và transaction đồng bộ

```sql
CREATE TABLE dq_stream.evaluation_outbox (
    decision_event_id uuid PRIMARY KEY,
    evaluation_id uuid NOT NULL UNIQUE
        REFERENCES dq_stream.evaluation_ledger(evaluation_id),
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    decision_version bigint NOT NULL,
    event_type text NOT NULL CHECK (
        event_type IN ('DQ_DECISION_PUBLISHED')
    ),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz
);
```

Để publish một decision version mới, transaction cần:

1. Kiểm source event version và reference snapshot/quality evidence đã duyệt.
2. Khóa current decision key hoặc dùng CAS theo `decision_version`.
3. Nếu cùng `evaluation_id` đã commit, trả idempotent success.
4. Nếu đã có decision version cao hơn, không ghi đè/lùi.
5. INSERT ledger decision version mới, UPDATE current projection, INSERT outbox **trong cùng transaction**.
6. Chỉ COMMIT sau khi kiểm các row counts/constraints; rollback nếu conflict.

### 12.3. CAS current decision, một lược đồ ví dụ

Giả sử caller đã lấy `expected_current_decision_version` và transaction đang giữ lock, sau khi đã INSERT `evaluation_ledger` mới:

```sql
UPDATE dq_stream.evaluation_current
SET decision_version = :new_decision_version,
    evaluation_id = :new_evaluation_id,
    quality_outcome = :new_quality_outcome,
    reference_snapshot_id = :new_reference_snapshot_id,
    updated_at = :evaluated_at
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND event_id = :event_id
  AND event_version = :event_version
  AND rule_id = :rule_id
  AND decision_version = :expected_current_decision_version
  AND :new_decision_version
      = :expected_current_decision_version + 1
RETURNING decision_version;
```

Với decision đầu tiên, cần nhánh `INSERT` khi current chưa có và khóa/unique conflict handling phù hợp; câu SQL này chỉ áp dụng **sửa quyết định đã tồn tại**. **Nếu trả 0 row phải ROLLBACK** và phân loại conflict, không tiếp tục INSERT outbox như thể đã thành công. Mọi bước cần chạy **trong transaction** có xác minh ledger + pointer + outbox.

### 12.4. Re-evaluate những event bị reference correction ảnh hưởng

Với ví dụ `R10→R11` của `C-42`, khoảng thay đổi [09:30,10:05):

```sql
SELECT
    tenant_id, source_system, event_id, event_version,
    event_at, customer_id
FROM dq_stream.order_events
WHERE tenant_id = 'T1'
  AND customer_id = 'C-42'
  AND event_type = 'ORDER_CREATED'
  AND event_at >= '2026-12-10 09:30:00+07'::timestamptz
  AND event_at <  '2026-12-10 10:05:00+07'::timestamptz
ORDER BY event_at, event_id;
```

Kết quả sẽ gồm `O-100`, không gồm `O-101`. Tuy nhiên cần giữ **impact detector** dựa trên diff của các intervals trước/sau (không hardcode một range duy nhất), và chạy cả những event cần đối soát nếu thay policy/rule version.

### 12.5. Đừng chỉ lấy “những event trước giờ CDC được nhận”

Một correction ghi nhận lúc 11:00 có thể thay reference cho sự kiện 09:30; lọc events với `ingested_at >= 11:00` bỏ sót toàn bộ sự kiện cũ. Dùng **reference key + affected valid-time interval + event-time index** để lập kế hoạch replay.

Nếu event đã được xử lý trước khi snapshot R11 có mặt, phải phát **decision revision** cho nó. Không chỉ cập nhật reference lookup state rồi mong output lịch sử tự thay đổi: bảng aggregate và consumer có thể không rejoin nữa.

### 12.6. Không đếm trùng decision history

Để lấy số current FAIL theo rule:

```sql
SELECT
    rule_id,
    COUNT(*) AS current_decisions,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'FAIL'
    ) AS current_fail_count,
    COUNT(*) FILTER (
        WHERE quality_outcome = 'INSUFFICIENT_DATA'
    ) AS current_unknown_count
FROM dq_stream.evaluation_current
GROUP BY rule_id;
```

Đây là **số decision rows hiện có**, không phải tỷ lệ trên expected events. Nếu source thiếu hoàn toàn hoặc rule chưa chạy, các keys đó không có trong `evaluation_current` và biến khỏi mẫu số. Để công bố **quality coverage toàn stream**, phải đối chiếu **expected event/rule instances** độc lập, như phần tiếp theo.

## 13. PostgreSQL: độ bao phủ và những phép kiểm chưa có kết quả

### 13.1. Không xây denominator chỉ từ kết quả đã phát

Giả sử pipeline nhận 100 events nhưng rule engine chỉ tạo 80 decisions. Dashboard tính `FAIL/80` sẽ bỏ qua 20 events chưa được kiểm. Tệ hơn, nếu producer ngừng gửi toàn bộ source `SALES_B`, bảng event cũng không có hàng nào để tạo 20 expected decisions đó.

Hai lớp kỳ vọng cần phân biệt:

1. **Expected source windows/partitions và event IDs:** lấy từ producer manifest, source ledger hoặc lịch nguồn đáng tin.
2. **Expected rule instances:** sinh từ event IDs và rule catalog/policy có version; đối chiếu với decisions đã thực sự được tạo.

**Dữ liệu vắng hoàn toàn** không thể được phát hiện chỉ bằng `LEFT JOIN order_events→evaluation_current`, vì nếu sự kiện không xuất hiện trong `order_events` thì không có dòng phía trái.

### 13.2. Manifest các event cần có và phép kiểm phải chạy

```sql
CREATE TABLE dq_stream.expected_events (
    manifest_version text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    expected_by timestamptz NOT NULL,
    manifest_sealed boolean NOT NULL,
    PRIMARY KEY (
        manifest_version, tenant_id, source_system,
        event_id, event_version
    )
);

CREATE TABLE dq_stream.expected_evaluations (
    manifest_version text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_version bigint NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    mandatory boolean NOT NULL DEFAULT TRUE,
    PRIMARY KEY (
        manifest_version, tenant_id, source_system,
        event_id, event_version, rule_id
    ),
    FOREIGN KEY (
        manifest_version, tenant_id, source_system,
        event_id, event_version
    ) REFERENCES dq_stream.expected_events (
        manifest_version, tenant_id, source_system,
        event_id, event_version
    )
);
```

Đây là **mô hình minh họa với manifest event IDs đã có**. Hệ nhiều triệu events có thể dùng counts, per-shard sequence ranges, source offsets và snapshot manifests thay vì lưu từng expected ID, miễn vẫn chứng minh được **những keys/segments bị thiếu**. `expected_evaluations.reference_snapshot_id` ghim snapshot phục vụ một lần đánh giá; khi cần đánh giá lại theo R11, tạo **manifest/verification run version mới**, không âm thầm sửa kết quả R10 trong cùng run.

### 13.3. Truy vấn phân loại các khoảng trống ở event và rule

```sql
SELECT
    e.manifest_version,
    e.tenant_id,
    e.source_system,
    e.event_id,
    e.event_version,
    e.rule_id,
    e.reference_snapshot_id AS expected_reference_snapshot,
    o.event_at AS observed_event_at,
    c.reference_snapshot_id AS decided_reference_snapshot,
    c.quality_outcome,
    CASE
        WHEN source_manifest.manifest_sealed IS DISTINCT FROM TRUE
            THEN 'SOURCE_MANIFEST_NOT_READY'
        WHEN o.event_id IS NULL
            THEN 'SOURCE_EVENT_MISSING'
        WHEN c.event_id IS NULL
            THEN 'MISSING_RESULT'
        WHEN c.reference_snapshot_id IS DISTINCT
                FROM e.reference_snapshot_id
            THEN 'WRONG_REFERENCE_SNAPSHOT'
        WHEN c.quality_outcome = 'INSUFFICIENT_DATA'
            THEN 'INSUFFICIENT_DATA'
        ELSE c.quality_outcome
    END AS effective_state
FROM dq_stream.expected_evaluations AS e
JOIN dq_stream.expected_events AS source_manifest
  ON source_manifest.manifest_version = e.manifest_version
 AND source_manifest.tenant_id = e.tenant_id
 AND source_manifest.source_system = e.source_system
 AND source_manifest.event_id = e.event_id
 AND source_manifest.event_version = e.event_version
LEFT JOIN dq_stream.order_events AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.event_id = e.event_id
 AND o.event_version = e.event_version
LEFT JOIN dq_stream.evaluation_current AS c
  ON c.tenant_id = e.tenant_id
 AND c.source_system = e.source_system
 AND c.event_id = e.event_id
 AND c.event_version = e.event_version
 AND c.rule_id = e.rule_id
WHERE e.manifest_version = :manifest_version
ORDER BY e.tenant_id, e.source_system, e.event_id, e.rule_id;
```

### 13.4. Cách xử lý trạng thái

| `effective_state` | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `SOURCE_MANIFEST_NOT_READY` | Chưa được chốt expected set. | Chờ owner/watermark, không kết luận source completeness. |
| `SOURCE_EVENT_MISSING` | Event expected không có trong output đã nhận. | Đối soát source/CDC; sau deadline/chốt có thể FAIL completeness. |
| `MISSING_RESULT` | Event đến nhưng rule không có decision. | Kiểm scheduler/worker/outbox, chạy lại rule. |
| `WRONG_REFERENCE_SNAPSHOT` | Có decision nhưng đánh với snapshot khác. | Re-evaluate đúng snapshot/run; không dùng PASS cũ. |
| `INSUFFICIENT_DATA` | Rule chạy nhưng chưa có reference/truth. | Recheck theo readiness, owner và SLA. |
| `PASS` / `FAIL` | Đã có decision current cho snapshot kỳ vọng. | Xác minh evidence và policy applicability. |
| `NOT_APPLICABLE` | Được khai không áp dụng. | Chỉ chấp nhận nếu có evidence xác thực tại scope. |

Truy vấn ví dụ này **không kiểm đầy đủ evidence/N/A** do `evaluation_current` mới lưu outcome+snapshot; production phải đối chiếu `evaluation_ledger` và các bằng chứng thời điểm, reason, applicability. Không được lấy một dòng N/A thiếu proof làm “đã hoàn thành” chỉ vì có trong current projection.

### 13.5. Cần kiểm danh mục quy tắc không bị rỗng

```sql
SELECT
    e.manifest_version,
    e.tenant_id,
    e.source_system,
    e.event_id,
    e.event_version
FROM dq_stream.expected_events AS e
WHERE e.manifest_version = :manifest_version
  AND NOT EXISTS (
      SELECT 1
      FROM dq_stream.expected_evaluations AS r
      WHERE r.manifest_version = e.manifest_version
        AND r.tenant_id = e.tenant_id
        AND r.source_system = e.source_system
        AND r.event_id = e.event_id
        AND r.event_version = e.event_version
  );
```

Nếu query trả row, phải xác minh event được miễn **tất cả rules** có chứng cứ hay rule catalog bị thiếu. Một expected event không có rule không được tự gán quality PASS. Nếu cả `expected_events` rỗng, còn cần kiểm **source schedule/window manifest** bên ngoài: có thể ngày nghỉ hợp lệ hoặc producer hoàn toàn mất dữ liệu.

### 13.6. Điểm và tỷ lệ phải có mẫu số cụ thể

Một số tỷ lệ:

\[
\mathrm{arrival\_coverage}
=\frac{\text{expected event IDs đã nhận}}{\text{tổng expected IDs theo manifest}}
\]

\[
\mathrm{decision\_coverage}
=\frac{\text{rule instances áp dụng có PASS/FAIL tin dùng}}
{\text{tất cả rule instances áp dụng gồm U và MISSING}}
\]

\[
\mathrm{reference\_readiness\_share}
=\frac{\text{expected lookup scopes đã có reference proof đủ}}
{\text{expected lookup scopes cần tham chiếu}}
\]

Các mẫu số `0` phải được xử lý theo **evidence của policy**, không gán 100%. Một reference lookup bị N/A có proof được loại khỏi mẫu số áp dụng cho rule ấy, nhưng không làm mất các rule completeness/timeliness khác. Không so % theo record với % theo reference key/shard nếu không ghi grain.

## 14. Java 17: đánh giá một sự kiện trên snapshot tham chiếu

Java sau là **pure decision logic**: nhận một sự kiện, một snapshot reference đã xác minh và danh sách intervals thuộc customer tương ứng. Nó **không** tự truy vấn source, nhận CDC hay công bố output. Điều quan trọng là **cùng event + cùng snapshot/policy** cho cùng kết quả, và thiếu readiness không bị suy thành FAIL.

### 14.1. Một lớp Java 17 có thể đọc độc lập

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class TemporalReferenceQualityCheck {
    public enum QualityOutcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Event(
        String tenantId,
        String sourceSystem,
        String eventId,
        long eventVersion,
        String eventType,
        String customerId,
        Instant eventAt
    ) {}

    public record Snapshot(
        String snapshotId,
        String tenantId,
        String referenceSource,
        String sourceCheckpoint,
        Instant completeThrough,
        boolean fullKeyspaceVerified,
        boolean intervalsVerified,
        boolean sealed
    ) {}

    public record Interval(
        String snapshotId,
        String tenantId,
        String customerId,
        String rowVersion,
        String customerStatus,
        Instant validFrom,
        Instant validTo,
        String evidenceRef
    ) {}

    public record Assessment(
        QualityOutcome outcome,
        String reasonCode,
        String referenceSnapshotId,
        String referenceRowVersion,
        boolean requiresRecheck
    ) {}

    public static Assessment evaluate(
        Event event,
        Snapshot snapshot,
        List<Interval> referenceHistory
    ) {
        if (event == null
                || blank(event.tenantId())
                || blank(event.sourceSystem())
                || blank(event.eventId())
                || event.eventVersion() < 1
                || event.eventAt() == null) {
            return insufficient(
                "INVALID_EVENT_CONTEXT", null);
        }

        // Quy tắc applicability phải được version hóa:
        // ORDER_CREATED cần lookup, HEARTBEAT được miễn.
        if ("HEARTBEAT".equals(event.eventType())) {
            return new Assessment(
                QualityOutcome.NOT_APPLICABLE,
                "VERIFIED_EVENT_TYPE_NOT_ORDER",
                null, null, false
            );
        }
        if (!"ORDER_CREATED".equals(event.eventType())) {
            return insufficient(
                "UNKNOWN_EVENT_TYPE_OR_APPLICABILITY", null);
        }
        if (blank(event.customerId())) {
            // Completeness rule riêng sẽ FAIL nếu bắt buộc.
            return insufficient(
                "CUSTOMER_ID_REQUIRED_FOR_LOOKUP", null);
        }
        if (snapshot == null
                || blank(snapshot.snapshotId())
                || blank(snapshot.referenceSource())
                || blank(snapshot.sourceCheckpoint())
                || !Objects.equals(
                    snapshot.tenantId(), event.tenantId())
                || !snapshot.sealed()
                || !snapshot.fullKeyspaceVerified()
                || !snapshot.intervalsVerified()
                || snapshot.completeThrough() == null
                || snapshot.completeThrough()
                    .isBefore(event.eventAt())) {
            return insufficient(
                "REFERENCE_SNAPSHOT_NOT_READY",
                snapshot == null ? null : snapshot.snapshotId()
            );
        }

        if (referenceHistory == null) {
            return insufficient(
                "REFERENCE_HISTORY_NOT_LOADED",
                snapshot.snapshotId());
        }

        // Query layer phải trả toàn bộ intervals thuộc đúng
        // snapshot/tenant/customer, không LIMIT 1 theo updatedAt.
        Interval match = null;
        int matched = 0;
        for (Interval row : referenceHistory) {
            if (row == null
                    || !Objects.equals(
                        row.snapshotId(), snapshot.snapshotId())
                    || !Objects.equals(
                        row.tenantId(), event.tenantId())
                    || !Objects.equals(
                        row.customerId(), event.customerId())
                    || blank(row.rowVersion())
                    || blank(row.customerStatus())
                    || row.validFrom() == null
                    || (row.validTo() != null
                        && !row.validTo()
                            .isAfter(row.validFrom()))) {
                return insufficient(
                    "REFERENCE_INTERVAL_INVALID_OR_WRONG_SCOPE",
                    snapshot.snapshotId());
            }
            boolean inRange =
                !event.eventAt().isBefore(row.validFrom())
                && (row.validTo() == null
                    || event.eventAt().isBefore(row.validTo()));
            if (inRange) {
                matched++;
                match = row;
            }
        }

        if (matched > 1) {
            return insufficient(
                "OVERLAPPING_REFERENCE_INTERVALS",
                snapshot.snapshotId());
        }
        if (matched == 0) {
            // FAIL chỉ vì snapshot đã xác minh closed-world.
            return new Assessment(
                QualityOutcome.FAIL,
                "NO_VALID_REFERENCE_AT_EVENT_TIME",
                snapshot.snapshotId(), null, false
            );
        }

        if (blank(match.evidenceRef())) {
            return insufficient(
                "REFERENCE_ROW_WITHOUT_EVIDENCE",
                snapshot.snapshotId());
        }
        if ("ACTIVE".equals(match.customerStatus())) {
            return new Assessment(
                QualityOutcome.PASS,
                "CUSTOMER_ACTIVE_AS_OF_EVENT",
                snapshot.snapshotId(),
                match.rowVersion(), false
            );
        }
        if ("BLOCKED".equals(match.customerStatus())
                || "SUSPENDED".equals(match.customerStatus())
                || "CLOSED".equals(match.customerStatus())) {
            return new Assessment(
                QualityOutcome.FAIL,
                "CUSTOMER_NOT_ALLOWED_AS_OF_EVENT",
                snapshot.snapshotId(),
                match.rowVersion(), false
            );
        }
        return insufficient(
            "UNKNOWN_REFERENCE_STATUS_CODE",
            snapshot.snapshotId());
    }

    private static Assessment insufficient(
        String reason, String snapshotId
    ) {
        return new Assessment(
            QualityOutcome.INSUFFICIENT_DATA,
            reason, snapshotId, null, true
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 14.2. Giải thích các quyết định quan trọng

- `event_at` phải được parse từ nguồn theo timezone contract rồi lưu dạng `Instant`/UTC; không ép `LocalDateTime` vào UTC nếu input thiếu timezone.
- `snapshot.sealed` và `fullKeyspaceVerified` là **claim từ metadata tin cậy** mà caller phải xác minh; nếu client tùy ý set true thì logic không thể biết thiếu reference thực.
- `snapshot.completeThrough` so với `eventAt` để tránh kết luận quá sớm.
- Nếu có nhiều intervals cùng khớp, **U và alert**; không chọn hàng có `updatedAt` mới nhất rồi che conflict.
- Nếu không có row nhưng snapshot đã được chứng minh **closed-world đầy đủ**, rule tồn tại/cho phép có thể FAIL theo policy.
- Một event HEARTBEAT được N/A chỉ vì **rule contract đã xác minh event type**; không dùng `event_type=NULL` làm N/A.
- `requiresRecheck=false` cho PASS/FAIL **không có nghĩa bất biến vĩnh viễn**: khi correction hồi tố tạo snapshot mới, pipeline impact detector vẫn phải tái đánh giá.
- `referenceHistory` ở đây phải được lấy qua lookup service và được **snapshot-pinned**. Một service trả mixed rows từ R10/R11 là lỗi dữ liệu đầu vào; code phát hiện mismatch ID nhưng không tự chứng minh source history đúng.

### 14.3. Ma trận kiểm thử

| Event/snapshot | Kết quả |
| --- | --- |
| `O-100` 10:00 trên R10, ACTIVE [09:00,10:05) | `PASS`. |
| `O-100` 10:00 trên R11, BLOCKED từ 09:30 | `FAIL`. |
| `O-101` 10:06 trên R10 hoặc R11, BLOCKED | `FAIL`. |
| Event 10:00, `completeThrough=09:55` | `INSUFFICIENT_DATA`, recheck. |
| Một event có hai intervals cùng hiệu lực | `INSUFFICIENT_DATA`, reference conflict. |
| Snapshot chưa sealed | `INSUFFICIENT_DATA`. |
| Customer không có row, snapshot full keyspace/time verified | `FAIL` theo closed-world contract. |
| `customer_id=NULL` ở order | Lookup U; completeness rule có thể FAIL. |
| Event type HEARTBEAT được xác minh | `NOT_APPLICABLE`. |
| Event type NULL hoặc mã mới chưa được policy nhận | `INSUFFICIENT_DATA`. |
| Reference row thiếu evidence | `INSUFFICIENT_DATA`, không khẳng định PASS. |
| History row khác tenant/snapshot | `INSUFFICIENT_DATA`, từ chối dữ liệu lookup không tương thích. |

### 14.4. Điều Java trên **không** làm thay

Nó không quản lý CDC offset, transaction, state checkpoint, watermark, reference-snapshot provenance, pending-store retry, publish/consumer replay hay audit. Nó cũng không áp dụng chính sách **tài chính/authorization**: một quyết định kiểm dữ liệu có thể là PASS theo rule nhưng hành động cho phép giao dịch phải được một service có thẩm quyền kiểm thêm quyền và trạng thái hiện tại.

Khi cần production, tách một `ReferenceSnapshotProvider` (có consistent state), một `TemporalReferenceQualityCheck` thuần, một `DecisionLedgerWriter` (CAS/outbox/idempotent) và một `CorrectionImpactPlanner` (range-based re-evaluation). Tránh trộn các tầng trong một hàm xử lý message khó test.

## 15. Phát lại, cập nhật downstream và tác động không thể đảo

### 15.1. Cùng một event có thể sinh nhiều decision events

Ví dụ:

```text
Event key: T1 / SALES_A / O-100 / version 1
Rule: CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME

Decision 1:
  as-of snapshot R10
  quality PASS
  decision_version 1

Decision 2:
  as-of snapshot R11
  quality FAIL
  decision_version 2
  supersedes decision 1
```

Consumer current-state phải giữ **decision 2**, decision history giữ cả hai. Nếu decision 1 được broker gửi lại sau decision 2, consumer phải **bỏ stale version**, không hồi trạng thái về PASS.

### 15.2. Event ID, decision version, source version có vai trò khác nhau

| ID/version | Khóa dùng vào việc gì? |
| --- | --- |
| `(tenant, source, event_id, event_version)` | Identity của sự kiện nghiệp vụ. |
| `reference_snapshot_id` | Bộ tham chiếu đã dùng để đánh giá sự kiện. |
| `rule_id + rule_version` | Ngữ nghĩa phép kiểm. |
| `decision_version` | Thứ tự các quyết định thay thế của cùng event+rule. |
| `decision_event_id` | Dedup một lần delivery tới consumer. |
| `source CDC position` | Đảm bảo đã áp mọi cập nhật reference trong nguồn. |
| `consumer_applied_checkpoint` | Consumer đã áp đến phiên bản nào. |

Không dùng `decision_version` làm source-record version cho mọi nghiệp vụ. Không suy `reference_snapshot_id` có thứ tự thời gian từ chuỗi tên `R10/R11`; thứ tự quyền lực phải từ metadata/ledger đã phê duyệt.

### 15.3. Consumer áp bản thay thế theo CAS

Một consumer có thể xử lý:

```text
if same decision_event_id and same payload_hash:
    ALREADY_PROCESSED
else if incoming_decision_version <= current_decision_version:
    STALE_OR_DUPLICATE
else if incoming_version == current_version + 1:
    APPLY_NEXT_VERSION
else:
    GAP_RECONCILE (unless full-state skip-gap policy)
```

Cập nhật current projection **và** inbox trong cùng transaction của consumer. Với event chứa **full after-image của quality decision**, có thể cho phép vượt gap nếu policy không cần mọi intermediate side effect và biết event mới authoritative. Với **delta-based aggregates**, phải xử lý chuỗi decision transitions hoặc rebuild từ current snapshot để không đếm đôi.

### 15.4. Khi PASS→FAIL ảnh hưởng aggregate

Giả sử `valid_order_count` chỉ tính các orders có quality PASS. Khi `O-100` chuyển PASS→FAIL, cần:

- Tính lại materialized aggregate từ current authoritative decisions; **hoặc**
- Gửi adjustment `-1` được khóa bằng `decision_transition_id`, bảo đảm đúng một lần.

Nếu consumer lại nhận decision version 1 sau version 2 và cộng `+1`, báo cáo sai. Vì vậy cần version guard, idempotent side effect, event-time/partition-specific recompute và đối soát control totals.

### 15.5. Quản lý tác động thực

Rule DQ FAIL có thể yêu cầu quarantine/review; không mặc định xóa order thật. Nếu order đã thanh toán/giao, data retraction không thể tự hoàn tác tiền/hàng/điều khoản pháp lý. Dùng incident/compensation có owner và approval. Kết quả rule là **tín hiệu đánh giá dữ liệu**, không tự là hành động kinh doanh.

### 15.6. Lưu lịch sử để giải thích quyết định ngày trước

Với kiểm toán, ghi:

```yaml
event_identity: "T1:SALES_A:O-100:v1"
rule_id: "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME"
rule_version: "v3"
decision_version: 2
quality_outcome: "FAIL"
event_at: "2026-12-10T10:00:00+07:00"
reference_snapshot_id: "R11"
reference_source_checkpoint: "ref-offset-1100"
reference_row_version: "r11-v2"
reference_evidence_ref: "correction-proof-r11-b"
evaluated_at: "2026-12-10T11:35:00+07:00"
supersedes_decision_version: 1
reason_code: "RETROACTIVE_REFERENCE_CORRECTION"
```

Không log dữ liệu cá nhân không cần thiết. `event_identity` có thể pseudonymize, evidence refs phải mở qua hệ phân quyền và tuân retention. Một hash đơn giản của ID cá nhân không tự là anonymization nếu dễ dò ngược.

## 16. Giám sát reference readiness và chất lượng streaming

### 16.1. Không chỉ nhìn latency của order stream

Trong bài toán đối chiếu, một order đến đúng giờ nhưng reference CDC trễ vẫn có thể làm kết quả chưa đủ chứng cứ. Một dashboard tối thiểu nên phân nhóm chỉ số:

| Nhóm | KPI | Tử số/mẫu số hoặc đơn vị |
| --- | --- | --- |
| **Source arrival** | `expected_event_arrival_coverage` | Expected events đã nhận / expected events từ manifest. |
| **Reference availability** | `reference_keyspace_coverage` | Key-ranges được xác minh hoàn chỉnh / expected key-ranges. |
| **Temporal readiness** | `reference_as_of_ready_share` | Expected lookups có snapshot bao phủ business time / tất cả lookups phải đánh giá. |
| **Streaming progress** | `event_watermark_lag` | Wall clock − event watermark, chú ý semantics đồng hồ và nguồn. |
| **Reference progress** | `reference_watermark_lag` | Wall clock − reference readiness watermark đáng tin. |
| **Reference delivery** | `cdc_checkpoint_gap` | Source checkpoint − processor applied checkpoint theo namespace. |
| **DQ coverage** | `decision_coverage` | Expected applicable rule instances đã P/F / expected applicable instances gồm U/M. |
| **Reference ambiguity** | `overlap_conflict_rate` | Khóa/interval bị overlap trong snapshot / số keys được kiểm. |
| **Pending** | `pending_reference_evaluations` | Số event×rule đang chờ, với tuổi backlog. |
| **Late correction** | `retroactive_correction_count` | Số changes có hiệu lực trước cutoff đã publish. |
| **Re-evaluation** | `impact_recheck_coverage` | Affected event×rule instances đã đánh giá lại / tổng expected bị ảnh hưởng. |
| **Decision revisions** | `decision_revision_rate` | Events có outcome thay đổi / events có re-evaluation đủ evidence. |
| **Consumer sync** | `decision_consumer_reconciliation` | Required consumer×decision instances đã áp đúng / expected instances. |
| **Outcome quality** | `verified_false_fail_rate` | Các FAIL bị xác minh sai / FAIL đã được truth-review. |
| **Reference SLA** | `reference_ready_by_deadline_share` | Lookup scopes sẵn sàng trước SLA / expected scopes theo lịch. |

**Các đơn vị không thể cộng bừa:** key-range, customer reference, event, rule instance, CDC offset và consumer checkpoint là những grain khác nhau. Báo mẫu số và trường `as_of` cùng policy version để so sánh có ý nghĩa.

### 16.2. U tăng khi reference chậm không nhất thiết là dữ liệu xấu đi

Giả sử:

```text
Minute 1: 10,000 expected order events
          9,800 processed with ready reference
            200 U because reference not ready

Minute 2: 10,000 expected order events
          6,000 processed with ready reference
          4,000 U because reference consumer lagged
```

Tỷ lệ U tăng từ 2% lên 40%. Đây là tín hiệu **độ bao phủ phép đo giảm**, chưa chứng minh tỷ lệ khách BLOCKED tăng. Phân biệt `data-quality FAIL`, `reference-readiness U`, `execution MISSING` và `NOT_APPLICABLE`. Nếu dashboard bỏ U khỏi mẫu số thì `PASS rate` trên 60% có thể trông cao dù dữ liệu chưa được kiểm.

### 16.3. Sự kiện thất bại do reference khác sự kiện chưa đủ reference

```text
Case A:
  reference coverage verified through 11:00
  event_at = 10:00
  valid reference row = BLOCKED
  quality = FAIL

Case B:
  reference coverage only through 09:55
  event_at = 10:00
  no reference row received yet
  quality = INSUFFICIENT_DATA

Case C:
  reference worker TIMED_OUT
  no evaluation result row
  collection = MISSING_RESULT
  execution = TIMED_OUT
```

Ba trường hợp có **owner và hành động khác nhau**: A liên quan rule/sự thật nghiệp vụ; B liên quan readiness/reference producer; C liên quan hệ thống thực thi phép kiểm.

### 16.4. Cảnh báo có thể hành động

| Alert | Điều kiện | Hành động |
| --- | --- | --- |
| `REFERENCE_CDC_STALLED` | Checkpoint không tiến theo SLA của source. | Kiểm connector, log retention, permissions; không tự gán FAIL cho orders. |
| `REFERENCE_COVERAGE_GAP` | Expected tenant/key-range chưa hoàn chỉnh. | Khôi phục snapshot/range, giữ U và pending. |
| `REFERENCE_INTERVAL_OVERLAP` | Hai history intervals cùng key/time conflict. | Quarantine/reference steward review; không dùng LIMIT 1. |
| `REFERENCE_SCHEMA_DRIFT` | Schema version mới không tương thích. | Chặn decoder sai, contract migration. |
| `PENDING_EVALUATION_OVER_SLA` | U tồn quá thời hạn recheck. | Escalate reference owner, xem gate nghiệp vụ. |
| `RETROACTIVE_CORRECTION_SPIKE` | Số thay đổi hồi tố tăng bất thường. | Kiểm producer policy, impact/replay capacity. |
| `RE_EVALUATION_BACKLOG` | Affected decisions chưa được tính lại. | Tăng worker/chia range, kiểm required consumers. |
| `STALE_DECISION_APPLIED` | Consumer nhận version mới nhưng state bị lùi. | Kiểm inbox/version guard, replay current authoritative. |
| `EXPECTED_EVALUATION_MISSING` | Manifest có rule nhưng không có decision. | Chạy lại scoring, không gán PASS. |
| `SOURCE_EVENT_ARRIVAL_GAP` | Manifest kỳ vọng events nhưng không nhận. | Source ingestion/CDC, rule completeness. |

Một alert nên kèm `tenant, source, key-range, event-time range, reference snapshot/checkpoint, rule version, consumer, deadline` và evidence reference cần thiết. Tránh đưa trực tiếp PII/số định danh nhạy cảm vào alert công khai.

### 16.5. Phát hiện cải thiện thật, không chỉ giảm số ticket

Sau khi sửa consumer reference CDC:

- `reference_as_of_ready_share` phải tăng **trên cùng expected scope**.
- `pending_reference_evaluations` và tuổi backlog phải giảm.
- `decision_coverage` tăng, số `MISSING_RESULT` không tăng do worker timeout.
- Re-evaluations cần chứng minh `PASS/FAIL` bằng snapshot mới.
- `consumer_reconciliation_coverage` phải bắt kịp revisions.
- Theo dõi verified precision/false positive của rule, không lấy giảm số FAIL làm bằng chứng tự động.

Đừng thay ngưỡng rule hoặc làm N/A hàng loạt chỉ để metric xanh hơn.

## 17. Các ca biên quan trọng

### 17.1. Tỷ giá đổi nhưng ngày hiệu lực khác ngày ingest

Một giao dịch USD có `event_at` lúc 23:55 ở `Asia/Ho_Chi_Minh`. Bảng tỷ giá được ghi ngày hôm sau. Cần xác định:

- Cặp `USD/VND` hay `VND/USD`, loại rate `BUY/SELL/MID`.
- Business date theo timezone nào, có holiday/weekend rule không.
- `rate_valid_from` và `rate_valid_to` là instant hay local business date.
- Reference rate source và phiên bản chính thức.
- Rounding stage và `BigDecimal`/`NUMERIC` để tránh lỗi nhị phân khi tính tiền.

Rate ghi lúc 00:10 không có nghĩa mọi giao dịch 23:55 phải dùng rate mới; phải theo **hợp đồng hiệu lực**. Nếu không có rate hợp lệ và source chưa chốt, dùng U; nếu rate source đã chốt và contract khẳng định rate bắt buộc thì reference completeness rule có thể FAIL. Không tự lấy rate mới nhất cho các giao dịch quá khứ.

### 17.2. Mapping danh tính bị merge/split hồi tố

Registry từng coi hai customer IDs thuộc cùng người, sau đó tách vì match sai. Những order đã gán golden entity từ trước cần tái xét lineage và quyền truy cập; không chỉ update cột tên. Impact range có thể không chỉ theo thời gian mà theo **graph liên kết, tenant và alias mapping version**. Re-evaluate phải tôn trọng cannot-link/hard identity rules, audit merge/split, đồng bộ aggregates và caches.

### 17.3. Reference correction không làm thay đổi kết luận P/F

Nếu trạng thái được sửa từ `SUSPENDED` sang `BLOCKED` và rule đều coi “không cho phép”, outcome vẫn FAIL. Nhưng **reference row version, reason, downstream analytics hoặc legal interpretation** có thể thay đổi; cần ghi quyết định evidence/version mới khi policy yêu cầu. Không chỉ re-evaluate những event có outcome khác; một số outputs cần cập nhật **giá trị reference liên quan** dù binary quality outcome không đổi.

### 17.4. Reference bị xóa theo quyền riêng tư

Nếu lịch sử tham chiếu không còn được giữ vì chính sách erasure, không tự phục hồi từ replay trái phép. Rule as-of cần cơ chế evidence thay thế hợp lệ hoặc đánh `INSUFFICIENT_DATA` với lý do `HISTORICAL_REFERENCE_UNAVAILABLE`; owner đánh giá rủi ro và lưu bằng chứng ở mức tối thiểu theo luật/retention.

### 17.5. Duplicate CDC event khác nhiều phiên bản hợp lệ

Hai delivery có cùng `change_event_id` là duplicate transport. Hai source changes có ID/sequence khác nhau cho cùng customer **không phải duplicate** nếu là thay đổi trạng thái hợp lệ theo thời gian. Một lỗi phổ biến là `DISTINCT(customer_id)` khi ingest CDC khiến mất cả đoạn lịch sử, tạo sai as-of joins.

### 17.6. Overlap do reference có nhiều “loại” trạng thái

Một customer có `KYC_STATUS=VERIFIED` đồng thời `ACCOUNT_STATUS=BLOCKED`. Nếu schema gộp hai loại vào một cột `customer_status`, validator có thể coi overlap và trả U không cần thiết. Đúng hơn là khóa reference thêm `status_type/policy_domain` và tra đúng miền của rule. Không xóa một trạng thái chỉ để “không overlap”.

### 17.7. Reference cập nhật theo batch vào giữa một checkpoint

Processor đang dùng R10, nhận R11 trong lúc xử lý một window. Nếu một nửa events dùng R10 và nửa dùng R11 mà không ghi snapshot per event, kết quả khó đối soát. Giải pháp:

- Pin `reference_snapshot_id` cho mỗi evaluation attempt/window/epoch theo policy; hoặc
- Ghi chính xác version reference tại từng lookup và cho phép per-event consistency, với downstream versioned decisions.

Đừng báo “window PASS” dựa trên một snapshot mơ hồ nếu các evaluation thực sự dùng những versions khác nhau.

### 17.8. Thay đổi chính sách so với sửa dữ liệu tham chiếu

Khi policy `ALLOWED_STATUSES` đổi từ `ACTIVE only` sang `ACTIVE or SUSPENDED`, đó là **rule-version change**, không phải reference correction. Re-evaluation cần mang cả `old_rule_version/new_rule_version`, có thể mở rộng scope theo cohort/effective date. Không nói “dữ liệu reference sai” nếu chính sách nghiệp vụ thay đổi hợp lệ.

### 17.9. Tự động đóng pending khi reference chốt nhưng interval vẫn thiếu

`reference_snapshot_sealed=true` có thể không đủ: nếu expected key-range tồn tại nhưng history interval có gap, phải có kiểm integrity/closed-world semantics. Đừng lấy việc chốt file/snapshot làm bằng chứng mọi reference key có version hợp lệ ở mọi thời điểm.

### 17.10. Event time vượt hiện tại hoặc bị sai clock

Nếu event chứa timestamp năm sau do thiết bị lệch đồng hồ, reference readiness có thể không bao giờ đạt. Rule **event-time validity** phải nhận diện timestamp bất thường theo source/policy, không để pending vô hạn rồi coi reference source trễ. Cần đưa về quarantine/review, phân biệt malformed clock vs hợp đồng hỗ trợ future-dated scheduled events.

## 18. Runbook xử lý sự cố tham chiếu thay đổi trong stream

### 18.1. Bước A — Khoanh vùng triệu chứng và xác định semantics

1. Xác định `incident_id`, `rule_id`, `rule_version`, source stream và reference owner.
2. Lấy **đúng logical event identity**: `tenant + source + event_id + event_version`.
3. Xác định business time mà rule yêu cầu: `event_at`, `authorization_at`, settlement time hay latest-at-decision.
4. Lấy `reference_snapshot_id`, source CDC checkpoint, complete-through, key-range/tenant và schema version thực dùng.
5. So payload gốc, event-time/processing-time, source sequence và output decision ledger.
6. Kiểm affected cohorts: nào đã PASS/FAIL, nào U, nào MISSING, và consumers đã nhận phiên bản nào.

Đừng vội dùng reference current API để “chứng minh” một kết quả lịch sử sai: API có thể đã đổi sau quyết định. Cần tái tạo theo snapshot/recorded cutoff của lần đánh giá được điều tra.

### 18.2. Bước B — Phân loại root cause

| Dấu hiệu | Nguyên nhân có thể | Điều cần chứng minh |
| --- | --- | --- |
| Reference key không thấy ở event-time join | CDC chưa đủ hoặc key không tồn tại thật. | Manifest/key-range readiness, checkpoint, effective intervals. |
| PASS/FAIL khác giữa hai lần replay | Dùng latest-state thay as-of; snapshot không pin. | Snapshot ID và rule version của hai lần. |
| Hai intervals cùng khớp | SCD2 overlap, lẫn status_type, bad correction. | Grain/reference provenance/interval check. |
| Nhiều U tăng mạnh | CDC bị trễ, source shard vắng, unknown event type. | Pending reason breakdown, source/reference watermarks. |
| FAIL tăng sau source correction | Truth đổi hồi tố hoặc policy đổi. | Reference diff valid-time, rule-version diff, evidence. |
| Kết quả đúng ở processor nhưng dashboard sai | Consumer stale, duplicate revision, aggregate chưa recompute. | Applied decision version, inbox, checkpoint, totals. |
| Event bị đánh “no customer” sau khi registry tombstone | Xóa history sai hoặc chưa xử lý erasure policy. | Raw/contract/retention/tombstone semantics. |

### 18.3. Bước C — Khôi phục reference state

1. Nếu CDC lag/gap: khôi phục connector, replay từ **checkpoint có chứng cứ**, kiểm source offset và idempotency.
2. Nếu history sai/overlap: owner reference sửa effective dates/trạng thái có approval, tạo **snapshot version mới**.
3. Nếu source chưa chốt: giữ U và durable pending; đặt recheck trigger/deadline.
4. Nếu schema/contract đổi: nâng decoder/temporal mapping có version, không parse mù theo field cũ.
5. Nếu state store phải rebuild: snapshot + CDC consistent position, verify key-range/interval integrity trước khi switch.
6. Lưu trace/decision của lần trước; không sửa trực tiếp ledger lịch sử để xóa bằng chứng sai.

### 18.4. Bước D — Re-evaluate đúng phạm vi

1. Tính **diff của reference valid-time intervals** giữa hai snapshots.
2. Lấy affected event IDs theo reference key/tenant/status_type và business-time intervals.
3. Dùng immutable event payload và rule version được policy duyệt để chạy lại.
4. So `PASS→FAIL`, `FAIL→PASS`, `U→PASS/FAIL` hoặc no-change evidence; ghi decision versions mới.
5. Với results còn U, ghi reference/source readiness, owner, recheck và SLA.
6. Với hard rule FAIL, áp quality gate/quarantine và owner remediation theo phạm vi; không tự hủy giao dịch nghiệp vụ.
7. Chạy regression checks: validity, completeness, uniqueness, temporal consistency và timeliness trên source và consumer.

### 18.5. Bước E — Đối soát downstream và đóng

1. Ghi revision qua ledger+outbox atomic, phát event có version.
2. Consumer dedup và so decision version; không cho event cũ ghi đè.
3. Recompute derived outputs/rolling windows, caches, reports đã chịu ảnh hưởng.
4. Đối soát required consumer manifest với applied decision checkpoints và semantic outputs.
5. Tính `impact_recheck_coverage`, `decision_coverage`, `consumer_reconciliation_coverage` trên **expected scope**.
6. Kiểm SLA và side effects nghiệp vụ đã xử lý/waiver có approval.
7. Ghi root cause, test hồi quy (late CDC, retroactive update, overlap, duplicate), monitoring coverage và follow-up owners.
8. Chỉ đóng incident khi closure policy/owner có đủ evidence; nếu correction mới làm đảo kết luận, reopen theo version.

### 18.6. Mẫu thông tin lưu trong incident

```yaml
incident_id: "INC-REF-20261210-007"
affected_reference_source: "CUSTOMER_REGISTRY"
affected_tenant: "T1"
affected_reference_key: "C-42"
old_snapshot_id: "R10"
new_snapshot_id: "R11"
affected_business_interval:
  from: "2026-12-10T09:30:00+07:00"
  to_exclusive: "2026-12-10T10:05:00+07:00"
rule_id: "CUSTOMER_ALLOWED_AT_ORDER_EVENT_TIME"
rule_version: "v3"
expected_affected_event_count: 1
rechecked_event_count: 1
outcome_changes:
  pass_to_fail: 1
  fail_to_pass: 0
reference_evidence_ref: "correction-proof-r11-b"
consumer_reconciliation_state: "PENDING"
incident_state: "VERIFYING"
owner: "customer-registry-steward"
```

Các con số là giả định từ ví dụ hai orders. `rechecked_event_count=1` **không chứng minh** downstream đã đồng bộ; cần consumer receipts. Incident record nên giữ version lịch sử và nguồn evidence đã phê duyệt, không chỉ state cuối.

### 18.7. Đóng vòng phản hồi

Từ một sự cố “JOIN latest-state làm sai order lịch sử”, hãy tạo các đầu việc có thể kiểm:

- Thêm contract định nghĩa `valid_from/valid_to` và quy tắc closed-world/reference readiness.
- Thêm fixture: event 10:00, reference đổi 10:05, event đến 10:07 phải PASS.
- Thêm fixture: correction hiệu lực 09:30 nhận 11:00, phải sinh revision cho O-100.
- Thêm kiểm overlap/gap các reference intervals.
- Thử duplicate/out-of-order CDC và decision delivery, bảo đảm không double-count aggregate.
- Theo dõi pending U, source checkpoint, impacted re-evaluation backlog và consumer reconciliation.
- Kiểm observation window sau deploy, tránh coi 0 alert là thành công nếu source/checks ngừng chạy.

## 19. Bài thực hành có đáp án

### Bài 1 — Event time hay processing time?

Customer C-42 ACTIVE tới 10:05, BLOCKED từ 10:05. Order O-100 xảy ra 10:00, ingest 10:07.

**Đáp án:** với rule “được phép tại `event_at`”, tra 10:00 nên trạng thái **ACTIVE**, quality PASS khi reference đủ. Tra current tại 10:07 rồi đánh FAIL là sai temporal semantics. Với rule authorization cần trạng thái **ngay lúc authorization**, phải xác định thời điểm riêng, không mặc định lấy 10:00.

### Bài 2 — Hai orders cùng khách nhưng khác kết quả

O-100 tại 10:00, O-101 tại 10:06; BLOCKED có hiệu lực từ 10:05.

**Đáp án:** theo R10, O-100 PASS, O-101 FAIL. Không có mâu thuẫn vì hai orders nằm ở hai phía ranh giới hiệu lực.

### Bài 3 — Reference CDC chưa đến

Order `event_at=10:00`; processor có reference watermark/coverage mới đến 09:55 và không tìm thấy customer row.

**Đáp án:** `INSUFFICIENT_DATA` / `REFERENCE_NOT_READY`, không FAIL. Chờ snapshot có proof tới ít nhất 10:00; nếu vượt reference delivery SLA thì rule timeliness riêng có thể FAIL. Không coi missing row là “khách không tồn tại”.

### Bài 4 — Reference đã chốt nhưng không có key

Customer `C-404` không có interval trong snapshot đã seal, đã xác minh full keyspace và effective-time coverage đúng scope.

**Đáp án:** rule referential existence có thể `FAIL` theo closed-world policy. Nếu contract là open-world (registry không bao giờ đủ mọi khách) thì không được kết luận FAIL chỉ từ missing; cần rule/scope phù hợp.

### Bài 5 — N/A và missing event type

Rule chỉ áp `ORDER_CREATED`. Event A được xác minh là `HEARTBEAT`; event B không có `event_type`.

**Đáp án:** A có thể `NOT_APPLICABLE` có chứng cứ; B `INSUFFICIENT_DATA` về applicability, không N/A. Rule validity/completeness của `event_type` có thể FAIL riêng theo contract.

### Bài 6 — Hai interval reference chồng lấn

C-42 có row ACTIVE [09:00,10:15) và BLOCKED [10:00,11:00) trong **cùng snapshot/status_type**. Event xảy ra 10:05.

**Đáp án:** lookup có **2 matches**, không tự chọn hàng mới nhất. Phát reference integrity FAIL/overlap alert và event-level U/hold theo policy, yêu cầu reference steward sửa source/version.

### Bài 7 — Snapshot R10 và R11

R10: C-42 ACTIVE [09:00,10:05), BLOCKED từ 10:05. R11: ACTIVE [09:00,09:30), BLOCKED từ 09:30. Event O-100 lúc 10:00.

**Đáp án:** R10 → PASS; R11 → FAIL. Không xóa PASS lịch sử; tạo decision revision R11 có `supersedes` và reconciliation plan. So sánh hai snapshots này chỉ là **mô phỏng các lần đánh giá sau khi snapshots tương ứng tồn tại**.

### Bài 8 — Xác định event phải đánh giá lại

Reference C-42 chuyển ranh giới BLOCKED từ 10:05 về 09:30. Có events tại 09:15, 09:45, 10:00 và 10:30 cùng customer.

**Đáp án:** impacted valid-time interval **[09:30,10:05)**, nên kiểm lại events **09:45 và 10:00**. Event 09:15 vẫn ACTIVE, 10:30 vẫn BLOCKED nếu không có thay đổi rule/reference khác. Nếu đổi status của cả khoảng mà endpoints không đổi, vẫn cần kiểm toàn khoảng thay đổi.

### Bài 9 — CDC tới lệch thứ tự

Reference CDC event seq 12 tới trước seq 11. Consumer hiện mới chắc chắn áp seq 10, các event là **một sequence không gián đoạn do producer cam kết**.

**Đáp án:** không áp seq 12 và bỏ seq 11 tùy ý. Đặt `GAP`, fetch/replay seq 11 từ nguồn hoặc restore snapshot checkpoint; sau đó áp 12 nếu hợp lệ, ghi inbox/checkpoint atomic. Nếu source sequence là per-shard và không liên tục theo customer, phải dùng shard offset đúng namespace.

### Bài 10 — Trùng delivery khác trùng business event

Broker gửi cùng `change_event_id=E12` hai lần. Một giờ sau, registry phát `E13` cập nhật customer C-42 với hiệu lực mới.

**Đáp án:** E12 delivery thứ hai là duplicate/idempotent; E13 là **thay đổi nghiệp vụ mới có thể hợp lệ**, không bỏ chỉ vì trùng customer ID. Lịch sử reference cần giữ các versions/effective intervals đúng contract.

### Bài 11 — Source checkpoint và snapshot không tương thích

Reference state snapshot chụp ở offset 1000; CDC replay bắt đầu từ 1100, không có bằng chứng 1001–1099 đã được áp.

**Đáp án:** có khả năng **mất changes**; không được seal snapshot và tuyên bố full readiness. Replay đúng từ checkpoint S có dedup, validate key ranges/history, mới cho phép đánh event. Timestamp nhận message không thay thế source offset.

### Bài 12 — Hai loại FAIL sau cùng một timeout

Đến deadline, reference vẫn không đủ; bản ghi order có một trường bắt buộc `customer_id=NULL`. Rule lookup và rule source timeliness có thể có kết quả gì?

**Đáp án:** `REQUIRED_CUSTOMER_ID` có thể FAIL completeness nếu contract bắt buộc và có proof; `CUSTOMER_ALLOWED_AT_EVENT_TIME` U do không có khóa để tra; `REFERENCE_DELIVERY_SLA` có thể FAIL vì trễ đủ chứng cứ. Không gộp cả ba thành một FAIL “customer không tồn tại”.

### Bài 13 — Đúng version nhưng sai payload ở consumer

Decision ledger cho O-100 version 2 là FAIL theo R11; consumer cũng ghi version 2 nhưng state PASS.

**Đáp án:** `SAME_VERSION_PAYLOAD_MISMATCH`, không xem là reconciled. Kiểm consumer writer/schema/hash, replay/upsert từ authoritative decision v2 và đối soát again; không tự phát version 3 khi nguyên nhân chỉ là consumer corruption.

### Bài 14 — Retraction và aggregate

`valid_order_count` từng cộng O-100 là +1 khi PASS theo R10. Theo R11 order chuyển FAIL. Consumer nhận revision v2 **hai lần**.

**Đáp án:** aggregate phải **giảm đúng 1** hoặc recompute từ current decisions. Dùng `decision_transition_id`/inbox idempotency; lần delivery thứ hai không trừ tiếp. Nếu consumer chỉ có full state, rebuild một tập event keys có thể an toàn hơn delta.

### Bài 15 — Java 17 thực hành

Tạo các đối tượng `TemporalReferenceQualityCheck.Event/Snapshot/Interval` với `Instant.parse("2026-12-10T03:00:00Z")` tương đương 10:00 +07; kiểm:

1. Snapshot R10 có ACTIVE [09:00,10:05) → PASS.
2. Snapshot R11 có BLOCKED từ 09:30 → FAIL.
3. `completeThrough` trước event time → U.
4. History cùng key có hai intervals khớp → U.
5. Reference thiếu evidence → U.
6. HEARTBEAT → N/A.
7. Event type NULL → U.
8. Snapshot khác tenant/snapshot ID → U.

**Đáp án trọng tâm:** code dùng `eventAt`, không dùng `Instant.now()` để chọn version; test giữ ổn định theo snapshot. `Instant.parse` nhận timestamp UTC có ký tự Z; đừng parse `2026-12-10 10:00 +07` như UTC 10:00 vì lệch 7 giờ.

### Bài 16 — KPI readiness có mẫu số

Một giờ có 1.000 expected event×rule instances theo manifest; 600 đã lookup với snapshot đủ, 300 U do CDC trễ, 100 expected events chưa tới nên chưa có lookup. Dashboard hiện chỉ có 600 decisions (540 PASS, 60 FAIL).

**Đáp án:**

```text
expected_event_arrival_coverage = 900/1000 = 90%
reference_ready_coverage_of_expected = 600/1000 = 60%
reference_ready_coverage_of_received = 600/900 ≈ 66.67%
pass_share_among_decided = 540/600 = 90%
decided_coverage_of_expected = 600/1000 = 60%
```

`pass_share_among_decided=90%` **không** nghĩa 90% toàn bộ expected events đạt DQ. 400 events chưa có kết luận (trong đó 100 còn chưa đến). Cần giám sát source arrival và reference readiness riêng, không coi tất cả 400 là FAIL accuracy.

### Bài 17 — Rule policy thay đổi, reference không thay

Kỳ trước rule chỉ cho `ACTIVE`, kỳ sau cho phép `ACTIVE` và `SUSPENDED` từ ngày hiệu lực D; reference history không đổi.

**Đáp án:** dùng `rule_version`/`policy_effective_at`, đối chiếu lại event cohorts thuộc phạm vi D. Không gắn nhãn reference DQ FAIL hay “registry corrected” nếu điều thực tế thay đổi là policy. Khi so pass rate trước/sau, cần version-harmonized cohorts.

### Bài 18 — Bài tổng hợp khắc phục lỗi stream

Hệ đặt hàng T1 ghi 20.000 events trong ngày. Reference registry đổi status có hiệu lực từ 09:30 nhưng CDC tới muộn 11:00; processor đã dùng latest-state và publish 3.000 decisions trên snapshot không ghim phiên bản, trong đó 250 orders có thể bị ảnh hưởng. Một mart tính `allowed_order_count` bằng delta và consumer đôi khi nhận event revision trùng.

**Kế hoạch đáp án:**

1. **Khoanh vùng:** pin source event IDs, business times, reference source/key-range, recorded/valid time và policy. Kiểm manifest để xác định thật sự đủ 20.000 expected events hay chỉ đã nhận 20.000.
2. **Ngừng sai lan:** tách provisional vs verified, HOLD consumer rủi ro cao theo policy; không tự xóa orders hay đảo giao dịch.
3. **Khôi phục reference:** replay CDC đúng checkpoint, kiểm interval overlap/gap và keyspace readiness; tạo snapshot đã seal có evidence.
4. **Xác định impact:** diff các intervals cũ/mới và lấy đầy đủ event IDs theo reference key/business as-of, không chọn chỉ 250 alerts chưa xác minh.
5. **Hậu kiểm:** chạy DQ P/F/U/N/A trên snapshot pin, ghi event/version/rule/reference lineage, không biến missing results thành PASS.
6. **Revision:** CAS decision ledger, outbox, idempotency; consumer dùng version guard và inbox để không áp revision cũ/lặp.
7. **Aggregate:** recompute hoặc adjustment idempotent cho `allowed_order_count`, verify expected sums và related windows.
8. **Coverage:** theo dõi event arrival, reference keyspace, decision coverage, impact recheck, required-consumer reconciliation và SLA.
9. **RCA:** contract valid-time vs latest-state, missing readiness/watermarks, snapshot pin, duplicate delivery handling và tests.
10. **Đóng:** giữ incident/decision history, approvals, residual U, side effects và owner; chỉ đóng khi ảnh hưởng đã được đối soát theo policy.

**Kết luận thực hành:** stream “đã chạy qua message” chưa có nghĩa kết luận DQ cuối cùng đúng. Reference thay đổi đòi semantics theo thời gian, evidence, quyết định có version và phản hồi sửa sai xuống hệ dùng dữ liệu.

## 20. Checklist triển khai và ghi nhớ

### 20.1. Trước khi viết phép đối chiếu

- [ ] Rule định nghĩa rõ **business time**: event, authorization, settlement hay processing time.
- [ ] Reference có **source owner**, schema/contract, status_type và khóa đầy đủ tenant/namespace.
- [ ] Phân biệt `valid_from/valid_to`, `reference_recorded_at`, `cdc_seen_at` và event time.
- [ ] Nếu cần as-of lịch sử, reference có version/temporal history hoặc snapshot đủ để tái lập.
- [ ] Khoảng hiệu lực có ranh giới **[start,end)** được kiểm, xử lý `valid_to=NULL` theo policy.
- [ ] Có cơ chế phát hiện overlap/gap và thứ tự cập nhật CDC, không chỉ `LIMIT 1`.
- [ ] Ref readiness/watermark được chứng minh theo key-range/shard, không suy từ `MAX(updated_at)`.
- [ ] Rule có trạng thái `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` và evidence applicability rõ.
- [ ] Expected source events/rule instances lấy từ manifest/schedule độc lập.

### 20.2. Khi stream chạy và reference thay đổi

- [ ] Mỗi decision ghi event ID/version, rule ID/version, reference snapshot/version và business as-of.
- [ ] Thiếu reference trước khi nguồn chốt là U/pending, **không tự FAIL**.
- [ ] Missing rule result sau timeout được tách khỏi U và data FAIL.
- [ ] Durable pending store có retry trigger, owner, deadline và idempotency key.
- [ ] CDC inbox, source checkpoint/offset và gap recovery không mất updates.
- [ ] Snapshot bootstrap có consistent CDC start position và interval validation.
- [ ] Reference update hồi tố kích hoạt **impact detection theo valid-time**, không chỉ theo thời điểm nhận.
- [ ] Re-evaluation giữ lịch sử cũ, phát decision version mới và supersedes lineage.
- [ ] Consumer có inbox/version guards; không áp stale version và không double-count aggregates.
- [ ] Side effects nghiệp vụ có quyền/compensation riêng; DQ revision không tự đảo thanh toán hoặc thông báo.

### 20.3. Giám sát và kết thúc xử lý sự cố

- [ ] Dashboard thể hiện source arrival, reference readiness, DQ decision coverage, U/MISSING và verified FAIL riêng.
- [ ] Độ bao phủ được tính trên **expected events/key-ranges/rule instances**, không chỉ outputs đã có.
- [ ] Theo dõi watermark lag, pending age, CDC gaps, overlap, correction backlog, consumer checkpoint lag.
- [ ] Các historical SLA breaches vẫn được ghi dù replay/backfill hiện tại đã hoàn thành.
- [ ] Reference snapshot/decision history được lưu có version, quyền và retention phù hợp.
- [ ] Có test phát event trễ, CDC lệch thứ tự, duplicate, missing key, overlap và correction hồi tố.
- [ ] Có workflow reopen/restate khi reference truth thay đổi hoặc consumer phát hiện mismatch.
- [ ] Incident chỉ đóng khi affected events, required consumers và dependent outputs được đối soát theo policy, với owner/evidence.

### 20.4. Ghi nhớ

- **Reference có thể thay đổi trong lúc event được xử lý.** Đối chiếu theo trạng thái mới nhất, theo event-time as-of và theo snapshot đã ghim là **ba cách khác nhau**, chỉ đúng khi phù hợp ngữ nghĩa nghiệp vụ.
- **Đừng biến thiếu tham chiếu thành dữ liệu sai trước khi có bằng chứng độ bao phủ nguồn.** Sau khi source/interval đã chốt và closed-world policy được chứng minh, một key không tồn tại mới có thể là FAIL; trước đó thường là U. N/A cần chứng cứ rule không áp dụng, còn job timeout tạo MISSING_RESULT ở tầng thu thập.
- **Valid time không phải recorded time.** Sửa hồi tố có thể làm PASS ngày hôm qua chuyển thành FAIL hôm nay mà không sửa event; lưu cả phiên bản reference và decision history để giải thích và khắc phục.
- **Watermark, CDC offset và readiness manifest không thay thế nhau.** Kiểm đúng source/tenant/key-range, lưu checkpoint, xử lý event/reference đến muộn hoặc không đúng thứ tự.
- **Revision phải lan tới consumer một cách idempotent.** Re-evaluate impacted event-time intervals, ghi ledger + outbox có version, cập nhật projection/aggregates, đối soát checkpoint và giữ lịch sử.
- Với **DATA_QUALITY**, kết hợp data profiling, temporal SQL PostgreSQL, Java 17, quality rules, monitoring và incident runbook để đánh giá **tính đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu streaming, kể cả khi nguồn tham chiếu biến động và có correction hồi tố.
