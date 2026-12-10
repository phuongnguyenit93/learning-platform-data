# Xử lý lô thất bại, chạy lại và nạp lại từng phân vùng

> **Chương:** Kiểm soát theo lô  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân loại đúng sự cố theo batch và phân vùng; chọn retry, replay hay backfill phù hợp; lập manifest đầu vào/đầu ra, kiểm khóa và phiên bản, xử lý idempotency và ghi đè đồng thời; xác thực đủ sáu chiều chất lượng trước khi publish; thực hành SQL PostgreSQL, Java 17, vận hành quarantine, giám sát checkpoint/SLA và đối soát sau chạy lại.

## 1. Một lô báo thất bại không có nghĩa toàn bộ dữ liệu đều sai

Một pipeline nhận đơn từ `SALES_A` và `SALES_B`, chia dữ liệu theo `business_date`. Mỗi đêm, job nạp các đơn đã chốt vào `curated.orders` rồi xây `daily_revenue`.

Giả sử job ngày 09/12 xử lý 10 phân vùng logic (mỗi phân vùng là một tổ hợp `tenant + source + business_date`):

| Phân vùng | Nguồn kỳ vọng | Đã nhận | Trạng thái công việc | Kết luận ban đầu |
| --- | ---: | ---: | --- | --- |
| T1/SALES_A/2026-12-09 | 5.000 đơn | 5.000 | Đã chạy, kiểm đạt | Có thể publish theo policy. |
| T1/SALES_B/2026-12-09 | 3.000 đơn | 2.200 | Ingest còn thiếu 800 | **Chưa đủ nguồn**, không thể tuyên bố hoàn tất. |
| T2/SALES_A/2026-12-09 | 2.000 đơn | 2.000 | Timeout sau khi ghi một phần vào staging | Cần kiểm attempt và staging, không tự coi dữ liệu sai. |
| T2/SALES_B/2026-12-09 | 1.000 đơn | 1.000 | Rule validity xác minh mã lạ | Có **DQ FAIL** theo rule đã chốt. |

Ở đây có **ba vấn đề khác nhau**: thiếu đầu vào, lỗi thực thi, và dữ liệu vi phạm rule. Nếu quản trị chỉ có hai trạng thái `SUCCESS/FAILED` sẽ dễ dẫn đến ba thao tác nguy hiểm:

1. Chạy lại cả tháng khi chỉ một phân vùng bị timeout, làm tăng chi phí và rủi ro ghi đè.
2. Gắn `FAIL` dữ liệu cho những đơn chưa thể đánh giá vì nguồn chưa đến.
3. Ghi thẳng vào bảng phục vụ trong khi phân vùng chưa qua quality gate, để người dùng thấy kết quả nửa vời.

**Nguyên tắc:** xử lý theo **đúng logical partition, input version, run attempt và quality evidence**; chỉ công bố bản dữ liệu có khả năng tái lập, đủ nguồn và được xác nhận theo policy.

### 1.1. Bốn kết quả dễ bị nhầm

| Thuật ngữ | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Batch execution status** | Job có chạy thành công về mặt kỹ thuật? | `SUCCEEDED`, `FAILED`, `TIMED_OUT`. |
| **Source readiness** | Dữ liệu nguồn đủ và ổn định để kiểm chưa? | Manifest `source_complete=true`, watermark chốt. |
| **Data-quality outcome** | Rule đánh giá dữ liệu đạt hay không? | `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`. |
| **Publish status** | Bản kết quả đã được kích hoạt cho consumer? | `STAGED`, `PUBLISHED`, `REPLACED`, `BLOCKED`. |

`execution_status=SUCCEEDED` **không chứng minh** quality PASS; `DQ_FAIL` không đồng nghĩa toàn bộ worker bị lỗi kỹ thuật. Một job timeout cũng không mặc nhiên làm dữ liệu source FAIL.

## 2. Hiểu đúng lô, phân vùng, lần chạy và phiên bản

### 2.1. Batch, partition, attempt

**Batch** là một đơn vị điều phối được xác định bởi lịch, đầu vào và policy. **Partition** là đơn vị có thể nạp/kiểm/đối soát/publish độc lập theo business contract. **Attempt** là một lần thực thi cụ thể để tạo phiên bản kết quả cho partition hoặc nhóm partitions.

Một thiết kế ví dụ:

```text
batch_id        = orders-close-2026-12-09
tenant_id       = T1
source_system   = SALES_A
business_date   = 2026-12-09
partition_key   = T1|SALES_A|2026-12-09
source_snapshot = source-checkpoint-881
transform_ver   = orders-standardize-v5
rule_set_ver    = orders-dq-v4
attempt_id      = run-20261210T0200Z-03
generation_id   = gen-009184
```

**Không đồng nhất:** `batch_id` dùng cho lịch điều phối; `attempt_id` cho lần chạy; `generation_id` cho bản output đã sinh; `source_snapshot` cho đầu vào bất biến. Một partition có thể có nhiều attempts nhưng thường chỉ một **active generation** tại một thời điểm.

### 2.2. Partition theo ngày nào?

| Mốc | Ý nghĩa | Rủi ro nếu dùng nhầm |
| --- | --- | --- |
| `event_at` | Thời điểm giao dịch thực xảy ra. | Đọc dữ liệu đến muộn vào ngày ingest thay vì ngày nghiệp vụ. |
| `business_date` | Ngày theo timezone/calendar hợp đồng. | Dịch ngày nếu áp UTC tùy tiện. |
| `ingested_at` | Nguồn đi vào pipeline lúc nào. | Backfill ngày cũ bị xếp vào partition hôm nay. |
| `source_updated_at` | Source thay đổi bản ghi lúc nào. | Update cũ không được refresh ngày event. |
| `batch_started_at` | Job bắt đầu chạy lúc nào. | Retry hôm sau tạo nhầm business_date. |
| `published_at` | Output được công bố lúc nào. | Nhầm thời điểm publish với thời điểm dữ liệu có hiệu lực. |

Một đơn ngày 09/12 đến ngày 11/12 có thể phải **nạp lại partition 09/12** và các aggregates phụ thuộc, không tự động ghi vào 11/12 chỉ vì đó là ngày retry.

### 2.3. Đơn vị phân vùng không nhất thiết là thư mục vật lý

`tenant + source + business_date` là một **logical partition**. Nó có thể ánh xạ vào:

- Một physical table partition theo ngày chứa nhiều tenant/source.
- Một object-storage prefix riêng.
- Một nhóm file Parquet/Delta/Iceberg đã có manifest và snapshot.
- Một partition key trong warehouse hoặc một batch scope ở stream processor.

Đừng giả định `TRUNCATE PARTITION` theo ngày sẽ chỉ xóa đúng tenant/source khi partition vật lý chứa nhiều nhóm. Mọi thao tác thay thế phải lọc theo **toàn bộ logical key** hoặc dùng cơ chế snapshot/copy-on-write của storage engine.

### 2.4. Manifest là danh sách những thứ **phải có**

Một partition manifest đáng tin có thể gồm:

```yaml
partition_key:
  tenant_id: "T1"
  source_system: "SALES_A"
  business_date: "2026-12-09"
source_snapshot_id: "SALES_A-20261209-final-v3"
source_complete: true
source_watermark: "2026-12-10T01:00:00+07:00"
expected_logical_order_count: 5000
expected_distinct_order_count: 5000
schema_version: "source-order-v7"
business_calendar_version: "calendar-v3"
transform_version: "orders-standardize-v5"
rule_set_version: "orders-dq-v4"
expected_consumer_set_version: "orders-consumers-v2"
```

Nếu chưa có manifest hoàn chỉnh, không được suy “0 expected records” chỉ vì bảng nguồn đang rỗng. **Source/partition hoàn toàn vắng phải vẫn được nhìn thấy từ danh mục expected partitions.**

## 3. Phân loại sự cố trước khi chọn cách chạy lại

### 3.1. Ma trận nguyên nhân

| Nhóm sự cố | Dấu hiệu | Hướng xử lý ban đầu | Bẫy |
| --- | --- | --- | --- |
| **Transient infrastructure** | Network timeout, pod chết, tạm hết kết nối. | Retry bounded + backoff cùng input/version. | Retry vô hạn gây quá tải. |
| **Nguồn chưa sẵn sàng** | Manifest thiếu, watermark chưa chốt, partition tới muộn. | `WAIT_FOR_SOURCE`, recheck theo deadline. | Chạy lại cùng input thiếu không giải quyết được gì. |
| **Sai schema/contract** | Parse lỗi sau source deploy, field đổi nghĩa. | Cách ly, sửa parser/contract version, backfill phạm vi. | Retry code cũ cứ lỗi mãi. |
| **DQ hard-rule FAIL** | Mã ngoài danh mục, số tiền sai có chứng cứ. | Quarantine/owner remediation, không publish kết quả sai. | Tăng retry count như thể lỗi hạ tầng. |
| **Resource exhaustion** | OOM, disk full, query bị hủy. | Phân tích resource, chunk/repartition/replan. | Retry cùng batch quá lớn lặp lại OOM. |
| **Partial staging write** | Một phần file/row đã ghi trước crash. | Dọn generation chưa commit hoặc replace idempotent. | Append tiếp tạo duplicate. |
| **Consumer publish failure** | Staging đạt nhưng cập nhật active pointer thất bại. | Retry publish CAS, không recompute khi không cần. | Ghi đè active generation mới. |
| **Kết quả đã publish nhưng sai transform** | Raw đúng; rule/ETL phiên bản cũ lỗi. | Sửa transform + rebuild/backfill affected partitions. | Sửa dữ liệu nguồn đúng thành sai. |
| **Lỗi lịch sử đến muộn** | Điều chỉnh event cũ, CDC replay, backdated correction. | Reopen partition theo checkpoint và dependent outputs. | Chỉ chạy partition ngày hiện tại. |
| **Thiếu phép kiểm** | Worker quality timeout, không có result row. | Chạy lại phép kiểm, giữ kết quả chưa đủ điều kiện publish. | Coi “0 lỗi được báo” = PASS. |

### 3.2. Phân loại khả năng retry

**Transient/retryable** khi cùng operation và cùng source snapshot có thể thành công nếu điều kiện tạm thời thay đổi (mạng, lock, worker). **Permanent/non-retryable** khi input hoặc logic phải sửa trước (schema không tương thích, rule xác minh lỗi). **Uncertain** khi chưa đủ chứng cứ (source incomplete, reference not ready, chưa biết event type).

Không dùng lỗi HTTP/SQLSTATE một cách cơ học để kết luận: `unique_violation` có thể là request idempotent đã commit hoặc hai payload xung đột; cần đọc existing key và hash để phân loại. `timeout` có thể xảy ra **sau COMMIT**; không được tự tạo generation mới/append lần nữa trước khi kiểm ledger trạng thái.

### 3.3. Phân biệt lỗi hiện tại và dấu vết lịch sử

Một partition từng FAIL vào 10:00 rồi được reprocess và PASS lúc 11:00. Cả hai quyết định phải còn trong audit:

```text
attempt_01 = TIMED_OUT (staging partial, not published)
attempt_02 = SUCCEEDED, DQ PASS, generation G2 published
incident   = recovered after validation
```

Không xóa attempt_01 để dashboard có “100% success”; đo **current active generation quality** riêng với **first-attempt failure rate** và **recovery time**.

## 4. Chọn retry, restart, replay hay backfill

### 4.1. Bốn hành động có ý nghĩa khác nhau

| Hành động | Đầu vào/biến đổi | Khi dùng |
| --- | --- | --- |
| **Retry attempt** | Chạy lại cùng operation trên **cùng immutable input snapshot, schema, transform và rule policy**. | Hạ tầng lỗi tạm; phép đo timeout. |
| **Restart from checkpoint** | Tiếp tục các bước chưa hoàn tất theo checkpoint đáng tin, vẫn giữ input/version. | Job lớn chia chặng, checkpoint nhất quán. |
| **Replay** | Phát lại nguồn event/snapshot đã xác định để dựng đúng state, xử lý idempotency. | Missing event, CDC lag/gap, consumer bị thiếu. |
| **Backfill/reprocess partition** | Tạo **generation mới** cho partition lịch sử, có thể dùng input hoặc transform/reference version mới có phê duyệt. | Sửa quy tắc, late arrival, backdated correction, schema migration. |

Một hành động không được gọi “retry” nếu đã ngầm thay source snapshot hoặc rule version. Đó là **reprocess với đầu vào/chính sách khác**, cần provenance/approval và kết quả so được.

### 4.2. Quy tắc quyết định

1. **Nguồn chưa chốt** → chờ manifest/watermark; nếu quá SLA thì đánh rule timeliness riêng; không giả định lỗi data accuracy.
2. **Job fail trước commit** → xác minh staging generation, retry bounded hoặc restart từ checkpoint atomic.
3. **Job fail sau commit nhưng trước ACK** → kiểm generation ledger; nếu đã publish, trả idempotent success, không publish lần hai.
4. **Hard DQ FAIL** → quarantine/fix/waiver có policy, không chuyển PASS bằng retry.
5. **Transform/reference thay đổi** → lập backfill plan với source + transform + policy versions và affected partitions.
6. **Consumer lạc checkpoint** → replay/rebuild consumer, không nạp lại dữ liệu nguồn nếu output source đúng.
7. **Nhiều partitions bị ảnh hưởng** → chạy theo kế hoạch phạm vi/dependency, không tùy tiện “rerun all”.

### 4.3. Có thể retry những gì?

Một phép `SELECT` trên snapshot bất biến thường dễ lặp an toàn. Nhưng các bước có side effects:

- `INSERT` trực tiếp vào bảng active có thể tạo dòng trùng.
- Gọi API thanh toán, gửi email hoặc phát thông báo có thể chạy **hai lần**.
- Cộng delta vào aggregate có thể cộng **hai lần**.
- Đánh dấu file “done” trước khi consumer commit có thể mất output.

Chỉ auto-retry nếu operation được chứng minh **idempotent** hoặc có key/transaction bảo vệ; các tác động nghiệp vụ khó đảo phải qua chính sách riêng.

## 5. Trạng thái batch cần thể hiện cả dữ liệu lẫn việc xuất bản

### 5.1. State machine theo generation của partition

```mermaid
flowchart TD
    A["EXPECTED_PARTITION from manifest"] --> B["WAITING_FOR_SOURCE"]
    B -->|Ready snapshot| C["CLAIMED + leased attempt"]
    C --> D["STAGING generation G"]
    D --> E["VALIDATING DQ + reconciliation"]
    E --> F{"Quality gate satisfied?"}
    F -->|No: verified FAIL| G["BLOCKED + quarantine/remediate"]
    F -->|Unknown/U/MISSING| H["PENDING_EVIDENCE + recheck"]
    F -->|Yes| I["VALIDATED generation G"]
    I --> J["CAS publish active pointer"]
    J -->|Commit| K["PUBLISHED G + outbox"]
    J -->|Conflict| L["STALE_ATTEMPT / reconciliation"]
    C -->|Transient error| M["RETRY_WAIT bounded"]
    D -->|Worker crash| M
    M -->|New fenced attempt| C
    G -->|Fix + new generation| C
    H -->|Inputs/evidence ready| C
    K --> N["Consumer rebuild / receipts"]
    N --> O["END_TO_END_RECONCILED"]
```

`PUBLISHED` nghĩa là active pointer đã trỏ vào generation mới; nó **chưa tự chứng minh** mọi consumer đã cập nhật. `END_TO_END_RECONCILED` là cổng khác, có expected consumer manifest/checkpoint và SLA.

### 5.2. Trạng thái thực thi và chất lượng phải tách

| Execution | Source readiness | DQ outcome | Publish |
| --- | --- | --- | --- |
| `SUCCEEDED` | `READY` | `PASS` | Có thể `PUBLISHED` khi gate đủ. |
| `SUCCEEDED` | `READY` | `FAIL` | `BLOCKED` hoặc partial policy có chứng cứ. |
| `SUCCEEDED` | `NOT_READY` | `INSUFFICIENT_DATA` | `NOT_PUBLISHED`. |
| `TIMED_OUT` | Chưa chắc | Chưa có kết quả tin dùng | `STAGED` hoặc `UNPUBLISHED`. |
| `SUCCEEDED` | `READY` | `NOT_APPLICABLE` cho **một rule** | Cần các rule khác và policy xác nhận. |

Không đặt `quality_outcome=PASS` cho **cả partition** chỉ vì không có rule nào chạy. Nếu **expected rules** rỗng do lỗi cấu hình, phải ghi `CONFIGURATION_GAP`; nếu rule áp dụng nhưng thiếu kết quả, dùng `MISSING_RESULT` ở tầng thu thập, **không** auto-N/A.

### 5.3. Một partition trống vẫn phải được đánh giá

Nếu lịch đã duyệt xác nhận ngày nghỉ và expected 0 events, rule count-matching có thể PASS. Các metric như mean amount có thể N/A hoặc U theo applicability policy. Nếu expected 5.000 nhưng observed 0 và snapshot đã chốt, completeness FAIL; trước khi chốt thì U. **“0 dòng” không tự đồng nghĩa PASS, FAIL hay N/A**.

## 6. Quyết định phạm vi nạp lại: một phân vùng hay cả chuỗi phụ thuộc?

### 6.1. Lập impact graph trước khi backfill

Đơn của `2026-12-09` có thể đóng góp vào:

- `curated.orders` theo `tenant/source/business_date`.
- `daily_sales` của ngày 09/12.
- `weekly_sales` chứa ngày 09/12.
- `customer_lifetime_value` hoặc feature window 7/30 ngày.
- Báo cáo đã phát hành/commission payout ở kỳ liên quan.

Nếu chỉ rebuild `curated.orders` nhưng không cập nhật bảng tổng hợp theo ngày/tuần, dữ liệu trở nên **không nhất quán giữa các lớp**.

```mermaid
flowchart LR
    A["Source partition 2026-12-09"] --> B["Curated orders G2"]
    B --> C["Daily revenue: 2026-12-09"]
    C --> D["Weekly/Monthly revenue"]
    B --> E["Customer rolling 30-day features"]
    D --> F["Published reports"]
    E --> G["ML / downstream consumers"]
```

Mỗi node có **đơn vị tái tính riêng**. Không giả định mọi bảng dẫn xuất cũng chia cùng partition: một cửa sổ rolling 30 ngày có thể cần rebuild **nhiều ngày sau ngày dữ liệu được sửa**.

### 6.2. Xác định affected partitions từ nguyên nhân

| Nguyên nhân | Phạm vi tối thiểu hợp lý | Kiểm thêm |
| --- | --- | --- |
| Một file nguồn đến muộn cho ngày D | Tenant/source/ngày D. | Các output phụ thuộc D và cửa sổ sau D. |
| Bug nhân rate từ version `v5` trong 5 ngày | Mọi partition chạy `v5` bị ảnh hưởng. | Có thể gồm nhiều tenant/nguồn, không chỉ các ngày có alert. |
| Sửa rule mapping từ ngày hiệu lực E | Các partition/source/loại event chịu mapping. | Reference version và as-of. |
| Lỗi consumer cache một partition | Consumer projection/derived output sai. | Source có cần rebuild không? Có thể không. |
| Thay identity mapping của một customer | Các fact liên kết customer, có thể nhiều năm. | Privacy/isolation và aggregates theo customer. |
| Nguồn B ngừng gửi một ngày | Expected partition của B trong ngày đó. | Source A không bị tái nạp vô cớ. |

**Căn cứ cho phạm vi** phải là transformation lineage, source manifest, rule version và dependency graph. Đừng chọn phạm vi chỉ theo vài bản ghi detector đã phát hiện: phần lớn cùng bug có thể chưa được gắn cờ.

### 6.3. Partition quá lớn: chia nhỏ nhưng giữ transaction boundary

Nếu một partition có 100 triệu dòng, có thể chia **work chunks** theo hash-range, file ID hoặc stable source sequence để xử lý song song. Tuy nhiên:

1. Từng chunk có unique ID/expected count và checksum.
2. Checkpoint ghi **sau khi chunk output được lưu bền vững**.
3. Không cho một chunk viết trực tiếp vào active generation khi chưa qua gate chung.
4. Chỉ đánh partition `STAGED_COMPLETE` nếu tất cả expected chunks có manifest/receipts.
5. Validate aggregate toàn partition trước atomic publish.

**Chunk** là đơn vị thực thi, **partition** vẫn là đơn vị công bố có tính toàn vẹn theo ví dụ này.

### 6.4. Trường hợp phụ thuộc liên phân vùng

Một rule uniqueness theo `customer_id + order_reference` trên **toàn tenant** có thể phát hiện duplicate giữa hai ngày. Nếu chỉ kiểm riêng partition D, bạn có thể bỏ sót duplicate nằm ở D−1. Cần chạy global/cross-partition rule hoặc query reference scope tương thích. Bảng golden record hay ledger cũng có thể có ràng buộc liên ngày.

Do đó “nạp lại từng phân vùng” không có nghĩa **bỏ qua mọi kiểm tra ngoài phân vùng**. Kiểm local và global theo đúng phạm vi contract; publish gate có thể yêu cầu cả hai.

## 7. Idempotency và exactly-once effect trong batch

### 7.1. Idempotent nghĩa gì?

Một phép toán `f` là idempotent nếu áp nhiều lần cho cùng input đã định danh vẫn cho cùng trạng thái cuối:

\[
f(f(S, I), I) = f(S,I)
\]

Với nạp lại partition, cần:

- Tái chạy **cùng input snapshot + transform version + config** tạo cùng logical result.
- Một `generation_id` được ghi đúng một lần hoặc có thể tạo lại mà không append duplicate.
- Publish một generation nhiều lần không làm thêm side effects.
- Consumer nhận event publish lặp có inbox/dedup theo `event_id` và version.

Đừng dùng `CURRENT_TIMESTAMP`, random ID hoặc thứ tự không ổn định làm business key cho mọi rerun; chúng có thể khiến cùng record nguồn thành record mới.

### 7.2. Mô hình generation bất biến và active pointer

Thay vì:

```sql
-- Anti-pattern: xóa live partition rồi nạp, lộ dữ liệu nửa vời.
DELETE FROM curated_orders
WHERE business_date = :day;

INSERT INTO curated_orders
SELECT ... FROM incoming_orders;
```

Thiết kế:

```text
source snapshot S1
  -> attempt A1
  -> staging G1 (immutable output)
  -> DQ validated G1
  -> atomic active pointer: partition P -> G1

source snapshot S2 (late fixes)
  -> attempt A2
  -> staging G2
  -> DQ validated G2
  -> compare-and-swap P active G1 -> G2
```

Reader dùng pointer/snapshot có phiên bản ổn định. Không đọc `G2` trước khi publish; không trộn một phần G1 với G2 cho cùng logical partition.

### 7.3. Vì sao generation_id không phải idempotency key?

Nếu mỗi retry tạo ID mới `G2a`, `G2b` thì có thể có nhiều staging outputs cho cùng input. Hệ thống nên có:

```text
build_fingerprint = hash(
    partition_key,
    source_snapshot_id,
    transform_version,
    rule_set_version,
    material_parameters,
    output_schema_version
)
```

Fingerprint giúp nhận diện **cùng kế hoạch build**. `generation_id` nhận diện output vật lý đã materialize. Hai generation cho cùng fingerprint chỉ nên publish một bản theo policy, hoặc chứng minh deterministic equivalent; không giả định hash trùng là dữ liệu hoàn toàn giống nếu input/salt/canonicalization chưa kiểm.

### 7.4. Fencing token để chặn worker cũ

Một worker A lấy lease 10 phút, bị treo; worker B được cấp lease mới và đang rebuild. Nếu A tỉnh lại rồi commit `G_old` sau B, hệ thống có thể ghi đè kết quả mới.

Giải pháp dùng **monotonic fencing token** hoặc `attempt_epoch` được database cấp tăng dần mỗi lần claim:

```text
lease A: token 41  -- hết hạn
lease B: token 42  -- active
late A tries publish with token 41 -> REJECT
B publish with token 42        -> allowed when CAS matches
```

**Lease expiry không tự dừng tiến trình cũ**. Mọi write quan trọng vào shared authoritative state phải kiểm fencing token và compare-and-swap. Nếu stage nằm trên object store, ghi vào prefix riêng theo generation/attempt; worker cũ không được ghi đè staging mới.

### 7.5. Exactly once delivery khác exactly once effect

Broker/outbox thường phát **at-least-once**. Có thể cùng event được consumer nhận hai lần nhưng chỉ tạo một hiệu ứng nhờ:

- Inbox khóa `(consumer,event_id)`.
- Cập nhật projection và inbox trong **cùng transaction** ở consumer.
- Phiên bản tăng theo logical partition/key, chống event cũ ghi đè mới.
- Aggregate recompute từ snapshot hoặc adjustment có idempotency key.

Không tuyên bố “exactly once end-to-end” chỉ vì producer ghi một lần hoặc broker có dedup. Với external side effects (gửi SMS, thanh toán), cần idempotency riêng và chính sách compensation.

## 8. Chu trình nạp lại phân vùng an toàn

### 8.1. Một plan được phê duyệt

```yaml
reprocess_plan_id: "BACKFILL-20261210-015"
reason_code: "LATE_ORDERS_AND_CORRECTED_FX_POLICY"
partition:
  tenant_id: "T1"
  source_system: "SALES_A"
  business_date: "2026-12-09"
input_snapshot_id: "orders-SA-20261209-final-v4"
source_manifest_version: "manifest-v4"
transform_version: "orders-standardize-v6"
rule_set_version: "orders-quality-v5"
output_schema_version: "orders-curated-v3"
expected_active_generation: "gen-009184"
target_generation: "gen-009208"
approval_ref: "data-owner-approved-015"
required_outputs:
  - "curated.orders"
  - "daily_revenue:2026-12-09"
  - "rolling_customer_spend:2026-12-09..2027-01-08"
```

Mốc và identifiers đều minh họa. Trong production, tính phạm vi rolling window phải dựa công thức/lookback thực và ngày effective, không mặc định mọi window 30 ngày cần 31 ngày.

### 8.2. Các bước theo thứ tự

1. **Đóng băng kế hoạch**: expected partition/source manifest, snapshot, rule/transform version, output schema, dependencies và approval.
2. **Claim lease**: lấy token duy nhất; không chạy hai worker cùng viết một generation.
3. **Build staging**: ghi kết quả vào generation chưa publish, có idempotent record keys; lưu chunk checksums/counters.
4. **Seal staging**: không cho tiếp tục append; xác nhận các expected chunks và file/object receipts.
5. **Validate**: profiling, completeness, validity, accuracy, consistency, uniqueness, timeliness; kiểm reconciliation nguồn→output.
6. **Gate**: PASS các hard rules, đủ evidence, source ready, scope/consumer policy phù hợp. U hoặc missing mandatory results thì **không coi đạt**.
7. **Atomic publish**: cập nhật active generation pointer bằng compare-and-swap + fencing; ghi audit/outbox trong cùng transaction khả thi.
8. **Propagate**: rebuild/notify derived tables và consumers theo dependency graph, dùng versioned checkpoints.
9. **Reconcile**: kiểm các output và consumer bắt buộc, chốt độ bao phủ và SLA.
10. **Finalize**: archive/GC staging cũ theo retention/rollback, đóng incident có evidence; không xóa raw tùy tiện.

### 8.3. Giai đoạn nào được phép retry?

| Bước | Khả năng retry | Điều kiện |
| --- | --- | --- |
| Tải snapshot bất biến | Có | Checksum/snapshot ID, không tự đổi input. |
| Build chunk staging | Có | Idempotent chunk key hoặc replace temporary output. |
| Seal/validate | Có | Cùng immutable generation, deterministic rules/refs. |
| Publish CAS | Có điều kiện | Kiểm active pointer, token và ledger; nếu đã commit, trả already-published. |
| Notification/outbox relay | Có | At-least-once + consumer inbox. |
| Business side effect | Không mặc định | Cần dedicated idempotency hoặc approval/compensation. |
| Update source truth | Không được suy từ batch replay | Phải do source owner/quy trình correction phê duyệt. |

### 8.4. Kiểm soát rollback

**Rollback pointer** từ G2 về G1 chỉ an toàn nếu:

- G1 còn tương thích schema/reference/contract với consumers.
- G2 chưa tạo external effects không thể đảo.
- Phiên bản rollback được audit và phát event để consumers nhận biết.
- Không làm mất nguồn dữ liệu mới đã được commit hợp lệ.
- Policy cho phép quay lại generation cũ, có owner phê duyệt.

Nhiều trường hợp cần **roll-forward** bằng G3 sửa đúng thay vì rollback về G1 đã sai. Không tự gọi rollback là thao tác “xóa G2” trong khi downstream đã dùng G2.

## 9. PostgreSQL: manifest, generation và active partition

Đây là **lược đồ minh họa** trong PostgreSQL, được thiết kế để đọc hiểu và mở rộng. Nó dùng generation bất biến, phiên bản publish theo partition và outbox trong cùng database. Ở production phải bổ sung quyền, retention, migrations, monitoring, transaction handling và kiểm chứng immutable snapshot. Các tham số như `:batch_id`, `:dataset_id` dùng prepared statements của ứng dụng.

### 9.1. Danh mục partition và con trỏ đang phục vụ

```sql
CREATE SCHEMA IF NOT EXISTS dq_batch;

CREATE TABLE dq_batch.partition_inventory (
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    business_date date NOT NULL,
    active_generation_id uuid,
    publish_seq bigint NOT NULL DEFAULT 0
        CHECK (publish_seq >= 0),
    fencing_token bigint NOT NULL DEFAULT 0
        CHECK (fencing_token >= 0),
    lease_owner text,
    lease_until timestamptz,
    PRIMARY KEY (dataset_id, partition_key),
    UNIQUE (
        dataset_id, tenant_id, source_system, business_date
    )
);
```

**Quan trọng:** `partition_inventory` phải có row cho mọi partition kỳ vọng, kể cả source chưa gửi event. Nguồn để sinh các row này là business calendar/danh mục nguồn/manifest độc lập, không phải chỉ lấy `SELECT DISTINCT` trên bảng đã nạp.

### 9.2. Manifest nguồn cho từng batch

```sql
CREATE TABLE dq_batch.batch_expected (
    batch_id text NOT NULL,
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    source_snapshot_id text NOT NULL,
    source_manifest_version text NOT NULL,
    source_complete boolean NOT NULL DEFAULT false,
    expected_logical_count bigint
        CHECK (expected_logical_count >= 0),
    expected_distinct_keys bigint
        CHECK (expected_distinct_keys >= 0),
    source_watermark timestamptz,
    expected_by timestamptz NOT NULL,
    PRIMARY KEY (batch_id, dataset_id, partition_key),
    FOREIGN KEY (dataset_id, partition_key)
        REFERENCES dq_batch.partition_inventory(
            dataset_id, partition_key
        )
);
```

`expected_logical_count=NULL` nghĩa là chưa biết mẫu số, **không** mặc định 0. `source_complete=true` cần dựa trên ký xác nhận chốt nguồn hoặc cơ chế watermark/manifest được xác minh; boolean này không tự là chứng cứ. Khi muốn thay source snapshot/manifest, tạo **batch plan/manifest version mới**, không sửa metadata đầu vào của một generation đã validate rồi để nó “tự đổi nghĩa”.

### 9.3. Bản output được tạo cho một attempt

```sql
CREATE TABLE dq_batch.generations (
    generation_id uuid PRIMARY KEY,
    batch_id text NOT NULL,
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    source_snapshot_id text NOT NULL,
    transform_version text NOT NULL,
    rule_set_version text NOT NULL,
    output_schema_version text NOT NULL,
    build_fingerprint text NOT NULL,
    claimed_fencing_token bigint NOT NULL,
    generation_state text NOT NULL CHECK (
        generation_state IN (
            'BUILDING','SEALED','VALIDATING','VALIDATED',
            'BLOCKED','ABANDONED','PUBLISHED'
        )
    ),
    created_at timestamptz NOT NULL,
    sealed_at timestamptz,
    validated_at timestamptz,
    input_record_count bigint,
    staged_record_count bigint,
    output_checksum text,
    FOREIGN KEY (batch_id, dataset_id, partition_key)
        REFERENCES dq_batch.batch_expected(
            batch_id, dataset_id, partition_key
        )
);

CREATE TABLE dq_batch.staged_orders (
    generation_id uuid NOT NULL
        REFERENCES dq_batch.generations(generation_id),
    source_record_id text NOT NULL,
    amount_vnd numeric(20,2),
    currency_code text NOT NULL,
    source_payload_hash text NOT NULL,
    parse_ok boolean NOT NULL,
    PRIMARY KEY (generation_id, source_record_id)
);
```

Trong ví dụ, một generation chứa đúng **một logical partition** và `source_record_id` phải duy nhất trong namespace của partition. Với event log có nhiều lần thay đổi của cùng order, trước khi INSERT phải dựng **current-state theo contract** hoặc đổi grain sang `event_id`; không xóa các event hợp lệ chỉ vì trùng `order_id`.

**Mỗi attempt có thể sinh generation riêng**; nếu retry sử dụng staging cũ, cần checkpoint + fencing bảo vệ mọi write. Ví dụ ưu tiên **new generation per restart** để worker cũ không đụng cùng staging. `build_fingerprint` cho phép nhận biết những generation dùng cùng input/config, nhưng hai outputs cùng fingerprint vẫn cần đối chiếu hash và chính sách deterministic.

### 9.4. Expected DQ rules và kết quả

```sql
CREATE TABLE dq_batch.expected_rules (
    generation_id uuid NOT NULL
        REFERENCES dq_batch.generations(generation_id),
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    mandatory boolean NOT NULL DEFAULT TRUE,
    hard_gate boolean NOT NULL DEFAULT FALSE,
    PRIMARY KEY (generation_id, rule_id)
);

CREATE TABLE dq_batch.rule_results (
    generation_id uuid NOT NULL,
    rule_id text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMED_OUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT FALSE,
    reason_code text,
    evidence_ref text,
    evaluated_at timestamptz,
    PRIMARY KEY (generation_id, rule_id),
    FOREIGN KEY (generation_id, rule_id)
        REFERENCES dq_batch.expected_rules(
            generation_id, rule_id
        )
);
```

Một expected rule **không có result row** phải được phát hiện bằng `LEFT JOIN` từ `expected_rules`. `NOT_APPLICABLE` chỉ được loại khi **applicability thật sự được chứng minh**. Có thể lưu `rule_result_attempts` append-only riêng nếu rule retries; projection `rule_results` chứa authoritative result cho generation, không lấy bản PASS cũ của generation khác.

### 9.5. Outbox thông báo thay generation

```sql
CREATE TABLE dq_batch.publish_outbox (
    event_id uuid PRIMARY KEY,
    dataset_id text NOT NULL,
    partition_key text NOT NULL,
    generation_id uuid NOT NULL
        REFERENCES dq_batch.generations(generation_id),
    publish_seq bigint NOT NULL,
    event_type text NOT NULL
        CHECK (event_type = 'PARTITION_GENERATION_PUBLISHED'),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz,
    UNIQUE (dataset_id, partition_key, publish_seq),
    FOREIGN KEY (dataset_id, partition_key)
        REFERENCES dq_batch.partition_inventory(
            dataset_id, partition_key
        )
);
```

Các `PRIMARY KEY/UNIQUE` ngăn một số hình thức ghi trùng, **không thay thế kiểm semantic**: một producer có thể gửi hai event IDs khác nhau cho cùng logical order. Ghi nhận business key, sequence và manifest đúng hợp đồng.

## 10. PostgreSQL: claim lease và chống worker stale

### 10.1. Một phép claim có fencing token

Với partition đã có trong inventory và batch_expected:

```sql
UPDATE dq_batch.partition_inventory AS p
SET
    fencing_token = p.fencing_token + 1,
    lease_owner = :worker_id,
    lease_until = clock_timestamp()
        + INTERVAL '10 minutes'
WHERE p.dataset_id = :dataset_id
  AND p.partition_key = :partition_key
  AND (
      p.lease_until IS NULL
      OR p.lease_until <= clock_timestamp()
  )
  AND EXISTS (
      SELECT 1
      FROM dq_batch.batch_expected AS e
      WHERE e.batch_id = :batch_id
        AND e.dataset_id = p.dataset_id
        AND e.partition_key = p.partition_key
        AND e.source_complete IS TRUE
        AND e.source_snapshot_id <> ''
  )
RETURNING
    p.fencing_token,
    p.active_generation_id,
    p.publish_seq,
    p.lease_until;
```

Nếu trả **0 row**, không được tự cho rằng partition “đã thành công”: có thể chưa có input ready, đang có lease hoặc key không tồn tại. Phải điều tra trạng thái có chứng cứ. Nếu trả 1 row, worker giữ token đó trong generation/attempt metadata. Nếu token sắp tràn `bigint`, hệ thống phải có maintenance policy, không để overflow xảy ra âm thầm.

### 10.2. Heartbeat/renew lease không được lấy lại quyền từ token cũ

```sql
UPDATE dq_batch.partition_inventory
SET lease_until = clock_timestamp()
    + INTERVAL '10 minutes'
WHERE dataset_id = :dataset_id
  AND partition_key = :partition_key
  AND fencing_token = :claimed_token
  AND lease_owner = :worker_id
  AND lease_until > clock_timestamp()
RETURNING fencing_token, lease_until;
```

Trả 0 row → **mất quyền**, worker cần ngừng công bố và chuyển staging riêng thành `ABANDONED` nếu được phép. Khi lease hết hạn, worker mới có thể claim token cao hơn. Kiểm token bắt buộc **ngay tại thao tác chuyển trạng thái authoritative**; không đủ nếu chỉ kiểm lúc bắt đầu job.

### 10.3. Tạo generation sau khi claim

Ứng dụng phải ghi `generations` với đúng `claimed_fencing_token`, source snapshot và policy version. Nếu một generation đã tồn tại từ retry cũ nhưng token không còn current, **không tự tái sử dụng nó để publish**. Có thể giữ staging/metadata cho audit/diagnosis hoặc làm nguồn dữ liệu để một attempt mới so checksum, nhưng quyền publish phải được cấp lại qua token mới và validation có hiệu lực.

### 10.4. Race condition và giới hạn của lease

Worker A có thể:

1. Claim token 41, đọc source snapshot S.
2. Bị pause lâu hơn 10 phút.
3. Worker B claim token 42, build/validate G2.
4. A tỉnh lại và ghi staging G1.

G1 vẫn là dữ liệu vật lý tồn tại, nhưng **không được đổi active pointer** nếu token của A không còn hợp lệ. Nếu A có quyền ghi vào các shared tables **không kiểm token** hoặc cùng staging path với B, fencing ở publish chưa đủ để bảo vệ phần staging. Dùng **generation-specific path**, immutability/checksum, quyền và validation barrier ở mọi bước có shared writes.

## 11. PostgreSQL: profiling và kiểm manifest trước publish

### 11.1. Ghi theo khóa logic, tránh append lại bản trùng

Với source snapshot đã chốt, làm sạch và phân loại event tại bước transform rồi mới chèn vào `staged_orders`. Ví dụ minh họa insert một dòng:

```sql
INSERT INTO dq_batch.staged_orders (
    generation_id,
    source_record_id,
    amount_vnd,
    currency_code,
    source_payload_hash,
    parse_ok
) VALUES (
    :generation_id,
    :source_record_id,
    :amount_vnd,
    'VND',
    :source_payload_hash,
    :parse_ok
);
```

Nếu cùng `source_record_id` được INSERT lần hai trong cùng generation, primary key phát hiện duplicate **thay vì âm thầm cộng thêm dòng**. Để retry chunk, có thể bắt đầu bằng generation mới hoặc transaction thay chunk idempotent sau khi kiểm token/checkpoint. Không dùng `ON CONFLICT DO NOTHING` rồi tuyên bố mọi record đã nạp: điều đó có thể che hai payload khác nhau dưới một key.

### 11.2. Profiling trên staging

```sql
SELECT
    generation_id,
    COUNT(*) AS staged_rows,
    COUNT(DISTINCT source_record_id)
        AS distinct_logical_keys,
    COUNT(*) FILTER (WHERE parse_ok IS FALSE)
        AS parse_failed_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd < 0
    ) AS negative_amount_rows,
    MIN(amount_vnd) AS min_amount_vnd,
    MAX(amount_vnd) AS max_amount_vnd,
    ROUND(AVG(amount_vnd), 2) AS mean_known_amount,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount_vnd
    ) AS median_known_amount
FROM dq_batch.staged_orders
WHERE generation_id = :generation_id
GROUP BY generation_id;
```

**Điều kiện:** `COUNT(DISTINCT ...)` trên staging phản ánh số logical keys **đã chấp nhận**, không thấy key source bị loại trước staging. Để đo completeness đúng, cần key-level expected manifest, số raw received, quarantine counts và stable source snapshot. `NULL` bị hàm aggregate bỏ qua nên phải báo số missing riêng.

### 11.3. Kiểm số lượng so với expected, không suy từ observed

```sql
WITH observed AS (
    SELECT
        generation_id,
        COUNT(*)::bigint AS n_rows,
        COUNT(DISTINCT source_record_id)::bigint
            AS n_distinct_keys
    FROM dq_batch.staged_orders
    WHERE generation_id = :generation_id
    GROUP BY generation_id
)
SELECT
    e.batch_id,
    e.partition_key,
    e.source_complete,
    e.expected_logical_count,
    e.expected_distinct_keys,
    COALESCE(o.n_rows, 0) AS observed_rows,
    COALESCE(o.n_distinct_keys, 0)
        AS observed_distinct_keys,
    CASE
        WHEN e.source_complete IS DISTINCT FROM TRUE
          OR e.expected_logical_count IS NULL
          OR e.expected_distinct_keys IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN COALESCE(o.n_rows, 0)
                <> e.expected_logical_count
          OR COALESCE(o.n_distinct_keys, 0)
                <> e.expected_distinct_keys
            THEN 'FAIL'
        ELSE 'PASS'
    END AS manifest_count_outcome
FROM dq_batch.generations AS g
JOIN dq_batch.batch_expected AS e
  ON e.batch_id = g.batch_id
 AND e.dataset_id = g.dataset_id
 AND e.partition_key = g.partition_key
LEFT JOIN observed AS o
  ON o.generation_id = g.generation_id
WHERE g.generation_id = :generation_id;
```

Ví dụ **assume** input count kỳ vọng là chính xác cho grain **các đơn được phép xuất vào curated**, không tính rejected/quarantine riêng. Nếu policy cho phép reject có kiểm soát, expected count của raw, accepted, rejected và quarantined phải được đối soát bằng công thức riêng; **không ép expected raw = accepted curated** khi có exception hợp lệ được duyệt.

**Điểm then chốt:** `source_complete` chưa được xác minh thì phải là U ngay cả khi count đang bằng expected. Count bằng nhau **không chứng minh tập keys giống nhau**: có thể một key thiếu và một key lạ thay vào. Với rủi ro cao, đối chiếu full key set/hash hoặc control totals độc lập.

### 11.4. Hai loại chênh lệch phải phân biệt

| Tình huống | Kết quả/diễn giải |
| --- | --- |
| `expected=5.000`, received=4.500, source chưa chốt | U về completeness, cần chờ readiness. |
| `expected=5.000`, source chốt, staged=4.500 | FAIL completeness trên scope đã xác minh. |
| `expected=0`, source chốt, staged=0 | Có thể PASS count; các rule khác xét applicability riêng. |
| `expected=NULL`, staged=0 | Không thể dùng 0 observed để suy 0 expected; U/config gap. |
| `expected=5.000`, staged=5.000 nhưng 10 keys khác nhau | Count PASS nhưng **key-set reconciliation FAIL**. |
| `expected=5.000`, staged=5.000 nhưng values sai scale | Count PASS, accuracy/semantics có thể FAIL. |
| `expected=5.000`, staged=5.000, rule job timeout | Completeness có thể PASS; quality gate vẫn thiếu kết quả. |

### 11.5. Key-set reconciliation

Để phát hiện keys thiếu/lạ, manifest cần nguồn danh sách key hoặc snapshot source đã chốt. Giả sử có view `source_expected_keys` đúng `generation_id + source_record_id` (view chỉ minh họa, không được tạo trong DDL trên):

```sql
WITH missing AS (
    SELECT m.source_record_id
    FROM source_expected_keys AS m
    WHERE m.generation_id = :generation_id
      AND NOT EXISTS (
          SELECT 1
          FROM dq_batch.staged_orders AS s
          WHERE s.generation_id = m.generation_id
            AND s.source_record_id = m.source_record_id
      )
),
unexpected AS (
    SELECT s.source_record_id
    FROM dq_batch.staged_orders AS s
    WHERE s.generation_id = :generation_id
      AND NOT EXISTS (
          SELECT 1
          FROM source_expected_keys AS m
          WHERE m.generation_id = s.generation_id
            AND m.source_record_id = s.source_record_id
      )
)
SELECT 'MISSING' AS difference_kind, source_record_id
FROM missing
UNION ALL
SELECT 'UNEXPECTED', source_record_id FROM unexpected;
```

Nếu có 0 khác biệt, cần chắc rằng `source_expected_keys` là snapshot **đầy đủ và đáng tin**, không phải chỉ lặp lại staged keys. Một key-set reconciliation độc lập kết hợp counts, hashes và amount control totals sẽ mạnh hơn `COUNT(*)` một mình.

## 12. PostgreSQL: từ rule results tới quality gate

### 12.1. Không lấy `0 results` làm `0 lỗi`

Rule catalog đã được đóng băng cho mỗi generation. Khi kết quả chưa tới hoặc worker lỗi, phải coi là **chưa đánh giá được**, không được bỏ qua:

```sql
WITH effective_rules AS (
    SELECT
        e.generation_id,
        e.rule_id,
        e.mandatory,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.evidence_ref,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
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
        END AS effective_outcome
    FROM dq_batch.expected_rules AS e
    LEFT JOIN dq_batch.rule_results AS r
      ON r.generation_id = e.generation_id
     AND r.rule_id = e.rule_id
    WHERE e.generation_id = :generation_id
)
SELECT
    generation_id,
    rule_id,
    mandatory,
    hard_gate,
    execution_status,
    quality_outcome,
    effective_outcome
FROM effective_rules
ORDER BY rule_id;
```

Ví dụ:

| Rule | Execution | Outcome có thể tin | Quyết định |
| --- | --- | --- | --- |
| `SOURCE_MANIFEST_COMPLETE` | `SUCCEEDED` | `PASS` | Một evidence của source readiness. |
| `AMOUNT_VALID` | `SUCCEEDED` | `FAIL` | Không publish theo hard gate. |
| `CUSTOMER_REFERENCE_EXISTS` | `SUCCEEDED` | U do ref chưa chốt | Chờ reference; chưa thể PASS. |
| `UNIQUE_ORDER_KEY` | `TIMED_OUT` | Chưa có result | `MISSING_RESULT`, chạy lại rule. |
| `REALTIME_SLA` trên approved backfill | `SUCCEEDED` | `NOT_APPLICABLE` có proof | Loại riêng rule SLA này, không miễn mọi timeliness rule. |

### 12.2. Tính cổng kiểm cho generation

```sql
WITH effective_rules AS (
    SELECT
        e.rule_id,
        e.mandatory,
        e.hard_gate,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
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
        END AS effective_outcome
    FROM dq_batch.expected_rules AS e
    LEFT JOIN dq_batch.rule_results AS r
      ON r.generation_id = e.generation_id
     AND r.rule_id = e.rule_id
    WHERE e.generation_id = :generation_id
),
rule_gate AS (
    SELECT
        COUNT(*) AS expected_rule_count,
        COUNT(*) FILTER (
            WHERE effective_outcome = 'FAIL'
        ) AS verified_fail_count,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE
              AND effective_outcome = 'FAIL'
        ) AS hard_fail_count,
        COUNT(*) FILTER (
            WHERE mandatory IS TRUE
              AND effective_outcome NOT IN (
                  'PASS','NOT_APPLICABLE'
              )
        ) AS mandatory_not_decided_count,
        COUNT(*) FILTER (
            WHERE effective_outcome IN (
                'MISSING_RESULT','INSUFFICIENT_DATA'
            )
        ) AS unknown_rule_count
    FROM effective_rules
)
SELECT
    expected_rule_count,
    verified_fail_count,
    hard_fail_count,
    mandatory_not_decided_count,
    unknown_rule_count,
    CASE
        WHEN expected_rule_count = 0
            THEN 'CONFIGURATION_GAP'
        WHEN hard_fail_count > 0
            THEN 'BLOCK_HARD_FAIL'
        WHEN verified_fail_count > 0
            THEN 'REVIEW_OTHER_VERIFIED_FAIL'
        WHEN mandatory_not_decided_count > 0
            THEN 'PENDING_EVIDENCE'
        WHEN unknown_rule_count > 0
            THEN 'PENDING_OPTIONAL_POLICY_DECISION'
        ELSE 'RULES_READY'
    END AS rule_gate_proposal
FROM rule_gate;
```

**Lưu ý:** `NOT_APPLICABLE` của một rule bắt buộc chỉ được chấp nhận khi applicability proof có hiệu lực. Một số hard rules có thể **không cho phép N/A theo policy**, cần thêm check rule metadata/contract. Đoạn SQL chọn chính sách **thận trọng**: bất kỳ FAIL nào cũng cần review; bất kỳ U/MISSING nào chưa được phê duyệt cũng chưa đủ điều kiện publish. Một hệ thống cho phép partial publish phải có documented waiver, tách outcome thật khỏi quyết định chấp nhận rủi ro.

### 12.3. Nguồn đủ và DQ đủ là hai cổng tách

Để đánh `VALIDATED`, yêu cầu đồng thời:

- `batch_expected.source_complete=true` với snapshot/manifest có provenance.
- `expected_logical_count` và `expected_distinct_keys` xác định, staging khớp theo count/keys và reconciliation.
- Source keys/values/reference sẵn sàng theo các rule cụ thể.
- Expected rules không rỗng; các mandatory/hard gate đạt policy.
- Staging đã **SEALED** (không có writer còn append), immutable checksum/manifest đã ghi.
- Worker giữ lease/token hiện hành; không dùng quyền attempt cũ.

**Không gộp chỉ số “completeness 100%” vào quyết định nếu thực chất chỉ là `COUNT(*)` trên những record đã nhận.** Phải có expected source inventory và điểm chốt.

## 13. PostgreSQL: publish generation bằng compare-and-swap

### 13.1. Tại sao cần atomic pointer?

Nếu bạn DELETE active rows trước rồi INSERT lại, consumer có thể đọc lúc partition trống. Nếu bạn APPEND rows rồi xóa cũ sau, consumer có thể thấy cả G1 và G2 (double count). Với con trỏ:

```text
Before COMMIT:  P -> G1
After COMMIT:   P -> G2
No visible intermediate mix for one partition.
```

Ở PostgreSQL, một transaction có thể cập nhật pointer và ghi event outbox atomically. Tuy nhiên một báo cáo đọc **nhiều partition** cần snapshot transaction nhất quán hoặc publish set/epoch chung nếu cần “toàn bộ ngày D của mọi source cùng lúc”; pointer mỗi partition chỉ bảo đảm atomicity **cấp partition**.

### 13.2. Giao dịch công bố có điều kiện

**Tiền điều kiện tại service/stored procedure:** generation `VALIDATED` đúng input/manifest, expected-rule gate đã được chứng minh, staging sealed, source/record reconciliation PASS, quyền approval hợp lệ, expected active generation từ plan và lease/token còn hiệu lực.

```sql
BEGIN;

-- Step 1: lock partition pointer; read current version.
SELECT
    active_generation_id,
    publish_seq,
    fencing_token,
    lease_owner,
    lease_until
FROM dq_batch.partition_inventory
WHERE dataset_id = :dataset_id
  AND partition_key = :partition_key
FOR UPDATE;

-- Application/stored procedure verifies all preconditions
-- and generation's source snapshot / validation evidence.
-- If any condition fails: ROLLBACK.

-- Step 2: guarded CAS. IS NOT DISTINCT FROM handles
-- NULL expected_active_generation_id for initial publish.
UPDATE dq_batch.partition_inventory AS p
SET
    active_generation_id = :new_generation_id,
    publish_seq = p.publish_seq + 1,
    lease_owner = NULL,
    lease_until = NULL
FROM dq_batch.generations AS g
WHERE p.dataset_id = :dataset_id
  AND p.partition_key = :partition_key
  AND p.active_generation_id IS NOT DISTINCT
      FROM :expected_active_generation_id
  AND p.fencing_token = :claimed_token
  AND p.lease_owner = :worker_id
  AND p.lease_until > clock_timestamp()
  AND g.generation_id = :new_generation_id
  AND g.dataset_id = p.dataset_id
  AND g.partition_key = p.partition_key
  AND g.claimed_fencing_token = p.fencing_token
  AND g.generation_state = 'VALIDATED'
RETURNING
    p.active_generation_id, p.publish_seq;

-- Step 3: assert exactly one row updated.
-- The application binds the returned publish_seq.
-- If row count != 1: ROLLBACK, investigate conflict/lease.

-- Step 4: write publish event in SAME transaction.
INSERT INTO dq_batch.publish_outbox (
    event_id,
    dataset_id,
    partition_key,
    generation_id,
    publish_seq,
    event_type,
    payload
) VALUES (
    :publish_event_id,
    :dataset_id,
    :partition_key,
    :new_generation_id,
    :returned_publish_seq,
    'PARTITION_GENERATION_PUBLISHED',
    jsonb_build_object(
        'dataset_id', :dataset_id,
        'partition_key', :partition_key,
        'generation_id', :new_generation_id,
        'publish_seq', :returned_publish_seq
    )
);

UPDATE dq_batch.generations
SET generation_state = 'PUBLISHED'
WHERE generation_id = :new_generation_id
  AND generation_state = 'VALIDATED';

-- Assert exactly one row in final UPDATE too.
COMMIT;
```

**Đây là khung transaction có bước kiểm ở ứng dụng**, không phải script hoàn chỉnh tự dừng khi `UPDATE ... RETURNING` trả 0 row. Khi triển khai phải đóng gói **kiểm row count, approval, gate, outbox, generation state** trong stored procedure/transaction coordinator và rollback trên mọi lỗi. Đừng copy code và bỏ qua comment `ROLLBACK`.

### 13.3. Tránh publish một generation hai lần

Giả sử app timeout sau COMMIT, rồi retry publish với cùng `new_generation_id`:

1. Đọc active pointer; nếu nó **đã trỏ tới generation đó**, và outbox/ledger với publish_seq tương ứng tồn tại, xác nhận `ALREADY_PUBLISHED`.
2. Nếu active trỏ generation khác với publish_seq cao hơn, không tự ghi lại generation cũ. Phân loại `SUPERSEDED` hoặc `STALE_PLAN`; xem audit.
3. Nếu active vẫn trỏ G1 và lease hết hạn/token đổi, không tái publish với token cũ.
4. Không cấp publish_seq mới chỉ vì một HTTP retry có cùng `publish_event_id`.
5. Với cùng build fingerprint nhưng generation khác, so policy và source snapshot; không tự coi nó đã publish nếu chỉ nhìn hash cấu hình.

Event outbox được relay at-least-once; consumer dùng `event_id` và `(dataset_id, partition_key, publish_seq)` để chống áp lặp/lùi.

### 13.4. Reader chỉ đọc active generation

```sql
SELECT
    p.dataset_id,
    p.partition_key,
    p.active_generation_id,
    p.publish_seq,
    s.source_record_id,
    s.amount_vnd,
    s.currency_code
FROM dq_batch.partition_inventory AS p
JOIN dq_batch.staged_orders AS s
  ON s.generation_id = p.active_generation_id
WHERE p.dataset_id = :dataset_id
  AND p.partition_key = :partition_key;
```

Đây là mô hình **materialized versioned output**. Không dùng một query khác quét mọi `staged_orders` bỏ điều kiện active generation, vì nó sẽ đếm cả staging thất bại và versions lịch sử. Với báo cáo nhiều partitions, chọn transaction isolation/snapshot phù hợp hoặc chốt một `published_dataset_snapshot_id` chung nếu yêu cầu cross-partition atomic publish.

### 13.5. Pointer mới không đồng nghĩa các bảng downstream đã cập nhật

`publish_seq=42` tại `curated.orders` có thể đã commit, nhưng `daily_revenue` chỉ tính đến seq 41. Cần lưu:

```text
source_generation_published = G2, seq 42
consumer = daily_revenue
consumer_applied_generation = G1, seq 41
consumer_state = LAGGING (or FAIL after its SLA)
```

Giám sát end-to-end cần expected consumer set, applied checkpoint, reconciliation evidence và deadline riêng. Một event “delivered” chưa chứng minh output đúng.

## 14. Nạp lại phân vùng lịch sử và dữ liệu đến muộn

### 14.1. Lập run plan cho backfill

Một kế hoạch có trách nhiệm cần:

```text
reason: source_late / correction / transform_bug / policy_migration
tenant/source/partition list: explicit & approved
source snapshot / CDC checkpoint: immutable identifiers
business event-time range: explicit
source expected manifest version: verified
transform/schema/reference/rule versions: pinned
expected active generations: per partition
output dependencies: daily/weekly/rolling windows/consumers
parallelism/retry budget: bounded
publish gate: hard rules, coverage, owner
reconciliation checks: counts, distinct keys, hashes, totals
rollback/forward-fix: documented
```

Không chạy `WHERE business_date >= :start_date` mà quên `tenant/source`, đặc biệt khi bảng vật lý chứa nhiều logical partitions.

### 14.2. Late arrival có thể cần hai phép đo khác nhau

Giả sử partition ngày D đã chốt tại T0 nhưng source sau đó phát correction/event muộn. Cần:

- **Cập nhật completeness/accuracy** của bản mới theo source snapshot S2.
- **Giữ bằng chứng timeliness lịch sử**: event đến sau SLA là một sự kiện đã xảy ra; nạp lại không xóa việc trễ.
- Phân biệt `event_at` (ngày kinh doanh) với `ingested_at` (ngày đến).
- Phê duyệt policy **reopen window**: ngày D có được tái công bố sau T0 không, và ai cần nhận restatement.

Nếu tất cả event tới cuối cùng, nguồn hiện đầy đủ nhưng pipeline vẫn có thể đã **FAIL timeliness trong kỳ ban đầu**. Không tự biến điểm SLA lịch sử thành PASS chỉ vì backfill đã hoàn thành.

### 14.3. Backfill và batch live chạy cùng lúc

Nếu batch live tạo generation G10 trong lúc backfill tạo G9 cho cùng partition:

1. Mỗi worker giữ snapshot/manifest riêng và fencing token.
2. Active pointer CAS tránh stale plan ghi đè mới.
3. Có policy thứ tự publish: generation mới hơn không chỉ dựa vào `created_at` mà dựa **input/source version có quyền**, effective time và approval.
4. Nếu backfill dựa transform mới nhưng source snapshot cũ, không mặc định nó “mới hơn” batch live chỉ vì transform version lớn.
5. Consumer dùng `publish_seq` tăng đơn điệu; semantic correctness của generation vẫn do policy/evidence quyết định.

Có thể phải **rebase** kế hoạch: build lại G11 từ source snapshot mới nhất và transform được duyệt thay vì cố xuất G9/G10 cũ.

### 14.4. Các cửa sổ tổng hợp phụ thuộc

Nếu một correction ở ngày D ảnh hưởng `rolling_7d_total` được tính cho các ngày D..D+6, job backfill phải xác định **những output dates chịu ảnh hưởng**, kiểm ngày kết thúc theo calendar, late grace và filter thực tế. Một weekly summary có thể dùng tuần ISO hay tuần nghiệp vụ; không suy theo lịch máy khi policy chưa xác nhận.

### 14.5. Snapshot + CDC checkpoint khi dựng lại toàn bộ

Nếu consumer mất lịch sử events hoặc partition quá hỏng:

1. Chụp snapshot bất biến tại position `S` được nguồn/CDC hỗ trợ.
2. Dựng staging theo cùng `S`.
3. Replay các event **sau S** theo offset/sequence phù hợp và dedup.
4. Xác nhận target bắt kịp checkpoint được phép publish.
5. Chuyển active pointer theo CAS, giữ rollback horizon.

Nếu snapshot ở offset 1000 nhưng bắt đầu replay từ 1100, có thể mất 1001..1099. Nếu replay từ trước 1000 mà không idempotent, có thể đếm đôi. **Timestamp wall clock không thay thế stable CDC position**.

## 15. Java 17: quyết định cách khôi phục theo nguyên nhân

Đoạn Java 17 sau là **planner không có side effects**. Nó không tự UPDATE PostgreSQL, gọi broker hoặc thực hiện retry. Mục tiêu là chuyển **failure evidence** thành hành động an toàn, tách “job thất bại” khỏi “data FAIL” và tránh dùng attempt đã mất fencing token.

### 15.1. Mô hình lỗi và hành động

```java
import java.util.Objects;

public final class BatchRecoveryPlanner {
    public enum FailureCause {
        TRANSIENT_INFRA,
        SOURCE_NOT_READY,
        SCHEMA_OR_CONTRACT,
        VERIFIED_DATA_QUALITY_FAIL,
        RESOURCE_EXHAUSTED,
        PARTIAL_STAGING,
        PUBLISH_OUTCOME_UNCERTAIN,
        CONSUMER_LAG_OR_GAP,
        HISTORICAL_CORRECTION,
        UNKNOWN
    }

    public enum Action {
        RETRY_SAME_SNAPSHOT,
        WAIT_FOR_SOURCE,
        FIX_CONTRACT_AND_REPROCESS,
        QUARANTINE_AND_REMEDIATE,
        SPLIT_OR_RESIZE_JOB,
        NEW_FENCED_GENERATION,
        CHECK_PUBLISH_LEDGER,
        REPLAY_OR_REBUILD_CONSUMER,
        PLAN_PARTITION_BACKFILL,
        STOP_STALE_WORKER,
        REQUIRES_MANUAL_TRIAGE,
        EXHAUSTED_RETRY_BUDGET
    }

    public record RecoveryContext(
        String partitionKey,
        String sourceSnapshotId,
        String transformVersion,
        String ruleSetVersion,
        FailureCause failureCause,
        boolean sourceReady,
        boolean inputSnapshotImmutable,
        boolean operationIdempotent,
        boolean sideEffectsAlreadyReconciled,
        long claimedFencingToken,
        long currentFencingToken,
        int attemptsSoFar,
        int maxAttempts
    ) {}

    public record Decision(
        Action action,
        String reasonCode,
        boolean autoRetryAllowed
    ) {}

    public static Decision decide(RecoveryContext c) {
        Objects.requireNonNull(c, "context");

        if (blank(c.partitionKey())
                || blank(c.sourceSnapshotId())
                || blank(c.transformVersion())
                || blank(c.ruleSetVersion())
                || c.failureCause() == null
                || c.claimedFencingToken() <= 0
                || c.currentFencingToken() <= 0
                || c.attemptsSoFar() < 0
                || c.maxAttempts() < 1) {
            return out(
                Action.REQUIRES_MANUAL_TRIAGE,
                "INVALID_OR_UNTRUSTED_RECOVERY_CONTEXT",
                false
            );
        }

        if (c.claimedFencingToken()
                != c.currentFencingToken()) {
            return out(
                Action.STOP_STALE_WORKER,
                "FENCING_TOKEN_REVOKED",
                false
            );
        }

        if (c.failureCause()
                == FailureCause.PUBLISH_OUTCOME_UNCERTAIN) {
            // Timeout có thể xảy ra SAU commit; kiểm ledger trước.
            return out(
                Action.CHECK_PUBLISH_LEDGER,
                "MUST_VERIFY_ACTIVE_POINTER_AND_OUTBOX",
                false
            );
        }

        if (c.failureCause()
                == FailureCause.CONSUMER_LAG_OR_GAP) {
            return out(
                Action.REPLAY_OR_REBUILD_CONSUMER,
                "SOURCE_GENERATION_MAY_ALREADY_BE_CORRECT",
                false
            );
        }

        if (!c.sourceReady()) {
            return out(
                Action.WAIT_FOR_SOURCE,
                "SOURCE_MANIFEST_OR_WATERMARK_NOT_READY",
                false
            );
        }

        return switch (c.failureCause()) {
            case TRANSIENT_INFRA ->
                decideTransientRetry(c);

            case SOURCE_NOT_READY ->
                out(
                    Action.WAIT_FOR_SOURCE,
                    "SOURCE_CLOSED_FLAG_NEEDS_VERIFICATION",
                    false
                );

            case SCHEMA_OR_CONTRACT ->
                out(
                    Action.FIX_CONTRACT_AND_REPROCESS,
                    "REQUIRES_VERSIONED_TRANSFORM_OR_SCHEMA",
                    false
                );

            case VERIFIED_DATA_QUALITY_FAIL ->
                out(
                    Action.QUARANTINE_AND_REMEDIATE,
                    "VERIFIED_RULE_FAILURE_IS_NOT_RETRYABLE",
                    false
                );

            case RESOURCE_EXHAUSTED ->
                out(
                    Action.SPLIT_OR_RESIZE_JOB,
                    "REPLAN_CHUNKS_OR_RESOURCE_LIMITS",
                    false
                );

            case PARTIAL_STAGING ->
                out(
                    Action.NEW_FENCED_GENERATION,
                    "DO_NOT_APPEND_TO_UNTRUSTED_PARTIAL_STAGE",
                    false
                );

            case HISTORICAL_CORRECTION ->
                out(
                    Action.PLAN_PARTITION_BACKFILL,
                    "INCLUDE_DEPENDENT_OUTPUTS_AND_APPROVAL",
                    false
                );

            case UNKNOWN ->
                out(
                    Action.REQUIRES_MANUAL_TRIAGE,
                    "NO_CONFIRMED_FAILURE_CAUSE",
                    false
                );

            case PUBLISH_OUTCOME_UNCERTAIN,
                 CONSUMER_LAG_OR_GAP ->
                throw new IllegalStateException(
                    "Handled before switch");
        };
    }

    private static Decision decideTransientRetry(
        RecoveryContext c
    ) {
        if (c.attemptsSoFar() >= c.maxAttempts()) {
            return out(
                Action.EXHAUSTED_RETRY_BUDGET,
                "RETRY_BUDGET_EXHAUSTED",
                false
            );
        }
        if (!c.inputSnapshotImmutable()
                || !c.operationIdempotent()
                || !c.sideEffectsAlreadyReconciled()) {
            return out(
                Action.REQUIRES_MANUAL_TRIAGE,
                "RETRY_PRECONDITIONS_NOT_MET",
                false
            );
        }
        return out(
            Action.RETRY_SAME_SNAPSHOT,
            "BOUNDED_RETRY_WITH_BACKOFF",
            true
        );
    }

    private static Decision out(
        Action action, String reason, boolean retry
    ) {
        return new Decision(action, reason, retry);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }
}
```

### 15.2. Điều kiện an toàn của planner

| Input | Action | Vì sao? |
| --- | --- | --- |
| `TRANSIENT_INFRA`, source ready, immutable, idempotent, token hiện hành, còn ngân sách | `RETRY_SAME_SNAPSHOT` | Chạy lại cùng input/version. |
| `TRANSIENT_INFRA` nhưng side effects chưa xác minh | `REQUIRES_MANUAL_TRIAGE` | Có thể operation đã commit một phần. |
| `PUBLISH_OUTCOME_UNCERTAIN` sau timeout | `CHECK_PUBLISH_LEDGER` | Không biết COMMIT đã xảy ra chưa. |
| `SOURCE_NOT_READY`, manifest chưa chốt | `WAIT_FOR_SOURCE` | Retry liên tục không sinh input còn thiếu. |
| `VERIFIED_DATA_QUALITY_FAIL` | `QUARANTINE_AND_REMEDIATE` | Dữ liệu sai thật không biến đúng nhờ retry. |
| `SCHEMA_OR_CONTRACT` | `FIX_CONTRACT_AND_REPROCESS` | Cần phiên bản logic mới. |
| `PARTIAL_STAGING` | `NEW_FENCED_GENERATION` | Tránh append vào stage dở dang. |
| `CONSUMER_LAG_OR_GAP` | `REPLAY_OR_REBUILD_CONSUMER` | Không sửa nguồn đang đúng. |
| `HISTORICAL_CORRECTION` | `PLAN_PARTITION_BACKFILL` | Cần dependency graph và rebaseline/approval. |
| Token hiện hành khác token worker | `STOP_STALE_WORKER` | Worker cũ không có quyền publish. |
| Hết retry budget | `EXHAUSTED_RETRY_BUDGET` | Alert owner, không tự lặp vô hạn. |

### 15.3. Hàm `decide` không chứng minh được điều gì?

- `sourceReady=true` chỉ đáng tin nếu đã xác minh manifest/watermark; caller không được tự đặt để skip readiness.
- `sideEffectsAlreadyReconciled=true` phải có proof từ ledger/inbox/external services; không có nghĩa “đã gửi request”.
- Trong một retry thật, worker cần **claim fencing token mới** hoặc thực hiện bước retry trong lease hiện hành. Planner không tự cấp token.
- Quyết định `NEW_FENCED_GENERATION` cần cơ chế đảm bảo staging cũ được cách ly, không tự mở khóa publish của attempt cũ.
- Retry budget thường có **exponential backoff + jitter**, giới hạn tổng thời gian, overload protection và cancel; planner chỉ trả chính sách, không điều khiển lịch.
- `HISTORICAL_CORRECTION` cần owner xác nhận source truth và phạm vi; một anomaly không đủ chứng minh correction.
- Không dùng `double` để tính số tiền; ví dụ Java này chỉ xử lý metadata/quyết định. Với tiền/FX dùng `BigDecimal` và policy rounding đã duyệt.

### 15.4. Bộ kiểm thử Java nên có

```text
1. transient + immutable + idempotent -> RETRY_SAME_SNAPSHOT
2. same event after unknown publish commit -> CHECK_PUBLISH_LEDGER
3. token 41 vs current 42 -> STOP_STALE_WORKER
4. source incomplete -> WAIT_FOR_SOURCE
5. hard DQ FAIL -> QUARANTINE_AND_REMEDIATE
6. schema changed -> FIX_CONTRACT_AND_REPROCESS
7. staging partial -> NEW_FENCED_GENERATION
8. consumer checkpoint gap -> REPLAY_OR_REBUILD_CONSUMER
9. backdated source correction -> PLAN_PARTITION_BACKFILL
10. retry attempts exhausted -> EXHAUSTED_RETRY_BUDGET
11. missing snapshot/policy version -> REQUIRES_MANUAL_TRIAGE
12. non-idempotent external side effect -> no automatic retry
```

## 16. SQL và KPI giám sát theo expected partitions

### 16.1. Không tạo dashboard từ những partitions đã chạy

Với mỗi batch, bắt đầu từ `batch_expected` để thấy cả source vắng:

```sql
SELECT
    e.batch_id,
    e.dataset_id,
    e.partition_key,
    e.source_snapshot_id,
    e.source_complete,
    e.expected_logical_count,
    e.expected_by,
    p.active_generation_id,
    p.publish_seq,
    g.batch_id AS active_generation_batch,
    g.generation_state AS active_generation_state,
    CASE
        WHEN e.source_complete IS DISTINCT FROM TRUE
            THEN 'SOURCE_NOT_READY'
        WHEN e.expected_logical_count IS NULL
            THEN 'EXPECTED_COUNT_UNKNOWN'
        WHEN g.generation_id IS NULL
            THEN 'NO_ACTIVE_GENERATION'
        WHEN g.batch_id IS DISTINCT FROM e.batch_id
            THEN 'CURRENT_BATCH_NOT_PUBLISHED'
        WHEN g.source_snapshot_id
                IS DISTINCT FROM e.source_snapshot_id
            THEN 'SOURCE_SNAPSHOT_MISMATCH'
        WHEN g.generation_state <> 'PUBLISHED'
            THEN 'ACTIVE_GENERATION_NOT_FINAL'
        ELSE 'PUBLISHED_FOR_BATCH'
    END AS partition_progress
FROM dq_batch.batch_expected AS e
JOIN dq_batch.partition_inventory AS p
  ON p.dataset_id = e.dataset_id
 AND p.partition_key = e.partition_key
LEFT JOIN dq_batch.generations AS g
  ON g.generation_id = p.active_generation_id
WHERE e.batch_id = :batch_id
ORDER BY e.dataset_id, e.partition_key;
```

`CURRENT_BATCH_NOT_PUBLISHED` không nhất thiết là lỗi nếu business policy cho phép active generation từ batch trước dùng tới giờ. Nhưng để báo **tiến độ một batch**, nó chưa hoàn thành. Một bảng `batch_expected` trống cũng không có nghĩa “không có partition kỳ vọng”: phải đối soát với schedule/danh mục nguồn độc lập.

### 16.2. Tỷ lệ bao phủ nguồn và publish

```sql
WITH progress AS (
    SELECT
        e.batch_id,
        e.partition_key,
        e.source_complete,
        e.expected_logical_count,
        CASE
            WHEN g.generation_id IS NOT NULL
             AND g.batch_id = e.batch_id
             AND g.source_snapshot_id
                 = e.source_snapshot_id
             AND g.generation_state = 'PUBLISHED'
                THEN 1 ELSE 0
        END AS current_batch_published
    FROM dq_batch.batch_expected AS e
    JOIN dq_batch.partition_inventory AS p
      ON p.dataset_id = e.dataset_id
     AND p.partition_key = e.partition_key
    LEFT JOIN dq_batch.generations AS g
      ON g.generation_id = p.active_generation_id
    WHERE e.batch_id = :batch_id
)
SELECT
    COUNT(*) AS expected_partitions,
    COUNT(*) FILTER (
        WHERE source_complete IS TRUE
    ) AS source_ready_partitions,
    COUNT(*) FILTER (
        WHERE expected_logical_count IS NULL
    ) AS unknown_expected_count_partitions,
    COALESCE(SUM(current_batch_published), 0)
        AS published_partitions,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE source_complete IS TRUE
        ) / NULLIF(COUNT(*),0), 2
    ) AS source_ready_coverage_percent,
    ROUND(
        100.0 * COALESCE(
            SUM(current_batch_published),0
        ) / NULLIF(COUNT(*),0), 2
    ) AS current_batch_publish_coverage_percent
FROM progress;
```

**Các tỷ lệ này là partition coverage**, không phải row completeness, consumer reconciliation hay tỷ lệ dữ liệu đúng. Nếu expected partitions = 0 do mất manifest, tỷ lệ `NULL` là đúng; không gán 100%. Tỷ trọng partition nhỏ/lớn có thể khác đáng kể, nên bổ sung expected logical-key coverage theo policy (đừng cân bằng observed count khi đang mất nguồn).

### 16.3. Các KPI vận hành khác

| KPI | Mẫu số và đơn vị | Khi nào hữu ích |
| --- | --- | --- |
| `source_arrival_coverage` | Expected logical keys đã nhận / keys kỳ vọng, theo snapshot. | Bắt thiếu source/partition. |
| `staging_reconciliation_coverage` | Expected keys khớp staged key/payload / expected keys. | Phát hiện thiếu hoặc sai transform. |
| `DQ_rule_decision_coverage` | Mandatory rule instances có P/F / mandatory applicable instances. | Tránh publish khi rule timeout/U. |
| `retry_rate` | Attempts bổ sung / batches hoặc logical partition jobs. | Chỉ số sức khỏe execution. |
| `first_attempt_success_share` | Jobs thành công ở attempt đầu / jobs kỳ vọng. | Sức khỏe pipeline không bị che bởi retry. |
| `recoverable_failure_share` | Incidents recoverable/confirmed execution failures. | Đánh giá cơ chế retry/recovery. |
| `quarantine_record_rate` | Quarantined logical records / raw expected logical records. | Phân biệt lỗi dữ liệu với lỗi job. |
| `active_generation_freshness` | Thời gian từ source watermark/effective time tới active publish. | Kiểm SLA/kịp thời. |
| `publish_cas_conflict_rate` | CAS rejected / publish attempts. | Phát hiện concurrent reruns/stale workers. |
| `consumer_checkpoint_lag` | Publish seq còn thiếu / required consumer theo partition. | Kiểm downstream consistency. |
| `full_end_to_end_coverage` | Expected partition-consumer obligations reconciled / total expected obligations. | Đo hoàn tất thật. |
| `backfill_latency` | Từ approval/ready tới validated/published/reconciled. | Theo dõi các giai đoạn khác nhau. |
| `incident_reopen_share` | Incidents reopened / resolved incidents theo cohort. | Đánh giá hiệu quả khắc phục. |

**Không gộp** số lần retry với số bản ghi lỗi: một batch có thể retry 5 lần trên 1.000.000 bản ghi hoàn toàn đúng; một batch chạy 1 lần cũng có thể chứa 100.000 bản ghi sai.

### 16.4. Alert theo nguyên nhân, không chỉ “batch failed”

| Alert | Điều kiện | Hành động |
| --- | --- | --- |
| `SOURCE_NOT_READY_OVER_SLA` | Expected source chưa đủ sau deadline. | Kiểm producer/manifest, rule timeliness. |
| `RETRY_BUDGET_EXHAUSTED` | Attempt count vượt policy. | Điều tra root cause, không retry vô hạn. |
| `STAGING_PARTIAL_OR_UNSEALED` | Chunk receipt/manifest chưa đầy đủ. | Quarantine staging, new generation/restart. |
| `VALIDATION_MISSING` | Expected rule không có result. | Chạy lại QA worker, không publish. |
| `HARD_DQ_FAILURE` | Rule hard FAIL có evidence. | Remediate/quarantine, owner quyết định. |
| `STALE_FENCING_TOKEN` | Lease token đã đổi. | Ngăn stale publish, log/conflict investigation. |
| `PUBLISH_OUTBOX_STALLED` | Publish commit nhưng event chưa dispatch. | Retry relay, kiểm outbox backlog. |
| `CONSUMER_BEHIND_SLA` | Consumer checkpoint thấp hơn publish seq sau hạn. | Replay/rebuild consumer, đối soát. |
| `SCHEMA_OR_METRIC_DRIFT` | Source/transform versions khác contract. | Phân tích ý nghĩa, không tự xem drift là dữ liệu sai. |
| `BACKFILL_DEPENDENCY_GAP` | Curated published nhưng aggregate chưa cập nhật. | Recompute outputs, giữ incident mở. |

**Khi có nhiều alert từ cùng root cause**, dùng incident ID/dedup và group theo source/partition/transform version, không spam 1 triệu notifications cho cùng một lỗi.

## 17. Runbook vận hành retry và nạp lại

### 17.1. Preflight

1. Xác nhận `batch_id/dataset_id/partition_key`, tenant/source/ngày theo business calendar.
2. Đọc manifest đã chốt: source snapshot ID, watermark, expected keys/count, version, owner.
3. Xác định loại lỗi: execution, missing source, DQ FAIL, schema, publish, downstream.
4. Xem source/active generation/outbox và các attempts để biết có COMMIT trước timeout không.
5. Xác định phụ thuộc derived outputs và risk tier trước khi chọn phạm vi.
6. Không bắt đầu backfill nếu chưa biết nguồn truth hoặc policy thay đổi chưa được phê duyệt.

### 17.2. Recovery

1. Transient + safe idempotency → retry có giới hạn/backoff, giữ input/transform/rules.
2. Source chưa đủ → WAIT, theo dõi SLA/recheck; không giả lập zero expected.
3. Partial stage → hủy/đánh dấu abandoned, claim token mới và build generation độc lập.
4. DQ FAIL → quarantine và sửa tại owner nguồn/transform; hậu kiểm trên snapshot mới.
5. Historicals → duyệt backfill plan và dependents; build stage, không xóa live trực tiếp.
6. Publish uncertain → kiểm ledger/pointer/outbox trước khi retry.
7. Consumer lag → replay/rebuild consumer, không bắt nguồn phải reprocess khi đã đúng.

### 17.3. Validation và publish

1. Seal staging/check chunks, checksum và expected manifest.
2. Profiling null, distinct keys, ranges, units, currency, duplicates, source arrival.
3. Reconcile count **và key set/control totals** với snapshot đáng tin.
4. Chạy mọi expected DQ rules, giữ P/F/U/N/A cùng evidence và execution riêng.
5. Kiểm cross-partition dependencies, unique/business constraints và hard gates.
6. Publish qua CAS/fencing và outbox atomic; không thực hiện direct truncate/append live.
7. Xác minh `publish_seq`, active generation và events; không tự ghi `SUCCESS` vì chỉ có log “publish requested”.

### 17.4. Sau publish

1. Đối soát required consumers theo publish_seq/checkpoint và output semantic.
2. Rebuild aggregate/feature/caches và published report bị ảnh hưởng, xử lý restatement khi cần.
3. Kiểm SLA/timeliness theo mốc nguồn và đích; giữ historical failures đã xảy ra.
4. Tính full coverage theo expected manifest; ghi U/MISSING/gap còn tồn.
5. Ghi RCA: source, transform, infra, validation/monitoring gaps.
6. Tăng sức bền bằng contract tests, failure injection, replay/idempotency tests và điều chỉnh runbook.
7. Chỉ đóng incident theo closure policy/owner với evidence, không xóa lịch sử failed attempts.

## 18. Các bẫy thiết kế và kiểm thử khả năng phục hồi

### 18.1. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| `DELETE/INSERT` trực tiếp live partition trong nhiều transactions. | Reader thấy 0, thiếu hoặc double rows. | Build immutable generation + atomic pointer. |
| Rerun cùng một job nhưng ngầm đổi input snapshot. | Không thể giải thích before/after. | Pin snapshot/version hoặc mở reprocess plan mới. |
| Append vào staging cũ sau timeout mà không kiểm. | Trùng chunks/records hoặc trộn attempts. | New generation; idempotent chunks có fencing. |
| Không có expected partition manifest. | Source vắng biến khỏi dashboard. | Inventory độc lập + batch_expected. |
| Dùng `MAX(ingested_at)` chứng minh nguồn đủ. | Một source mới che source chậm. | Source watermark/expected IDs theo scope. |
| Không phân biệt data FAIL với worker TIMEOUT. | Quarantine oan dữ liệu, retry sai chiến lược. | Quality outcome và execution riêng. |
| Missing rule results được tính PASS. | Điểm đẹp giả, publish chưa kiểm. | LEFT JOIN expected rules + missing result handling. |
| N/A khi không có reference. | Bỏ rule quan trọng khỏi mẫu số. | `INSUFFICIENT_DATA` và owner/recheck. |
| Không có version fence. | Worker cũ ghi đè publish mới. | Monotonic token + CAS. |
| Retry publish khi client timeout mà không kiểm ledger. | Tăng publish_seq hoặc phát event lặp không kiểm soát. | Check active pointer/outbox; idempotent decision. |
| Chỉ so `COUNT(*)`. | Key thiếu và key lạ bù trừ; values sai. | Key-set, checksum/control totals, accuracy rules. |
| Tạo ID mới cho từng retry. | Same logical record thành duplicate. | Stable source/business ID và generation scoped stage. |
| Rerun mọi ngày để sửa một ngày. | Chi phí lớn, rủi ro overwrite. | Impact graph + affected partitions/outputs. |
| Chỉ rebuild partition D mà quên rolling window. | Features và aggregates không nhất quán. | Dependency-aware backfill. |
| Consumer ACK = downstream đúng. | Cache/aggregate vẫn cũ hoặc sai payload. | Applied seq + reconciled content/checkpoint. |
| Không giữ failed attempts. | Không đo được first-pass stability/RCA. | Append-only attempt/decision ledger. |
| Auto-retry permanent schema error vô hạn. | Overload, DLQ spam, không chữa nguyên nhân. | Retry taxonomy + bounded budget. |
| Rerun tạo side effects ngoài dữ liệu lần hai. | Trừ tiền/gửi email lặp. | Dedicated idempotency/compensation. |
| Rollback pointer xóa output mới không xét consumer. | Mất dữ liệu hợp lệ, external action sai. | Approved roll-forward/rollback protocol. |
| Chạy checks chỉ trên accepted rows. | Quarantine/missing source không tính vào coverage. | Expected/raw/accepted/quarantine accounting. |

### 18.2. Kịch bản failure injection

Một nhóm DATA_QUALITY nên kiểm định kỳ các sự cố sau trong môi trường test có dữ liệu và snapshots an toàn:

1. **Crash trước staging commit:** generation chưa sealed; rerun không duplicate.
2. **Crash sau staging commit, trước cập nhật checkpoint:** chunk retry không double-count.
3. **Crash sau validation, trước publish:** generation vẫn chưa xuất hiện trên active view.
4. **Crash sau publish COMMIT, trước ACK:** retry trả `ALREADY_PUBLISHED` khi ledger khớp.
5. **Relay gửi publish event hai lần:** consumer inbox/dedup chặn side effects lặp.
6. **Worker A treo quá lease, B claim token mới:** A publish bị từ chối.
7. **Source B thiếu hẳn:** batch coverage giảm, không tự báo SUCCESS.
8. **Rule worker timeout:** missing result được nhìn thấy, gate không auto-PASS.
9. **Rule accuracy FAIL thật:** auto-retry hạ tầng không xóa được FAIL.
10. **Hai source keys bù nhau cùng COUNT:** reconciliation phát hiện missing/unexpected IDs.
11. **Event v9 đến trước v8:** consumer xử lý gap theo contract.
12. **Backfill D trùng live job D:** CAS/fencing ngăn stale overwrite.
13. **Source mới thay unit/currency:** semantic contract và accuracy rule chặn output sai.
14. **Reprocess D nhưng rolling window không rebuild:** dependency check giữ incident chưa đóng.
15. **Batch source đúng nhưng consumer mất checkpoint:** replay consumer, không sửa sai nguồn.

### 18.3. Kiểm chứng thật sự không tạo duplicate sau retry

Một bài test cần so **cùng logical key set**, không chỉ count:

```text
Input S, transform V:
  first run => G1
  transient failure => retry => G2

Expected:
  key_set(G1) == key_set(G2)
  canonical_content_hash(G1) == canonical_content_hash(G2)
  source_snapshot_id == S
  transform_version == V
  one active generation per partition at a time
  no duplicate consumer effect for repeated publish event
```

Nếu transform có nondeterministic values như `processed_at`, quyết định rõ trường nào nằm trong semantic content hash và trường nào chỉ là metadata thực thi; không đòi hash toàn file bằng nhau nếu timestamps kỹ thuật thay đổi. **Business-relevant output** phải deterministic theo cùng snapshot/policy hoặc variation được giải thích/kiểm soát.

### 18.4. Số liệu trước/sau chạy lại có thể đánh lừa

Một báo cáo ghi:

```text
Before retry: 500 invalid / 10,000 observed = 5%
After retry:  50 invalid / 8,000 observed = 0.625%
```

Không thể tuyên bố cải thiện 8 lần nếu 2.000 record biến mất khỏi input sau retry. Cần so:

- Cùng `expected logical keys` (10.000) hoặc cùng cohort đã chốt.
- Số absent, quarantined, duplicates, unknown, N/A và rules missing.
- Cùng `rule_set_version`, transform/normalization/reference versions.
- Cùng grain, source snapshot time, business calendar.
- Source readiness và deadline.

Một “số lỗi giảm” chỉ là **tín hiệu**; kết luận cải thiện chất lượng cần bằng chứng không đánh đổi completeness lấy validity bề ngoài.

## 19. Bài thực hành có đáp án

### Bài 1 — Phân loại bốn partition

Trong batch có A 5.000/5.000 PASS; B 2.200/3.000 nguồn chưa chốt; C 2.000/2.000 staging timeout; D 1.000/1.000 có mã hợp đồng sai đã xác minh.

**Đáp án:** A có thể publish khi đủ rules/consumer policy; B là `INSUFFICIENT_DATA` về completeness cho tới khi source chốt (quá SLA đánh timeliness riêng); C là execution failure, có thể retry an toàn trên snapshot/policy cũ sau khi kiểm staging; D là verified DQ FAIL, cần quarantine/remediation, **không** retry vô hạn.

### Bài 2 — `COUNT(*)` không đủ

Manifest kỳ vọng keys `A,B,C,D`. Staging có `A,B,C,X`. Cả hai có bốn dòng.

**Đáp án:** count bằng nhau nhưng key-set reconciliation có `MISSING=D` và `UNEXPECTED=X`. Completeness/consistency đối chiếu ID **không đạt**, không publish chỉ từ `COUNT(*)`.

### Bài 3 — Source chưa chốt và count bằng nhau

Expected count dự kiến là 5.000 nhưng `source_complete=false`; staging hiện cũng 5.000.

**Đáp án:** chưa thể xác nhận completeness PASS do expected chưa được chốt đáng tin, có thể còn late corrections/replacements. Giữ U, kiểm manifest/source watermark; không dùng equal count làm bằng chứng nguồn đầy đủ.

### Bài 4 — Bản staging rỗng

Nguồn A theo calendar đã duyệt nghỉ ngày Chủ nhật, manifest chốt expected 0; nguồn B manifest chốt expected 2.000 nhưng staging 0.

**Đáp án:** A có thể PASS count reconciliation, những rule amount/mean cần N/A/U theo applicability; B `FAIL` completeness nếu snapshots đủ. Không gán cả hai cùng “zero rows = FAIL”.

### Bài 5 — Chọn retry hay reprocess

| Tình huống | Đáp án |
| --- | --- |
| Worker mất network trong lúc đọc snapshot S, staging chưa publish. | Bounded retry cùng snapshot/policy sau khi kiểm trạng thái. |
| Schema producer đổi và parser hiện không đọc được. | Fix parser/contract version + reprocess. |
| 10% source partition tới muộn. | Chờ source chốt; sau đó new plan/backfill. |
| Hard rule chính xác FAIL có chứng từ. | Remediate/quarantine, không auto-retry. |
| Output source đúng, cache consumer chưa nhận seq mới. | Replay/rebuild consumer. |
| Một bug trong transform v5 ảnh hưởng năm ngày. | Rebuild affected partitions bằng v6 đã duyệt; rebuild dependents. |

### Bài 6 — Publish timeout sau COMMIT

Client không nhận ACK. Active pointer đã chuyển P→G2 và outbox có `event_id=E2`.

**Đáp án:** trả `ALREADY_PUBLISHED` nếu kiểm được cùng generation/publish_seq/decision; không tăng seq mới, không rerun source hay phát thêm event logic mới. Outbox relay có thể gửi lặp; consumer phải dedup.

### Bài 7 — Lease A hết hạn

A claim token 41, bị treo. B claim token 42 rồi publish G2. A trở lại muốn publish G1.

**Đáp án:** CAS yêu cầu `p.fencing_token=41` thất bại; A phải dừng. Chỉ kiểm lease lúc A bắt đầu là chưa đủ; kiểm token ở **commit boundary**.

### Bài 8 — Cùng generation trên mọi retry?

Lần đầu xử lý chunk có 100 dòng, crash sau INSERT 50 dòng. Retry tiếp tục `INSERT` 100 dòng vào cùng staging.

**Đáp án:** có thể tạo conflict/duplicate hoặc đếm sai. An toàn hơn dùng generation mới, hoặc cơ chế chunk commit atomic với `chunk_id`, checkpoint sau durable commit, idempotent replace và fencing. Không dùng `ON CONFLICT DO NOTHING` rồi suy rằng mọi 100 dòng có payload đúng.

### Bài 9 — Nạp lại theo ngày nghiệp vụ

Một đơn có `event_at=2026-12-09`, `ingested_at=2026-12-11`. Aggregate doanh thu dựa business_date theo Asia/Ho_Chi_Minh.

**Đáp án:** xác định business_date đúng contract/timezone; nếu là 09/12 thì cập nhật partition 09/12 và các outputs/cửa sổ phụ thuộc. Không ghi vào partition 11/12 chỉ vì ngày ingest. Đánh timeliness riêng nếu đến quá SLA.

### Bài 10 — Rolling window

Một metric `rolling_7d_spend` tại ngày t cộng dữ liệu từ `t−6..t`. Có correction vào D.

**Đáp án:** output có thể bị ảnh hưởng ở các ngày **D..D+6** (nếu không có filter/closing boundary khác). Cần lên lịch dựng lại những output dates đó sau khi source D mới đạt gate; không chỉ nạp lại D của fact table.

### Bài 11 — SQL tính coverage

Batch manifest kỳ vọng 12 partitions, trong đó 10 có source_complete=true, 9 đã active generation đúng snapshot/batch.

```text
source_ready_coverage = 10/12 ≈ 83.33%
current_batch_publish_coverage = 9/12 = 75%
```

**Đáp án:** không dùng 9/9 = 100% khi ba partitions còn thiếu output. Nếu batch_expected bị thiếu hẳn hai partitions do catalog sai, phải đối soát danh mục expected độc lập trước khi tin mẫu số 12.

### Bài 12 — SQL xác định missing rules

Generation G có expected rules `R1,R2,R3`, actual có `R1=PASS` và `R3=NOT_APPLICABLE` nhưng thiếu proof; R2 không có result.

**Đáp án:** R1 PASS nếu evidence hợp lệ; R2 `MISSING_RESULT`; R3 cũng **không được N/A** trong scoring nếu không có applicability evidence, phải giữ unknown/invalid-result. Quality gate chưa đạt dù không có FAIL được báo.

### Bài 13 — Hai bản sao cùng sai

Source snapshot và staged output đều ghi số tiền ×10; control totals khớp.

**Đáp án:** consistency giữa hai bản sao có thể PASS theo phép so máy, nhưng accuracy vẫn FAIL khi chứng từ/authoritative business truth đối chứng chứng minh sai. **Agreement không phải truth**.

### Bài 14 — Chạy Java planner

Kiểm các nhánh `BatchRecoveryPlanner`:

1. `TRANSIENT_INFRA`, token current, immutable input, idempotent, còn retries → `RETRY_SAME_SNAPSHOT`.
2. Publish timeout không biết commit → `CHECK_PUBLISH_LEDGER`.
3. Token 41, current 42 → `STOP_STALE_WORKER`.
4. `SOURCE_NOT_READY` → `WAIT_FOR_SOURCE`.
5. `VERIFIED_DATA_QUALITY_FAIL` → `QUARANTINE_AND_REMEDIATE`.
6. `SCHEMA_OR_CONTRACT` → `FIX_CONTRACT_AND_REPROCESS`.
7. `PARTIAL_STAGING` → `NEW_FENCED_GENERATION`.
8. Consumer gap → `REPLAY_OR_REBUILD_CONSUMER`.
9. Retry budget hết → `EXHAUSTED_RETRY_BUDGET`.

**Lưu ý:** planner không thực hiện transaction; executor phải kiểm lại token/active pointer dưới lock trước mọi commit.

### Bài 15 — Backfill và batch live tranh quyền

Backfill đang build từ snapshot S1, batch live đã publish S2 mới hơn. Backfill có transform version cao hơn nhưng source S1 cũ.

**Đáp án:** không dùng transform version hoặc timestamp chạy làm quy tắc duy nhất để quyết định “mới hơn”. CAS/fencing ngăn overwrite mù; owner cần xác minh semantic input/version, có thể rebase backfill lên S2 và transform mới rồi tạo generation tiếp theo. Đừng rollback source S2 chỉ vì backfill chạy lâu.

### Bài 16 — Bài tổng hợp thực chiến

Một nguồn thay `currency_code` từ USD sang VND nhưng transform chưa đổi, tạo 2.000 đơn sai amount trong partitions D1..D3. Trong 3 partitions, D2 cũng thiếu 300 source IDs; pipeline đã publish D1 và D3, D2 bị timeout. Hãy đưa ra kế hoạch khắc phục có đủ:

1. **Phân loại:** semantic/accuracy transform bug, missing source D2 và execution timeout D2 là ba vấn đề riêng.
2. **Scope:** tất cả source/tenant/partitions chịu mapping theo effective date, không chỉ 2.000 record đã được detector báo.
3. **Source:** xác minh raw truth và currency policy, không tự sửa dữ liệu nguồn nếu source đúng.
4. **Fix:** versioned transform, approve new rate/unit policy nếu cần; giữ raw snapshots, build G mới.
5. **D2:** chờ manifest/expected IDs đủ; nếu quá SLA ghi timeliness FAIL theo policy, không coi timeout là accuracy FAIL.
6. **Validate:** key-set/raw-to-curated amount, reference rates, null/validity, duplicate/retry, totals và cross-partition rules.
7. **Publish:** stage + seal + quality gate + fencing/CAS; outbox; không xóa D1/D3 live trước.
8. **Dependents:** recompute daily/weekly/rolling aggregates, cache, reports; đối soát consumer checkpoint/seq.
9. **Metrics:** expected partitions, record coverage, U/Missing, verified FAIL, reprocessing lag, full reconciliation coverage.
10. **RCA:** contract currency semantics, schema compatibility test, pre-publish reconciliation và monitor source completeness.

**Tiêu chí đóng:** mọi bản ghi/partition trong impact manifest có trạng thái được giải quyết theo policy; mandatory quality rules có evidence; required outputs/consumers đạt checkpoints; owner chấp nhận residual actions có audit. Không đóng chỉ vì ba worker đều báo `exit code=0`.

## 20. Checklist vận hành và ghi nhớ

### 20.1. Checklist trước khi chạy lại

- [ ] Đúng một `dataset/batch/tenant/source/partition` theo business calendar, không dùng lọc ngày ingest thay event date.
- [ ] Manifest độc lập có expected partitions/keys/counts, source snapshot và watermark.
- [ ] Biết nguyên nhân retryable, permanent, unknown; không retry dữ liệu FAIL vô hạn.
- [ ] Phạm vi affected partitions/derived outputs có impact graph và approval.
- [ ] Immutable snapshot, transform/rule/schema/reference versions được pin.
- [ ] Phân biệt `batch_id`, `attempt_id`, `generation_id` và `publish_seq`.
- [ ] Retry budget, backoff/jitter, cancellation và owner/escalation rõ.
- [ ] Lease/fencing token và generation-scoped staging an toàn trước worker cũ.
- [ ] Side effects không idempotent có policy riêng.

### 20.2. Checklist trước publish

- [ ] Staging đã sealed, expected chunks/objects có receipts/checksums.
- [ ] Đếm đúng logical grain, không nhầm delivery attempts/CDC updates với orders.
- [ ] Nguồn đủ theo manifest; không suy từ `MAX(timestamp)`.
- [ ] Đối soát counts **và key sets**, payload/control totals, null và quarantine.
- [ ] Rules P/F/U/N/A có evidence, missing result được phát hiện từ expected rules.
- [ ] Hard gates/mandatory coverage thỏa policy; N/A được xác minh.
- [ ] Global/cross-partition constraints được kiểm khi áp dụng.
- [ ] Generation `VALIDATED` được commit có version, owner, snapshot refs.
- [ ] CAS/fencing kiểm đúng expected active generation, rollback nếu 0 row.
- [ ] Pointer/outbox/generation state được commit atomically; publish timeout được reconcile.

### 20.3. Checklist sau publish và đóng sự cố

- [ ] Active view chỉ đọc published generation, không trộn staging cũ.
- [ ] Publish seq không giảm; consumer inbox chặn event lặp/out-of-order.
- [ ] Derived partitions/windows đã rebuild và đối soát.
- [ ] Required consumers đã áp đúng generation/checkpoint/payload.
- [ ] Arrival, scoring, publish và consumer coverage dùng đúng **mẫu số kỳ vọng**.
- [ ] Lỗi timeliness lịch sử được ghi nhận dù backfill đã khắc phục.
- [ ] Có audit attempts, nguyên nhân thất bại, retry/rollback/forward-fix.
- [ ] Báo cáo/bút toán đã công bố được correction/restatement theo owner và quy định.
- [ ] Incident chỉ đóng với evidence và approval; prevention actions có owner, hạn và test.

### 20.4. Ghi nhớ

- **Retry** chạy lại cùng snapshot/policy cho lỗi có thể phục hồi; **replay** dựng lại chuỗi dữ liệu/sự kiện theo checkpoint; **backfill/reprocess** tạo kết quả mới cho một hoặc nhiều phân vùng và phụ thuộc đã xác định. Không gọi mọi thao tác là “chạy lại”.
- **Một phân vùng được nạp đúng phải có nguồn kỳ vọng đầy đủ, staging bất biến, quality rules có bằng chứng, publish atomic và consumer checkpoint được đối soát.** Job SUCCESS không phải DQ PASS; publish không phải end-to-end completed.
- Dùng **manifest/expected keys, stable grain, generation ID, idempotency, fencing token và compare-and-swap** để tránh nạp trùng, source vắng và worker cũ ghi đè kết quả mới.
- Phân biệt **PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE** ở tầng chất lượng với trạng thái execution, rule-result collection và publish. Không tính missing results thành PASS hoặc N/A.
- Với **DATA_QUALITY**, kết hợp data profiling, PostgreSQL, Java 17, key reconciliation, monitoring, SLA, replay và regression tests để kiểm soát **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của batch pipeline, kể cả trong các lần thất bại và nạp lại lịch sử.
