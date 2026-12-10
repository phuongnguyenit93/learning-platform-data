# Thiết kế kết quả kiểm tra gồm mã quy tắc, bằng chứng và phạm vi lỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế **kết quả kiểm tra chất lượng dữ liệu có cấu trúc**, thay vì chỉ trả một giá trị boolean hoặc chuỗi thông báo lỗi.
2. Gán **mã quy tắc ổn định**, phiên bản, khía cạnh chất lượng, mức độ nghiêm trọng và trạng thái kết quả đúng ngữ nghĩa.
3. Ghi **bằng chứng có thể kiểm chứng**: giá trị quan sát, điều kiện kỳ vọng, khóa thực thể, nguồn tham chiếu, thời điểm, phiên bản và phương pháp đánh giá.
4. Xác định chính xác **phạm vi lỗi** ở mức trường, bản ghi, nhóm khóa, phân vùng, cửa sổ thời gian, tập dữ liệu hoặc quan hệ giữa các hệ thống.
5. Tính các chỉ số từ tập kết quả mà không đếm trùng, làm sai mẫu số hoặc biến trường hợp **chưa đánh giá được** thành “đạt”.
6. Hiện thực mô hình kết quả và ví dụ tạo kết quả bằng **SQL/PostgreSQL** và **Java**, phục vụ cách ly bản ghi, cảnh báo và giám sát pipeline.

**Ngữ cảnh:** Trong module **DATA_QUALITY**, chất lượng dữ liệu được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, không dừng ở việc xác nhận định dạng. Sau data profiling và thiết kế quy tắc, hệ thống phải giải thích được **quy tắc nào đã chạy, thất bại ở đâu, dựa trên bằng chứng gì, ảnh hưởng bao nhiêu dữ liệu và ai cần xử lý**. Đây là mục tiêu của bài thuộc chương **Quy tắc chất lượng**.

## 1. Vì sao kết quả chỉ có PASS/FAIL là chưa đủ?

Giả sử pipeline ghi nhận đơn hàng trả về:

```text
shipping_address_check = false
```

Kết quả này không cho biết đơn nào thiếu địa chỉ, điều kiện nào khiến địa chỉ bắt buộc, dữ liệu thuộc batch nào, quy tắc dùng phiên bản nào hoặc liệu đã có bằng chứng đủ tin cậy hay chưa. Khi có 10.000 đơn, một giá trị `false` cho toàn batch càng khó giúp xác định các đơn cần xử lý.

Một kết quả hữu ích hơn phải trả lời được:

| Câu hỏi | Thông tin bắt buộc |
| --- | --- |
| **Đang kiểm tra điều gì?** | `rule_id`, `rule_version`, mô tả kỳ vọng và loại chất lượng |
| **Đánh giá đối tượng nào?** | Dataset, grain, khóa bản ghi/nhóm, trường và phạm vi thời gian |
| **Kết luận là gì?** | `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE`, `ERROR` theo ngữ nghĩa đã công bố |
| **Tại sao kết luận như vậy?** | Điều kiện so sánh, giá trị đo, ngưỡng, bằng chứng và nguồn tham chiếu |
| **Lỗi ảnh hưởng đến đâu?** | Một trường/bản ghi, tập khóa, partition, cửa sổ, dataset, hoặc hệ thống tiêu thụ nào |
| **Có thể tái hiện không?** | `run_id`, `snapshot_id`, `as_of`, `rule_version`, thời điểm chạy và nguồn dữ liệu |
| **Ai chịu trách nhiệm?** | Owner quy tắc, owner nguồn, mức độ nghiêm trọng, hướng xử lý và trạng thái khắc phục |

Kết quả kiểm tra phải phục vụ cả **kỹ sư tìm nguyên nhân**, **người vận hành xử lý**, **nhà phân tích đọc chỉ số** và **người kiểm toán tái hiện kết luận**. Chỉ ghi một cột `is_valid` không đủ cho các nhu cầu đó.

## 2. Phân biệt quy tắc, lần chạy, kết quả, bằng chứng và sự cố

Các khái niệm liên quan nhưng không đồng nhất:

- **Rule definition:** hợp đồng mô tả điều kiện nghiệp vụ cần kiểm tra, đầu vào, phạm vi áp dụng, mã, phiên bản và mức độ xử lý.
- **Evaluation run:** một lần thực thi bộ quy tắc trên một phiên bản dữ liệu tại thời điểm xác định; có `run_id` và trạng thái chạy.
- **Rule result:** kết luận của **một quy tắc đối với một đối tượng hoặc nhóm được đánh giá** trong một run; có outcome, scope và evidence.
- **Evidence:** dữ liệu/nguồn chứng minh kết luận của phép kiểm tra; có thể lưu trực tiếp dưới dạng an toàn hoặc dẫn tới kho chứng cứ có quyền truy cập.
- **Incident/violation case:** hồ sơ theo dõi và khắc phục một hay nhiều kết quả lỗi, có thể được nhóm xuyên nhiều lần chạy.
- **Metric:** giá trị tổng hợp như tỷ lệ thất bại, số bản ghi lỗi hoặc coverage, được tính từ tập kết quả và định nghĩa rõ mẫu số.

Ví dụ một đơn thiếu địa chỉ xuất hiện trong ba lần chạy liên tiếp có thể sinh **ba rule results** (mỗi `run_id` một kết quả), nhưng hệ thống quản lý sự cố chỉ cần **một hồ sơ đang mở** cho cùng nguyên nhân và thực thể. Ngược lại, một run có thể chứa hàng nghìn kết quả lỗi mà chỉ số dashboard hiển thị một dòng tổng hợp.

```mermaid
flowchart TD
    A["Rule definition + version"] --> C["Evaluation run + snapshot"]
    B["Dataset + reference data"] --> C
    C --> D["Rule results: outcome + scope + evidence"]
    D --> E["Metrics: counts / rates / coverage"]
    D --> F["Quarantine / incident / remediation"]
    F --> G["Fix + re-evaluation"]
    G --> D
    E --> H["Monitoring + alert"]
```

## 3. Mã quy tắc ổn định và phiên bản

**`rule_id`** là định danh ổn định cho **nghĩa của một quy tắc** trong hệ thống, không nên tạo mới theo thứ tự chạy hoặc số dòng dữ liệu. Một quy ước minh họa:

```text
DQ.<DOMAIN>.<ENTITY>.<ASSERTION>

DQ.ORDER.DELIVERY_ADDRESS_REQUIRED
DQ.ORDER.UNIQUE_CURRENT_ORDER_ID
DQ.PAYMENT.AMOUNT_MATCHES_SETTLEMENT
DQ.PIPELINE.EVENT_AVAILABLE_WITHIN_SLA
```

Tên mã nên đủ dễ hiểu để liên kết với tài liệu, nhưng **không dùng tên mã thay thế nội dung quy tắc**. Một contract của quy tắc cần mô tả rõ:

| Trường rule definition | Ví dụ | Vai trò |
| --- | --- | --- |
| `rule_id` | `DQ.ORDER.DELIVERY_ADDRESS_REQUIRED` | Liên kết ổn định giữa các lần chạy |
| `rule_version` | `1.2.0` | Xác định chính xác logic và các tham số ở lần chạy |
| `dimension` | `COMPLETENESS` | Đầy đủ; hoặc VALIDITY, ACCURACY, CONSISTENCY, UNIQUENESS, TIMELINESS |
| `target` và `grain` | `orders_current`, một dòng cho một đơn | Định nghĩa đối tượng được kiểm tra |
| `applicability` | Đơn cần giao và đã đủ điều kiện tạo vận đơn | Xác định khi nào quy tắc thực sự áp dụng |
| `expected_condition` | `shipping_address` không rỗng sau chuẩn hóa được duyệt | Điều kiện pass/fail |
| `reference_policy` | Không cần nguồn tham chiếu ngoài | Nếu có nguồn thì cần source/version và thời điểm hiệu lực |
| `severity_policy` | `HIGH` nếu chặn tạo vận đơn | Hướng xử lý theo tác động thực tế |
| `owner` | Nhóm quản lý đơn hàng | Người chịu trách nhiệm giải quyết |
| `effective_from`, `effective_to` | Mốc hiệu lực của quy tắc | Không đánh giá dữ liệu lịch sử bằng logic mới một cách âm thầm |

**Khi nào thay version?** Khi đổi điều kiện “đã đủ điều kiện giao”, thay ngưỡng SLA, sửa quy tắc làm tròn, thay bộ mã hoặc quy tắc chuẩn hóa có thể đổi kết luận, phải cập nhật version và lưu lịch sử. Nếu thay đổi mang ý nghĩa hoàn toàn khác, có thể cần một `rule_id` mới; hai rule mang cùng ID nhưng diễn giải khác nhau sẽ khiến xu hướng lịch sử mất giá trị.

Không gắn `rule_id` với một bản ghi cụ thể: cùng mã phải được áp dụng cho nhiều đối tượng. Khóa định danh từng **rule result** có thể được tạo từ `run_id + rule_id + rule_version + scope_type + scope_key`, với cách mã hóa chuẩn hóa và duy nhất. `rule_id` không thay thế `result_id`.

## 4. Contract kết quả kiểm tra: các trường cốt lõi

Một mô hình linh hoạt nên phân biệt **trường bắt buộc cho mọi kết quả** với **trường tùy mức phạm vi**. Bảng sau là **schema khuyến nghị cho bài thực hành**, không phải một chuẩn bắt buộc của mọi công cụ:

| Nhóm | Trường | Ý nghĩa |
| --- | --- | --- |
| Định danh | `result_id` | Định danh kết quả, duy nhất trong kho kết quả; có thể suy ra nhất quán từ run/rule/scope |
| Định danh | `run_id`, `rule_id`, `rule_version` | Liên kết lần đánh giá và đúng logic quy tắc |
| Phân loại | `dimension`, `severity` | Khía cạnh chất lượng và mức ảnh hưởng; severity độc lập outcome |
| Đầu vào | `dataset`, `data_snapshot_id`, `source_system` | Nguồn và phiên bản dữ liệu được kiểm tra |
| Đầu vào | `event_window_start`, `event_window_end`, `as_of` | Cửa sổ nghiệp vụ dạng nửa mở và cutoff đánh giá |
| Phạm vi | `scope_type`, `scope_key`, `grain` | Cấp độ và khóa nhận diện vùng dữ liệu được kiểm tra |
| Phạm vi | `affected_field`, `affected_ids_ref` | Trường bị ảnh hưởng và nơi lưu danh sách bản ghi bị lỗi nếu cần |
| Kết luận | `outcome`, `reason_code` | Kết quả và mã giải thích nguyên nhân/không thể đánh giá |
| Kết luận | `observed_value`, `expected_condition`, `threshold` | Quan sát so với kỳ vọng/ngưỡng, phù hợp kiểu dữ liệu |
| Tập đánh giá | `total_count`, `eligible_count`, `evaluated_count`, `failed_count` | Mẫu số/tử số cho kết quả tổng hợp; không bắt buộc cho mỗi kết quả cấp dòng |
| Bằng chứng | `evidence_ref`, `evidence_summary`, `reference_version` | Chứng cứ truy vết, có thể đặt trong kho bảo vệ riêng |
| Truy vết | `evaluated_at`, `engine_version`, `query_or_code_version` | Giải thích kết quả và khả năng tái hiện |
| Xử lý | `owner`, `remediation_state` | Điều phối xử lý; có thể nằm ở hệ thống incident riêng |

**Các kiểu dữ liệu nên rõ ràng.** Mốc thời gian dùng kiểu timestamp có múi giờ; số tiền dùng decimal/NUMERIC; `scope_key` có thể là JSON object với tên khóa công khai, hoặc bộ khóa đã được schema hóa. Nếu dùng JSON, cần thống nhất kiểu và thứ tự canonicalization khi tạo định danh; không dựa vào cách render bất kỳ để tạo hash bền vững.

Một kết quả ở cấp trường không nhất thiết có `failed_count`; kết quả ở cấp batch có thể không có `affected_field`; kết quả tham chiếu không đủ dữ liệu không nên điền `observed_value = 0` chỉ để đủ schema. Những trường không áp dụng phải có định nghĩa rõ và sử dụng `null` phù hợp, không bịa giá trị.

### Ví dụ cấu trúc một kết quả FAIL

Đây là JSON **minh họa**. Bản ghi `O-102` thuộc lô được đánh giá, đơn giao hàng đã thanh toán nhưng địa chỉ trống:

```json
{
  "result_id": "run-20261210-a|DQ.ORDER.DELIVERY_ADDRESS_REQUIRED|1.2.0|row-102",
  "run_id": "run-20261210-a",
  "rule_id": "DQ.ORDER.DELIVERY_ADDRESS_REQUIRED",
  "rule_version": "1.2.0",
  "dimension": "COMPLETENESS",
  "severity": "HIGH",
  "dataset": "orders_current",
  "data_snapshot_id": "orders-snapshot-20261210-1200",
  "scope_type": "FIELD",
  "scope_key": {
    "source_system": "checkout",
    "order_row_id": 102,
    "order_id": "O-102",
    "field": "shipping_address"
  },
  "outcome": "FAIL",
  "reason_code": "REQUIRED_FIELD_EMPTY",
  "expected_condition": "Nonblank address for a paid delivery order",
  "observed_value": {
    "is_null": false,
    "blank_after_trim": true
  },
  "evidence_summary": {
    "delivery_method": "SHIP",
    "order_status": "PAID",
    "field_path": "shipping_address"
  },
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "owner": "order-data-owner"
}
```

Phần `observed_value` chỉ chứa **thuộc tính chứng minh trường trống**, không ghi nguyên văn địa chỉ cá nhân vào kết quả chất lượng. Trong hệ thống thật, `order_id`, `source_system` và định danh bản ghi cũng phải được kiểm soát quyền xem theo chính sách áp dụng.

## 5. Thiết kế trạng thái kết quả: kết luận chính xác đến đâu?

Mô hình kết quả nên phân biệt ít nhất năm trạng thái:

| `outcome` | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `PASS` | Đã đánh giá bằng điều kiện phù hợp và đạt | Đơn phải giao có địa chỉ đủ theo quy tắc |
| `FAIL` | Đã đánh giá và vi phạm điều kiện | Đơn `PAID` phải giao nhưng địa chỉ trống |
| `SKIPPED` | Quy tắc không áp dụng theo điều kiện đã định | Đơn nhận tại cửa hàng không cần địa chỉ giao hàng |
| `INDETERMINATE` | Quy tắc có thể áp dụng nhưng thiếu chứng cứ/điều kiện để kết luận | Không biết loại giao hàng, thiếu nguồn chuẩn, tham chiếu chưa cập nhật |
| `ERROR` | Không thể thực thi/đánh giá đúng vì lỗi kỹ thuật | Truy vấn lỗi, hết timeout, đọc bảng tham chiếu thất bại |

Với batch rỗng, có thể lưu một kết quả tổng hợp `INDETERMINATE` với `reason_code=NO_DATA` hoặc trạng thái batch `NO_DATA` riêng. Không tự báo `PASS` khi không có đối tượng đủ điều kiện mà cũng không có bằng chứng xác nhận đó là tình trạng mong đợi.

**`severity` không phải outcome.** Một vi phạm `FAIL` có thể có mức `LOW` nếu ảnh hưởng nhỏ, `HIGH` khi làm kẹt giao hàng, hoặc `CRITICAL` nếu có nguy cơ chuyển tiền sai. Ngược lại, `ERROR` của một quy tắc thiết yếu cũng có thể cần cảnh báo nghiêm trọng vì pipeline mất khả năng giám sát.

**`reason_code` không thay outcome.** Ví dụ cùng `INDETERMINATE` nhưng một trường hợp thiếu ID (`MISSING_BUSINESS_KEY`), một trường hợp tham chiếu chưa sẵn sàng (`REFERENCE_NOT_READY`); chúng cần hướng xử lý khác nhau.

Không gộp `SKIPPED`, `INDETERMINATE` và `ERROR` vào `PASS` để làm đẹp tỷ lệ. Nếu quy tắc chỉ áp dụng trên một nhóm con, xác định `eligible_count` từ **điều kiện áp dụng** trước khi tính tỷ lệ đạt.

### Minh họa phân loại có điều kiện

Quy tắc: “Đơn `SHIP` đã `PAID` hoặc `READY_TO_SHIP` phải có địa chỉ giao hàng không trống.”

| Dòng | `delivery_method` | `status` | `shipping_address` | Outcome |
| --- | --- | --- | --- | --- |
| O-1 | `SHIP` | `PAID` | `123 Example St` | `PASS` |
| O-2 | `SHIP` | `PAID` | `NULL` | `FAIL` |
| O-3 | `PICKUP` | `PAID` | `NULL` | `SKIPPED` |
| O-4 | `SHIP` | `READY_TO_SHIP` | `"   "` | `FAIL` |
| O-5 | `SHIP` | `CANCELLED` | `NULL` | `SKIPPED` |
| O-6 | `SHIP` | `READY_TO_SHIP` | `48 Sample Rd` | `PASS` |
| O-7 | `SHIP` | `NULL` | `NULL` | `INDETERMINATE` |
| O-8 | `PICKUP` | `READY_TO_SHIP` | `NULL` | `SKIPPED` |

Trong ví dụ này, tập đã đánh giá thực sự là **4** dòng (`PASS=2`, `FAIL=2`), nên tỷ lệ lỗi trên tập được đánh giá là **2/4 = 50%**. Có **3** dòng được bỏ qua có chủ đích và **1** dòng chưa xác định được điều kiện áp dụng. Tỷ lệ `2/8 = 25%` trên toàn batch trả lời câu hỏi khác; không được công bố là “tỷ lệ đơn giao hàng lỗi địa chỉ” nếu mẫu số 8 còn chứa đơn không cần giao.

## 6. Phạm vi lỗi: lỗi ở đâu và lan đến đâu?

**Scope** có hai lớp thông tin:

1. **Evaluation scope:** quy tắc được áp dụng trên phạm vi nào, ví dụ batch đơn thanh toán ngày 09/12.
2. **Failure scope:** trong phạm vi đó **chính xác những trường/bản ghi/nhóm nào** vi phạm; đây là đối tượng cần sửa hoặc cần xác minh.

Nếu chỉ lưu `dataset=orders` mà không lưu khóa dòng hoặc nhóm thất bại, người vận hành không thể tìm bản ghi. Nếu chỉ lưu `order_id` mà quy tắc thật đo trên toàn ngày, người đọc dễ suy diễn sai rằng mọi lỗi đều có thể quy về một đơn.

| `scope_type` | Grain của kết quả | Ví dụ lỗi | Bằng chứng/phạm vi tối thiểu |
| --- | --- | --- | --- |
| `FIELD` | Một trường trong một bản ghi | `shipping_address` trống | Khóa dòng, field path, trạng thái null/blank |
| `ROW` | Một bản ghi logic | `amount_vnd` âm đối với đơn phải thu | Khóa bản ghi, trạng thái nghiệp vụ, điều kiện bị vi phạm |
| `KEY_GROUP` | Nhóm dòng cùng khóa được kiểm tra tính duy nhất | Hai bản ghi hiện hành cùng `order_id` | Khóa, số dòng, danh sách ID dòng hoặc evidence ref |
| `RELATIONSHIP` | Quan hệ giữa hai/tập nguồn | `order.customer_id` không tìm thấy trong khách hàng có hiệu lực | Khóa quan hệ, nguồn đích, thời điểm và kết quả join |
| `PARTITION` | Một phân vùng vật lý/logic | Partition ingest thiếu manifest | Partition key, expected/observed count, ready status |
| `WINDOW` | Một khoảng thời gian | p95 event-to-available vượt SLA | `[start,end)`, timezone, mẫu số, p95, threshold |
| `DATASET` | Cả tập dữ liệu/snapshot | Tỷ lệ mã trạng thái lỗi vượt 2% | Snapshot, quy tắc tổng hợp, tử số/mẫu số, ngưỡng |
| `PIPELINE` | Toàn tuyến xử lý hoặc lần chạy | Dữ liệu cập nhật trễ hơn mục tiêu | Job/run ID, điểm đo, thời gian cập nhật, lịch kỳ vọng |

**Đừng suy diễn mọi bản ghi trong phạm vi tổng hợp đều lỗi.** Nếu một partition 10.000 dòng có tỷ lệ mã ngoài miền 3%, kết quả `FAIL` ở cấp `PARTITION` chỉ nói **quy tắc ngưỡng của partition không đạt**. Nó không nói cả 10.000 dòng sai. Cần cung cấp bằng chứng số lượng 300 dòng và tham chiếu tới tập ID lỗi; chỉ đánh dấu những dòng vi phạm thật nếu có phép đánh giá cấp dòng.

Một nhóm khóa trùng 3 dòng có thể biểu diễn **3 dòng thuộc nhóm vi phạm** nhưng chỉ có **2 dòng dư** nếu kỳ vọng đúng một dòng cho mỗi khóa. Hai số khác nhau, nên sử dụng tên metric rõ ràng:

```text
duplicate_key_groups = 1
rows_in_duplicate_groups = 3
excess_rows = 3 - 1 = 2
```

Với `RELATIONSHIP`, cần giữ khóa của **hai phía** và phiên bản nguồn liên quan. Một phép nối trả về nhiều dòng do quan hệ một-nhiều hợp lệ chưa phải lỗi trùng; phải xác định đúng **grain và cardinality kỳ vọng**.

### Phạm vi lỗi xuyên nguồn và theo thời gian

Một sự kiện `event_at` ngày 09/12 nhưng `available_at` ngày 10/12 có thể nằm ở **cửa sổ nghiệp vụ 09/12** và **partition ingest 10/12**. Kết quả cần giữ cả hai nếu chúng quan trọng cho điều tra. Dùng khoảng nửa mở `[start,end)` để tránh đếm sự kiện đúng ranh giới hai cửa sổ hai lần.

Các sự kiện chưa từng tới đích **không có khóa dòng ở đích**; không thể tạo bằng chứng cấp dòng chỉ từ bảng đích. Phải dùng **manifest/danh sách ID từ nguồn** hoặc kết quả đối soát để ghi `MISSING_AT_DESTINATION` cho đúng các ID kỳ vọng. Khi chỉ có tổng count nguồn, chỉ có thể kết luận ở phạm vi tổng hợp, không tự bịa danh sách ID thiếu.

## 7. Bằng chứng: đủ để giải thích, đủ an toàn để lưu

Evidence cần chứng minh được ba điều:

- **Quan sát:** Dữ liệu tại thời điểm đo thật sự có gì? Ví dụ `shipping_address` trống hoặc dòng cùng khóa xuất hiện ba lần.
- **Kỳ vọng:** Tại sao điều đó là vi phạm? Ví dụ trạng thái `PAID` và phương thức `SHIP` theo rule version buộc phải có địa chỉ.
- **Truy vết:** Lấy dữ liệu từ đâu, ở phiên bản nào, so sánh với nguồn nào và đã dùng logic gì?

| Nhóm chứng cứ | Ví dụ | Hướng lưu |
| --- | --- | --- |
| Thuộc tính đã quan sát | `is_null=true`, số dòng = 3, độ trễ = 37 phút | Dạng dữ liệu có kiểu; tránh chuyển tất cả thành chuỗi |
| Điều kiện kỳ vọng | `required_when=SHIP_AND_PAID`, `max_latency_minutes=30` | Gắn `rule_version` và tham số |
| Dòng/nhóm liên quan | `order_row_id=102`, `duplicate_key=O-9` | Khóa có kiểm soát, danh sách ID có thể để riêng |
| Bằng chứng tham chiếu | Giao dịch cổng thanh toán đã xác nhận, danh mục mã được duyệt | `reference_source`, ID, snapshot và thời điểm hiệu lực |
| Vết pipeline | `run_id`, `source_partition`, `job_commit_id`, offset | Tái hiện dòng chảy và phát hiện điểm phát sinh lỗi |
| Bằng chứng tổng hợp | `failed_count=25` trên `eligible_count=1000` | Gắn cửa sổ, cutoff, query version và phạm vi lọc |

**Nguồn đối chiếu không tự động là ground truth.** Ví dụ so đơn hàng với bản sao lấy từ chính bảng đơn chỉ chứng minh hai bản sao nhất quán. Muốn kiểm chứng **tính chính xác của tiền thực thu**, cần nguồn chứng cứ có thẩm quyền như sự kiện thanh toán đã được xác nhận/đối soát, ở **cùng khóa, cùng thời điểm và cùng định nghĩa tiền ròng/gộp**.

### Không đưa dữ liệu nhạy cảm vào bằng chứng vượt nhu cầu

Với dữ liệu địa chỉ, email, số điện thoại, giấy tờ định danh hoặc giao dịch:

- Ưu tiên lưu **cờ null/blank, độ dài, loại vi phạm, giá trị đã che/mã hóa hoặc hash phù hợp**, thay vì nguyên văn giá trị.
- Nếu buộc phải lưu giá trị gốc để điều tra, dùng **evidence store riêng** có phân quyền, mã hóa, nhật ký truy cập và thời hạn lưu phù hợp.
- Tránh hiển thị giá trị nhạy cảm trong message, metrics label, exception, dashboard công khai hoặc log.
- **Hash không tự biến dữ liệu cá nhân thành không nhạy cảm**; với không gian giá trị nhỏ hoặc dễ đoán, vẫn có nguy cơ suy ra giá trị. Cần cân nhắc HMAC/salt, chính sách và mục đích sử dụng.

Với bằng chứng tổng hợp ở hàng triệu dòng, không cần nhúng toàn bộ bản ghi vi phạm vào một JSON: lưu `failed_count` và `evidence_ref` trỏ đến danh sách ID/query snapshot có quyền truy cập. Nên có **sample có phương pháp lấy mẫu rõ ràng** để điều tra nhanh, nhưng sample không thể thay cho con số tổng hoặc danh sách đầy đủ nếu cần xử lý chính xác.

## 8. Thiết kế kết quả để tính chỉ số mà không đếm sai

Một quy tắc có thể chạy ở nhiều cấp độ. Cần quyết định trước **mỗi result đại diện cho một đối tượng nào** và **một đối tượng có thể sinh nhiều kết quả không**.

### 8.1. Quy tắc cấp dòng

Nếu một rule kiểm tra 1.000 dòng và ghi đúng một outcome cho mỗi dòng, ta có thể tính:

\[
\text{Evaluated count}=\text{PASS count}+\text{FAIL count}
\]

\[
\text{Failure rate}_{evaluated}=
\frac{\text{FAIL count}}{\text{PASS count}+\text{FAIL count}}\times100\%
\]

Đồng thời cần công bố `SKIPPED`, `INDETERMINATE` và `ERROR` riêng. Không nên gọi `failure_rate_evaluated` là tỷ lệ “toàn bộ dữ liệu sai” nếu một phần đáng kể dữ liệu **chưa được đánh giá**.

Có thể thêm:

\[
\text{Evaluation coverage}=
\frac{\text{PASS count}+\text{FAIL count}}{\text{Tổng dòng trong tập mục tiêu}} \times100\%.
\]

Lưu ý `evaluation_coverage` ở đây là **độ bao phủ phép đánh giá**, khác với **độ bao phủ sự kiện nguồn đã tới đích**. Nếu bài toán sử dụng mẫu số **các dòng mà quy tắc áp dụng**, phải định nghĩa `eligible_count` và cách xử lý trạng thái chưa xác định điều kiện áp dụng.

### 8.2. Một dòng vi phạm nhiều quy tắc

Giả sử `O-102` vừa thiếu địa chỉ vừa có `amount_vnd` không hợp lệ. Hai rule tạo **hai kết quả FAIL**, nhưng chỉ có **một dòng duy nhất bị ảnh hưởng**. Do đó:

- `failed_rule_results = 2`: số cặp `(rule, dòng)` thất bại.
- `distinct_failed_rows = 1`: số dòng khác nhau có ít nhất một lỗi.

Đừng cộng `failed_count` của các rule rồi gọi đó là “số bản ghi bẩn”; có thể đếm trùng. Chỉ số cấp quy tắc phục vụ phân tích loại vi phạm; chỉ số cấp thực thể cần `COUNT(DISTINCT business_key)` hoặc khóa kỹ thuật thích hợp.

### 8.3. Quy tắc ngưỡng tổng hợp

Một rule `PARTITION` có điều kiện “tỷ lệ mã ngoài miền phải dưới 0,5%” cần lưu:

```text
eligible_count = 10000
failed_row_count = 70
observed_invalid_rate = 0.7%
threshold = 0.5%
outcome = FAIL
scope_type = PARTITION
```

Ở đây **`failed_row_count=70`** là số dòng vi phạm điều kiện cấp dòng; **`outcome=FAIL`** là kết luận về **ngưỡng trên cả partition**. Không được suy ra “10.000 kết quả FAIL”. Nếu partition chưa sẵn sàng hoặc tham chiếu chưa được cập nhật, outcome thích hợp có thể là `INDETERMINATE` với `reason_code=REFERENCE_NOT_READY`.

### 8.4. Tương quan với tác động nghiệp vụ

Severity và ưu tiên sửa nên xem thêm **thực thể quan trọng, hệ thống tiêu thụ và hành động có thể bị sai**. Một lỗi số tiền của một giao dịch đã quyết toán có thể quan trọng hơn hàng nghìn lỗi viết hoa trường mô tả. Tập lỗi cần liên kết tới doanh thu, giao hàng, đối soát hoặc báo cáo khi có căn cứ, nhưng không tự quy mọi kết quả `FAIL` thành tổn thất tài chính.

## 9. SQL/PostgreSQL: tạo kết quả kiểm tra ở cấp trường

Giả sử `orders_current` là **snapshot một dòng cho một đơn hàng**; các cột:

```text
orders_current(
    order_row_id BIGINT PRIMARY KEY,
    order_id TEXT,
    source_system TEXT,
    ingestion_batch_id TEXT,
    delivery_method TEXT,
    status TEXT,
    shipping_address TEXT,
    data_snapshot_id TEXT
)
```

Trong ví dụ, `delivery_method` thuộc `SHIP` hoặc `PICKUP`; `status` gồm `PAID`, `READY_TO_SHIP` và `CANCELLED`. Nếu thiếu `delivery_method` hoặc `status`, ta **chưa đủ thông tin áp dụng rule**. Khi đã biết đơn thuộc `PICKUP` hoặc `CANCELLED`, rule địa chỉ giao hàng được `SKIPPED`. Những lựa chọn này là **ngữ nghĩa nghiệp vụ giả định**, cần thay theo hợp đồng thực tế.

### 9.1. Ghi một outcome cho mỗi dòng, giữ bằng chứng an toàn

```sql
-- PostgreSQL. Một kết quả trên mỗi dòng của snapshot/batch.
WITH params AS (
    SELECT
        'batch-20261210-01'::text AS batch_id,
        'run-20261210-a'::text AS run_id,
        TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
),
scoped AS (
    SELECT o.*, p.run_id, p.as_of
    FROM orders_current AS o
    CROSS JOIN params AS p
    WHERE o.ingestion_batch_id = p.batch_id
),
classified AS (
    SELECT
        s.*,
        CASE
            WHEN delivery_method IS NULL OR status IS NULL
                THEN 'INDETERMINATE'
            WHEN delivery_method <> 'SHIP'
              OR status NOT IN ('PAID', 'READY_TO_SHIP')
                THEN 'SKIPPED'
            WHEN shipping_address IS NULL
              OR BTRIM(shipping_address) = ''
                THEN 'FAIL'
            ELSE 'PASS'
        END AS outcome
    FROM scoped AS s
)
SELECT
    run_id,
    'DQ.ORDER.DELIVERY_ADDRESS_REQUIRED'::text AS rule_id,
    '1.2.0'::text AS rule_version,
    'COMPLETENESS'::text AS dimension,
    'FIELD'::text AS scope_type,
    jsonb_build_object(
        'source_system', source_system,
        'order_row_id', order_row_id,
        'order_id', order_id,
        'field', 'shipping_address'
    ) AS scope_key,
    data_snapshot_id,
    as_of,
    outcome,
    CASE
        WHEN outcome = 'FAIL' THEN 'REQUIRED_FIELD_EMPTY'
        WHEN outcome = 'INDETERMINATE'
            THEN 'MISSING_APPLICABILITY_CONTEXT'
        WHEN outcome = 'SKIPPED' THEN 'RULE_NOT_APPLICABLE'
        ELSE 'CONDITION_SATISFIED'
    END AS reason_code,
    'Nonblank address when SHIP and status is PAID or READY_TO_SHIP'
        AS expected_condition,
    jsonb_build_object(
        'address_is_null', shipping_address IS NULL,
        'address_blank_after_trim',
            shipping_address IS NOT NULL
            AND BTRIM(shipping_address) = ''
    ) AS observed_value,
    jsonb_build_object(
        'delivery_method', delivery_method,
        'status', status,
        'column', 'shipping_address'
    ) AS evidence_summary
FROM classified
ORDER BY order_row_id;
```

**Các điểm cần hiểu:**

1. Kết quả có **`scope_type=FIELD`** cùng khóa dòng và tên trường; không cần công bố nguyên văn địa chỉ.
2. `INDETERMINATE` xuất hiện khi thiếu ngữ cảnh bắt buộc. Trong hệ thống có quy tắc bổ sung, có thể phát ra lỗi `MISSING_DELIVERY_METHOD`/**`MISSING_STATUS`** theo rule riêng để giải thích nguyên nhân gốc.
3. `SKIPPED` biểu diễn rule không áp dụng, không phải `PASS`. `PASS` chỉ được ghi khi đã xác định rule áp dụng và địa chỉ hợp lệ theo phép kiểm tra đang xét.
4. Dòng `shipping_address='  '` bị coi là trống sau `BTRIM`. Nếu cần chuẩn hóa Unicode/địa chỉ hợp lệ có nội dung thực, phải có logic và version khác; rule ở đây kiểm tra **độ đầy đủ**, chưa xác minh địa chỉ ngoài đời thật.
5. `data_snapshot_id` giả định trỏ tới snapshot bất biến hoặc có thể tái hiện. Chỉ lưu mốc `as_of` không đủ khi dữ liệu bị ghi đè tại chỗ.

Một bước vận hành có thể ghi SELECT này vào bảng `dq_rule_results` với schema đã công bố. Không nên dùng `INSERT` lặp mỗi lần retry mà không có khóa duy nhất/idempotency cho `(run_id,rule_id,rule_version,scope_type,scope_key)`; nếu không một dòng lỗi sẽ sinh nhiều kết quả và làm phồng số lượng vi phạm.

### 9.2. Tổng hợp outcome theo mẫu số phù hợp

Giả sử kết quả cấp dòng được lưu ở bảng:

```text
dq_rule_results(
    run_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    scope_type TEXT,
    scope_key JSONB,
    outcome TEXT,
    reason_code TEXT
)
```

Truy vấn thống kê cho một rule trong một run:

```sql
SELECT
    run_id,
    rule_id,
    COUNT(*) AS total_results,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'SKIPPED') AS skipped,
    COUNT(*) FILTER (
        WHERE outcome = 'INDETERMINATE'
    ) AS indeterminate,
    COUNT(*) FILTER (WHERE outcome = 'ERROR') AS errors,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS failure_pct_on_evaluated
FROM dq_rule_results
WHERE run_id = 'run-20261210-a'
  AND rule_id = 'DQ.ORDER.DELIVERY_ADDRESS_REQUIRED'
  AND scope_type = 'FIELD'
GROUP BY run_id, rule_id;
```

Truy vấn giả định **một kết quả duy nhất trên mỗi đối tượng cho rule/run**. Nếu kho kết quả có nhiều version/rerun hoặc event append kết quả, phải lọc đúng `rule_version` và chọn phiên bản kết quả có hiệu lực trước khi đếm. Với các kết quả `PARTITION` và `FIELD` trong cùng bảng, luôn lọc đúng `scope_type` và grain; nếu không một kết luận tổng hợp có thể bị đếm chung với hàng nghìn dòng con.

## 10. SQL: phát hiện nhóm khóa trùng và tạo bằng chứng ở cấp nhóm

Giả sử bảng `orders_current` có quy tắc **một dòng hiện hành cho mỗi cặp `(source_system,order_id)` trong một snapshot**. Khi đó trùng `order_id` là lỗi tính duy nhất, nhưng trong event log nhiều dòng cùng `order_id` có thể hoàn toàn hợp lệ.

```sql
WITH duplicate_groups AS (
    SELECT
        source_system,
        data_snapshot_id,
        order_id,
        COUNT(*) AS row_count,
        ARRAY_AGG(order_row_id ORDER BY order_row_id) AS row_ids
    FROM orders_current
    WHERE data_snapshot_id = 'orders-snapshot-20261210-1200'
      AND order_id IS NOT NULL
      AND BTRIM(order_id) <> ''
    GROUP BY source_system, data_snapshot_id, order_id
    HAVING COUNT(*) > 1
)
SELECT
    'DQ.ORDER.UNIQUE_CURRENT_ORDER_ID'::text AS rule_id,
    '1.0.0'::text AS rule_version,
    'UNIQUENESS'::text AS dimension,
    'KEY_GROUP'::text AS scope_type,
    jsonb_build_object(
        'source_system', source_system,
        'snapshot_id', data_snapshot_id,
        'order_id', order_id
    ) AS scope_key,
    'FAIL'::text AS outcome,
    'DUPLICATE_BUSINESS_KEY'::text AS reason_code,
    row_count,
    row_count - 1 AS excess_rows,
    to_jsonb(row_ids) AS evidence_row_ids
FROM duplicate_groups
ORDER BY row_count DESC, order_id;
```

Kết quả có một dòng cho **mỗi nhóm khóa trùng**, không phải cho mỗi đơn hay mỗi bản sao. Khi `row_count=3` thì có **1 nhóm lỗi**, **3 dòng trong nhóm trùng** và **2 dòng dư** nếu kỳ vọng một dòng. Với bảng rất lớn, không nên `ARRAY_AGG` hàng triệu khóa/dòng vào một JSON; lưu `row_count` và `evidence_ref` tới tập ID có quyền truy cập, hoặc giới hạn mẫu có khai báo kích thước.

Khóa `order_id` thiếu được lọc khỏi kiểm tra trùng ở trên để tránh gộp các `NULL` lại thành một thực thể. Cần có **quy tắc đầy đủ khóa riêng**; nếu không những dòng thiếu khóa sẽ “biến mất” khỏi báo cáo chất lượng. Nếu cùng một khóa xuất hiện ở hai nguồn được phép độc lập, cần đưa `source_system` vào scope như ví dụ, hoặc áp chính sách định danh dùng chung rõ ràng.

## 11. SQL: kiểm tra ngưỡng ở cấp batch hoặc partition

Giả sử có bảng số liệu tổng hợp theo partition:

```text
dq_partition_metrics(
    snapshot_id TEXT,
    partition_key DATE,
    source_system TEXT,
    eligible_count BIGINT,
    failed_count BIGINT,
    computed_at TIMESTAMPTZ
)
```

Quy tắc minh họa: **tỷ lệ mã trạng thái ngoài miền phải không vượt quá 0,5%** trên partition có ít nhất 100 dòng đủ điều kiện. Ngưỡng và min sample này là ví dụ, phải được quyết định theo nghiệp vụ.

```sql
WITH measured AS (
    SELECT
        snapshot_id, partition_key, source_system,
        eligible_count, failed_count, computed_at,
        CASE
            WHEN eligible_count > 0
                THEN failed_count::numeric / eligible_count
            ELSE NULL
        END AS invalid_rate
    FROM dq_partition_metrics
    WHERE snapshot_id = 'ingest-snapshot-20261210-1200'
)
SELECT
    'DQ.ORDER.STATUS_DOMAIN_RATE'::text AS rule_id,
    '1.0.0'::text AS rule_version,
    'PARTITION'::text AS scope_type,
    jsonb_build_object(
        'source_system', source_system,
        'partition_key', partition_key,
        'snapshot_id', snapshot_id
    ) AS scope_key,
    eligible_count,
    failed_count,
    ROUND(invalid_rate * 100, 3) AS observed_pct,
    0.5::numeric AS threshold_pct,
    CASE
        WHEN eligible_count = 0 THEN 'INDETERMINATE'
        WHEN eligible_count < 100 THEN 'INDETERMINATE'
        WHEN invalid_rate > 0.005 THEN 'FAIL'
        ELSE 'PASS'
    END AS outcome,
    CASE
        WHEN eligible_count = 0 THEN 'NO_DATA'
        WHEN eligible_count < 100 THEN 'INSUFFICIENT_SAMPLE'
        WHEN invalid_rate > 0.005 THEN 'THRESHOLD_EXCEEDED'
        ELSE 'WITHIN_THRESHOLD'
    END AS reason_code
FROM measured
ORDER BY partition_key, source_system;
```

Giả định các `eligible_count` và `failed_count` được tổng hợp **đúng cùng định nghĩa và grain**, `failed_count <= eligible_count`, không có số âm và dữ liệu chỉ gồm những partition đã xử lý theo snapshot. Trước khi dùng làm căn cứ ra quyết định cần kiểm tra các điều kiện chất lượng của **bảng metrics đầu vào**; nếu `failed_count > eligible_count` hoặc thiếu version, không nên trả `PASS`/`FAIL` như dữ liệu hợp lệ.

Một partition không có dòng trong bảng tổng hợp cũng sẽ **không xuất hiện** trong SELECT này. Muốn kiểm tra partition bị thiếu, phải LEFT JOIN bảng `expected_partitions`/lịch kỳ vọng và tạo kết quả `NO_DATA` hoặc `MISSING_PARTITION` theo đúng chính sách. Đừng nhầm “không có dòng metrics” với “0 lỗi”.

## 12. Java 17+: mô hình kết quả có kiểu và bằng chứng an toàn

Java có thể chạy kiểm tra tại API, consumer hoặc pipeline. Ví dụ sau sử dụng `record`, `enum` và `Map`, xác định rõ rule ID, kết quả, phạm vi và bằng chứng:

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class DeliveryAddressRule {
    enum Outcome { PASS, FAIL, SKIPPED, INDETERMINATE, ERROR }
    enum ScopeType { FIELD, ROW, KEY_GROUP, PARTITION, WINDOW, DATASET }

    record Order(
        long rowId,
        String orderId,
        String sourceSystem,
        String deliveryMethod,
        String status,
        String shippingAddress
    ) {}

    record RuleResult(
        String runId,
        String ruleId,
        String ruleVersion,
        ScopeType scopeType,
        Map<String, String> scopeKey,
        Outcome outcome,
        String reasonCode,
        Map<String, Boolean> observedFlags,
        Instant evaluatedAt
    ) {}

    private static final String RULE_ID =
        "DQ.ORDER.DELIVERY_ADDRESS_REQUIRED";
    private static final String RULE_VERSION = "1.2.0";
    private static final Set<String> REQUIRED_STATES =
        Set.of("PAID", "READY_TO_SHIP");

    static RuleResult evaluate(Order order, String runId, Instant at) {
        Objects.requireNonNull(order);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(at);

        boolean addressNull = order.shippingAddress() == null;
        boolean addressBlank = !addressNull
            && order.shippingAddress().isBlank();

        Outcome outcome;
        String reason;
        if (order.deliveryMethod() == null || order.status() == null) {
            outcome = Outcome.INDETERMINATE;
            reason = "MISSING_APPLICABILITY_CONTEXT";
        } else if (!"SHIP".equals(order.deliveryMethod())
                || !REQUIRED_STATES.contains(order.status())) {
            outcome = Outcome.SKIPPED;
            reason = "RULE_NOT_APPLICABLE";
        } else if (addressNull || addressBlank) {
            outcome = Outcome.FAIL;
            reason = "REQUIRED_FIELD_EMPTY";
        } else {
            outcome = Outcome.PASS;
            reason = "CONDITION_SATISFIED";
        }

        // Không đưa địa chỉ gốc vào evidence hoặc log.
        return new RuleResult(
            runId,
            RULE_ID,
            RULE_VERSION,
            ScopeType.FIELD,
            Map.of(
                "rowId", Long.toString(order.rowId()),
                "field", "shipping_address",
                "source", Objects.toString(order.sourceSystem(), "UNKNOWN")
            ),
            outcome,
            reason,
            Map.of(
                "addressIsNull", addressNull,
                "addressBlankAfterTrim", addressBlank
            ),
            at
        );
    }

    public static void main(String[] args) {
        Order order = new Order(
            102L, "O-102", "checkout", "SHIP", "PAID", "   "
        );
        RuleResult result = evaluate(
            order, "run-20261210-a", Instant.parse("2026-12-10T05:01:00Z")
        );
        System.out.println(result.outcome());    // FAIL
        System.out.println(result.reasonCode()); // REQUIRED_FIELD_EMPTY
    }
}
```

Ví dụ dùng `String.isBlank()` (Java 11+) để phát hiện chuỗi chỉ gồm các ký tự whitespace được Java nhận diện, trong khi SQL mẫu dùng `BTRIM`. **Hai cách chuẩn hóa không bảo đảm giống nhau trên mọi Unicode**; khi áp dụng hai engine phải có một hợp đồng chuẩn hóa chung và kiểm tra các trường hợp biên. Tập `REQUIRED_STATES` chỉ là quy tắc của bài thực hành; sản phẩm thực cần phiên bản danh mục, nguồn cấu hình và thời gian hiệu lực.

Trong hệ thống lớn, có thể tách:

- **Rule evaluator** nhận dữ liệu và reference context, trả kết luận theo một kiểu dữ liệu thống nhất.
- **Result writer** chịu trách nhiệm idempotency, batch và lưu audit.
- **Evidence service** quản lý tham chiếu chứng cứ/ẩn dữ liệu nhạy cảm.
- **Metric aggregator** tổng hợp kết quả theo grain và scope chính xác.
- **Incident handler** phát sự cố và điều phối remediation.

Không nên viết quá nhiều logic giao hàng, truy vấn bảng tham chiếu, gửi cảnh báo và gửi email ngay trong một hàm `evaluate`. Chia trách nhiệm giúp việc kiểm tra có thể lặp lại và hạn chế hành động ngoài ý muốn khi job retry.

## 13. Từ kết quả kiểm tra đến xử lý và giám sát

Một luồng vận hành phù hợp:

```mermaid
flowchart TD
    A["Nhận batch / snapshot / event window"] --> B["Xác thực rule version & reference"]
    B --> C["Chạy quy tắc theo grain đã định"]
    C --> D["Ghi result + scope + evidence"]
    D --> E["Tổng hợp metrics, coverage, lỗi"]
    D --> F{"Outcome / severity?"}
    F -->|FAIL nghiêm trọng| G["Quarantine / chặn tác vụ nguy hiểm"]
    F -->|FAIL mức thấp| H["Gắn cờ + xử lý theo lịch"]
    F -->|INDETERMINATE / ERROR| I["Điều tra ngữ cảnh hoặc hệ thống kiểm tra"]
    F -->|PASS / SKIPPED| J["Luồng tiếp tục theo policy"]
    G --> K["Xác minh, sửa nguồn, backfill"]
    H --> K
    I --> K
    K --> L["Re-evaluate với version + snapshot mới"]
    E --> M["Dashboard / SLA / alert"]
```

### Lưu kết quả lặp lại an toàn

Một lần chạy lại có thể tạo các bản ghi giống hệt; nếu không chống lặp, dashboard sẽ báo số lỗi tăng dù dữ liệu không đổi. Có thể dùng khóa duy nhất được chuẩn hóa theo `(run_id, rule_id, rule_version, scope_type, scope_key)` và thao tác `UPSERT`/`MERGE` hoặc phiên bản event bất biến. Khi chạy trên **snapshot mới**, dùng `run_id`/`snapshot_id` khác để lưu lịch sử đúng mục đích.

**Không tự xóa lịch sử lỗi khi bản ghi được sửa.** Khi lần chạy mới trả `PASS`, hồ sơ sự cố có thể chuyển `RESOLVED` sau khi downstream được đối soát; kết quả `FAIL` cũ vẫn là bằng chứng lịch sử có thời điểm. Với rule thay đổi version, cần phân biệt “dữ liệu được sửa” với “tiêu chí kiểm tra thay đổi”.

### Theo dõi các chỉ số khác nhau

| Chỉ số | Câu hỏi trả lời | Lưu ý |
| --- | --- | --- |
| `failed_rule_results` | Có bao nhiêu kết quả kiểm tra thất bại? | Một bản ghi có thể sinh nhiều FAIL |
| `distinct_failed_rows` | Bao nhiêu bản ghi riêng biệt có ít nhất một lỗi? | Cần khóa đúng grain |
| `evaluation_coverage` | Bao nhiêu đối tượng mục tiêu đã được đánh giá ra PASS/FAIL? | Không gộp SKIPPED/INDETERMINATE/ERROR |
| `indeterminate_count` | Bao nhiêu đối tượng chưa thể có kết luận? | Điều tra nguồn chuẩn, thiếu ngữ cảnh, lateness |
| `rule_execution_error_count` | Bao nhiêu phép đánh giá lỗi kỹ thuật? | Không tự diễn giải là dữ liệu đầu vào sai |
| `quarantine_backlog` | Có bao nhiêu trường hợp lỗi chưa xử lý? | Cần phân biệt lỗi mới và lỗi lặp của run khác |
| `time_to_detect` / `time_to_resolve` | Phát hiện và khắc phục mất bao lâu? | Phụ thuộc định nghĩa thời điểm bắt đầu và kết thúc |
| `reopen_count` | Bao nhiêu lỗi đã sửa nhưng tái diễn? | Giúp truy nguyên lỗi logic hoặc nguồn |

Chỉ cảnh báo dựa vào **một tỷ lệ thất bại** dễ gây báo động giả khi mẫu số rất nhỏ, batch chưa hoàn tất hoặc vừa thay version. Một alert nên đi kèm `rule_id`, phiên bản, nguồn/partition, time window, mẫu số, số lỗi, xu hướng, severity, chủ sở hữu và đường dẫn evidence có phân quyền.

## 14. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `is_valid=false` không có rule ID | Không biết điều kiện nào lỗi, khó sửa | Rule ID/version và reason code ổn định |
| Tạo rule ID từ vị trí dòng hoặc tên job tạm | ID thay đổi mỗi lần chạy | Rule registry có quản trị và version |
| Gộp `SKIPPED`/`INDETERMINATE` vào `PASS` | Đánh giá cao sai tỷ lệ chất lượng | Tách outcome và tính coverage |
| Coi mọi `ERROR` là lỗi dữ liệu | Che sự cố hệ thống kiểm tra | Phân biệt execution failure và data violation |
| Chỉ ghi tên bảng mà thiếu khóa dòng/nhóm | Không tìm được bản ghi ảnh hưởng | `scope_type`, `scope_key`, evidence ref |
| Ghi FAIL partition rồi đánh dấu mọi dòng lỗi | Phóng đại phạm vi vi phạm | Phân biệt kết luận ngưỡng và các dòng FAIL |
| Lưu toàn bộ PII thô làm evidence | Tăng rủi ro lộ dữ liệu | Tối thiểu hóa, phân quyền, mã hóa, retention |
| Dùng nguồn tham chiếu sao chép từ dữ liệu cần kiểm tra | PASS nhưng dữ liệu vẫn có thể sai | Chọn nguồn chứng cứ độc lập theo mục đích |
| Chỉ lưu thời điểm chạy mà thiếu snapshot/version | Không tái hiện được sau update/backfill | Lưu snapshot, as-of, version tham chiếu |
| Đếm tổng FAIL từ nhiều rule thành số dòng hỏng | Đếm lặp các dòng vi phạm nhiều rule | Tổng hợp theo distinct row/business key |
| Khử trùng ngay trên dữ liệu nguồn rồi không đo lỗi trùng | Mất bằng chứng duplicate và retry | Đo cả dòng vật lý và logic theo grain |
| Chỉ giữ một số mẫu lỗi rồi coi là toàn bộ | Không thể xử lý hết trường hợp | Lưu tổng chính xác và evidence ref tới tập lỗi |
| Không phân biệt current-state và event log | Báo trùng sai ở nhiều sự kiện cùng đơn | Chốt grain và khóa nghiệp vụ trước khi kiểm tra |

## 15. Bài tập thực hành

Một pipeline nhận **2.000 dòng vật lý** trong batch `B-27`. Sau khi xác định event ID hợp lệ:

- Có **20 dòng dư** do cùng event ID được gửi lại.
- Có **10 dòng thiếu ID sự kiện**, không xác định được liệu chúng có trùng nhau.
- Sau khi chọn một dòng cho mỗi ID hợp lệ và giữ 10 dòng thiếu ID, có **1.980 đối tượng để đánh giá** một quy tắc bắt buộc.
- Kết quả quy tắc đó: `PASS=1.920`, `FAIL=30`, `SKIPPED=20`, `INDETERMINATE=10`, `ERROR=0`.
- Trong 30 kết quả FAIL, có 5 trường hợp cũng vi phạm một quy tắc số tiền khác.

**Câu hỏi:**

1. Có thể nói **2.000 sự kiện duy nhất** không? Giải thích sự khác nhau giữa `received_rows`, dòng dư và bản ghi thiếu ID.
2. Tính tỷ lệ FAIL trên những đối tượng có kết luận `PASS` hoặc `FAIL`; nêu mẫu số.
3. Vì sao không thể xem tổng số kết quả FAIL của hai quy tắc là số bản ghi duy nhất bị lỗi?
4. Thiết kế một `scope_key` cho lỗi thiếu địa chỉ; những giá trị nào nên lưu trực tiếp, những giá trị nào nên đưa vào evidence store có quyền truy cập?
5. Nếu kiểm tra tính chính xác số tiền không chạy được vì bảng thanh toán chưa sẵn sàng, chọn `FAIL`, `SKIPPED`, `INDETERMINATE` hay `ERROR`? Nêu điều kiện để chọn đúng một trong hai trạng thái cuối.
6. Nếu dashboard báo `FAIL=30` ở cấp dòng và `FAIL=1` ở cấp partition do tỷ lệ lỗi vượt ngưỡng, có được báo “31 bản ghi sai” không?
7. Nêu những trường cần giữ để kiểm chứng lại kết quả `B-27` sau ba tháng, khi rule và dữ liệu nguồn đều đã được cập nhật.

**Gợi ý tự kiểm:**

- Tỷ lệ FAIL trên tập đã được đánh giá = `30/(1.920+30) = 30/1.950 ≈ 1,5385%`. Các nhóm `SKIPPED` và `INDETERMINATE` không đi vào mẫu số này.
- 20 dòng dư có thể đã bị loại khỏi tập logic theo khóa hợp lệ; 10 dòng thiếu ID **không chứng minh** 10 sự kiện khác nhau. Phải công bố mức chắc chắn.
- 5 dòng vi phạm hai rule làm số **kết quả lỗi theo rule** tăng, nhưng không tăng thêm 5 **bản ghi duy nhất** nếu chúng đã nằm trong nhóm 30.
- Chưa có bảng thanh toán **do dữ liệu tham chiếu chưa sẵn sàng** thường dẫn tới `INDETERMINATE` với `REFERENCE_NOT_READY`; nếu code/truy vấn chết bất thường khi đọc nguồn thì `ERROR` với mã lỗi thực thi.
- Một FAIL ở cấp partition là **một kết luận ngưỡng**, không phải một dòng hỏng bổ sung.

## Checklist thiết kế rule result trước khi vận hành

- [ ] `rule_id` ổn định, `rule_version` và định nghĩa ứng dụng có owner rõ.
- [ ] Khía cạnh chất lượng, điều kiện áp dụng, nguồn chuẩn và ngưỡng đúng nghiệp vụ.
- [ ] `run_id`, snapshot/cutoff, window, source và phiên bản dữ liệu truy vết được.
- [ ] `scope_type`, `scope_key` và grain đủ xác định chính xác phạm vi lỗi.
- [ ] Outcome phân biệt `PASS`, `FAIL`, `SKIPPED`, `INDETERMINATE`, `ERROR`.
- [ ] Reason code nêu được vì sao lỗi hoặc vì sao không kết luận được.
- [ ] Bằng chứng có observed/expected, nguồn tham chiếu, time/version; không lộ dữ liệu nhạy cảm.
- [ ] Mẫu số, tử số, coverage và số lỗi không bị đếm trùng giữa rule hoặc scope.
- [ ] Kết quả cấp partition/window không bị suy diễn thành mọi dòng đều sai.
- [ ] Khi sample evidence, lưu phương pháp lấy mẫu và đường dẫn tập lỗi đầy đủ nếu cần.
- [ ] Có xử lý retry/idempotency và lịch sử kết quả trước/sau sửa hoặc backfill.
- [ ] Có owner, severity, hướng xử lý, khả năng tái hiện và cảnh báo dựa trên SLA.

## Ghi nhớ

Một kết quả kiểm tra chất lượng dữ liệu hữu ích phải trả lời được **quy tắc nào**, **đã kiểm tra cái gì**, **kết luận ra sao**, **dựa vào bằng chứng nào**, **lỗi nằm ở phạm vi nào** và **có thể kiểm chứng lại bằng phiên bản dữ liệu/quy tắc nào**. **Mã quy tắc** cung cấp định danh ổn định; **bằng chứng** giải thích kết luận; **phạm vi lỗi** giúp xử lý đúng bản ghi hoặc nhóm bị ảnh hưởng. Trong **DATA_QUALITY**, việc thiết kế ba phần này thành hợp đồng có cấu trúc là nền tảng để sử dụng SQL/Java, data profiling, theo dõi sáu khía cạnh chất lượng, giám sát pipeline và sửa lỗi có kiểm soát.
