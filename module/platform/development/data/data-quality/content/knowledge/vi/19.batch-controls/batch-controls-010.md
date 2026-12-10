# Xác minh tính đầy đủ sau khi chạy lại hoặc nạp bù

**Chương:** Kiểm soát theo lô  
**Module:** `DATA_QUALITY`

Một batch thanh toán ngày 09/12 được kỳ vọng có **10.000 giao dịch logic**. Lần chạy đầu nhận **9.850 thông điệp vật lý**, trong đó **150 lần nhận là retry** của sự kiện đã có. Sau loại trùng đúng khóa nghiệp vụ, chỉ còn **9.700 giao dịch logic**. Trong số đó, 9.300 giao dịch đạt để sử dụng, 250 đang cách ly để đối soát và 150 bị từ chối. Còn **300 giao dịch kỳ vọng chưa xuất hiện**.

Ngày hôm sau, nhóm vận hành nạp bù 300 giao dịch còn thiếu. Một job sửa dữ liệu khác giải quyết 200/250 giao dịch bị cách ly. Hệ thống lúc này có đủ **10.000 khóa giao dịch kỳ vọng**, nhưng chỉ **9.800 giao dịch được chấp nhận**; 50 vẫn cách ly và 150 vẫn bị từ chối. Báo cáo doanh thu có thể công bố “completeness 100%” hay chưa? Câu trả lời phụ thuộc **định nghĩa completeness** và **điều kiện cho phép sử dụng**, chứ không chỉ phụ thuộc số lượng dòng.

Đây là bài toán thực tế của kiểm soát theo lô: **chạy lại (rerun)**, **nạp bù (backfill)** và **reprocess** có thể làm mất dữ liệu, sinh bản ghi trùng, ghi đè revision mới bằng dữ liệu cũ, thay đổi quyết định xử lý hoặc khiến dashboard báo hoàn tất sai. Một pipeline có thể chạy thành công về mặt kỹ thuật nhưng vẫn chưa khôi phục đủ dữ liệu theo contract.

Trong `DATA_QUALITY`, chất lượng không chỉ là đúng định dạng: hệ thống phải kiểm soát **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** bằng profiling, rule, SQL/Java, xử lý bản ghi lỗi và giám sát pipeline. Bài này tập trung vào **bằng chứng xác minh tính đầy đủ sau chạy lại/nạp bù**; dữ liệu chỉ được công bố khi phạm vi nguồn, mẫu số kỳ vọng, sự kiện logic, trạng thái xử lý, snapshot và điều kiện phát hành đều rõ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **transport receipt**, **logical record/event**, **entity revision**, **record được phép sử dụng**, **partition hoàn tất** và **data product sẵn sàng**.
2. Thiết lập **expected source grid, manifest, control totals, watermark, snapshot/as-of** trước khi chạy lại hoặc nạp bù.
3. Đối soát **số lượng**, **tập khóa**, **bản ghi thừa**, **bản ghi thiếu**, **duplicate**, **fingerprint** và **số tiền/tổng nghiệp vụ** theo grain đúng.
4. Tách **keyset completeness** khỏi **usable completeness** và **timeliness tại deadline**.
5. Thiết kế trạng thái `PENDING`, `CHECK_ERROR`, `MISSING_MANIFEST`, `NO_DATA`, `NOT_EXPECTED`, `INCOMPLETE`, `RECONCILED` và `RELEASE_BLOCKED` một cách nhất quán.
6. Giữ tính lũy đẳng khi replay/backfill, không tạo thêm event logic, current rows, quarantine cases hay side effects.
7. Viết truy vấn PostgreSQL kiểm tra expected/observed, completeness theo nguồn, identity gaps và điều kiện chặn batch.
8. Viết Java 17+ để phát hiện thiếu/thừa bản ghi, sai manifest, trạng thái chưa đo và dữ liệu chưa thể dùng.
9. Kiểm thử **crash, partial write, race, correction đến muộn, nguồn mất toàn bộ, explicit empty batch, policy drift và privacy suppression**.
10. Ghi nhận bằng chứng, quyết định phát hành và lịch sử phục hồi để có thể kiểm toán và tái lập.

## 1. Chạy thành công không đồng nghĩa dữ liệu đã đủ

### 1.1. Những loại “hoàn tất” khác nhau

| Câu khẳng định | Thực chất đã biết gì? | Điều vẫn có thể thiếu |
| --- | --- | --- |
| Job exit code = 0 | Chương trình kết thúc theo logic ứng dụng. | Nguồn chưa đến, record bị bỏ qua, output chưa commit. |
| Đã đọc hết file/topic | Không còn dữ liệu sẵn có ở vị trí đang đọc. | File nguồn không được tạo, offset gaps, cuối kỳ chưa chốt. |
| Input count = output count | Hai số đếm trùng nhau theo một phép đo. | Có thể **thiếu 10 và thừa 10**, trùng logical IDs, sai giá trị. |
| Duplicate-free curated table | Không có hai row cùng business key đã định nghĩa. | Những business keys kỳ vọng **chưa xuất hiện**. |
| Expected keyset đã đủ | Mỗi khóa kỳ vọng có một đại diện được quan sát. | Record vẫn `REJECT`, `QUARANTINE` hoặc `CHECK_ERROR`. |
| Mọi row đã `ACCEPT` | Các row **đã thấy** vượt qua kiểm tra record. | Một nguồn bắt buộc có thể mất hoàn toàn. |
| Snapshot `RECONCILED` | Những kiểm soát đầy đủ đã xác định có chứng cứ đạt. | Có thể chưa đủ quyền, chưa qua gate sản phẩm downstream. |
| Product `PUBLISHED` | Đã phát hành một version đầu ra. | Không được hiểu rằng SLA deadline lịch sử đã đạt. |

**Luôn ghi rõ điều kiện hoàn tất đang nói tới.** Một kết quả `job_status=SUCCESS` chỉ là thông tin vận hành; không tự sinh `data_quality_status=COMPLETE`.

### 1.2. Đối tượng của một lần đối soát

Một phép xác minh phải chỉ ra:

~~~text
verification_id / processing_run_id
asset_id / data_product_id / intended_usage
tenant_id / source_system
business_period / partition / event window
expected_source_registry_version
source_snapshot_id / control_manifest_id
expected_key_definition / event_or_entity_grain
source_revision_policy / canonicalization_version
rule_policy_version / transformation_version
verification_as_of / deadline
evidence_refs / owner / decision_state
~~~

Không so một manifest ở **ngày nghiệp vụ** với output lọc theo **ngày ingest** mà không có mapping. Không so source event history với bảng một-row-mỗi-order rồi gọi chênh count là mất dữ liệu.

### 1.3. Một nguồn có thể hợp lệ không phát sinh record

Ví dụ `BANK_SETTLEMENT` không có settlement trong ngày lễ. Có hai trạng thái khác nhau:

- **`COMPLETE_ZERO`:** nguồn gửi manifest hoàn tất, expected_count = 0, snapshot/watermark và chữ ký/nguồn tin cậy hợp lệ.
- **`MISSING_MANIFEST`:** pipeline không nhận bất cứ thông tin nào về nguồn, không biết thực sự có 0 record hay không.

Trong cả hai, bảng dữ liệu có thể chứa **0 row**. Chỉ trường hợp thứ nhất có căn cứ để kết luận **đầy đủ một tập rỗng**. Không được tính \(0/0=100\%\) cho tỷ lệ record mà không giải thích; báo **`COMPLETE_ZERO` và rate không áp dụng** nếu policy thiết kế như vậy.

## 2. Phân biệt các thao tác phục hồi

| Thao tác | Mục đích | Danh tính sự kiện | Nguy cơ |
| --- | --- | --- | --- |
| **Retry** | Thử lại một thao tác đang lỗi, thường cùng input. | Giữ **logical event/operation ID**. | Ghi lại side effect hai lần. |
| **Rerun** | Chạy lại một batch với cùng hoặc gần cùng input. | Giữ keys nguồn, batch có `run_id` mới hoặc attempt mới. | Output mới bị cộng dồn thay vì thay snapshot đúng cách. |
| **Replay** | Đọc lại lịch sử event từ log/raw. | Giữ event ID/revision, ordering contract. | Consumer tái phát lệnh tiền/email. |
| **Backfill** | Bù khoảng thời gian/partition còn thiếu. | Giữ identities và business period nguồn. | Dùng ingest time mới thay event time hoặc overwrite current revision mới. |
| **Correction** | Sửa một giá trị/ngữ nghĩa sai với bằng chứng. | **Revision mới** hoặc correction protocol. | Gộp nhầm với duplicate, làm mất lịch sử. |
| **Reconciliation rerun** | Chạy lại phép đo/đối soát mà không nhất thiết ghi dữ liệu. | Cùng source snapshot/expected manifest và policy hoặc version được ghi rõ. | Đổi tiêu chuẩn rồi gọi chênh lệch là dữ liệu cải thiện. |

Một backfill có thể thực thi pipeline cũ, nhưng **không được phát ra một business payment mới** chỉ vì `processing_run_id` khác. Ngược lại, một correction hợp lệ không được biến mất vì thuật toán dedupe chỉ biết `order_id` và giữ dòng đầu.

### 2.1. Chạy lại có thể chỉ sửa lỗi vận hành, không sửa lỗi nội dung

Ví dụ lookup currency registry bị outage. Rerun sau khi registry phục hồi có thể tạo `VALIDITY=PASS` cho record chưa đo được trước đó. Trước khi công bố, phải phân biệt:

- **Lỗi đo:** rule cũ `CHECK_ERROR`; chưa có bằng chứng dữ liệu sai.
- **Lỗi dữ liệu:** rule cũ `FAIL` được xác nhận; cần correction hoặc policy thay đổi có kiểm soát.
- **Thay đổi thời điểm:** dữ liệu đến muộn nhưng đúng; completeness có thể được khôi phục ở as-of mới, **timeliness cũ vẫn trượt**.

## 3. Bốn lớp completeness cần báo riêng

### 3.1. Source/manifest completeness

Giả sử registry yêu cầu tập nguồn \(S_\text{required}\) cho ngày \(t\). Đặt:

\[
S_\text{complete}=\{s\in S_\text{required}\mid
\text{manifest của }s\text{ đã xác minh COMPLETE}\}.
\]

Khi đó:

\[
\operatorname{SourceCoverage}
=\frac{|S_\text{complete}|}{|S_\text{required}|}.
\]

Nếu \(|S_\text{required}|=0\), không tự công bố 100%; kiểm tra registry/calendar trước. Nguồn `NOT_EXPECTED` chỉ được loại khỏi mẫu số **theo lịch/hợp đồng đã phê duyệt**, không loại vì không tìm thấy dữ liệu.

### 3.2. Logical keyset completeness

Với một snapshot nguồn có thẩm quyền, tập khóa kỳ vọng là \(E\) và tập khóa đầu ra theo cùng grain là \(O\). Đặt:

\[
M=E\setminus O\quad(\text{missing}),\qquad
X=O\setminus E\quad(\text{unexpected/extra}),
\]
\[
I=E\cap O\quad(\text{matched}).
\]

Khi có thể so khóa chính xác:

\[
|E|=|I|+|M|,\qquad
|O|=|I|+|X|.
\]

\[
\operatorname{KeysetCoverage}
=\frac{|I|}{|E|}\quad\text{nếu }|E|>0.
\]

**Đủ keyset** khi `M=∅` **và** `X=∅` (cùng scope), không phải chỉ \(|E|=|O|\). Hai tập có thể cùng 10.000 keys nhưng **thiếu 5 keys và thừa 5 keys**.

Một row `QUARANTINE` vẫn có thể được **quan sát** trong \(O\), nhưng không được đồng nhất với “record sẵn sàng sử dụng”.

### 3.3. Usable completeness

Đặt \(U\subseteq O\) là các keys có **decision cuối cho phép dùng** ở đúng data product/usage: thường `ACCEPT` hoặc `WARN` **được policy cho phép**, không có gate/suppression cấm.

\[
\operatorname{UsableCoverage}
=\frac{|E\cap U|}{|E|}\quad\text{nếu }|E|>0.
\]

Số bản ghi `REJECT`, `QUARANTINE`, `PENDING`, `CHECK_ERROR` và `SUPPRESSED` phải được **công bố tách riêng**. Không “giải quyết completeness” bằng cách loại chúng khỏi mẫu số; nếu suppression làm một record không được sử dụng, chính sách quyền là ưu tiên và cần **redesign expected contract** chứ không tự phục hồi dữ liệu cấm.

### 3.4. Timeliness tại deadline

Một record được nạp bù ngày mai có thể đạt completeness ở snapshot ngày mai nhưng **không thể được tính là on-time ngày hôm qua**:

\[
\operatorname{OnTimeCoverage}(t_\text{deadline})
=\frac{\#\text{expected keys ready trước deadline}}
{\#\text{expected keys phải ready trước deadline}}.
\]

Số `ready_at` phải đến từ audit đáng tin, không lấy timestamp do job backfill tự gán. Giữ lại `as_of` trước và sau, cùng bằng chứng nguồn để tính lại khi có restatement nhưng không sửa thầm SLA lịch sử.

## 4. Ví dụ tính tay: completeness tăng không đồng nghĩa release

Source manifest của batch `SETTLEMENT-20261209` xác nhận **10.000 logical payment IDs** được kỳ vọng.

| Trạng thái | Trước phục hồi | Sau nạp bù và một phần sửa lỗi |
| --- | ---: | ---: |
| Expected logical IDs | 10.000 | 10.000 |
| Physical receipts | 9.850 | 10.270 *(thêm 300 mới và 120 retry)* |
| Exact retry receipts | 150 | 270 |
| Observed unique logical IDs | 9.700 | 10.000 |
| ACCEPT/WARN được phép sử dụng | 9.300 | 9.800 |
| QUARANTINE | 250 | 50 |
| REJECT | 150 | 150 |
| Missing expected IDs | 300 | 0 |
| Extra logical IDs | 0 | 0 |

Giải thích:

1. Lúc đầu, `9.850 - 150 = 9.700` logical IDs. Chỉ **9.300** là usable.
2. Backfill đưa thêm **300 IDs** bị thiếu, không tạo IDs mới cho những retry.
3. Trong 250 cases quarantine, **200 được revalidate và phát hành**, còn 50 chưa giải quyết.
4. Bản ghi reject không biến mất khỏi kiểm kê logical records; chúng vẫn có evidence và decision riêng.

| Metric | Trước | Sau |
| --- | ---: | ---: |
| Keyset coverage | 9.700/10.000 = **97%** | 10.000/10.000 = **100%** |
| Usable coverage | 9.300/10.000 = **93%** | 9.800/10.000 = **98%** |
| Missing rate | 300/10.000 = **3%** | 0/10.000 = **0%** |
| Unusable rate | 400/10.000 = **4%** | 200/10.000 = **2%** |

Nếu final settlement report yêu cầu **100% usable expected payments**, thì sau backfill:

~~~text
job_result               = SUCCESS
source_manifest_state    = COMPLETE
logical_keyset_coverage  = 100%
usable_coverage          = 98%
remaining_quarantine     = 50
remaining_rejected       = 150
data_product_decision    = RELEASE_BLOCKED
reason                  = UNUSABLE_EXPECTED_PAYMENTS
~~~

Ngay cả khi 200 records còn lại được sửa và nạp lại hợp lệ, **trạng thái đúng hạn của batch ban đầu** vẫn phải giữ theo snapshot tại deadline. Không dùng `physical_receipts=10.270` làm mẫu số completeness; các retry **không** bổ sung business events.

## 5. Xây dựng kỳ vọng trước khi kiểm tra kết quả

### 5.1. Expected source grid là điểm xuất phát

Ví dụ dữ liệu ngày 09/12 của tenant A có hai nguồn:

| Tenant | Source bắt buộc | Business period | Manifest dự kiến |
| --- | --- | --- | --- |
| A | `ORDER_API` | 2026-12-09 | Bắt buộc, có thể chứa 0 hoặc nhiều orders. |
| A | `BANK_SETTLEMENT` | 2026-12-09 | Bắt buộc, kiểm control totals. |
| A | `CAMPAIGN_PARTNER` | 2026-12-09 | Không bắt buộc nếu calendar đã ghi `NOT_EXPECTED`. |

Quy tắc cốt lõi:

> **Nguồn không gửi gì cũng phải có một vị trí trong lưới kỳ vọng.**

Nếu chỉ `GROUP BY source_system` trên raw receipts, nguồn mất toàn bộ sẽ **không tạo dòng nào** trong báo cáo, khiến dashboard sai thành “không có lỗi”.

Expected grid phải đến từ **data contract/registry** đã phê duyệt, có version và business calendar. Không tạo nó bằng cách lấy `DISTINCT source_system` từ output của batch đang kiểm.

### 5.2. Manifest nguồn phải có chứng cứ hoàn tất

Một manifest tối thiểu:

~~~text
tenant_id / source_system / business_period
manifest_id / source_snapshot_id / source_revision
manifest_state = COMPLETE | PENDING | CHECK_ERROR | NOT_EXPECTED
expected_logical_key_count
expected_file_list / partition list
start_offset / exclusive_end_offset (nếu dùng log)
source_watermark / extracted_at / effective_as_of
expected_amount_sum / currency (nếu là nghiệp vụ tiền)
checksum_algorithm / checksum_value / canonicalization_version
source_contract_version / producer_signature_or_control_ref
~~~

Nếu source có **đúng 0 bản ghi** nhưng đã gửi `COMPLETE`, expected_count = 0 là một chứng cứ hợp lệ. Nếu **không có manifest**, đó là `MISSING_MANIFEST` — không được thay bằng count = 0. Nếu manifest `PENDING`, chưa có đủ điều kiện kết luận tính đầy đủ cuối kỳ.

### 5.3. Nhiều file/partition: thiếu đúng một shard vẫn có thể nguy hiểm

Một batch có 12 file, 11 file đã đến. Nếu mỗi file chứa số lượng record khác nhau, `file_coverage=11/12` không thể suy `record_coverage=91,67%`. Cần kiểm:

- Tập **file IDs/partition IDs kỳ vọng** và tập thực nhận.
- Checksum/tính toàn vẹn byte của từng file (khi có).
- Record count **theo file**, không chỉ tổng.
- Không duplicate file IDs nhưng payload khác.
- Offset continuity đối với stream/log; phân biệt **inclusive start/exclusive end**.
- Trạng thái commit/readiness khi nhiều writer đồng thời.

Không xác nhận batch complete chỉ dựa trên một marker “_SUCCESS” không được đảm bảo nguyên tử với file manifest và data files. Dùng **atomic manifest/pointer publish**, hoặc staged files và commit protocol được thiết kế.

## 6. Chốt baseline: không dùng output hiện tại để định nghĩa expected

Nếu một job trước backfill ghi 9.700 logical events, rồi nhóm vận hành nói “expected = 9.700 vì đó là số output cũ”, phép kiểm sẽ **bỏ sót 300 sự kiện vốn không tới từ đầu**.

Nguồn kỳ vọng có thể được xác nhận bằng:

1. **Bản chụp nguồn có thẩm quyền** chứa danh sách logical IDs đầy đủ.
2. **Signed/export control manifest** với expected_count và tập file/partition/offset.
3. **Change-data-capture source sequence** và high-watermark, có bằng chứng không thiếu khoảng.
4. **Business ledger/canonical system** cung cấp tổng payment IDs cho ngày.
5. **Registry lịch giao dữ liệu** theo nguồn/tenant/business calendar; file không có record phải có explicit empty confirmation.

Đừng so chỉ hai downstream tables cùng phát sinh từ **một nguồn đã mất record**, rồi kết luận chúng khớp. Reconciliation cần bằng chứng **độc lập hoặc có nguồn có thẩm quyền**.

### 6.1. Trường hợp không có danh sách ID từ nguồn

Có thể chỉ biết `expected_count=10.000`, chưa thể truy cập 10.000 IDs. Khi đó:

- So counts là kiểm tra **cần nhưng chưa đủ**.
- Có thể so totals, per-partition counts, min/max sequence, key range, cryptographic checksums từ manifest nếu độc lập và được định nghĩa giống nhau.
- Yêu cầu một extraction/authoritative query bổ sung để xác minh keyset khi rủi ro cao.
- Gắn kết quả `COUNT_RECONCILED_ONLY` hoặc `PARTIAL_EVIDENCE`, **không gọi KEYSET_VERIFIED**.

Hash tổng hợp hoặc `SUM(id)` có thể trùng dù thiếu/thừa IDs; muốn dùng fingerprint cần định nghĩa **canonical multiset hashing**, thứ tự cố định và thuật toán/versions, không tự cộng hash các record rồi coi đó là chứng minh hoàn hảo.

## 7. Xác định đúng logical grain và revision

| Tập dữ liệu | Grain dùng kiểm completeness | Bẫy phổ biến |
| --- | --- | --- |
| **Order event log** | `(tenant, source, source_event_id, event_revision)` hoặc contract event identity. | Chỉ dùng `order_id`, làm mất CREATED/PAID/SHIPPED. |
| **Order current state** | `(tenant, source, order_id)`, một revision hiện hành. | Đếm cả event revisions là nhiều orders. |
| **Payment capture ledger** | `(tenant, operation_type, payment_operation_id)`. | Dùng receipt ID nên retry thành nhiều payments. |
| **Customer snapshot** | `(tenant, canonical_customer_id, snapshot_id)`. | Merge/unmerge làm thay grain, cần mapping version. |
| **CDC transactions** | Source transaction/row identity + source commit sequence. | Đếm mỗi CDC update như một entity mới. |
| **Daily file extracts** | Business key trong đúng file/window/source version. | Dedupe cross-day sai khi event xuất hiện ở kỳ khác. |

Đối soát event history không đồng nghĩa đối soát current entities. Khi một payment có hai source revisions hợp lệ, cần biết contract muốn **hai event versions** hay **một logical operation current**.

### 7.1. Tính lũy đẳng khi rerun/backfill

Một logical source key phải **giữ nguyên** qua các run. `processing_run_id` chỉ là metadata xử lý. Với cùng `tenant/source/logical_key/revision`:

- **Cùng fingerprint** → exact retry/replay; không tạo bản ghi/side effect mới.
- **Khác fingerprint ở cùng revision** → `KEY_PAYLOAD_CONFLICT`; giữ evidence và chặn theo policy.
- **Revision mới có contract hợp lệ** → correction/revalidation; không tự coi duplicate.
- **Revision thấp hơn current** → giữ lịch sử/as-of, không overwrite current nếu ordering contract cho phép.

Không dùng `INSERT ... ON CONFLICT DO NOTHING` mà không đọc lại fingerprint: nó có thể **che lỗi dữ liệu** thay vì bảo đảm idempotency.

### 7.2. Candidate duplicate khác duplicate đã xác minh

Hai payments cùng khách và cùng amount trong một phút có thể **đều hợp lệ**. Hai messages cùng receipt content có thể là redelivery của **một** operation. Muốn xác minh duplicate cần **business identity/operation key và side-effect ledger**, không tự `SELECT DISTINCT amount,customer,date`.

Một source resend 100 receipts cho cùng 10 IDs làm **physical counts tăng** nhưng không thể làm `logical completeness` tăng nếu các ID kỳ vọng khác vẫn thiếu.

## 8. Phân biệt trạng thái trước và sau phục hồi

| Trạng thái | Có bằng chứng gì? | Hành động xác minh |
| --- | --- | --- |
| `EXPECTED_NOT_SEEN` | Key nằm trong expected snapshot, không có observed record. | Backfill đúng source/window, tra lineage. |
| `OBSERVED_NOT_EXPECTED` | Có key output nhưng không nằm trong expected snapshot. | Điều tra wrong scope, extra source, bug mapping. |
| `ACCEPT` | Record đã đo, đủ điều kiện dùng theo policy. | Có thể tính usable coverage. |
| `WARN` | Record được phép dùng có điều kiện theo usage. | Tính usable **chỉ khi policy cho phép WARN**. |
| `REJECT` | Vi phạm được xác nhận, không được dùng. | Giữ reason/evidence, producer correction. |
| `QUARANTINE` | Đang giữ để kiểm/xác minh/sửa. | Không tính usable, có owner/SLA. |
| `PENDING` | Chưa chốt watermark/parent/kiểm tra. | Không giả định PASS/FAIL; chưa final. |
| `CHECK_ERROR` | Hệ thống không kiểm được. | Không gọi lỗi dữ liệu confirmed hoặc PASS. |
| `MISSING_MANIFEST` | Không biết nguồn cần có đã hoàn tất chưa. | Không công bố batch complete. |
| `COMPLETE_ZERO` | Nguồn xác nhận tập rỗng hợp lệ. | Record rate `NOT_APPLICABLE`, source control đạt. |
| `NOT_EXPECTED` | Registry/calendar xác nhận nguồn không cần gửi kỳ này. | Không tính như missing/zero gửi thật. |
| `SUPPRESSED` | Quyền dữ liệu cấm xử lý/đưa vào output. | Không phục hồi từ raw/backfill trái chính sách. |

Sau backfill, một key có thể chuyển `EXPECTED_NOT_SEEN → QUARANTINE → ACCEPT` qua các snapshots. **Không ghi đè lịch sử snapshot cũ** để giả vờ nó đã đạt ngay từ đầu.

## 9. Luồng kiểm soát hai pha: phục hồi rồi xác minh

### 9.1. Pha phục hồi (write path)

1. Khoanh đúng `asset/tenant/source/business_window` và **expected snapshot**.
2. Đóng băng source manifest/revision, policy và transformation version làm baseline.
3. Tạo `backfill_run_id` riêng, nhưng **giữ business keys nguồn**.
4. Nạp vào **staging có version**, dùng upsert/merge có transaction và idempotency.
5. Ghi raw receipts, dedupe conflict, record decisions và quarantine theo identities bền vững.
6. Không publish overwrite vào current khi còn source revision conflicts hoặc quyền suppression.
7. Ghi output manifest chỉ sau khi ghi/validate đủ, không chỉ khi job “chạy hết”.

### 9.2. Pha xác minh (read-only gate)

1. Kiểm **expected source grid** và tất cả source manifests.
2. Đối soát **file/partition/offset coverage**.
3. So **expected vs observed logical keys**, không chỉ count.
4. Kiểm **duplicate logical keys**, revision ordering, extra records và payload conflicts.
5. Đối soát **record-level decisions**: ACCEPT/WARN/REJECT/QUARANTINE/PENDING/CHECK_ERROR/SUPPRESSED.
6. Kiểm thêm **business control totals**, freshness và source consistency.
7. Tính **keyset coverage và usable coverage**; so thresholds và hard gates.
8. Phát hành **verification report bất biến** kèm evidence refs, snapshot, policy và verdict.
9. Chỉ khi `VERIFIED_AND_RELEASE_ALLOWED` mới đổi pointer data product sang snapshot mới.

Rerun thành công không tự chuyển bước 8 thành PASS. **Tầng xác minh phải độc lập với dấu “job SUCCESS”** và chịu trách nhiệm phát hành.

## 10. Ma trận quyết định của batch/product

| Kết quả kiểm tra | Trạng thái batch | Có publish không? |
| --- | --- | --- |
| Mọi source COMPLETE; keysets khớp; usable đạt contract; gates đạt. | `VERIFIED_AND_RELEASE_ALLOWED` | Có, atomic theo snapshot/version. |
| Keysets khớp nhưng còn `REJECT/QUARANTINE`, product cần 100% usable. | `RELEASE_BLOCKED_UNUSABLE` | Không. |
| Một source bắt buộc không có manifest. | `MISSING_MANIFEST` | Không chốt. |
| Source chưa đến deadline/watermark chưa chốt. | `PENDING_SOURCE` | Không phát hành bản chốt; có thể preview nếu contract cho phép. |
| Checker source hoặc control checksum thất bại. | `CHECK_ERROR` | Không tự coi dữ liệu sai hay đúng. |
| Số lượng khớp nhưng missing/extra keys. | `KEYSET_MISMATCH` | Không, dù count bằng nhau. |
| Expected count không khớp danh sách expected keys. | `INVALID_EXPECTATION` | Không, cần sửa nguồn kỳ vọng. |
| Nguồn explicit zero hoàn tất, output cũng rỗng. | `COMPLETE_ZERO` | Có thể release tập rỗng nếu product contract cho phép. |
| Hai source/event revisions có xung đột. | `IDENTITY_CONFLICT` | Quarantine/hold theo scope. |
| Có business payment side effect trùng được xác nhận. | `CRITICAL_GATE_FAILED` | Không; incident dù tổng counts đẹp. |
| Data product cố dùng bản ghi đã bị suppression. | `SECURITY_BLOCKED` | Không. |
| Chỉ có control totals hoặc counts, chưa có keyset evidence. | `PARTIAL_EVIDENCE` | Theo policy; không nói đã xác minh đầy đủ keyset. |

Một đơn vị phục hồi có thể đạt `keyset=100%` nhưng **không đủ để release**. Trọng số chất lượng cũng không thể làm mất hard gate, đặc biệt khi tác động thanh toán, quyền dữ liệu hoặc báo cáo pháp lý.

## 11. Mô hình dữ liệu PostgreSQL cho một lần xác minh

Các ví dụ sau dùng **PostgreSQL**; dữ liệu đã được chốt tại một `verification_id`. Trong production, các bảng manifest và expected keys phải được tạo từ **nguồn có thẩm quyền**, bảng observed là một **snapshot đã chọn revision hợp lệ** của đầu ra sau reprocess. Một receipt vật lý **không** được đồng nhất với một row observed.

### 11.1. Registry nguồn kỳ vọng và manifest

~~~sql
CREATE TABLE dq_verification_runs (
    verification_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    expected_registry_version TEXT NOT NULL,
    rule_policy_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    verification_as_of TIMESTAMPTZ NOT NULL,
    batch_deadline TIMESTAMPTZ NOT NULL,
    run_state TEXT NOT NULL CHECK (
        run_state IN ('OPEN', 'SEALED', 'VERIFIED', 'BLOCKED')
    ),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE dq_required_source_scopes (
    verification_id TEXT NOT NULL
        REFERENCES dq_verification_runs(verification_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    required_for_product BOOLEAN NOT NULL DEFAULT TRUE,
    warn_allowed_as_usable BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (
        verification_id, tenant_id, source_system, business_date
    )
);

CREATE TABLE dq_source_manifests (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    manifest_state TEXT NOT NULL CHECK (
        manifest_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    expected_key_count BIGINT CHECK (
        expected_key_count IS NULL OR expected_key_count >= 0
    ),
    source_watermark TIMESTAMPTZ,
    source_manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
        verification_id, tenant_id, source_system, business_date
    ),
    FOREIGN KEY (
        verification_id, tenant_id, source_system, business_date
    )
    REFERENCES dq_required_source_scopes (
        verification_id, tenant_id, source_system, business_date
    ),
    CHECK (
        manifest_state <> 'COMPLETE'
        OR expected_key_count IS NOT NULL
    )
);
~~~

**Quan trọng:**

- `dq_required_source_scopes` được lấy từ **registry đã phê duyệt**, không sinh bằng `SELECT DISTINCT` từ observed.
- `required_for_product=FALSE` chỉ hợp lệ khi **calendar/data contract** xác nhận nguồn không bắt buộc ở scope này; không gắn FALSE sau khi thấy nó mất.
- `source_snapshot_id` phải chỉ đến nội dung bất biến hoặc dữ liệu phiên bản hóa; cùng ID mà nội dung thay đổi sẽ phá khả năng tái lập.
- `manifest_state='COMPLETE'` không tự chứng minh đúng content; phải xác minh metadata, signature/checksum (khi áp dụng), file list/offset và control totals.
- `run_state='SEALED'` chỉ được chuyển khi source snapshot và observed snapshot **đã ổn định**, không ghi tiếp vào cùng verification sau khi đối soát.
- `PENDING/CHECK_ERROR` không được tính là một nguồn COMPLETE. `NOT_EXPECTED` phải được registry/calendar cho phép; không phải tên khác của `MISSING_MANIFEST`.

### 11.2. Danh sách logical keys kỳ vọng và kết quả sau phục hồi

~~~sql
CREATE TABLE dq_expected_logical_keys (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_key TEXT NOT NULL,
    expected_business_revision BIGINT,
    expected_amount_minor BIGINT,
    currency TEXT,
    PRIMARY KEY (
        verification_id, tenant_id, source_system,
        business_date, logical_key
    ),
    FOREIGN KEY (
        verification_id, tenant_id, source_system, business_date
    )
    REFERENCES dq_required_source_scopes (
        verification_id, tenant_id, source_system, business_date
    ),
    CHECK (
        expected_business_revision IS NULL
        OR expected_business_revision >= 1
    )
);

CREATE TABLE dq_observed_logical_keys (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_key TEXT NOT NULL,
    selected_business_revision BIGINT NOT NULL CHECK (
        selected_business_revision >= 1
    ),
    source_snapshot_id TEXT NOT NULL,
    decision_state TEXT NOT NULL CHECK (
        decision_state IN (
            'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
            'PENDING', 'CHECK_ERROR', 'SUPPRESSED'
        )
    ),
    payload_fingerprint TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    ready_at TIMESTAMPTZ,
    record_evidence_ref TEXT NOT NULL,
    PRIMARY KEY (
        verification_id, tenant_id, source_system,
        business_date, logical_key
    )
);
~~~

Đây là **bảng projected logical keys**, **một row mỗi business key trong mỗi `verification_id`**. Nếu sự kiện có hai revision, tầng source event history có thể chứa cả hai, còn bảng này chứa **revision đã chọn hợp lệ**. Khi source contract muốn xác minh *event versions* thay vì *business entities*, cần đổi grain/PK (thêm revision vào khóa), **không âm thầm trộn cả hai**.

**Không có FK từ observed sang expected** trong bảng minh họa: cần giữ khả năng phát hiện **extra keys**. Một `observed` không có expected tương ứng phải xuất hiện trong `EXTRA_KEYS`, không bị database từ chối trước khi kiểm toán.

Trong sản xuất cần ràng buộc run context, scope permission, canonicalization version, expected snapshot ID, schema validity và tính bất biến dữ liệu. Bảng trên tối giản để minh họa phép đối soát; không phải full production schema.

### 11.3. Lưu raw attempts, không nhầm với logical rows

~~~sql
CREATE TABLE dq_recovery_receipts (
    receipt_id TEXT PRIMARY KEY,
    processing_run_id TEXT NOT NULL,
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_key TEXT,
    source_revision BIGINT,
    payload_fingerprint TEXT,
    received_at TIMESTAMPTZ NOT NULL,
    raw_object_ref TEXT NOT NULL,
    CHECK (source_revision IS NULL OR source_revision >= 1)
);
~~~

Một `logical_key=NULL` cần được báo **INVALID_IDENTITY** theo receipt, không ép thành một khóa `UNKNOWN` dùng chung. Số receipts có thể tăng mỗi lần replay; `logical_key` đã được dedupe đúng grain mới dùng để xác minh completeness.

### 11.4. Kiểm scope đầu vào trước khi xác minh

Trước khi chạy các SQL tiếp theo:

1. `verification_id` phải có **run metadata** và trạng thái đủ ổn định để chốt.
2. Mỗi required scope phải có **manifest** hoặc xuất hiện như `MISSING_MANIFEST`.
3. Expected keys chỉ đến từ **nguồn được kiểm toán**, cùng snapshot/period.
4. Observed keys chỉ đến từ **đầu ra được chốt**, cùng scope và projection policy; không lấy bảng đang bị writer thay đổi trực tiếp.
5. Tập file/offset/source watermark khớp nguồn trước khi xét tập record.
6. Một source snapshot mới sau correction phải có **verification ID mới**, không âm thầm thay input baseline của báo cáo cũ.

## 12. SQL kiểm tra nguồn mất toàn bộ hoặc explicit empty

### 12.1. Phải bắt đầu từ registry

~~~sql
SELECT
    s.verification_id, s.tenant_id,
    s.source_system, s.business_date,
    s.required_for_product,
    m.source_snapshot_id,
    m.expected_key_count,
    CASE
        WHEN m.verification_id IS NULL
            THEN 'MISSING_MANIFEST'
        WHEN m.manifest_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        WHEN m.manifest_state = 'PENDING'
            THEN 'PENDING'
        WHEN m.manifest_state = 'NOT_EXPECTED'
         AND s.required_for_product
            THEN 'CONTRACT_CONFLICT'
        WHEN m.manifest_state = 'NOT_EXPECTED'
            THEN 'NOT_EXPECTED'
        WHEN m.manifest_state = 'COMPLETE'
         AND m.expected_key_count = 0
            THEN 'COMPLETE_ZERO_PENDING_OUTPUT_CHECK'
        WHEN m.manifest_state = 'COMPLETE'
            THEN 'COMPLETE_PENDING_RECONCILIATION'
        ELSE 'INVALID_MANIFEST'
    END AS source_precheck
FROM dq_required_source_scopes AS s
LEFT JOIN dq_source_manifests AS m
  ON m.verification_id = s.verification_id
 AND m.tenant_id = s.tenant_id
 AND m.source_system = s.source_system
 AND m.business_date = s.business_date
WHERE s.verification_id = 'VERIFY-20261209-v2'
ORDER BY s.tenant_id, s.source_system, s.business_date;
~~~

Nếu không có row cho `BANK_SETTLEMENT`, không phải vì query “không tìm thấy nguồn”; phải xem **registry** có scope đó hay không. Nếu registry thiếu nguồn bắt buộc do cấu hình sai, đây là **INVALID_EXPECTATION/REGISTRY_ERROR**, không tự công bố PASS.

### 12.2. Tìm observed scope không có trong registry

~~~sql
SELECT
    o.verification_id, o.tenant_id,
    o.source_system, o.business_date,
    COUNT(*) AS unregistered_scope_records
FROM dq_observed_logical_keys AS o
LEFT JOIN dq_required_source_scopes AS s
  ON s.verification_id = o.verification_id
 AND s.tenant_id = o.tenant_id
 AND s.source_system = o.source_system
 AND s.business_date = o.business_date
WHERE o.verification_id = 'VERIFY-20261209-v2'
  AND s.verification_id IS NULL
GROUP BY o.verification_id, o.tenant_id,
         o.source_system, o.business_date;
~~~

**Không được bỏ qua nhóm này** chỉ vì nó không thuộc bảng required scope. Có thể là wrong tenant, wrong business date, source mới chưa khai báo hoặc lỗi filter; cần điều tra trước khi publish.

### 12.3. Source `COMPLETE_ZERO` vẫn cần kiểm observed

Nếu manifest expected_count = 0, cả `dq_expected_logical_keys` và `dq_observed_logical_keys` của scope đó phải rỗng theo policy. Nếu output chứa 10 row “cũ” vì snapshot pointer sai, đó là **EXTRA_KEYS**, dù source tự khai ngày này không có giao dịch.

Không gán `keyset_coverage=100%` bằng phép chia \(0/0\); hiển thị:

~~~text
source_state      = COMPLETE_ZERO
expected_keys     = 0
observed_keys     = 0
keyset_rate       = NULL (not applicable for empty denominator)
equality_verified = TRUE
~~~

## 13. PostgreSQL: so tập khóa thiếu, thừa và sai revision

### 13.1. Missing expected keys

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    e.logical_key, e.expected_business_revision
FROM dq_expected_logical_keys AS e
LEFT JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND o.logical_key IS NULL
ORDER BY e.tenant_id, e.source_system,
         e.business_date, e.logical_key;
~~~

**Đọc kết quả:** mỗi dòng là một **expected logical key chưa được quan sát**, không nhất thiết là record bị REJECT. Một record bị REJECT có thể vẫn có dòng observed với `decision_state='REJECT'` — nó thuộc nhóm **unusable**, không phải **missing key**.

### 13.2. Extra/unexpected keys

~~~sql
SELECT
    o.tenant_id, o.source_system, o.business_date,
    o.logical_key, o.selected_business_revision,
    o.decision_state
FROM dq_observed_logical_keys AS o
LEFT JOIN dq_expected_logical_keys AS e
  ON e.verification_id = o.verification_id
 AND e.tenant_id = o.tenant_id
 AND e.source_system = o.source_system
 AND e.business_date = o.business_date
 AND e.logical_key = o.logical_key
WHERE o.verification_id = 'VERIFY-20261209-v2'
  AND e.logical_key IS NULL
ORDER BY o.tenant_id, o.source_system,
         o.business_date, o.logical_key;
~~~

Extra keys có thể là:

- Record thuộc **business date khác**, bị lọc theo `ingested_at`.
- Replay đưa record từ một source/snapshot cũ.
- Logical identity bị đổi giữa các lần backfill.
- Output chứa source không được khai báo.
- Một giao dịch hợp lệ nhưng **expected source baseline chưa được cập nhật**.

**Không tự xóa tất cả extra**; trước hết cần xác minh scope và nguồn có thẩm quyền, nhất là với correction hợp lệ.

### 13.3. So set bằng `EXCEPT` khi keys đã duy nhất

~~~sql
WITH expected_only AS (
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    EXCEPT
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
),
observed_only AS (
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    EXCEPT
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
)
SELECT 'MISSING' AS kind, * FROM expected_only
UNION ALL
SELECT 'EXTRA' AS kind, * FROM observed_only
ORDER BY kind, tenant_id, source_system,
         business_date, logical_key;
~~~

`EXCEPT` sử dụng **ngữ nghĩa tập hợp** (loại bản sao). Nó phù hợp khi bảng đã có PK theo đúng logical grain. Nếu cần kiểm **multiset counts** trước dedupe, phải dùng `EXCEPT ALL` hoặc grouping theo key cùng multiplicity; `EXCEPT` đơn thuần sẽ che duplicate physical rows.

### 13.4. Khóa có mặt nhưng revision không đúng baseline

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    e.logical_key,
    e.expected_business_revision,
    o.selected_business_revision,
    o.decision_state
FROM dq_expected_logical_keys AS e
JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND e.expected_business_revision IS NOT NULL
  AND e.expected_business_revision
      <> o.selected_business_revision;
~~~

**Không mặc định revision lớn hơn là sai**: source có thể đã phát correction hợp lệ *sau* baseline. Nếu có, phải đối soát source snapshot/as-of và có thể mở **verification mới**, không sửa lén `expected_business_revision` trong bản cũ.

### 13.5. Số lượng bằng nhau vẫn thiếu/thừa keys

Ví dụ:

~~~text
Expected: {A, B, C, D}
Observed: {A, B, C, X}
COUNT(Expected) = COUNT(Observed) = 4
Missing = {D}
Extra   = {X}
Matched = {A, B, C}
Keyset coverage = 3/4 = 75%
~~~

Chỉ so `COUNT(*)` cho hai bảng sẽ **PASS sai**. Để báo đầy đủ cần ít nhất `expected, observed, matched, missing, extra` — và trạng thái sử dụng của matched.

## 14. PostgreSQL: kiểm record-level decisions và usable coverage

### 14.1. Báo cáo trạng thái cho những keys đã khớp

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    o.decision_state,
    COUNT(*) AS matched_expected_keys
FROM dq_expected_logical_keys AS e
JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
GROUP BY e.tenant_id, e.source_system,
         e.business_date, o.decision_state
ORDER BY e.tenant_id, e.source_system,
         e.business_date, o.decision_state;
~~~

Không gộp `REJECT` và `QUARANTINE` thành một “missing” duy nhất; chúng chỉ **không được phép dùng**. `PENDING/CHECK_ERROR` còn thiếu bằng chứng đánh giá, **không phải lỗi dữ liệu được xác nhận**.

### 14.2. Usable phải xét `WARN` theo đúng policy

~~~sql
SELECT
    s.tenant_id, s.source_system, s.business_date,
    COUNT(e.logical_key) AS expected_keys,
    COUNT(o.logical_key) AS matched_keys,
    COUNT(o.logical_key) FILTER (
        WHERE o.decision_state = 'ACCEPT'
           OR (
               o.decision_state = 'WARN'
               AND s.warn_allowed_as_usable
           )
    ) AS matched_usable_keys,
    COUNT(o.logical_key) FILTER (
        WHERE o.decision_state IN (
            'QUARANTINE', 'REJECT', 'CHECK_ERROR',
            'PENDING', 'SUPPRESSED'
        )
    ) AS matched_not_usable_keys,
    CASE
        WHEN COUNT(e.logical_key) > 0 THEN
            ROUND(
                100.0 * COUNT(o.logical_key) FILTER (
                    WHERE o.decision_state = 'ACCEPT'
                       OR (
                           o.decision_state = 'WARN'
                           AND s.warn_allowed_as_usable
                       )
                ) / COUNT(e.logical_key), 2
            )
        ELSE NULL
    END AS usable_coverage_pct
FROM dq_required_source_scopes AS s
LEFT JOIN dq_expected_logical_keys AS e
  ON e.verification_id = s.verification_id
 AND e.tenant_id = s.tenant_id
 AND e.source_system = s.source_system
 AND e.business_date = s.business_date
LEFT JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE s.verification_id = 'VERIFY-20261209-v2'
GROUP BY s.tenant_id, s.source_system,
         s.business_date, s.warn_allowed_as_usable
ORDER BY s.tenant_id, s.source_system, s.business_date;
~~~

**Chỉ số này là bản chẩn đoán dựa trên expected key rows.** Nó **không đủ để cho release** nếu manifest thiếu, expected key list sai count, có extra keys, snapshot mismatch hoặc violation critical. `matched_not_usable_keys` cố ý không gồm `WARN` bị policy cấm; nếu WARN không được dùng, cần tính riêng `warn_disallowed_count` hoặc coi `expected - usable` là tất cả keys chưa usable. **Không cộng cột này với missing rồi gọi tổng mọi record không usable nếu chưa xử lý nhóm WARN bị cấm.**

### 14.3. Phát hiện observed khác source snapshot đã chốt

~~~sql
SELECT
    o.tenant_id, o.source_system, o.business_date,
    o.logical_key,
    m.source_snapshot_id AS manifest_snapshot,
    o.source_snapshot_id AS observed_snapshot
FROM dq_observed_logical_keys AS o
JOIN dq_source_manifests AS m
  ON m.verification_id = o.verification_id
 AND m.tenant_id = o.tenant_id
 AND m.source_system = o.source_system
 AND m.business_date = o.business_date
WHERE o.verification_id = 'VERIFY-20261209-v2'
  AND o.source_snapshot_id
      IS DISTINCT FROM m.source_snapshot_id;
~~~

Một source snapshot mismatch không chứng minh business row sai. Nó chứng minh **không thể xác minh trên baseline đã tuyên bố**; cần `INVALID_CONTEXT` hoặc mở verification mới theo policy. Không dùng counts khớp để lờ lỗi provenance.

## 15. Tổng hợp quyết định batch với các kiểm tra độc lập

### 15.1. Cách tổ chức aggregate từ tập scope

Các CTE dưới đây:

- Tính số expected keys, observed keys.
- Tính matched, missing và extra **bằng join trên khóa**, không suy từ count.
- Tính matched usable theo policy cho phép WARN.
- Gắn manifest state và expected_count từ registry, tránh source biến mất khỏi report.
- Chặn khi snapshot bất nhất hoặc record chưa có quyết định hợp lệ.

~~~sql
WITH expected_counts AS (
    SELECT
        verification_id, tenant_id,
        source_system, business_date,
        COUNT(*) AS expected_rows
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY verification_id, tenant_id,
             source_system, business_date
),
observed_counts AS (
    SELECT
        verification_id, tenant_id,
        source_system, business_date,
        COUNT(*) AS observed_rows,
        COUNT(*) FILTER (
            WHERE decision_state IN ('PENDING', 'CHECK_ERROR')
        ) AS unfinalized_rows,
        COUNT(*) FILTER (
            WHERE decision_state IN (
                'REJECT', 'QUARANTINE', 'SUPPRESSED'
            )
        ) AS unusable_rows
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY verification_id, tenant_id,
             source_system, business_date
),
expected_matching AS (
    SELECT
        e.verification_id, e.tenant_id,
        e.source_system, e.business_date,
        COUNT(*) FILTER (
            WHERE o.logical_key IS NOT NULL
        ) AS matched_rows,
        COUNT(*) FILTER (
            WHERE o.logical_key IS NULL
        ) AS missing_rows,
        COUNT(*) FILTER (
            WHERE o.decision_state = 'ACCEPT'
               OR (
                   o.decision_state = 'WARN'
                   AND s.warn_allowed_as_usable
               )
        ) AS usable_matched_rows
    FROM dq_expected_logical_keys AS e
    JOIN dq_required_source_scopes AS s
      ON s.verification_id = e.verification_id
     AND s.tenant_id = e.tenant_id
     AND s.source_system = e.source_system
     AND s.business_date = e.business_date
    LEFT JOIN dq_observed_logical_keys AS o
      ON o.verification_id = e.verification_id
     AND o.tenant_id = e.tenant_id
     AND o.source_system = e.source_system
     AND o.business_date = e.business_date
     AND o.logical_key = e.logical_key
    WHERE e.verification_id = 'VERIFY-20261209-v2'
    GROUP BY e.verification_id, e.tenant_id,
             e.source_system, e.business_date
),
extras AS (
    SELECT
        o.verification_id, o.tenant_id,
        o.source_system, o.business_date,
        COUNT(*) AS extra_rows
    FROM dq_observed_logical_keys AS o
    LEFT JOIN dq_expected_logical_keys AS e
      ON e.verification_id = o.verification_id
     AND e.tenant_id = o.tenant_id
     AND e.source_system = o.source_system
     AND e.business_date = o.business_date
     AND e.logical_key = o.logical_key
    WHERE o.verification_id = 'VERIFY-20261209-v2'
      AND e.logical_key IS NULL
    GROUP BY o.verification_id, o.tenant_id,
             o.source_system, o.business_date
),
snapshot_mismatches AS (
    SELECT
        o.verification_id, o.tenant_id,
        o.source_system, o.business_date,
        COUNT(*) AS mismatched_rows
    FROM dq_observed_logical_keys AS o
    JOIN dq_source_manifests AS m
      ON m.verification_id = o.verification_id
     AND m.tenant_id = o.tenant_id
     AND m.source_system = o.source_system
     AND m.business_date = o.business_date
    WHERE o.verification_id = 'VERIFY-20261209-v2'
      AND o.source_snapshot_id
          IS DISTINCT FROM m.source_snapshot_id
    GROUP BY o.verification_id, o.tenant_id,
             o.source_system, o.business_date
),
summary AS (
    SELECT
        s.verification_id, s.tenant_id,
        s.source_system, s.business_date,
        s.required_for_product,
        m.manifest_state, m.expected_key_count,
        COALESCE(ec.expected_rows, 0) AS expected_rows,
        COALESCE(oc.observed_rows, 0) AS observed_rows,
        COALESCE(em.matched_rows, 0) AS matched_rows,
        COALESCE(em.missing_rows, 0) AS missing_rows,
        COALESCE(em.usable_matched_rows, 0) AS usable_rows,
        COALESCE(x.extra_rows, 0) AS extra_rows,
        COALESCE(oc.unfinalized_rows, 0) AS unfinalized_rows,
        COALESCE(oc.unusable_rows, 0) AS unusable_rows,
        COALESCE(sm.mismatched_rows, 0) AS snapshot_mismatches
    FROM dq_required_source_scopes AS s
    LEFT JOIN dq_source_manifests AS m
      ON m.verification_id = s.verification_id
     AND m.tenant_id = s.tenant_id
     AND m.source_system = s.source_system
     AND m.business_date = s.business_date
    LEFT JOIN expected_counts AS ec
      ON ec.verification_id = s.verification_id
     AND ec.tenant_id = s.tenant_id
     AND ec.source_system = s.source_system
     AND ec.business_date = s.business_date
    LEFT JOIN observed_counts AS oc
      ON oc.verification_id = s.verification_id
     AND oc.tenant_id = s.tenant_id
     AND oc.source_system = s.source_system
     AND oc.business_date = s.business_date
    LEFT JOIN expected_matching AS em
      ON em.verification_id = s.verification_id
     AND em.tenant_id = s.tenant_id
     AND em.source_system = s.source_system
     AND em.business_date = s.business_date
    LEFT JOIN extras AS x
      ON x.verification_id = s.verification_id
     AND x.tenant_id = s.tenant_id
     AND x.source_system = s.source_system
     AND x.business_date = s.business_date
    LEFT JOIN snapshot_mismatches AS sm
      ON sm.verification_id = s.verification_id
     AND sm.tenant_id = s.tenant_id
     AND sm.source_system = s.source_system
     AND sm.business_date = s.business_date
    WHERE s.verification_id = 'VERIFY-20261209-v2'
)
SELECT
    tenant_id, source_system, business_date,
    manifest_state, expected_key_count,
    expected_rows, observed_rows, matched_rows,
    missing_rows, extra_rows, usable_rows,
    unfinalized_rows, unusable_rows, snapshot_mismatches,
    CASE WHEN expected_rows > 0
        THEN ROUND(100.0 * matched_rows / expected_rows, 2)
        ELSE NULL END AS keyset_coverage_pct,
    CASE WHEN expected_rows > 0
        THEN ROUND(100.0 * usable_rows / expected_rows, 2)
        ELSE NULL END AS usable_coverage_pct,
    CASE
        WHEN manifest_state IS NULL
            THEN 'MISSING_MANIFEST'
        WHEN manifest_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        WHEN manifest_state = 'PENDING'
            THEN 'PENDING'
        WHEN manifest_state = 'NOT_EXPECTED'
         AND required_for_product
            THEN 'CONTRACT_CONFLICT'
        WHEN manifest_state = 'NOT_EXPECTED'
            THEN 'NOT_EXPECTED'
        WHEN expected_key_count IS NULL
            THEN 'INVALID_EXPECTATION'
        WHEN expected_key_count <> expected_rows
            THEN 'INVALID_EXPECTATION'
        WHEN snapshot_mismatches > 0
            THEN 'INVALID_CONTEXT'
        WHEN missing_rows > 0 OR extra_rows > 0
            THEN 'KEYSET_MISMATCH'
        WHEN unfinalized_rows > 0
            THEN 'INCOMPLETE_MEASUREMENT'
        WHEN usable_rows <> expected_rows
            THEN 'RELEASE_BLOCKED_UNUSABLE'
        WHEN expected_rows = 0 AND observed_rows = 0
            THEN 'COMPLETE_ZERO'
        ELSE 'VERIFIED_KEYS_AND_USABLE'
    END AS verification_state
FROM summary
ORDER BY tenant_id, source_system, business_date;
~~~

### 15.2. Giới hạn của query tổng hợp

1. Nó **chỉ phân loại các scope có trong registry**. Phải chạy truy vấn 12.2 để phát hiện **observed scopes ngoài registry**.
2. Nó giả định cả expected và observed snapshots **đã được đóng băng**; không chạy trên bảng đang tiếp tục nhận write rồi hiểu kết quả thay đổi giữa các CTE là bản chốt.
3. `expected_key_count` được so với `COUNT(dq_expected_logical_keys)`. Nếu expected manifest **chỉ có count, không có keys**, trạng thái phải là **`PARTIAL_EVIDENCE`**, không tự tạo expected key rows giả cho đủ count.
4. `snapshot_mismatches` chặn output dùng sai source snapshot. Production còn phải kiểm rule version, transformation version, canonicalization, tenant, event window và manifest signatures.
5. `unusable_rows` ở đây đếm `REJECT/QUARANTINE/SUPPRESSED` trên **mọi observed**, kể cả extra keys; `usable_rows` mới được tính trên **matched expected**. Muốn xác định chính xác reason theo expected, join từ expected keyset.
6. `VERIFIED_KEYS_AND_USABLE` **chưa** đồng nghĩa product được phát hành: cần thêm **file/offset completeness, content checksum, business control totals, critical gate, privacy/consent, SLO và atomic publish**. Tên kết quả cố tình giới hạn phạm vi.
7. Nếu `required_for_product=FALSE` mà source `NOT_EXPECTED` nhưng observed lại có dữ liệu, policy cần **extra-source control** trước khi bỏ qua; không dùng case này để công bố sản phẩm không có nguồn bất ngờ.
8. Không dùng tự động `COALESCE(NULL,0)` cho **manifest expected_count**: NULL là thiếu bằng chứng. Các `COALESCE` trong tổng hợp chỉ áp **số dòng đã đếm từ snapshot cụ thể**, không thay cho nguồn kỳ vọng.

### 15.3. Điều kiện phát hành tổng thể

Một data product gồm nhiều sources phải được chốt bằng trạng thái **của toàn bộ expected source grid**, không chỉ trung bình các source rates:

~~~text
product_releasable =
    expected_source_registry_valid
    AND all_required_manifests_complete
    AND all_required_file_offset_controls_pass
    AND every_required_scope_keyset_reconciled
    AND all_expected_keys_usable_for_this_product
    AND no_unregistered_extra_scopes
    AND no_snapshot_or_revision_conflicts
    AND no_mandatory_check_error_or_pending
    AND all_business_control_totals_pass
    AND no_critical_integrity_or_security_gate_failed
    AND atomic_output_snapshot_is_ready
~~~

Phải đưa `manifest trạng thái thiếu`, `row chưa đủ để dùng` và `critical violation` ra **những reason codes riêng**. Không để một score tổng cao xóa mất điều kiện chặn.

## 16. Xác minh file, shard và offset trước record-level checks

### 16.1. Danh sách file kỳ vọng khác tổng số dòng

Một batch có ba file IDs `f-001`, `f-002`, `f-003`. Nếu chỉ có `f-001` và `f-003`, phải phát hiện `f-002` bị thiếu dù tổng dòng của hai file kia tình cờ khớp expected total.

~~~sql
WITH expected_files(file_id, expected_rows, expected_digest) AS (
    VALUES
        ('f-001', 1000::BIGINT, 'digest-001'),
        ('f-002', 2500::BIGINT, 'digest-002'),
        ('f-003', 1500::BIGINT, 'digest-003')
),
observed_files(file_id, observed_rows, observed_digest) AS (
    VALUES
        ('f-001', 1000::BIGINT, 'digest-001'),
        ('f-003', 1500::BIGINT, 'digest-003')
)
SELECT
    COALESCE(e.file_id, o.file_id) AS file_id,
    e.expected_rows, o.observed_rows,
    CASE
        WHEN e.file_id IS NULL THEN 'UNEXPECTED_FILE'
        WHEN o.file_id IS NULL THEN 'MISSING_FILE'
        WHEN e.expected_rows <> o.observed_rows
            THEN 'COUNT_MISMATCH'
        WHEN e.expected_digest <> o.observed_digest
            THEN 'CONTENT_MISMATCH'
        ELSE 'FILE_VERIFIED'
    END AS file_state
FROM expected_files AS e
FULL OUTER JOIN observed_files AS o
  ON o.file_id = e.file_id
ORDER BY file_id;
~~~

Các chuỗi `digest-001` là **placeholder**, không phải SHA-256 thật. Trong production, checksum phải tính theo **byte file** hoặc **canonical content** với thuật toán/version thống nhất. Chỉ dùng byte checksum để xác minh **copy integrity** khi producer là nguồn tin cậy; nó không chứng minh nội dung đúng nghiệp vụ. Cần file registry **độc lập** với output đang kiểm.

### 16.2. Offset continuity của các phần đọc

Giả sử nguồn cung cấp **offset ranges [start, end)** cho mỗi shard và contract bảo đảm các range phải kề nhau:

~~~sql
WITH committed_segments(partition_id, start_offset, end_offset) AS (
    VALUES
        ('p0', 0::BIGINT, 100::BIGINT),
        ('p0', 100::BIGINT, 180::BIGINT),
        ('p0', 200::BIGINT, 250::BIGINT),
        ('p1', 0::BIGINT, 120::BIGINT)
),
ordered AS (
    SELECT
        partition_id, start_offset, end_offset,
        LAG(end_offset) OVER (
            PARTITION BY partition_id
            ORDER BY start_offset, end_offset
        ) AS prior_end
    FROM committed_segments
)
SELECT
    partition_id, prior_end, start_offset, end_offset,
    CASE
        WHEN start_offset >= end_offset
            THEN 'INVALID_RANGE'
        WHEN prior_end IS NULL THEN 'FIRST_SEGMENT'
        WHEN start_offset > prior_end THEN 'OFFSET_GAP'
        WHEN start_offset < prior_end THEN 'OVERLAPPING_SEGMENT'
        ELSE 'CONTIGUOUS'
    END AS segment_state
FROM ordered
ORDER BY partition_id, start_offset;
~~~

Kết quả có **gap [180,200)** ở `p0`. Cần lưu ý:

- Segment đầu chưa chắc bắt đầu từ **expected start offset**; so thêm offset window từ control manifest.
- Tổng offset cuối chưa chứng minh đủ **expected partitions**; cần expected partition grid.
- Kafka/log có **compaction, transaction markers, aborted records, sparse offsets**; không mặc định mọi offset phải có business event. Dùng semantics nguồn và marker được bảo đảm.
- Một empty interval `start=end` có thể là **COMPLETE_EMPTY_RANGE** hợp lệ nếu manifest xác nhận. Query minh họa gắn INVALID_RANGE để buộc xử lý riêng, không khẳng định mọi empty interval đều sai.

Offset continuity **không thay thế** kiểm tập logical IDs, trạng thái bản ghi và business control totals.

## 17. Đối soát tổng nghiệp vụ và giá trị sau backfill

Đủ bản ghi **không chứng minh số tiền đúng**. Một output có 10.000 payment IDs có thể vẫn có một amount sai hoặc currency bị mapping nhầm.

### 17.1. Kiểm số tiền theo từng khóa

~~~sql
SELECT
    e.tenant_id, e.source_system,
    e.business_date, e.logical_key,
    e.currency AS expected_currency,
    o.currency AS observed_currency,
    e.expected_amount_minor,
    o.amount_minor AS observed_amount_minor
FROM dq_expected_logical_keys AS e
JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND e.expected_amount_minor IS NOT NULL
  AND (
      e.expected_amount_minor IS DISTINCT FROM o.amount_minor
      OR e.currency IS DISTINCT FROM o.currency
  );
~~~

Với tiền, phải thống nhất **currency, minor unit, rounding, refunds âm/dương, amount type**. Không cộng VND và USD thành một số. Amount NULL ở source có thể nghĩa là chưa xác minh, không phải 0; nếu expected không có giá trị authoritative, **không tự tạo accuracy proof** bằng việc so hai giá trị phát sinh từ một nguồn đã sai.

### 17.2. So tổng theo currency và source scope

~~~sql
WITH expected_totals AS (
    SELECT
        tenant_id, source_system, business_date, currency,
        COUNT(*) AS expected_rows,
        COUNT(expected_amount_minor) AS amounts_available,
        SUM(expected_amount_minor::NUMERIC) AS total_minor
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY tenant_id, source_system, business_date, currency
),
observed_totals AS (
    SELECT
        tenant_id, source_system, business_date, currency,
        COUNT(*) AS observed_rows,
        COUNT(amount_minor) AS amounts_available,
        SUM(amount_minor::NUMERIC) AS total_minor
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY tenant_id, source_system, business_date, currency
)
SELECT
    COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
    COALESCE(e.source_system, o.source_system) AS source_system,
    COALESCE(e.business_date, o.business_date) AS business_date,
    COALESCE(e.currency, o.currency) AS currency,
    e.expected_rows, o.observed_rows,
    e.total_minor AS expected_total_minor,
    o.total_minor AS observed_total_minor,
    CASE
        WHEN e.tenant_id IS NULL THEN 'UNEXPECTED_CURRENCY_GROUP'
        WHEN o.tenant_id IS NULL THEN 'MISSING_CURRENCY_GROUP'
        WHEN e.amounts_available <> e.expected_rows
          OR o.amounts_available <> o.observed_rows
            THEN 'UNKNOWN_AMOUNT'
        WHEN e.expected_rows <> o.observed_rows
            THEN 'COUNT_MISMATCH'
        WHEN e.total_minor IS DISTINCT FROM o.total_minor
            THEN 'CONTROL_TOTAL_MISMATCH'
        ELSE 'AGGREGATE_RECONCILED'
    END AS control_state
FROM expected_totals AS e
FULL OUTER JOIN observed_totals AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.currency IS NOT DISTINCT FROM e.currency
ORDER BY tenant_id, source_system, business_date, currency;
~~~

**Không coi AGGREGATE_RECONCILED là bằng chứng keyset/accuracy.** Hai sai lệch +100 và −100 có thể triệt tiêu ở tổng; vẫn cần đối soát per-key. Nếu expected = 0 và hai bảng rỗng, query tổng này không trả row; dùng **registry/manifest** để chứng minh COMPLETE_ZERO.

### 17.3. Control total phải độc lập

Nếu expected sum được tính từ **chính output sau backfill**, expected và observed có thể “khớp hoàn hảo” dù đã làm sai. Nên lấy control total độc lập từ **producer/ledger authoritative**, source snapshot đã chốt hoặc hệ thống đối soát được phê duyệt. Với nhóm critical, còn cần kiểm **operation uniqueness và side effects**, không chỉ count/sum.

## 18. So hai lần xác minh trước và sau rerun

### 18.1. Chỉ so cùng một định nghĩa

Muốn nói dữ liệu cải thiện, cần cùng **tenant/source/business period, logical grain, expected registry contract**, policy usability hoặc **re-score cùng một policy**. Nếu expected source snapshot mới đã có correction hợp lệ, cần ghi **thay đổi baseline**, không gọi mọi chênh lệch là pipeline làm mất hay khôi phục dữ liệu.

Nếu policy từ “WARN được sử dụng” chuyển thành “WARN bị chặn”, usable rate giảm dù dữ liệu không đổi. Đây là **policy effect**, không phải mặc nhiên data regression.

### 18.2. Phân biệt newly observed và disappeared

~~~sql
WITH old_observed AS (
    SELECT tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v1'
),
new_observed AS (
    SELECT tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
),
newly_observed AS (
    SELECT * FROM new_observed
    EXCEPT
    SELECT * FROM old_observed
),
disappeared AS (
    SELECT * FROM old_observed
    EXCEPT
    SELECT * FROM new_observed
)
SELECT 'NEWLY_OBSERVED' AS change_type, * FROM newly_observed
UNION ALL
SELECT 'DISAPPEARED' AS change_type, * FROM disappeared
ORDER BY change_type, tenant_id, source_system,
         business_date, logical_key;
~~~

Nếu có **300 newly observed và 0 disappeared**, số keys tăng đúng 300; nhưng **không chứng minh** 300 keys đó nằm trong expected set. Cần join vào expected keys đã chốt. Nếu observed biến mất, xem correction, suppression, re-key hay overwrite; **không tự coi mất row là dedupe thành công**.

### 18.3. Chuyển trạng thái cùng một expected key

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    e.logical_key,
    old.decision_state AS previous_state,
    now.decision_state AS current_state,
    old.selected_business_revision AS previous_revision,
    now.selected_business_revision AS current_revision
FROM dq_expected_logical_keys AS e
LEFT JOIN dq_observed_logical_keys AS old
  ON old.verification_id = 'VERIFY-20261209-v1'
 AND old.tenant_id = e.tenant_id
 AND old.source_system = e.source_system
 AND old.business_date = e.business_date
 AND old.logical_key = e.logical_key
LEFT JOIN dq_observed_logical_keys AS now
  ON now.verification_id = 'VERIFY-20261209-v2'
 AND now.tenant_id = e.tenant_id
 AND now.source_system = e.source_system
 AND now.business_date = e.business_date
 AND now.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND (
      old.decision_state IS DISTINCT FROM now.decision_state
      OR old.selected_business_revision
         IS DISTINCT FROM now.selected_business_revision
  )
ORDER BY e.tenant_id, e.source_system,
         e.business_date, e.logical_key;
~~~

Khi `QUARANTINE → ACCEPT`, cần bằng chứng **correction/revalidation** ở snapshot mới. Khi `ACCEPT → REJECT` do rule mới, phải công bố **policy drift**. Nếu `now` vắng mặt, đó là **disappeared** cần điều tra.

### 18.4. Không hồi tố SLA tại deadline

Một record được chấp nhận sau backfill **không tự chứng minh** đã ready trước deadline. Không ghép `decision_state='ACCEPT'` từ snapshot mới với timestamp cũ rồi báo `ON_TIME`. Kết luận SLA phải đọc **decision/ready history hoặc snapshot-as-of đã đóng băng tại deadline**, với event time, ingest time và ready time có nguồn tin cậy.

Ví dụ:

~~~text
deadline                 = 2026-12-10 08:00 +07:00
old_as_of                = 2026-12-10 08:00 +07:00
old_keyset_coverage      = 97%
old_usable_coverage      = 93%
new_as_of                = 2026-12-11 08:00 +07:00
new_keyset_coverage      = 100%
new_usable_coverage      = 98%
historical_SLA_at_08:00 = unchanged
~~~

## 19. Phát hành snapshot nguyên tử và idempotent

### 19.1. Không công bố theo từng phần

Nếu một job backfill cập nhật 10 partitions và crash sau partition 7, consumer có thể thấy **7 partition mới + 3 partition cũ** nếu hệ thống ghi trực tiếp vào bảng live. Cách làm an toàn:

1. Ghi vào **staging snapshot mới** `snapshot_v2`, không đổi live pointer.
2. Chốt snapshot input/output, chạy mọi control source, file, keyset, record usability, critical và total.
3. Ghi verification decision **bất biến** và evidence refs.
4. Chỉ khi verdict là `VERIFIED_AND_RELEASE_ALLOWED` mới chuyển **atomically** live pointer hoặc manifest commit theo storage.
5. Consumer phải đọc **một snapshot ID ổn định** cho một lần query, không đổi pointer giữa các phần.
6. Giữ `snapshot_v1` và quyết định cũ để rollback/kiểm toán theo retention.

### 19.2. DDL cho verification decision và publication pointer

~~~sql
CREATE TABLE dq_verification_decisions (
    verification_id TEXT PRIMARY KEY
        REFERENCES dq_verification_runs(verification_id),
    output_snapshot_id TEXT NOT NULL,
    verdict TEXT NOT NULL CHECK (
        verdict IN (
            'VERIFIED_AND_RELEASE_ALLOWED',
            'RELEASE_BLOCKED', 'INCOMPLETE', 'CHECK_ERROR'
        )
    ),
    evidence_manifest_ref TEXT NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL,
    approved_by TEXT NOT NULL
);

CREATE TABLE dq_product_snapshot_pointers (
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    output_snapshot_id TEXT NOT NULL,
    verification_id TEXT NOT NULL,
    pointer_version BIGINT NOT NULL CHECK (
        pointer_version >= 1
    ),
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_id, tenant_id, business_date)
);
~~~

### 19.3. Compare-and-swap pointer trong giao dịch

Giả sử `pointer_version=7` và verification mới đã được phê duyệt:

~~~sql
BEGIN;

SELECT output_snapshot_id, pointer_version
FROM dq_product_snapshot_pointers
WHERE asset_id = 'PAYMENTS'
  AND tenant_id = 'A'
  AND business_date = DATE '2026-12-09'
FOR UPDATE;

UPDATE dq_product_snapshot_pointers AS p
SET
    output_snapshot_id = v.output_snapshot_id,
    verification_id = v.verification_id,
    pointer_version = p.pointer_version + 1,
    published_at = CURRENT_TIMESTAMP
FROM dq_verification_decisions AS v
WHERE p.asset_id = 'PAYMENTS'
  AND p.tenant_id = 'A'
  AND p.business_date = DATE '2026-12-09'
  AND p.pointer_version = 7
  AND v.verification_id = 'VERIFY-20261209-v2'
  AND v.verdict = 'VERIFIED_AND_RELEASE_ALLOWED'
RETURNING p.output_snapshot_id, p.verification_id,
          p.pointer_version;

COMMIT;
~~~

**0 rows updated không có nghĩa đã thành công.** Có thể pointer đã thay đổi, verdict chưa cho phép, hoặc row không tồn tại. Tầng publish phải rollback hoặc đọc lại và so verification identity; không tự insert pointer bỏ qua gate.

Ví dụ này chỉ minh họa **transactional compare-and-swap cục bộ**. Production phải kiểm:

- `verification_id` thuộc **đúng asset/tenant/date** của pointer (DDL ngắn chưa biểu diễn toàn ràng buộc cross-table).
- `output_snapshot_id` là **snapshot bất biến đã hoàn tất** mọi file/partition.
- `approved_by` có quyền, evidence manifest tin cậy, không có suppression/security gate mới xuất hiện trước publish.
- Data lake/object store cần **atomic manifest commit hoặc transaction native**; transaction PostgreSQL không bao phủ storage bên ngoài.
- Có **publish request ID, audit và outbox idempotent**; retry sau timeout đọc lại pointer, không phát thêm thông báo hay side effect.

### 19.4. Rerun hai lần không được phát hành hai business effects

~~~text
First publish:
  snapshot pointer = snapshot_v2
  verification_id  = VERIFY-20261209-v2
Retry publish:
  pointer đã đúng snapshot_v2/verification_id
  => ALREADY_PUBLISHED
  => không tạo payment/email lần thứ hai
~~~

Nếu cần gửi thông báo downstream, ghi **transactional outbox** theo stable event ID và consumer phải idempotent. Không dùng `run_id` mới như một business operation mới khi replay.

## 20. Khi crash, writer race hoặc correction đến muộn

| Thời điểm crash | Điều có thể còn tồn tại | Cách phục hồi |
| --- | --- | --- |
| Trước staging write | Chưa có dữ liệu mới. | Retry theo keys nguồn ổn định. |
| Sau 7/10 partitions | Staging chưa hoàn chỉnh. | Resume/rewrite idempotent; **không publish**. |
| Sau staging, trước verification | Candidate tồn tại nhưng chưa đủ chứng cứ. | Verify trên snapshot đã chốt. |
| Sau verification PASS, trước pointer switch | Candidate được kiểm nhưng chưa live. | Retry CAS cùng verification ID. |
| Sau pointer switch, trước HTTP response | Snapshot mới đã live. | Return previous outcome, không switch lần nữa. |
| Sau outbox send, trước broker ACK | Message có thể gửi lại. | Consumer idempotent theo stable key. |
| External payment timeout | Không rõ side effect đã xảy ra chưa. | `UNKNOWN_EFFECT`/provider reconciliation. |

**Nhiều writer cùng backfill:** mỗi writer dùng staging snapshot riêng; lease/fencing hoặc optimistic pointer version tránh tranh chấp. Writer thua không xóa audit khi chưa đủ retention. Không dùng wall clock cục bộ để quyết định exclusive ownership nếu đồng hồ lệch.

**Không ghi đè revision mới bằng backfill cũ:** nếu current là `order O-1001 rev3`, replay `rev1` được giữ event history nhưng không làm current lùi, nếu nguồn bảo đảm revision tăng đơn điệu. Với valid-time correction, cần chính sách bitemporal thay vì chỉ `MAX(ingested_at)`.

**Poison message không tự sửa bằng retry:** một record `currency='??'` gửi 100 lần vẫn là một logical invalid record. Dùng retry cap/backoff cho lỗi kỹ thuật, quarantine/reject có owner cho lỗi xác nhận. Không tạo 100 quarantine cases hoặc dùng 100 receipts bù cho 100 keys kỳ vọng bị thiếu.

## 21. Java 17+: kiểm tập khóa và usability theo scope

Phần Java này minh họa **logic xác minh thuần**. Nó nhận một expected source grid, danh sách expected keys và projected observed rows từ **cùng verification snapshot**. Nó không ghi database, không gọi API, không tạo backfill job và không tự publish data product.

Các quyết định có thể kiểm được:

- Source thiếu manifest → `MISSING_MANIFEST`.
- Manifest `PENDING/CHECK_ERROR` → không tính PASS.
- Expected count không khớp expected keyset → `INVALID_EXPECTATION`.
- Một projected observed key bị trùng → `DUPLICATE_OBSERVED`, không tự lấy row đầu.
- Cùng key có hai fingerprints khác → `KEY_PAYLOAD_CONFLICT`.
- Expected/observed khác scope hoặc snapshot → chặn.
- Keyset đủ nhưng còn `QUARANTINE/REJECT/SUPPRESSED` → `RELEASE_BLOCKED_UNUSABLE`.
- Tập rỗng có manifest COMPLETE và output rỗng → `COMPLETE_ZERO`.

### 21.1. Mô hình và bộ xác minh (Java 17+)

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class BatchCompletenessVerifier {
    private BatchCompletenessVerifier() {}

    public enum ManifestState {
        COMPLETE, PENDING, CHECK_ERROR, NOT_EXPECTED
    }

    public enum DecisionState {
        ACCEPT, WARN, REJECT, QUARANTINE,
        PENDING, CHECK_ERROR, SUPPRESSED
    }

    public enum Verdict {
        MISSING_MANIFEST,
        PENDING_SOURCE,
        CHECK_ERROR,
        CONTRACT_CONFLICT,
        INVALID_EXPECTATION,
        DUPLICATE_OBSERVED,
        KEY_PAYLOAD_CONFLICT,
        INVALID_CONTEXT,
        KEYSET_MISMATCH,
        INCOMPLETE_MEASUREMENT,
        RELEASE_BLOCKED_UNUSABLE,
        NOT_EXPECTED,
        COMPLETE_ZERO,
        VERIFIED_KEYS_AND_USABLE
    }

    // Một source trong một tenant/business period.
    public record Scope(
            String tenant,
            String source,
            LocalDate businessDate) {}

    // Manifest null => nguồn kỳ vọng chưa có manifest.
    // expectedCount null => không thể xác minh mẫu số.
    public record SourceSpec(
            Scope scope,
            boolean requiredForProduct,
            ManifestState manifestState,
            Long expectedCount,
            String sourceSnapshotId,
            boolean warnAllowedAsUsable) {}

    public record LogicalKey(Scope scope, String logicalId) {}

    // Đây là projected data, không phải raw receipts.
    public record Observed(
            LogicalKey key,
            String sourceSnapshotId,
            DecisionState decision,
            String payloadFingerprint) {}

    public record ScopeReport(
            Scope scope,
            Verdict verdict,
            long expectedRows,
            long observedRows,
            long matchedRows,
            long missingRows,
            long extraRows,
            long usableRows,
            long unfinalizedRows,
            long duplicateObservedRows,
            long conflictingFingerprintRows,
            long snapshotMismatchRows) {
        // Không dùng 0/0 như một tỷ lệ completeness.
        public BigDecimal keysetCoveragePct() {
            if (expectedRows == 0) return null;
            return BigDecimal.valueOf(matchedRows)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(expectedRows),
                            2, RoundingMode.HALF_UP);
        }

        public BigDecimal usableCoveragePct() {
            if (expectedRows == 0) return null;
            return BigDecimal.valueOf(usableRows)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(expectedRows),
                            2, RoundingMode.HALF_UP);
        }

        public boolean recordLevelReady() {
            return verdict == Verdict.VERIFIED_KEYS_AND_USABLE
                    || verdict == Verdict.COMPLETE_ZERO;
        }
    }

    public record VerificationResult(
            List<ScopeReport> scopeReports,
            Set<Scope> unexpectedObservedScopes,
            boolean allRequiredRecordScopesReady) {}

    private static boolean filled(String s) {
        return s != null && !s.isBlank();
    }

    private static void requireScope(Scope scope) {
        if (scope == null || !filled(scope.tenant())
                || !filled(scope.source())
                || scope.businessDate() == null) {
            throw new IllegalArgumentException(
                    "Missing tenant/source/business date");
        }
    }

    public static VerificationResult verify(
            List<SourceSpec> expectedSourceRegistry,
            List<LogicalKey> expectedKeys,
            List<Observed> projectedObservedRows) {

        Objects.requireNonNull(expectedSourceRegistry);
        Objects.requireNonNull(expectedKeys);
        Objects.requireNonNull(projectedObservedRows);
        if (expectedSourceRegistry.isEmpty()) {
            throw new IllegalArgumentException(
                    "Approved source registry cannot be empty");
        }

        Map<Scope, SourceSpec> byScope =
                new LinkedHashMap<>();
        boolean hasRequired = false;
        for (SourceSpec spec : expectedSourceRegistry) {
            if (spec == null) {
                throw new IllegalArgumentException("Null source spec");
            }
            requireScope(spec.scope());
            if (byScope.putIfAbsent(
                    spec.scope(), spec) != null) {
                throw new IllegalArgumentException(
                        "Duplicated source scope in registry");
            }
            hasRequired |= spec.requiredForProduct();
            if (spec.expectedCount() != null
                    && spec.expectedCount() < 0) {
                throw new IllegalArgumentException(
                        "Negative manifest expected count");
            }
        }
        if (!hasRequired) {
            throw new IllegalArgumentException(
                    "No required scope: validate registry/calendar");
        }

        Map<Scope, Set<String>> expectedByScope =
                new HashMap<>();
        Map<Scope, Integer> duplicateExpected =
                new HashMap<>();
        for (LogicalKey key : expectedKeys) {
            if (key == null) {
                throw new IllegalArgumentException(
                        "Null expected logical key");
            }
            requireScope(key.scope());
            if (!byScope.containsKey(key.scope())
                    || !filled(key.logicalId())) {
                throw new IllegalArgumentException(
                        "Unknown scope or invalid expected key");
            }
            Set<String> ids = expectedByScope
                    .computeIfAbsent(
                        key.scope(), s -> new HashSet<>());
            if (!ids.add(key.logicalId())) {
                duplicateExpected.merge(
                        key.scope(), 1, Integer::sum);
            }
        }

        Map<Scope, Map<String, Observed>> obsByScope =
                new HashMap<>();
        Map<Scope, Integer> duplicateObserved =
                new HashMap<>();
        Map<Scope, Integer> conflictingPayloads =
                new HashMap<>();
        Set<Scope> unexpectedScopes = new HashSet<>();
        for (Observed row : projectedObservedRows) {
            if (row == null || row.key() == null
                    || !filled(row.key().logicalId())) {
                throw new IllegalArgumentException(
                        "Invalid observed row identity");
            }
            requireScope(row.key().scope());
            Scope scope = row.key().scope();
            if (!byScope.containsKey(scope)) {
                unexpectedScopes.add(scope);
                continue;
            }
            Map<String, Observed> ids = obsByScope
                    .computeIfAbsent(
                        scope, s -> new HashMap<>());
            Observed previous = ids.putIfAbsent(
                    row.key().logicalId(), row);
            if (previous != null) {
                duplicateObserved.merge(
                        scope, 1, Integer::sum);
                if (!Objects.equals(
                        previous.payloadFingerprint(),
                        row.payloadFingerprint())) {
                    conflictingPayloads.merge(
                            scope, 1, Integer::sum);
                }
            }
        }

        List<ScopeReport> reports = new ArrayList<>();
        boolean allRequiredReady = unexpectedScopes.isEmpty();

        for (SourceSpec spec : expectedSourceRegistry) {
            Scope scope = spec.scope();
            Set<String> e = expectedByScope.getOrDefault(
                    scope, Set.of());
            Map<String, Observed> o = obsByScope.getOrDefault(
                    scope, Map.of());

            long matched = 0;
            long missing = 0;
            long usable = 0;
            long unfinalized = 0;
            long snapshotMismatch = 0;
            long extra = 0;

            for (String id : e) {
                Observed row = o.get(id);
                if (row == null) {
                    missing++;
                    continue;
                }
                matched++;
                if (row.decision() == DecisionState.ACCEPT
                        || (row.decision() == DecisionState.WARN
                            && spec.warnAllowedAsUsable())) {
                    usable++;
                }
            }
            for (Map.Entry<String, Observed> entry :
                    o.entrySet()) {
                if (!e.contains(entry.getKey())) extra++;
                Observed row = entry.getValue();
                if (row.decision() == DecisionState.PENDING
                        || row.decision() == DecisionState.CHECK_ERROR
                        || row.decision() == null) {
                    unfinalized++;
                }
                if (!Objects.equals(
                        row.sourceSnapshotId(),
                        spec.sourceSnapshotId())) {
                    snapshotMismatch++;
                }
            }

            long dup = duplicateObserved.getOrDefault(
                    scope, 0);
            long conflicts = conflictingPayloads.getOrDefault(
                    scope, 0);
            long expectedDup = duplicateExpected.getOrDefault(
                    scope, 0);

            Verdict verdict;
            if (spec.manifestState() == null) {
                verdict = Verdict.MISSING_MANIFEST;
            } else if (spec.manifestState()
                    == ManifestState.CHECK_ERROR) {
                verdict = Verdict.CHECK_ERROR;
            } else if (spec.manifestState()
                    == ManifestState.PENDING) {
                verdict = Verdict.PENDING_SOURCE;
            } else if (spec.manifestState()
                    == ManifestState.NOT_EXPECTED) {
                verdict = spec.requiredForProduct()
                        || !e.isEmpty() || !o.isEmpty()
                        ? Verdict.CONTRACT_CONFLICT
                        : Verdict.NOT_EXPECTED;
            } else if (spec.expectedCount() == null
                    || spec.expectedCount() != e.size()
                    || expectedDup > 0) {
                verdict = Verdict.INVALID_EXPECTATION;
            } else if (conflicts > 0) {
                verdict = Verdict.KEY_PAYLOAD_CONFLICT;
            } else if (dup > 0) {
                verdict = Verdict.DUPLICATE_OBSERVED;
            } else if (!filled(spec.sourceSnapshotId())
                    || snapshotMismatch > 0) {
                verdict = Verdict.INVALID_CONTEXT;
            } else if (missing > 0 || extra > 0) {
                verdict = Verdict.KEYSET_MISMATCH;
            } else if (unfinalized > 0) {
                verdict = Verdict.INCOMPLETE_MEASUREMENT;
            } else if (usable != e.size()) {
                verdict = Verdict.RELEASE_BLOCKED_UNUSABLE;
            } else if (e.isEmpty() && o.isEmpty()) {
                verdict = Verdict.COMPLETE_ZERO;
            } else {
                verdict = Verdict.VERIFIED_KEYS_AND_USABLE;
            }

            ScopeReport report = new ScopeReport(
                    scope, verdict, e.size(), o.size(),
                    matched, missing, extra, usable,
                    unfinalized, dup, conflicts,
                    snapshotMismatch);
            reports.add(report);
            if (spec.requiredForProduct()
                    && !report.recordLevelReady()) {
                allRequiredReady = false;
            }
        }

        return new VerificationResult(
                List.copyOf(reports),
                Set.copyOf(unexpectedScopes),
                allRequiredReady);
    }
}
~~~

### 21.2. Cách đọc kết quả và ranh giới

1. `expectedSourceRegistry` phải lấy từ **hợp đồng nguồn đã duyệt**. Nếu registry thiếu BANK_SETTLEMENT, Java không thể tự biết đó là nguồn đáng lẽ phải có.
2. `expectedKeys` phải thực sự đến từ authoritative snapshot. Nếu thiếu danh sách khóa và chỉ có expected_count, **không tự tạo synthetic keys** để số đếm trùng; trả trạng thái **PARTIAL_EVIDENCE** ở tầng tích hợp.
3. `projectedObservedRows` đã phải là snapshot ổn định **một hàng mỗi logical key**. Java phát hiện duplicate rows từ danh sách, nhưng **không tự chọn survivor**.
4. Hai rows cùng key nhưng khác fingerprint bị gắn conflict. `payloadFingerprint` ở đây là giá trị đã canonical hóa cùng version; trong production phải kiểm canonicalization version, source revision và field semantics.
5. `allRequiredRecordScopesReady=TRUE` **chỉ chứng minh các control trong hàm**; không chứng minh file list, offset continuity, accuracy/control totals, quyền, absence of critical side effects hoặc readiness của publication pointer.
6. `COMPLETE_ZERO` chỉ khi manifest COMPLETE có expected_count=0 và không có rows, không phải khi đơn giản thiếu dữ liệu.
7. `NOT_EXPECTED` hợp lệ cho scope không bắt buộc theo calendar và không có observed/expected rows. Một scope không ở registry nhưng lại xuất hiện trong observed được báo ở `unexpectedObservedScopes`.
8. `SourceSpec.expectedCount` dùng `Long` để phân biệt **NULL unknown** với **0 explicit**; không dùng primitive `long=0` làm mặc định khi không có manifest.
9. Nếu `expectedKeys` chứa duplicate ngay từ registry, trả `INVALID_EXPECTATION`, không tự lấy distinct làm baseline rồi PASS.
10. Nếu observed receipt có một key hai revision, phải tạo projected snapshot **theo source revision policy** trước khi gọi verifier. Hàm không tự quyết sự kiện nào mới/cũ.
11. Đừng lưu raw PII/transaction payload trong `ScopeReport`. Với danh sách missing/extra keys thực tế, dùng evidence refs và phân quyền.

### 21.3. Ví dụ sử dụng với bốn keys

~~~java
// Đặt method này bên trong BatchCompletenessVerifier.
// LocalDate và List đã được import ở đầu file.
static void demonstration() {
Scope s = new Scope(
    "A", "BANK_SETTLEMENT", LocalDate.parse("2026-12-09"));

SourceSpec source = new SourceSpec(
    s, true, ManifestState.COMPLETE, 4L, "SNAP-A1", false);

List<LogicalKey> expected = List.of(
    new LogicalKey(s, "A"),
    new LogicalKey(s, "B"),
    new LogicalKey(s, "C"),
    new LogicalKey(s, "D")
);

List<Observed> observed = List.of(
    new Observed(new LogicalKey(s, "A"), "SNAP-A1",
        DecisionState.ACCEPT, "f1"),
    new Observed(new LogicalKey(s, "B"), "SNAP-A1",
        DecisionState.ACCEPT, "f2"),
    new Observed(new LogicalKey(s, "C"), "SNAP-A1",
        DecisionState.ACCEPT, "f3"),
    new Observed(new LogicalKey(s, "X"), "SNAP-A1",
        DecisionState.ACCEPT, "fx")
);

VerificationResult result = BatchCompletenessVerifier.verify(
    List.of(source), expected, observed);
ScopeReport report = result.scopeReports().get(0);

// report.expectedRows() = 4
// report.observedRows() = 4
// report.matchedRows() = 3
// report.missingRows() = 1
// report.extraRows() = 1
// report.keysetCoveragePct() = 75.00
// report.verdict() = KEYSET_MISMATCH
// result.allRequiredRecordScopesReady() = false
}
~~~

Đây là **method minh họa**: có thể đặt trực tiếp bên trong lớp `BatchCompletenessVerifier` đã định nghĩa ở phần 21.1, vì thế truy cập các nested enum/record bằng tên ngắn. Nếu gọi từ lớp khác, dùng tên đầy đủ như `BatchCompletenessVerifier.Scope` hoặc import nested types từ package thực tế. Các dòng chú thích là **kết quả mong đợi**, không khẳng định mã đã được chạy tại đây.

### 21.4. Property-based invariants

Cho cùng expected registry/policy:

\[
0\le\text{usable}\le\text{matched}\le\text{expected}
\]

\[
\text{expected}=\text{matched}+\text{missing}
\]

\[
\text{observed distinct}=\text{matched}+\text{extra}.
\]

Các bất biến này dùng trên tập **distinct logical keys**. Nếu `duplicateObservedRows>0`, phải báo lỗi projection trước khi dùng kết quả này như bằng chứng uniqueness. Khi expected=0, `keysetCoveragePct` trả NULL, không chia 0.

Kiểm thêm tính lũy đẳng: **chạy verifier hai lần trên cùng snapshot, registry và policy phải trả cùng verdict và counts**. Nếu kết quả thay đổi, snapshot đang mutable hoặc input không được version hóa.

## 22. Playbook vận hành khi kiểm tra thất bại

### 22.1. Nếu thiếu keys sau backfill

Ví dụ 300 expected keys không có trong observed projection:

1. Xuất **missing-key evidence** có phân quyền, gắn `verification_id` và authoritative source ref.
2. So expected manifest/file list/offset với raw landing; phân loại `NOT_EXTRACTED`, `EXTRACTED_NOT_STAGED`, `STAGED_NOT_CURATED`, `FILTERED_BY_RULE`, `INVALID_IDENTITY`.
3. Kiểm sự kiện có bị gộp nhầm do tenant/source namespace, merge entity, `DISTINCT` hoặc sai business date không.
4. Nếu thiếu ở raw, yêu cầu producer/connector cung cấp lại **đúng keys hoặc source partitions**.
5. Nếu có ở raw nhưng mất sau transform, sửa bug/schema mapping và **replay đúng phạm vi** trên snapshot mới.
6. Kiểm keys mới bổ sung không **nhân logical events**, không overwrite revision cao và không phát side effect lặp.
7. Chạy lại source, keyset, usability, totals và gates; lưu **before/after evidence**.

**Không thêm record giả để làm đẹp completeness.** Một entity đã bị xóa hợp lệ hoặc đã đổi danh tính cần xử lý eligibility/mapping theo policy phê duyệt, không insert một row “đủ” không có nguồn.

### 22.2. Nếu có extra keys sau rerun

Điều tra theo thứ tự:

- Record thuộc **business period** khác nhưng bị lọc theo ingest time?
- Source mới hợp lệ nhưng registry chưa cập nhật?
- Producer gửi correction revision khác?
- Chuẩn hóa khóa làm **một identity thành hai keys**?
- Dedupe bằng receipt ID thay vì logical event ID?
- Output vẫn chứa **partition cũ chưa được thay atomically**?

Đừng chạy `DELETE WHERE NOT IN expected` trước khi có evidence; extra có thể là **sự kiện nghiệp vụ hợp lệ nhưng kỳ vọng chưa đồng bộ**. Hành động có thể là sửa registry, sửa partitioning, quarantine hoặc correction có kiểm toán.

### 22.3. Nếu count khớp nhưng checksum hoặc totals không khớp

| Mức kiểm | Triệu chứng | Hướng điều tra |
| --- | --- | --- |
| File byte checksum | Same file ID, digest khác. | Copy/encoding/object version, manifest không bất biến. |
| Canonical row digest | Same key, fingerprint khác. | Schema version, timezone, currency, numeric scale, null semantics. |
| Tổng theo currency | Expected count đúng nhưng sum lệch. | Amount mapping, refund sign, rounding, side effect. |
| Business keyset | Missing và extra cùng số lượng. | Wrong tenant/source/date, identity mapping. |
| Usable decisions | Keyset đạt nhưng 200 blocked. | Quarantine, reject, CHECK_ERROR, suppression, critical gate. |

Giữ raw/lineage, tìm **điểm đầu tiên bất biến bị phá**, không sửa tổng bằng một correction âm/dương tùy tiện.

### 22.4. Nếu rerun làm số lượng giảm

Số logical rows giảm có thể do **cải thiện dedupe**, **source bị mất**, **entity merge đã xác minh**, **bug filter/join**, hoặc **quyền suppression**. Không kết luận từ dấu của count delta; so danh sách keys, revision, mapping và decisions.

### 22.5. Điều kiện đóng incident

Một incident missing payment chỉ nên đóng khi có nguyên nhân gốc, remediation, manifest/keys đúng, records đạt usability hoặc ngoại lệ được duyệt, business totals và side effects được đối soát, candidate snapshot đã xác minh và phát hành đúng gate (nếu được phép), downstream được thông báo về restatement, và audit giữ run/snapshot/version/owner.

## 23. Dashboard theo dõi sau nạp bù

### 23.1. Metrics và mẫu số

| Metric | Định nghĩa/mẫu số | Ý nghĩa |
| --- | --- | --- |
| `required_source_count` | Số required scopes từ registry đã chốt. | Không mất nguồn khỏi mẫu số. |
| `manifest_complete_count` | Scopes có manifest COMPLETE đáng tin. | Độ phủ nguồn. |
| `missing_manifest_count` | Required scopes không có manifest. | Nguồn im lặng. |
| `file_coverage_pct` | Required file IDs đã kiểm / required file IDs. | Phát hiện thiếu file. |
| `offset_gap_count` | Khoảng thiếu theo contract source offsets. | Rủi ro mất streaming events. |
| `physical_receipt_count` | Tổng receipts, gồm retries. | Lưu lượng thật, không bằng business events. |
| `distinct_logical_key_count` | Keys theo đúng grain/tenant/source/period. | Không nhân events khi replay. |
| `exact_retry_receipt_count` | Receipts phân loại exact retry. | Broker/producer redelivery. |
| `payload_conflict_count` | Event identities có payload mâu thuẫn. | Lỗi idempotency contract. |
| `expected_key_count` | Số keys từ authoritative snapshot. | Mẫu số completeness. |
| `matched_key_count` | Expected IDs có observed representative. | Tử số keyset coverage. |
| `missing_key_count` | \(|E\setminus O|\). | Events chưa xuất hiện. |
| `extra_key_count` | \(|O\setminus E|\). | Dữ liệu ngoài kỳ vọng. |
| `keyset_coverage_pct` | Matched/expected keys. | Độ đầy đủ logical identity. |
| `usable_coverage_pct` | Matched allowed/expected keys. | Khả năng dùng cho product. |
| `pending_count/check_error_count` | Rows/checks chưa kết luận. | Không coi lỗi đo là PASS. |
| `quarantine_backlog_age_p95` | p95 tuổi case chưa xử lý. | SLA sửa dữ liệu. |
| `control_total_delta_by_currency` | Tổng observed − expected theo currency. | Đối soát số tiền. |
| `revision_conflict_count` | Cùng entity/revision khác payload. | Phát hiện correction sai. |
| `newly_observed_after_backfill` | Keys chỉ có ở snapshot mới. | Hiệu quả nạp bù. |
| `disappeared_after_backfill` | Keys cũ không còn ở mới. | Phát hiện mới mất dữ liệu. |
| `release_blocked_count` | Products/partitions bị gate chặn. | Tác động phục hồi. |
| `critical_duplicate_effect_count` | Business operations có side effect lặp đã xác minh. | Sự cố critical. |
| `historical_timeliness_breach_count` | Keys chưa ready đúng deadline lịch sử. | Giữ SLA trung thực. |
| `verification_version_coverage` | Scopes được kiểm đúng policy/snapshot. | Không so khác tiêu chuẩn. |

**Lưu cả tử số, mẫu số và trạng thái.** Nếu expected_count = 0 nhưng manifest COMPLETE_ZERO, rate `NULL/N/A` kèm evidence; nếu nguồn thiếu manifest, rate cũng có thể NULL nhưng **trạng thái khác hoàn toàn**.

### 23.2. Phân đoạn số liệu

~~~text
verification_id / processing_run_id
tenant_id / source_system / business_date
source_snapshot_id / output_snapshot_id
entity_type / business_grain / key_namespace
manifest_state / source_contract_version
policy_version / transformation_version
record_decision_state / quarantine_reason
criticality / currency / payment_operation_type
first_seen_at / ready_at / verification_as_of
owner_team / incident_id / remediation_state
~~~

Không đưa raw payload/PII hoặc payment secrets vào dashboard. Các nhóm nhỏ có nguy cơ tái nhận diện cần suppression hiển thị và phân quyền, dùng opaque evidence refs.

### 23.3. Tín hiệu dễ bị hiểu sai

- `received_count` tăng sau replay nhưng `unique_key_count` không tăng: có thể toàn retries.
- `reject_rate` giảm vì checker `CHECK_ERROR`: không chứng minh chất lượng tốt hơn.
- `keyset=100%` nhưng `usable=98%`: vẫn còn records không được dùng.
- `source_complete_count=1/1` khi registry thiếu nguồn: mẫu số cấu hình sai.
- Tổng tiền khớp nhưng per-key lệch: hai sai số có thể triệt tiêu.
- Snapshot v2 có đủ keys nhưng report vẫn sai: pointer/materialized view chưa đổi atomically.
- `on_time_rate` tăng sau nạp bù: có thể đã tính lại lịch sử bằng trạng thái hiện tại.

### 23.4. Ngưỡng và escalation

| Rủi ro | Điều kiện minh họa | Quyết định |
| --- | --- | --- |
| Missing manifest | Một ngân hàng bắt buộc không có manifest. | Chặn bản chốt. |
| Missing critical key | Thiếu một payment quan trọng dù tỷ lệ nhỏ. | Gate theo severity. |
| Unusable expected records | Quarantine/reject trong product yêu cầu 100% usable. | RELEASE_BLOCKED_UNUSABLE. |
| Amount delta | Chênh chưa đối soát theo ledger/contract. | Escalate, không tự bù tổng. |
| Duplicate effect | Một double-charge đã xác minh. | Critical incident. |
| Checker outage | Rule bắt buộc không thể đo. | CHECK_ERROR/HOLD. |
| Late corrections | Đến trễ nhưng đã khôi phục. | Snapshot mới và restatement; SLA cũ giữ nguyên. |

Các ngưỡng phải có **owner/phê duyệt**, theo severity và business impact. Không cho một điểm tổng cao xóa hard gate.

## 24. Quyền riêng tư, data contracts và tính kịp thời

### 24.1. Erasure/suppression khi backfill

Một raw snapshot cũ có thể còn email mà người dùng đã yêu cầu xóa. Replay kỹ thuật “thành công” không được đưa email trở lại curated:

1. Kiểm suppression/erasure registry hiện hành **trước xử lý và trước publish**.
2. Không cho một record bị suppression thành ACCEPT chỉ vì schema/format hợp lệ.
3. Lưu tombstone/deny markers tối thiểu nếu cần ngăn reappearance, theo quyền và retention hợp pháp.
4. Đối soát downstream, backups, vùng quarantine và quyền truy cập.
5. Ghi `SUPPRESSED` hoặc phạm vi loại khỏi eligibility **đã được owner phê duyệt**, không tự xóa khỏi mẫu số để đạt KPI.

### 24.2. Contract đổi giữa hai lần chạy

Source v1 gửi `customer_id`, source v2 đổi thành `canonical_customer_id`. Nếu backfill v1 bằng mapping v2 không có converter được duyệt, count có thể khớp nhưng logical keys sai hoàn toàn. Cần lưu:

~~~text
source_contract_version
canonicalization_version
business_key_definition_version
source_snapshot_id
transformation_version
DQ_rule_policy_version
expected_manifest_version
~~~

Khi đổi contract, chạy **dual-run/backtest** trên cùng nguồn, đối soát mapping/version và lưu báo cáo riêng. Không trừ hai điểm/rates có định nghĩa khác nhau rồi nói dữ liệu tốt/xấu hơn.

### 24.3. Event time khác processing time

| Thời điểm | Ví dụ | Dùng cho |
| --- | --- | --- |
| `event_occurred_at` | Payment phát sinh 09/12 23:59. | Xếp business period theo contract. |
| `source_committed_at` | Ghi ledger 10/12 00:00. | Source commit/ordering. |
| `ingested_at` | Backfill đọc ngày 11/12. | Tracking transport/reprocessing. |
| `ready_at` | Dùng được sau validation 11/12 08:30. | Timeliness. |
| `verification_as_of` | Kiểm ở 11/12 09:00. | Đóng băng evidence. |
| `publication_time` | Công bố v2 11/12 09:10. | Audit release/restatement. |

Một correction đến sau deadline có thể làm dữ liệu đầy đủ hơn nhưng **không xóa lịch sử chậm**. Không dùng `MAX(ingested_at)` làm mặc định cho “revision đúng” khi replay.

## 25. Sơ đồ quyết định sau rerun/backfill

~~~mermaid
flowchart TD
    A[Bắt đầu rerun/backfill với run ID mới] --> B[Khóa expected registry và source snapshot]
    B --> C{Đủ required source manifests?}
    C -->|Không| D[MISSING_MANIFEST hoặc PENDING: không publish]
    C -->|Có| E[Ghi staging snapshot mới lũy đẳng]
    E --> F{File, partition, offset controls đạt?}
    F -->|Không| G[BLOCK: sửa extraction/chunk]
    F -->|Có| H[So expected và observed logical keys]
    H --> I{Missing, extra, duplicate hoặc conflict?}
    I -->|Có| J[KEYSET_MISMATCH: evidence và remediation]
    I -->|Không| K[Đánh giá usability và sáu chiều DQ]
    K --> L{PENDING/CHECK_ERROR bắt buộc?}
    L -->|Có| M[INCOMPLETE_MEASUREMENT: giữ hold]
    L -->|Không| N{Reject, quarantine, critical gate?}
    N -->|Có| O[RELEASE_BLOCKED: xử lý bản ghi]
    N -->|Không| P[Đối soát control totals]
    P --> Q{Snapshot, totals, quyền sử dụng hợp lệ?}
    Q -->|Không| R[INVALID_CONTEXT hoặc CONTROL_MISMATCH]
    Q -->|Có| S[Verification PASS với evidence bất biến]
    S --> T[Atomic pointer switch / manifest publish]
    T --> U[Audit as-of cũ và mới, restatement downstream]
    J --> V[Correction/replay có version và idempotency]
    G --> V
    M --> V
    O --> V
    V --> E
~~~

**Tất cả đường sửa lỗi quay lại pha xác minh**, không sửa một cờ `is_complete=TRUE`. Privacy/security block luôn ưu tiên trước phát hành dù các rule dữ liệu khác đều PASS.

## 26. Bộ ca kiểm thử ranh giới

Các test phải đối chiếu **bằng chứng nguồn**, số khóa, trạng thái, kết quả release và side effects. Không chỉ assert `job exit code=0`.

| Ca | Đầu vào/hoàn cảnh | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Expected 10.000, observed 9.700 unique, missing 300. | Keyset = 97%; không chốt đủ. |
| T02 | Backfill đúng 300 missing IDs. | Observed = 10.000; keyset = 100% nếu không có extra. |
| T03 | Backfill gửi lại 300 receipts của IDs đã có. | Logical keyset không tăng; missing vẫn 300. |
| T04 | Physical receipts = 10.270, logical unique = 10.000. | Đếm riêng retries; không dùng receipts làm số payments. |
| T05 | Keyset 100%, 50 QUARANTINE và 150 REJECT. | Usable = 98%; không release product cần 100%. |
| T06 | Expected {A,B,C,D}, observed {A,B,C,X}. | Counts bằng 4 nhưng missing D, extra X; coverage 75%. |
| T07 | Expected zero, manifest COMPLETE, output rỗng. | COMPLETE_ZERO; record rate N/A, không chia 0. |
| T08 | Không có manifest, output rỗng. | MISSING_MANIFEST; không coi COMPLETE_ZERO. |
| T09 | Required source không có dòng trong raw/input. | Expected grid vẫn hiện source và missing status. |
| T10 | Source theo lịch không cần gửi, có NOT_EXPECTED được duyệt. | Không tính là missing required source. |
| T11 | Required source tự gắn NOT_EXPECTED không có phê duyệt. | CONTRACT_CONFLICT/INVALID_POLICY. |
| T12 | Source manifest COMPLETE expected_count=100, expected key rows=99. | INVALID_EXPECTATION; không tự tạo key. |
| T13 | Manifest chỉ có count 100, không có danh sách IDs. | PARTIAL_EVIDENCE/COUNT_ONLY, không claim verified keyset. |
| T14 | Required 3 files; nhận 2/3 nhưng row totals tình cờ khớp. | MISSING_FILE; release blocked. |
| T15 | File ID giống nhưng checksum byte khác. | CONTENT_MISMATCH, kiểm source version. |
| T16 | Offset segments [0,100),[100,180),[200,250). | OFFSET_GAP [180,200) nếu contract contiguous. |
| T17 | Empty offset range được manifest xác nhận hợp lệ. | COMPLETE_EMPTY_RANGE, không suy mất business events. |
| T18 | Có một partition không có segment nhưng required. | Missing partition qua expected grid. |
| T19 | Streaming log có compaction tạo offset gaps hợp lệ. | Theo source semantics, không tự coi mọi gap là data loss. |
| T20 | Same event ID/revision và canonical hash giống, hai receipts. | Exact retry; một logical event. |
| T21 | Same event ID/revision nhưng hash khác. | KEY_PAYLOAD_CONFLICT/QUARANTINE, giữ evidence. |
| T22 | Correction revision 2 hợp lệ của một entity. | Revalidate version mới, không mất lịch sử rev1. |
| T23 | Backfill rev1 sau khi current đã là rev3. | History giữ rev1, current không lùi. |
| T24 | Hai tenant có cùng event ID. | Namespace tách; không false dedupe. |
| T25 | Event ID NULL ở nhiều receipts. | INVALID_IDENTITY từng receipt, không gộp một key NULL. |
| T26 | Source xuất đúng 10.000 keys nhưng output sai amount của 1 key. | Keyset có thể 100%; accuracy/control vẫn fail. |
| T27 | Hai amount sai +100 và −100, total không đổi. | Per-key mismatch phát hiện, không dựa tổng duy nhất. |
| T28 | Thay currency VND thành USD với amount không đổi. | Currency mismatch, không cộng total chung. |
| T29 | Expected amount NULL không có authoritative value. | UNKNOWN_AMOUNT, không ép NULL thành 0. |
| T30 | Cùng key ở manifest/observed nhưng source snapshot ID khác. | INVALID_CONTEXT/không cho claim reconciled. |
| T31 | Source snapshot mutable dù ID không đổi. | Vi phạm provenance, không tái lập; gate fail. |
| T32 | Một source manifest PENDING trước watermark. | Chưa chốt, không gọi source complete. |
| T33 | Manifest CHECK_ERROR vì checksum service outage. | CHECK_ERROR, không gọi dữ liệu FAIL đã xác nhận. |
| T34 | Rule bắt buộc CHECK_ERROR, những rule khác PASS. | Official verification chưa đủ, không fail-open. |
| T35 | Batch has all ACCEPT observed nhưng nguồn thứ hai mất. | Product chưa đủ source completeness. |
| T36 | WARN không được phép dùng cho settlement. | Không tính WARN vào usable. |
| T37 | WARN được phép ở dashboard khám phá. | Có thể tính usable tại usage đó, vẫn giữ warning. |
| T38 | SUPPRESSED do yêu cầu privacy, replay từ raw cũ. | Không khôi phục PII; source eligibility cần xử lý có phê duyệt. |
| T39 | Quarantine 200 keys được sửa và revalidate. | Usable tăng 200, nhưng keyset có thể không đổi. |
| T40 | Reprocess cùng snapshot/policy hai lần. | Cùng verdict và counts, không nhân side effects. |
| T41 | Hai writers cùng nạp bù một partition. | Unique/transaction/fencing bảo vệ, không duplicate current. |
| T42 | Job crash sau staging 7/10 partitions. | Không publish mixed snapshot. |
| T43 | Job crash sau verification PASS trước pointer switch. | Retry publish bằng cùng verification ID. |
| T44 | Pointer switch thành công nhưng response timeout. | ALREADY_PUBLISHED; không phát event khác ID. |
| T45 | Outbox gửi rồi broker ACK bị mất. | Consumer inbox/idempotent effect ngăn xử lý lặp. |
| T46 | Payment provider timeout sau capture. | UNKNOWN_EFFECT/RECONCILE, không cấp token mới. |
| T47 | Confirmed double-charge 1/1.000.000. | Critical gate FAIL dù counts/score đẹp. |
| T48 | Output v2 thiếu một key có ở v1. | DISAPPEARED, điều tra trước khi coi là dedupe. |
| T49 | Output v2 có 300 keys mới ngoài expected snapshot. | Extra keys, không tự coi backfill hoàn tất. |
| T50 | New source contract đổi business key, counts giữ nguyên. | Not comparable / mapping version, rebaseline có phê duyệt. |
| T51 | Backfill hôm sau khiến ngày trước đạt completeness 100%. | Historical timeliness tại deadline không tự đổi. |
| T52 | Cùng số raw receipts sau retry nhưng số logical keys giảm. | Dedupe có thể đúng; cần keyset, không chỉ count delta. |
| T53 | Quarantine case cùng key bị producer gửi lại 100 lần. | Một case có attempts, không tạo 100 business defects. |
| T54 | Source có hai logical revisions hợp lệ nhưng bảng current chỉ một row. | Kiểm đúng grain event history vs current. |
| T55 | Job exit 0 nhưng versioned manifest chưa commit. | Batch chưa sẵn sàng, không chốt. |
| T56 | New policy đổi WARN eligibility và score tăng/giảm. | Policy drift; re-score cùng baseline khi so. |
| T57 | Output chứa source không nằm trong registry. | UNREGISTERED_SCOPE, không bỏ qua. |
| T58 | Không có required source nào vì registry bị rỗng sai. | INVALID_EXPECTATION/CONFIG_ERROR, không tự pass. |
| T59 | Quarantine sửa thành ACCEPT nhưng thiếu revalidation evidence. | Release bị chặn. |
| T60 | Snapshot v2 PASS nhưng có suppression mới trước publish. | Security gate vẫn ưu tiên; không release trái quyền. |

### 26.1. Concurrency và crash test tối thiểu

**Kịch bản 1 — two writers, same logical keys**

~~~text
W1: ghi candidate v2 / keys A..Z, chưa publish
W2: ghi candidate v3 / cùng expected snapshot
W1: verify PASS, pointer_version=7
W2: verify PASS, pointer_version=7
W1: CAS live pointer 7 -> 8, thành công
W2: CAS với expected version 7 -> 0 rows
EXPECTED:
  không có mixed v2/v3 partitions
  W2 phải đọc/so pointer lại, không overwrite không kiểm soát
~~~

**Kịch bản 2 — crash sau partial staging**

~~~text
staging expected partitions = p1..p10
worker ghi p1..p7 rồi crash
EXPECTED:
  output snapshot không sealed
  verification không PASS
  live pointer vẫn snapshot cũ
  resume/backfill không tạo logical duplicate
~~~

**Kịch bản 3 — replay sau khi publish**

~~~text
snapshot_v2 được publish và outbox đã gửi event ID X
broker redeliver X sau timeout
EXPECTED:
  consumer inbox nhận ra X
  không thêm payment/email/aggregate effect
  audit thêm retry attempt nếu cần
~~~

**Kịch bản 4 — mất nguồn nhưng counts “đẹp”**

~~~text
expected sources = ORDER_API + BANK_SETTLEMENT
ORDER_API gửi đủ 10.000 receipts và có 500 retries
BANK_SETTLEMENT không có manifest
EXPECTED:
  MISSING_MANIFEST cho BANK_SETTLEMENT
  no final settlement release
  không dùng ORDER_API count để bù nguồn thiếu
~~~

**Kịch bản 5 — same count, different keys**

~~~text
expected keys = A,B,C,D
observed keys = A,B,C,X
EXPECTED:
  missing D; extra X; keyset coverage 75%
  dù expected_count=observed_count=4 vẫn block
~~~

### 26.2. Property checks cho test automation

Khi manifest/keyset có đủ căn cứ và mỗi logical key duy nhất:

\[
|E|=|E\cap O|+|E\setminus O|;
\qquad
|O|=|E\cap O|+|O\setminus E|.
\]

\[
0\le \operatorname{usable}\le\operatorname{matched}\le|E|.
\]

Một data quality test suite nên assert đồng thời:

- Identity: không nhân logical keys/operation effects.
- Completeness: không mất expected keys hoặc required sources.
- Correctness: per-key fingerprint/amount/relationships hợp contract.
- Timeliness: không sửa SLA deadline bằng trạng thái sau backfill.
- Consistency: snapshots/versions không trộn, pointer publish atomically.
- Privacy: suppression được áp dụng ở replay và serving.

## 27. Bài tập thực hành

### Tình huống A — Từ 97% keyset lên 100% nhưng vẫn không publish

Tài sản `payment_settlement_daily` có **10.000 payment IDs** được manifest của ngân hàng xác nhận. Lần chạy đầu nhận 9.850 physical receipts, trong đó 150 exact retries. Sau validation có 9.300 ACCEPT/WARN usable, 250 QUARANTINE, 150 REJECT. Backfill thêm 300 missing IDs và 120 exact retries; 200/250 quarantine cases được sửa và revalidate thành ACCEPT.

**Yêu cầu:**

1. Tính số observed logical IDs ban đầu và sau backfill.
2. Tính keyset coverage và usable coverage ở cả hai thời điểm.
3. Sau backfill, còn bao nhiêu records không usable?
4. Nếu report yêu cầu 100% usable expected payments, có được publish không?
5. Vì sao physical receipts sau backfill không thể là mẫu số đầy đủ?
6. Nếu 50 quarantine còn lại được sửa nhưng 150 REJECT không đổi, usable coverage mới là bao nhiêu?
7. Nếu mọi record cuối cùng đạt, SLA “sẵn sàng trước 08:00 hôm qua” có tự trở thành PASS không?

### Tình huống B — Source mất toàn bộ và explicit empty

Ngày 09/12 tenant A yêu cầu `ORDER_API` và `BANK_SETTLEMENT`. `ORDER_API` gửi 5.000 orders; `BANK_SETTLEMENT` không có row data.

**Yêu cầu:**

1. Nêu hai hoàn cảnh mà “không có row” ở `BANK_SETTLEMENT` có ý nghĩa khác nhau.
2. Thiết kế tối thiểu năm trường manifest để phân biệt chúng.
3. Viết dạng SQL `LEFT JOIN` từ required source registry để phát hiện nguồn vắng mặt.
4. Nếu ngân hàng gửi manifest COMPLETE với expected_count=0, output cũng rỗng, nên hiển thị tỷ lệ keyset thế nào?
5. Nếu manifest CHECK_ERROR, có được tính 0 lỗi không?
6. Khi bank file tới vào ngày 11/12, phải lưu thêm metadata nào để phân biệt completeness hiện tại và historical timeliness?

### Tình huống C — Same count nhưng sai key và sai amount

Authoritative source có:

~~~text
Key A: 100000 VND
Key B: 200000 VND
Key C: 300000 VND
Key D: 400000 VND
~~~

Output sau rerun:

~~~text
Key A: 100000 VND
Key B: 200000 VND
Key C: 350000 VND
Key X: 350000 VND
~~~

**Yêu cầu:**

1. Tính expected/observed/matched/missing/extra.
2. Tính keyset coverage. Tại sao count=4 không đủ?
3. Tính tổng tiền expected và observed. Nếu bằng nhau, kết luận được accuracy không?
4. Nêu hai phép kiểm khác aggregate totals để phát hiện lỗi.
5. Nếu X là correction hợp lệ nhưng chưa có trong expected source snapshot, phải làm gì?
6. Nếu input raw có một duplicate receipt B, có được đưa B thành hai logical rows để “bù” D không?

### Tình huống D — Rerun, crash và outbox

Một job backfill 10 partitions, chỉ 7 partitions vào staging trước khi process crash. Job khác resume, verification PASS nhưng crash ngay sau khi đổi pointer; publisher cũng từng gửi thông báo trước khi ACK.

**Yêu cầu:**

1. Tại sao không được publish snapshot 7/10 partitions?
2. Điều kiện tối thiểu để đánh dấu snapshot SEALED/VERIFIED?
3. Nêu cách CAS pointer theo `pointer_version` để tránh hai publishers tranh chấp.
4. Khi response của pointer update bị mất, làm sao biết đã publish rồi?
5. Tại sao outbox vẫn có thể gửi trùng thông báo?
6. Nếu consumer gọi external payment service, cần thêm khóa nào ngoài outbox event ID?
7. Nêu ba ca kiểm thử crash/retry và expected business outcome.

### Tình huống E — Thiết kế một verification pipeline

Bạn quản lý dữ liệu khách hàng, đơn hàng, thanh toán từ nhiều tenants, sources và business periods. Có backfill hằng tuần, correction theo source revision, dữ liệu PII, báo cáo tài chính có critical gates.

**Yêu cầu:**

1. Đề xuất schema tối thiểu cho registry, manifest, expected keys, observed projection và verification decisions.
2. Chọn grain/PK cho event history, customer current và payment operations.
3. Xác định điều kiện `COMPLETE_ZERO`, `MISSING_MANIFEST`, `KEYSET_MISMATCH`, `RELEASE_BLOCKED_UNUSABLE`.
4. Viết một SQL tìm expected keys thiếu và một SQL tìm extra keys.
5. Định nghĩa cách so control totals tiền theo currency và per-key.
6. Nêu một bộ 10 metrics dashboard với mẫu số.
7. Thiết kế atomic snapshot publish và rollback strategy.
8. Mô tả xử lý quyền erasure/suppression khi backfill từ backup cũ.
9. Liệt kê ít nhất tám test cases gồm source missing, explicit zero, same count/different keys, late correction, double side effect và checker outage.

## 28. Gợi ý đáp án và cách đối chiếu

### Đáp án A — Keyset, usability và SLA

1. Ban đầu `9.850 - 150 = 9.700` logical IDs; sau backfill **10.000**.
2. Trước: keyset \(9.700/10.000=\mathbf{97\%}\); usable \(9.300/10.000=\mathbf{93\%}\). Sau: keyset \(10.000/10.000=\mathbf{100\%}\); usable \(9.800/10.000=\mathbf{98\%}\).
3. Còn **200** không usable: **50 QUARANTINE + 150 REJECT**.
4. **Không.** Product cần 100% usable; phải `RELEASE_BLOCKED_UNUSABLE` và có evidence các keys còn lại.
5. Physical receipts gồm **150+120 retries**; lấy receipts làm business records sẽ phóng đại completeness và có thể tạo double-count doanh thu.
6. Nếu chỉ sửa thêm 50 quarantine, usable = **9.850/10.000 = 98,5%**, còn 150 REJECT vẫn chưa usable.
7. **Không.** Snapshot mới có thể đủ hơn, nhưng phải giữ **SLA đúng hạn ở snapshot/deadline cũ**; record nạp bù sau hạn không tự thành on-time.

### Đáp án B — Missing manifest khác empty batch

1. Có thể là nguồn thật sự **không có settlement** và gửi manifest `COMPLETE, expected_count=0`; hoặc nguồn **mất kết nối, chưa có manifest**, chưa biết có record hay không.
2. Ví dụ `tenant/source`, `business_date`, `source_snapshot_id`, `manifest_state`, `expected_key_count`, `watermark`, `file_list` và `control_checksum`.
3. Bắt đầu từ `required_source_scopes s LEFT JOIN source_manifests m` trên verification/tenant/source/business_date; `m IS NULL` ⇒ `MISSING_MANIFEST`.
4. Hiển thị **COMPLETE_ZERO**, expected=0, observed=0, `keyset_rate=NULL/N/A`, equality verified; **không** phép chia 0/0.
5. **Không.** `CHECK_ERROR` là lỗi khả năng đo, không phải xác nhận dữ liệu có 0 lỗi.
6. Ghi event/processing/ready time, deadline, snapshot/as-of cũ và mới, source manifest ID và verification version; late backfill không thay lịch sử chậm.

### Đáp án C — Số lượng và tổng tiền che lỗi

1. Expected = 4; observed = 4; matched = **3** (A/B/C); missing = **1** (D); extra = **1** (X).
2. Keyset coverage \(3/4=\mathbf{75\%}\). Chỉ so count=4 sẽ bỏ sót D và X.
3. Expected \(100.000+200.000+300.000+400.000=\mathbf{1.000.000\ VND}\); observed \(100.000+200.000+350.000+350.000=\mathbf{1.000.000\ VND}\). Totals **bằng nhau** nhưng C sai +50.000 và D bị thay bởi X; **không** chứng minh accuracy.
4. So **expected/observed keyset**, so **amount/currency per matched key**, và nếu có, so **fingerprint nguồn đáng tin**.
5. X cần mapping/correction/source revision có căn cứ, cập nhật authoritative snapshot và **verification mới**; không sửa expected v1 trong im lặng.
6. **Không.** Raw receipt B lặp vẫn cùng logical event B. Việc nhân đôi B không bù expected key D.

### Đáp án D — Atomic publish và retry

1. Snapshot 7/10 partitions không có completeness manifest đầy đủ; publish sẽ gây **mixed version**/mất source.
2. Có manifest/registry rõ, đủ partitions/file/offsets, expected/observed keysets, statuses usable, control totals, critical/privacy gates, immutable evidence và version.
3. Ghi `pointer_version` và chỉ `UPDATE ... WHERE pointer_version = expected` trong transaction; số row cập nhật phải là **1** để xác nhận thay đổi.
4. Đọc pointer hiện hành: nếu cùng `snapshot_id/verification_id` và verdict đã được duyệt → `ALREADY_PUBLISHED`.
5. Publisher có thể gửi thành công rồi crash trước ghi delivered/ACK, nên outbox có thể **redeliver**. Consumer inbox với stable event ID ngăn local effect lặp.
6. Cần **business operation idempotency key** ở provider/ledger, không chỉ outbox message ID. Provider timeout → `UNKNOWN_EFFECT` và reconciliation, không token mới tùy tiện.
7. Ví dụ partial staging crash (không publish), pointer CAS conflict (một winner, loser kiểm lại), outbox redelivery (consumer effect một lần), provider timeout (không double-charge).

### Đáp án E — Hệ thống xác minh đầy đủ

1. Registry nguồn kỳ vọng theo tenant/source/period, manifest state/count/snapshot, expected keys, observed logical projections và decision metadata `verification_id, policy_version, evidence_ref, verdict, approved_by`.
2. Event history theo `(tenant,source,event_id,revision)`; customer current theo `(tenant,canonical_customer_id)` sau matching có kiểm soát; payment operations theo `(tenant,operation_type,operation_id)`.
3. COMPLETE_ZERO phải có manifest COMPLETE expected=0 và output rỗng; MISSING_MANIFEST là required source không có manifest; KEYSET_MISMATCH là missing/extra keys; RELEASE_BLOCKED_UNUSABLE là keyset có thể đủ nhưng có records chưa được phép dùng.
4. Dùng `expected LEFT JOIN observed WHERE observed.key IS NULL` để tìm missing; `observed LEFT JOIN expected WHERE expected.key IS NULL` để tìm extra, join theo **cả tenant/source/period/logical key**.
5. So `amount_minor` và currency theo từng key; tính tổng **theo currency/scope**, đồng thời chứng minh manifest độc lập và không bỏ NULL, extra, duplicate.
6. Ví dụ required source count, complete manifest count, missing manifest count, keyset missing, extra keys, matched/expected coverage, usable/expected coverage, quarantine count, check error count, critical side-effect violations, per-currency control delta, publish-blocked count. Phải ghi **mẫu số và thời điểm**.
7. Stage snapshot bất biến, verify đầy đủ, tạo decision/evidence, **atomic pointer swap**; giữ snapshot trước và audit để rollback có kiểm soát.
8. Áp suppression/erasure hiện hành trước replay và publish, không phục hồi PII từ backups, quản lý tombstones/lineage và thông báo downstream phù hợp.
9. Kiểm: source missing manifest; explicit empty source; count equal but key different; source snapshot mismatch; duplicate retry; new correction revision; stale backfill; checker outage; external double-charge; partial staging crash; pointer CAS race; privacy suppression.

## 29. Checklist trước khi chốt một batch đã nạp bù

### Nguồn kỳ vọng và định danh

- [ ] Có **expected source registry** theo tenant/source/business period, được version hóa.
- [ ] Mọi nguồn bắt buộc có manifest hoặc được báo `MISSING_MANIFEST`; `NOT_EXPECTED` có calendar phê duyệt.
- [ ] Expected_count và expected logical keys có **nguồn độc lập/authoritative**.
- [ ] Grain của event history, current entity và payment operation được phân biệt.
- [ ] Source snapshot/as-of, source contract, canonicalization và policy version được chốt.
- [ ] Đã nhận đủ file/partition/offset ranges theo manifest, checksum/file sizes hợp lệ.

### Nội dung dữ liệu

- [ ] So **missing và extra keys**; không chỉ count.
- [ ] Phát hiện duplicate logical IDs/payload conflicts ở đúng grain.
- [ ] Không ghi đè current revision cao bằng event backfill cũ.
- [ ] Đã so business control totals **theo currency** và per-key khi có nguồn tin cậy.
- [ ] Có evidence cho record `REJECT/QUARANTINE/PENDING/CHECK_ERROR/SUPPRESSED`; không loại khỏi mẫu số tùy ý.
- [ ] Đã phân biệt `keyset coverage` với `usable coverage`; mọi critical gate độc lập score.
- [ ] Không có source/checker trạng thái unknown bị biến thành PASS hoặc “0 lỗi”.

### Tính lũy đẳng và phát hành

- [ ] Rerun giữ **logical event/operation identities**, không dùng processing run ID làm business key.
- [ ] Inbox/current/quarantine/decision/outbox có unique/idempotency và transactional kiểm conflict.
- [ ] Candidate staging snapshot **hoàn tất và bất biến** trước verify.
- [ ] Verification decision đã được owner/approver ghi với evidence và policy.
- [ ] Live pointer được chuyển **atomically**; consumer dùng một snapshot nhất quán.
- [ ] Retry publish/consumer/provider không tạo thêm financial/email side effects.
- [ ] Có khả năng rollback, reconciliation và incident handling.

### Giám sát và quyền dữ liệu

- [ ] Dashboard lưu numerator/denominator/status cho cả source, keyset và usable.
- [ ] Có so sánh before/after theo cùng baseline và giải thích policy/source snapshot drift.
- [ ] Giữ deadline/as-of cũ; late backfill không làm đẹp historical SLA.
- [ ] Quyền erasure/suppression được kiểm trước replay và serving; audit không lộ PII.
- [ ] Có owner/SLA cho missing source, unmatched keys, quarantine, check errors và critical violations.

## Ghi nhớ

- **Rerun/backfill thành công về kỹ thuật không đồng nghĩa batch đã đủ.** Phải có **nguồn kỳ vọng độc lập** và trạng thái manifest của tất cả nguồn bắt buộc.
- **Đầy đủ nguồn**, **đầy đủ tập logical keys**, **đầy đủ bản ghi có thể dùng** và **đúng hạn** là bốn điều khác nhau; cần báo riêng, không trộn bằng một phần trăm.
- **Đếm cùng số dòng chưa chứng minh đủ**: missing và extra có thể bù nhau. So set theo tenant/source/period/key, thêm revision, fingerprint và per-currency totals.
- **Raw retries không làm tăng logical completeness**, correction hợp lệ phải có revision, replay không được nhân side effects. Khi có conflict/`CHECK_ERROR` không được fail-open.
- **Manifest COMPLETE_ZERO khác MISSING_MANIFEST**; số 0 chỉ có ý nghĩa khi nguồn xác nhận tập rỗng. `NO_DATA/PENDING/CHECK_ERROR` không tự là PASS hay 0% lỗi.
- **Keyset 100% vẫn có thể bị chặn phát hành** nếu expected records đang `REJECT/QUARANTINE/SUPPRESSED`, hoặc còn critical/permission/control-total gate chưa đạt.
- **Staging và snapshot phải bất biến, publish atomically** sau verification; partial writes và pointer races không được lộ tới downstream.
- **Backfill muộn có thể khôi phục completeness ở snapshot mới nhưng không thay đổi timeliness tại deadline cũ.** Giữ before/after reports và audit/restatement.
- Trong `DATA_QUALITY`, xác minh đầy đủ phải đi cùng **hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, với SQL/Java, nguồn có thẩm quyền, versioned evidence, khả năng xử lý lỗi và quyết định release rõ ràng.
