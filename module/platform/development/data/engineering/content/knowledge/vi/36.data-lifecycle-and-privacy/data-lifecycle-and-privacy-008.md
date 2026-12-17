# Ghi nhận bằng chứng thực thi chính sách và ngoại lệ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chính sách đã khai báo**, **quyết định áp dụng**, **hành động thực thi** và **bằng chứng đã kiểm chứng kết quả** trong vòng đời dữ liệu.
2. Thiết kế cấu trúc một **evidence record** có khả năng truy vết từ phiên bản chính sách đến pipeline Spark/dbt, snapshot lakehouse và kết quả kiểm tra.
3. Xây dựng quy trình ghi nhận ngoại lệ có phạm vi, lý do, người phê duyệt, biện pháp giảm thiểu, thời hạn và bước đóng ngoại lệ.
4. Đưa việc thu thập bằng chứng vào DataOps: kiểm tra khi chạy job, khi phát hành dữ liệu, khi hết hạn lưu trữ và khi xử lý yêu cầu về quyền riêng tư.
5. Xác định cách bảo vệ nhật ký bằng chứng, kiểm tra tính đầy đủ, đánh giá giới hạn của bằng chứng và vận hành khi chính sách bị vi phạm.

Trong **Data Engineering**, dữ liệu đi từ nguồn, qua hệ thống ingest theo lô/thời gian thực, Spark và dbt, đến các bảng Bronze–Silver–Gold hoặc warehouse phục vụ người dùng. **Chính sách vòng đời và riêng tư** có thể yêu cầu giới hạn mục đích sử dụng, lưu trữ có thời hạn, hạn chế truy cập, che dữ liệu định danh, xử lý yêu cầu xóa hoặc ngừng sử dụng dữ liệu. Đội vận hành không thể chỉ nói rằng “pipeline đã cấu hình đúng”; họ cần chỉ ra **quy tắc nào đã được áp dụng, trên phạm vi nào, khi nào, ai hoặc hệ thống nào thực hiện, kết quả ra sao, và các ngoại lệ còn tồn tại hay không**.

> Các chính sách, mốc thời gian và tên dữ liệu trong bài là **giả định để thực hành thiết kế**. Nghĩa vụ pháp lý về bảo vệ dữ liệu cá nhân, lưu giữ, xóa và căn cứ ngoại lệ phụ thuộc loại dữ liệu, hợp đồng và nơi áp dụng; không dùng các con số minh họa làm thời hạn luật định.

## 1. Vì sao cần bằng chứng, không chỉ cần cấu hình?

Giả sử tổ chức có chính sách: “Bản ghi sự kiện khách hàng thuộc lớp Confidential được giữ tối đa **180 ngày** kể từ `collected_at_utc`, trừ bản ghi có căn cứ lưu giữ hợp lệ và đã được phê duyệt”. Đội dữ liệu thiết lập job dọn dẹp hằng đêm. Điều đó mới chứng minh **có kế hoạch**; chưa chứng minh job thực sự xóa đúng những bản ghi đủ điều kiện.

Để đánh giá mức thực thi, cần ít nhất:

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| **Policy definition** | Cam kết là gì, ở phiên bản nào, áp dụng cho tài sản nào? | `policyId`, phiên bản, phạm vi, chủ sở hữu, ngày hiệu lực, bản policy đã được phê duyệt |
| **Decision** | Đối tượng/bản ghi có thuộc phạm vi phải xử lý không? Có điều kiện loại trừ hợp lệ không? | Số bản ghi đủ điều kiện, snapshot input, quyết định và lý do legal hold |
| **Execution** | Job/cơ chế nào đã chạy và tác động lên đâu? | Run ID, Spark job, statement ID, transaction/snapshot ID, số bản ghi xử lý |
| **Verification** | Kết quả quan sát sau thực thi có đáp ứng chính sách không? | Kiểm tra độc lập trên snapshot đã công bố, số bản ghi còn vi phạm, đối soát downstream |
| **Exception handling** | Vì sao có phần chưa tuân thủ, ai duyệt, đến khi nào và bù đắp thế nào? | Exception ID, phê duyệt, phạm vi, hạn, biện pháp kiểm soát, trạng thái khắc phục |
| **Closure** | Đã hoàn thành mọi nghĩa vụ trong phạm vi hay còn tồn đọng? | Biên bản đối soát, bằng chứng thu hồi, công việc backup/purge còn mở |

**Tín hiệu “job succeeded” không tương đương “policy satisfied”.** Spark có thể hoàn thành nhưng bộ lọc xóa sai ngày; dbt test có thể không chạy; object file cũ vẫn tồn tại trong time travel; bảng Gold có thể đã được xuất sang BI; hoặc job thực thi thành công trên một phân vùng nhưng bỏ sót phân vùng khác.

### 1.1. Sơ đồ chuỗi bằng chứng

~~~mermaid
flowchart LR
    P["Chính sách đã phê duyệt<br/>policy ID + version"] --> S["Xác định phạm vi<br/>asset + snapshot + subject"]
    S --> D["Quyết định<br/>áp dụng / giữ lại / ngoại lệ"]
    D --> E["Thực thi<br/>Spark / dbt / SQL / storage"]
    E --> V["Xác minh độc lập<br/>kiểm tra kết quả"]
    V --> A["Evidence store<br/>audit + liên kết"]
    D --> X["Quy trình ngoại lệ<br/>phê duyệt + hạn"]
    X --> A
    A --> R["Đối soát, giám sát<br/>và báo cáo"]
~~~

Mục tiêu là xây dựng một **chuỗi sự kiện kiểm chứng được**, chứ không nhất thiết gom mọi nội dung vào một log lớn. Một sự kiện kiểm tra có thể liên kết đến kết quả test, metadata snapshot, bảng kiểm toán, ticket và bản phê duyệt được lưu ở nơi phù hợp.

## 2. Xác định chính sách và phạm vi có thể đo lường

Trước khi ghi bằng chứng, phải biến văn bản chính sách thành điều kiện xác định được trên dữ liệu.

| Khái niệm | Cần khai báo | Ví dụ |
| --- | --- | --- |
| **Policy identity** | ID, phiên bản, ngày hiệu lực, chủ sở hữu | `privacy.retention.events.v1` |
| **Scope** | Dataset, môi trường, phân loại, tập chủ thể, mục đích | `lakehouse.prod.bronze.customer_events`, Confidential |
| **Trigger** | Lịch, sự kiện, yêu cầu người dùng hoặc thay đổi phân loại | Job mỗi đêm; yêu cầu xóa; hết hạn quyền |
| **Condition** | Cột ngày, ngưỡng tuổi dữ liệu, timezone, ngoại lệ | Tuổi bản ghi vượt 180 ngày kể từ `collected_at_utc`; không có hold hợp lệ |
| **Expected action** | Xóa, ẩn, giảm quyền, ngừng xuất, đưa vào quarantine | Xóa khỏi snapshot phục vụ truy vấn; xử lý tệp gốc theo vòng đời |
| **Verification** | Phép kiểm tra và tiêu chí đạt | Không còn bản ghi quá hạn đủ điều kiện trong snapshot hiện hành |
| **Residual obligations** | Backup, time travel, export, downstream, thông báo | Theo dõi purge vật lý và các bản sao theo chính sách |
| **Owner / escalation** | Người phụ trách quyết định và sửa lỗi | Data owner, privacy steward, nhóm DataOps |

Không nên thiết kế một trường chung `retention_days = 180` rồi giả định mọi dữ liệu có cùng ngày bắt đầu. Phải xác định **mốc tính tuổi** (thời điểm thu thập, sự kiện, kết thúc hợp đồng hoặc lần tương tác cuối tùy nghiệp vụ), cách tính khi thiếu timestamp và quy tắc giữ lại dữ liệu có căn cứ khác.

Ví dụ chính sách **minh họa**, không phải định dạng được một công cụ tự hiểu:

~~~yaml
policyId: privacy.retention.customer_events
version: "1.0.0"
effectiveFrom: "2026-12-01T00:00:00Z"
owner: privacy-data-steward
scope:
  environment: prod
  asset: lakehouse.prod.bronze.customer_events
  classification: confidential
  purpose: analytics_operational
retention:
  anchorColumn: collected_at_utc
  maximumAgeDays: 180
  missingAnchor: quarantine_and_alert
  exclusions:
    - approved_legal_hold
enforcement:
  schedule: daily
  action: delete_eligible_rows_from_current_snapshot
  failOnVerificationError: true
verification:
  currentSnapshotMustContainEligibleExpiredRows: false
  downstreamImpactCheckRequired: true
  captureInputAndOutputSnapshotIds: true
  evidenceRequired: true
residualCopies:
  checkTimeTravelAndOldFiles: true
  checkBackupsAndExports: true
  trackPhysicalPurgeSeparately: true
~~~

Đây là tuyên bố ý định. Cần nối các trường vào tính năng hiện có của lakehouse, policy engine và scheduler. Nếu việc xóa là chủ đề nhạy cảm, **chính sách phải nêu rõ tính khả thi và nghĩa vụ đối với bản sao, backup và dữ liệu suy dẫn**, không chỉ mô tả thao tác DELETE trên một bảng.

## 3. Evidence record: ghi những trường gì?

Hãy chuẩn hóa sự kiện bằng chứng thành một bản ghi có thể liên kết qua **correlation ID** hoặc **case ID**. Nên dùng định danh ổn định cho policy và asset, tách thời điểm xảy ra sự kiện khỏi thời điểm hệ thống thu nhận.

| Nhóm | Trường gợi ý | Công dụng |
| --- | --- | --- |
| Định danh | `evidenceId`, `eventType`, `schemaVersion` | Không nhập nhằng kiểu bản ghi và hỗ trợ thay đổi cấu trúc |
| Chính sách | `policyId`, `policyVersion`, `policyDigest` | Biết chính xác bản quy tắc nào đã được áp dụng |
| Ngữ cảnh | `caseId`, `requestId`, `runId`, `batchId` | Xâu chuỗi yêu cầu → pipeline → kết quả |
| Tài sản | `assetId`, `environment`, `inputSnapshotId`, `outputSnapshotId` | Đánh giá phạm vi và phiên bản dữ liệu cụ thể |
| Danh tính | `actorType`, `workloadPrincipal`, `approverRef` (khi có) | Truy trách nhiệm; không lưu credential |
| Thời gian | `occurredAtUtc`, `recordedAtUtc`, `effectiveFrom`, `expiresAt` | Đối soát mốc thực thi, ghi nhận trễ và hạn ngoại lệ |
| Quyết định | `decision`, `reasonCode`, `exceptionId` | Vì sao áp dụng, từ chối hoặc trì hoãn |
| Kết quả | `action`, `status`, `eligibleCount`, `affectedCount`, `remainingViolations` | Phân biệt đã chạy, đã tác động và đã kiểm chứng |
| Tham chiếu bằng chứng | `queryId`, `jobArtifactRef`, `verificationRef` | Có thể tái kiểm tra mà không nhét dữ liệu gốc vào audit |
| Tính toàn vẹn | `recordDigest`, `signatureRef` hoặc thông tin lưu bất biến | Phát hiện sửa nội dung trong phạm vi cơ chế bảo vệ |

### 3.1. Phân biệt các loại sự kiện

Một tập sự kiện đơn giản có thể dùng các trạng thái:

| Sự kiện | Khi phát sinh | Ý nghĩa |
| --- | --- | --- |
| `POLICY_EVALUATED` | Đánh giá policy trên scope đã chốt | Đã xác định đối tượng, điều kiện và kết quả quyết định |
| `ACTION_STARTED` | Bắt đầu job/statement thực thi | Chưa được coi là hoàn thành |
| `ACTION_FINISHED` | Engine báo tác vụ đã kết thúc | Kết thúc lệnh; chưa khẳng định mục tiêu nghiệp vụ đạt |
| `VERIFICATION_PASSED` | Phép kiểm tra trên kết quả đã công bố đạt | Có bằng chứng đáp ứng tiêu chí ở phạm vi kiểm tra |
| `VERIFICATION_FAILED` | Còn vi phạm hoặc không thể kiểm chứng | Không được báo tuân thủ |
| `EXCEPTION_REQUESTED` | Có đề nghị ngoại lệ | Chưa được miễn áp dụng |
| `EXCEPTION_APPROVED` | Người đủ thẩm quyền duyệt phạm vi và thời hạn | Chỉ có hiệu lực trong phạm vi ghi rõ |
| `EXCEPTION_EXPIRED` / `EXCEPTION_REVOKED` | Hết hạn hoặc bị thu hồi sớm | Không còn quyền trì hoãn/bỏ qua quy tắc đó |
| `OBLIGATION_CLOSED` | Đã đối soát đủ tất cả nghĩa vụ trong scope | Khép lại yêu cầu, kèm bằng chứng phần việc còn/không còn |

Trạng thái `VERIFICATION_PASSED` cần nói **đã kiểm tra điều gì**. Ví dụ “SELECT ở snapshot mới không còn trả về bản ghi thuộc yêu cầu xóa” chỉ chứng minh đường đọc hiện hành; chưa chứng minh dữ liệu đã biến mất khỏi file lịch sử, object version, cache hoặc backup.

### 3.2. Ví dụ bản ghi bằng chứng

Giả sử job `retention-customer-events` hoàn tất xóa các bản ghi đủ điều kiện trên snapshot hiện hành. Bản ghi JSON **minh họa**:

~~~json
{
  "schemaVersion": "1.0",
  "evidenceId": "ev-20261216-00017",
  "eventType": "VERIFICATION_PASSED",
  "policyId": "privacy.retention.customer_events",
  "policyVersion": "1.0.0",
  "policyDigest": "sha256:example-policy-digest",
  "caseId": "retention-2026-12-16",
  "runId": "spark-run-742",
  "assetId": "lakehouse.prod.bronze.customer_events",
  "environment": "prod",
  "actorType": "workload",
  "workloadPrincipal": "svc:dataops-retention-prod",
  "occurredAtUtc": "2026-12-16T02:15:00Z",
  "recordedAtUtc": "2026-12-16T02:15:02Z",
  "inputSnapshotId": "snapshot-120",
  "outputSnapshotId": "snapshot-121",
  "decision": "enforce_retention",
  "action": "delete_expired_eligible_rows",
  "status": "passed",
  "eligibleCount": 2400,
  "affectedCount": 2400,
  "remainingViolations": 0,
  "verificationRef": "evidence://retention-2026-12-16/check-17",
  "residualCopyStatus": "pending_time_travel_backup_review",
  "recordDigest": "sha256:example-record-digest"
}
~~~

Các chuỗi `example-...` chỉ là **placeholder**, không phải giá trị hash thực. Khi triển khai, digest phải tính trên nội dung được chuẩn hóa và được ràng buộc với cơ chế lưu trữ/xác thực phù hợp. Bản ghi trên **không cho phép kết luận mọi bản sao vật lý đã bị xóa**, vì `residualCopyStatus` còn mở.

**Không ghi PII gốc vào bằng chứng** như email, số điện thoại, ảnh chứng minh thư, toàn bộ câu SQL chứa dữ liệu người dùng, payload message hoặc token xác thực. Khi cần liên kết các hành động cho một chủ thể, dùng mã hồ sơ/pseudonymous reference được kiểm soát quyền; nếu phải dùng phép băm của định danh, băm thường không đủ bảo vệ trước đoán từ điển, nên cân nhắc HMAC với khóa bí mật và chính sách quản lý khóa riêng. Pseudonymous identifier vẫn có thể thuộc phạm vi dữ liệu cần bảo vệ.

## 4. Làm thế nào để bằng chứng đủ đáng tin?

### 4.1. Bốn thuộc tính cần thiết

1. **Tính đầy đủ (completeness):** mọi lần kích hoạt chính sách quan trọng phải có kết quả hoặc sự kiện lỗi/thiếu; không chỉ ghi những lần thành công.
2. **Khả năng truy vết (traceability):** từ một bản ghi có thể lần đến phiên bản policy, workflow, dữ liệu đầu vào/đầu ra, query hoặc job kiểm chứng và người quyết định.
3. **Tính toàn vẹn (integrity):** phát hiện sửa, xóa hoặc chèn sự kiện trái phép bằng quyền ghi hạn chế, append-only/immutable storage, chữ ký hoặc chuỗi hash khi phù hợp.
4. **Khả năng tái đánh giá (reproducibility):** biết dữ liệu/snapshot, code version, tham số ngưỡng và thời điểm đã dùng; có thể kiểm tra lại khi nguồn và snapshot vẫn còn theo chính sách.

**Một hash đơn lẻ không chứng minh log bất biến.** Người có quyền sửa cả bản ghi và hash có thể tạo lại digest. Vì vậy cần chống sửa/xóa ở tầng lưu trữ và phân quyền, tách người quản lý log khỏi người bị giám sát, hoặc xác nhận dấu vết với hệ thống/khóa độc lập. Hash chain và chữ ký giúp phát hiện giả mạo khi **điểm tin cậy** được bảo vệ; chúng không tự bảo đảm mọi sự kiện đều từng được ghi.

### 4.2. Kiến trúc bằng chứng tối thiểu

~~~mermaid
flowchart TB
    P["Policy repository + phiên bản"] --> O["Orchestrator / Policy evaluator"]
    O --> S["Spark / dbt / SQL execution"]
    S --> V["Verification jobs / reconciliation"]
    O --> Q["Evidence event queue"]
    S --> Q
    V --> Q
    A["Approval / exception service"] --> Q
    Q --> N["Kiểm tra schema + chống trùng + thứ tự sự kiện"]
    N --> L["Evidence store: append-only / hạn chế quyền"]
    N --> M["Metrics & cảnh báo"]
    L --> R["Báo cáo kiểm toán / đối soát"]
    M --> R
~~~

Các quy tắc vận hành quan trọng:

- Ghi sự kiện theo **idempotency key** (`runId + policyId + eventType + scope`, có cân nhắc retry) để tránh duplicate khi hệ thống phát lại. Dùng ID duy nhất cho từng lần thử, nhưng nhóm chúng vào cùng một hành động logic.
- Cho phép sự kiện **đến trễ hoặc sai thứ tự**; sử dụng `occurredAtUtc` và `recordedAtUtc` riêng. Không suy diễn `VERIFICATION_PASSED` chỉ vì đã nhận `ACTION_FINISHED`.
- Giám sát **khoảng trống sự kiện**: mỗi policy activation theo lịch phải có quyết định và kết quả, kể cả job không chạy do scheduler lỗi.
- Bảo vệ đường ghi bằng identity riêng; writer không có quyền sửa/xóa lịch sử. Audit reader chỉ có quyền xem những trường phù hợp với vai trò.
- Mã hóa sự kiện khi truyền và lưu; đặt retention riêng cho bằng chứng, giới hạn truy cập vì audit log cũng có thể phản ánh hoạt động cá nhân.
- Có cơ chế backup, phục hồi và đối soát integrity của evidence store. Bằng chứng không tồn tại ở một nơi duy nhất dễ bị xóa cùng dữ liệu nguồn.

**Tách hai loại dữ liệu:** nhật ký trạng thái/đếm tổng hợp có thể giữ để chứng minh vận hành; payload chứa PII trong tài liệu hỗ trợ phải được hạn chế tối đa, có chính sách lưu trữ và quyền riêng của chính nó. Không vì nhu cầu kiểm toán mà mặc định lưu PII vô thời hạn.

## 5. Bằng chứng trong pipeline Spark, dbt và lakehouse

### 5.1. Spark: ghi nhận input, quyết định và output

Khi chạy job retention theo batch, Spark có thể ghi:

- `runId`, code version/commit, các tham số `policyVersion`, cutoff UTC, snapshot hoặc watermark nguồn.
- Số dòng nằm trong phạm vi, số dòng đủ điều kiện, số dòng có hold hợp lệ, số dòng bị tác động và số dòng bị cách ly do thiếu metadata.
- Transaction/snapshot ID sau ghi, trạng thái commit, lỗi và lần retry.
- Kết quả của **verification job** dùng snapshot đã công bố, có phép kiểm tra độc lập với phép lọc của job chính.

Ví dụ SQL mô tả kiểm tra các bản ghi **quá hạn và không có hold hợp lệ**:

~~~sql
-- Pseudocode SQL: thay cú pháp :cutoff_utc và snapshot
-- theo engine; chọn snapshot nhất quán đã được công bố.
SELECT COUNT(*) AS remaining_eligible_expired_rows
FROM lakehouse.prod.bronze.customer_events
WHERE collected_at_utc < :cutoff_utc
  AND approved_hold_active = FALSE;
~~~

Tiêu chí `remaining_eligible_expired_rows = 0` chỉ có nghĩa khi: (1) cutoff đã tính đúng với chính sách; (2) trạng thái hold được đối soát từ nguồn có thẩm quyền; (3) snapshot là phiên bản sau commit; (4) không có bản ghi bị bỏ qua do `collected_at_utc` NULL. Trường NULL cần phép kiểm tra/chính sách cách ly riêng, vì phép so sánh SQL với NULL không trả về TRUE.

**Tránh kiểm chứng vòng tròn:** nếu job xóa và job verify cùng sử dụng một bộ lọc sai, hai job vẫn có thể cùng báo PASS. Nên có kiểm tra độc lập về điều kiện đầu vào và cutoff, kiểm tra phân vùng, đối soát số liệu trước/sau, và bộ ca thử ranh giới ngày/timezone.

### 5.2. dbt: schema, test và artifact

Với mô hình hóa SQL bằng dbt, bằng chứng có thể lấy từ:

| Nguồn | Dữ kiện có ích | Giới hạn |
| --- | --- | --- |
| Model manifest / code version | Quan hệ lineage, mô hình, cấu hình, phiên bản SQL | Chứng minh cấu hình và phiên bản, chưa chứng minh dữ liệu đạt |
| Test results / run artifacts | Test ID, trạng thái pass/fail, số dòng lỗi, thời điểm | Chỉ chứng minh tập điều kiện thực sự chạy trên phạm vi tương ứng |
| Warehouse query history | Query ID, principal, thời gian, kết quả lệnh | Thành công của query không bảo đảm chính sách nghiệp vụ đúng |
| Catalog/metadata | Owner, classification, policy mapping | Có thể cập nhật chậm; cần thời điểm và provenance |

Chẳng hạn chính sách cấm xuất một trường PII sang bảng Gold có thể chuyển thành test schema hoặc kiểm tra danh sách cột của model; nhưng **tên cột đã biến mất không chứng minh dữ liệu không còn nhận dạng được**. Với bảng tổng hợp nhóm quá nhỏ, cần đánh giá riêng nguy cơ tái nhận dạng và các hạn chế phân quyền.

### 5.3. Lakehouse: xóa logic, xóa vật lý và dữ liệu lịch sử

Trong các định dạng bảng có snapshot/time travel như Delta Lake hoặc Apache Iceberg, thao tác `DELETE` có thể khiến dòng **không còn xuất hiện trong snapshot hiện hành**, trong khi file cũ, delete file, object version hoặc snapshot lịch sử vẫn còn cho đến khi quá trình bảo trì và retention cho phép thu gom.

Do đó, chia bằng chứng thành những cột mốc độc lập:

| Cột mốc | Có thể chứng minh | Chưa chứng minh |
| --- | --- | --- |
| **Active-view deletion** | Truy vấn thông thường trên snapshot hiện hành không trả dòng cần xóa | File cũ và bản sao đã biến mất |
| **Snapshot/history expiration** | Snapshot cũ không còn được giữ hoặc truy cập theo cơ chế đã kiểm tra | Mọi object storage version/backup ở nơi khác đều biến mất |
| **Physical file cleanup** | Job compaction/retention/vacuum và kiểm tra object liên quan hoàn thành | Các bản xuất ngoài nền tảng đã được xóa |
| **Backup/export reconciliation** | Backup/export được xóa, hết hạn hoặc đưa vào kiểm soát cách ly theo policy | Không còn bản sao chưa được kiểm kê |

Lịch sử và cơ chế dọn file có phụ thuộc phiên bản engine, chính sách time travel, object versioning, replication và retention lock. Không tự rút ngắn thời gian bảo vệ snapshot/backup hoặc chạy thao tác xóa file để “đạt KPI” khi việc đó phá khả năng phục hồi hoặc vi phạm yêu cầu lưu giữ. Phải có thiết kế phối hợp giữa **privacy requirement**, **retention**, **recovery** và **legal hold**.

### 5.4. Chỉ đánh dấu hoàn thành ở đúng phạm vi

Không gom `jobSucceeded: true`, `rowsDeleted: 100` và `requestCompleted: true` thành một cờ. Phải có các trạng thái:

- **ACTIVE_PATH_VERIFIED:** đường truy vấn hiện hành đã xác minh theo yêu cầu.
- **DOWNSTREAM_PENDING:** đang xử lý các bảng suy dẫn, materialized view, xuất BI hoặc cache thuộc phạm vi.
- **HISTORY_OR_BACKUP_PENDING:** có nghĩa vụ còn chờ theo lịch xóa hoặc kiểm soát bản sao.
- **EXCEPTION_ACTIVE:** một phần nghĩa vụ được tạm hoãn có phê duyệt; kèm giới hạn và ngày hết hạn.
- **CLOSED:** được phép đóng theo tiêu chí policy/case đã phê duyệt, kèm bằng chứng rõ từng phần việc.

Nếu chính sách cho phép đóng yêu cầu trong khi bản backup chưa thể purge ngay, phải ghi **trạng thái và căn cứ của nghĩa vụ backup đang được kiểm soát**, không diễn đạt gây hiểu nhầm rằng đã xóa vật lý mọi bản sao.

## 6. Quy trình quản lý ngoại lệ

**Ngoại lệ (exception/waiver)** là quyết định có thẩm quyền cho phép lệch khỏi một quy tắc cụ thể, trong một phạm vi và thời hạn xác định, với điều kiện bù đắp được chấp nhận. Ngoại lệ **không phải** tên gọi mới cho một lỗi chưa được duyệt. Nếu đang vi phạm mà chưa có phê duyệt, phải ghi nhận **violation/incident** và xử lý theo quy trình sự cố.

### 6.1. Thông tin tối thiểu của một ngoại lệ

| Trường | Ví dụ và yêu cầu |
| --- | --- |
| `exceptionId` và `policyRef` | Định danh duy nhất; gắn phiên bản chính sách cụ thể |
| `requester`, `owner`, `approver` | Tách người yêu cầu và người phê duyệt theo quy định |
| `scope` | Dataset, môi trường, partition/chủ thể, trường, hành động; càng hẹp càng tốt |
| `businessReason` | Lý do nghiệp vụ và vì sao chưa thể áp dụng quy tắc thông thường |
| `riskAssessment` | Dữ liệu nào bị ảnh hưởng, mức rủi ro, người chịu trách nhiệm chấp nhận rủi ro |
| `compensatingControls` | Giới hạn truy cập, mã hóa, masking, cách ly, giám sát bổ sung |
| `effectiveFrom`, `expiresAt` | Thời điểm hiệu lực và hết hạn; không mặc định vô thời hạn |
| `approvalEvidenceRef` | Bằng chứng quyết định và phiên bản chính sách tại thời điểm duyệt |
| `reviewSchedule`, `remediationPlan` | Mốc đánh giá lại và kế hoạch đưa về trạng thái tuân thủ |
| `closureEvidenceRef` | Bằng chứng xóa ngoại lệ/thu hồi quyền/chạy lại kiểm tra |

### 6.2. Máy trạng thái ngoại lệ

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> RISK_REVIEW
    RISK_REVIEW --> APPROVED
    RISK_REVIEW --> REJECTED
    APPROVED --> ACTIVE: Trong thời gian hiệu lực
    ACTIVE --> REMEDIATION: Đã xử lý nguyên nhân
    REMEDIATION --> CLOSED: Kiểm chứng đạt
    ACTIVE --> EXPIRED: Hết hạn
    ACTIVE --> REVOKED: Thu hồi sớm
    EXPIRED --> REMEDIATION
    REVOKED --> REMEDIATION
    REJECTED --> [*]
    CLOSED --> [*]
~~~

Một ngoại lệ quá hạn phải xuất hiện trong hàng đợi xử lý và cảnh báo, không được tự gia hạn chỉ vì job chưa sửa xong. Nếu cần gia hạn, tạo **quyết định mới** dựa trên đánh giá rủi ro mới; không sửa lùi ngày phê duyệt. Trường hợp bắt buộc ngừng xử lý dữ liệu hoặc thu hồi quyền ngay, việc hết hạn phải kích hoạt enforcement tương ứng.

### 6.3. Ví dụ ngoại lệ có thời hạn

Giả sử nguồn `legacy-crm` chưa thể cung cấp thời điểm `collected_at_utc` cho **một partition** trong bảng Bronze. Đây là dữ liệu Confidential, không thể tự suy thời điểm thu thập. Data steward đề nghị cách ly partition đó trong 7 ngày để đối soát, thay vì đưa vào dòng xử lý retention thông thường.

~~~yaml
exceptionId: ex-20261216-004
policyRef:
  id: privacy.retention.customer_events
  version: "1.0.0"
scope:
  asset: lakehouse.prod.bronze.customer_events
  partition: source=legacy-crm/batch=2026-12-15
  allowedDeviation: temporary_quarantine_missing_collected_at
requester: data-ingestion-owner
approver: privacy-data-steward
reason: missing_trusted_collection_timestamp
risk: retention_eligibility_cannot_be_determined
controls:
  - deny_analytics_access_to_quarantined_partition
  - encrypt_and_limit_operator_access
  - monitor_daily_and_alert_on_expiry
effectiveFrom: "2026-12-16T03:00:00Z"
expiresAt: "2026-12-23T03:00:00Z"
remediation:
  owner: legacy-crm-data-team
  action: reconcile_collection_time_or_delete_unsupported_records
  verifyWithPolicyVersion: "1.0.0"
status: active
approvalEvidenceRef: "evidence://exceptions/ex-20261216-004/approval"
~~~

Đây là **ví dụ quản trị nội bộ**, không phải miễn trừ tự động được pháp luật cho phép. Nếu yêu cầu bắt buộc phải xóa mà không có căn cứ giữ lại, “quarantine 7 ngày” có thể không hợp lệ; nhóm chịu trách nhiệm riêng tư phải đánh giá và quyết định hành động an toàn hơn. Không dùng ngoại lệ để cấp quyền rộng hơn trong lúc chưa xác minh dữ liệu.

### 6.4. Legal hold và break-glass là trường hợp riêng

- **Legal hold/retention hold:** có thể là nghĩa vụ phải giữ dữ liệu phục vụ tranh chấp/kiểm tra. Nó cần căn cứ, phạm vi, chủ sở hữu, ngày đánh giá lại và cơ chế thả hold. Không áp dụng một cờ `hold=true` vô thời hạn cho toàn bộ lakehouse mà thiếu bằng chứng.
- **Break-glass access:** truy cập khẩn cấp được kiểm soát riêng, xác thực mạnh, quyền ngắn hạn, ghi audit tức thời, cảnh báo người có thẩm quyền và đánh giá sau sử dụng. Không dùng để bỏ qua logging hoặc vượt quy định bắt buộc.
- **Sự cố chưa được duyệt:** nếu pipeline đã phát hành dữ liệu sai policy, đó là vi phạm cần xử lý; không thể tạo ngoại lệ lùi ngày để coi quá khứ đã tuân thủ.

## 7. Ví dụ xuyên suốt: yêu cầu xóa dữ liệu một khách hàng

### 7.1. Bối cảnh và giả định

Ngày **16/12/2026, 09:00 (Asia/Ho_Chi_Minh)**, hệ thống nhận yêu cầu giả định `REQ-2048` về việc xóa dữ liệu của một khách hàng. Tổ chức đặt **mục tiêu nội bộ 72 giờ** để xử lý đường dữ liệu đang phục vụ; các bản sao backup/time travel có vòng đời và quy trình kiểm soát riêng. Yêu cầu chỉ được thực thi sau khi kiểm tra danh tính, phạm vi và căn cứ áp dụng; giả sử lần này không có hold hoặc nghĩa vụ lưu giữ xung đột.

Các tài sản trong scope:

| Tài sản | Dữ liệu | Hành động dự kiến |
| --- | --- | --- |
| `bronze.customer_events` | Event gốc gắn với chủ thể | Xóa/loại khỏi snapshot hiện hành; lập lịch purge file lịch sử |
| `silver.customer_profiles` | Hồ sơ và thuộc tính đã chuẩn hóa | Xóa bản ghi hiện hành; kiểm tra materialized view |
| `gold.customer_segments` | Phân nhóm ở mức từng khách hàng | Xóa dòng và cập nhật tập phân nhóm |
| Export BI thuộc phạm vi | File xuất có nhận dạng chủ thể | Thu hồi hoặc xóa bản sao có thể truy cập theo khả năng quản trị |
| Backup và snapshot cũ | Bản sao có thể chứa dữ liệu cũ | Theo dõi hạn lưu, hạn chế restore không kiểm soát và nghĩa vụ purge |

Các bảng Gold **tổng hợp thực sự không thể nhận dạng một cá nhân** cần được đánh giá riêng để xác định phạm vi xử lý; không tự giả định mọi bảng tổng hợp đều phải xóa hoặc mọi bảng tổng hợp đều an toàn.

### 7.2. Trình tự và bằng chứng mong đợi

~~~mermaid
sequenceDiagram
    participant U as Privacy request service
    participant G as Policy / Governance
    participant O as Orchestrator
    participant D as Lakehouse / Spark / dbt
    participant V as Verification job
    participant E as Evidence store
    U->>G: REQ-2048 + identity verified
    G->>E: POLICY_EVALUATED + scope + hold decision
    G->>O: Thực thi yêu cầu đã được cho phép
    O->>E: ACTION_STARTED + run ID
    O->>D: Xóa/điều chỉnh các snapshot hiện hành
    D->>E: ACTION_FINISHED + transaction IDs
    O->>V: Kiểm tra trên output snapshots + exports
    V->>E: VERIFICATION_PASSED/FAILED theo asset
    O->>E: Nghĩa vụ backup/time-travel còn tồn
    E-->>U: Trạng thái hồ sơ và các phần chưa hoàn thành
~~~

Nhóm dữ liệu cần lưu:

1. **Tiếp nhận:** case ID, thời điểm, phạm vi, kết quả kiểm tra danh tính ở hệ thống phù hợp; không đưa giấy tờ định danh vào audit của pipeline.
2. **Đánh giá:** policy version, quyết định áp dụng, trạng thái hold và danh sách asset theo lineage tại thời điểm xử lý.
3. **Thực thi:** Spark/SQL job ID, input/output snapshot, số dòng tác động, trạng thái commit của từng dataset và kết quả xử lý export.
4. **Kiểm tra:** bộ test trên **snapshot mới**, số dòng khớp chủ thể còn lại trong đường truy vấn, kết quả xác minh export/caching và các câu lệnh/đầu ra được bảo vệ.
5. **Các nghĩa vụ còn mở:** time travel, file rác, versioned object, backup/restore; người phụ trách và mốc kiểm tra tiếp theo.
6. **Đóng hoặc tiếp tục xử lý:** tình trạng từng asset và căn cứ đóng hồ sơ, thông báo thích hợp cho người yêu cầu theo policy.

Ví dụ kiểm chứng trên bảng Silver (cú pháp tham số tùy SQL engine):

~~~sql
-- Không ghi giá trị subject_ref vào log dạng plaintext.
-- Truy vấn snapshot hiện hành đã commit và gắn query ID vào evidence.
SELECT COUNT(*) AS remaining_rows
FROM lakehouse.prod.silver.customer_profiles
WHERE subject_ref = :subject_ref;
~~~

`remaining_rows = 0` là bằng chứng **một phần**: cần lặp với các tài sản trong scope, kiểm tra cửa sổ dữ liệu đang ingest (tránh bản ghi cũ tái xuất hiện), và xem xét copy/cache cùng bản sao lịch sử. Nếu job mới xử lý 2/3 bảng, không đánh dấu toàn bộ yêu cầu đã hoàn thành.

### 7.3. Tình huống khó: đang xóa thì có dữ liệu đến muộn

Giả sử sự kiện từ `legacy-crm` về cùng khách hàng xuất hiện trên Kafka **sau khi** job xóa đã chạy. Nếu ingest vẫn cho phép ghi nó vào Bronze, snapshot hiện hành lại có dữ liệu cần xóa. Cần thiết kế một **suppression/deletion marker** hoặc quy tắc chặn/tái xử lý thích hợp ở ingestion, có phạm vi, thời hạn và căn cứ rõ ràng. Marker là dữ liệu nhạy cảm dạng tham chiếu, phải được bảo vệ, không chứa PII gốc không cần thiết.

Vì vậy, bằng chứng cuối cần bao gồm **kết quả kiểm tra sau khoảng thời gian tái nhập có nguy cơ** hoặc kiểm tra liên tục, không chỉ một SELECT ngay sau lệnh DELETE.

### 7.4. Không bỏ sót trường hợp chỉ xóa logic

Nếu sau 72 giờ tất cả bảng hiện hành và BI export đã được kiểm chứng nhưng backup còn trong lịch retention 30 ngày, trạng thái hợp lý là **ACTIVE_PATH_VERIFIED + BACKUP_PENDING**. Không tuyên bố “đã xóa khỏi tất cả nơi lưu” khi chưa có bằng chứng vật lý. Nếu policy có cơ chế đóng yêu cầu trước khi backup hết hạn, cần nêu chính xác biện pháp bảo vệ bản backup và nghĩa vụ còn tiếp tục.

## 8. Bảo vệ bằng chứng như một loại dữ liệu có rủi ro

Audit/evidence không phải vùng có thể giữ mọi thông tin mãi mãi. Nó có thể tiết lộ việc một người yêu cầu xóa dữ liệu, thời điểm truy cập, nhóm có quyền và các hoạt động nội bộ.

### 8.1. Biện pháp bắt buộc trong thiết kế

- **Data minimization:** chỉ lưu ID tham chiếu, aggregate counts, policy digest và liên kết artifact; hạn chế payload dữ liệu cá nhân.
- **Encryption at rest/in transit:** áp dụng TLS cho event ingestion và encryption cho evidence store, backup, dead-letter queue.
- **Least privilege và separation of duties:** pipeline được append sự kiện; auditor được đọc phù hợp; người quản lý pipeline không mặc định có quyền sửa lịch sử.
- **Tamper evidence:** object lock/immutable retention, chữ ký hoặc chuỗi hash nếu khả thi, xác thực dấu thời gian, kiểm tra integrity định kỳ.
- **Privacy-aware retention:** định thời hạn giữ audit theo loại sự kiện, nghĩa vụ nghiệp vụ và căn cứ phù hợp; xóa theo lịch khi không cần nữa.
- **Subject request handling:** chính evidence có thể thuộc phạm vi yêu cầu về quyền riêng tư; phải có cách đánh giá nghĩa vụ giữ lại và giới hạn tiết lộ.
- **Resilience:** ghi nhận lỗi khi evidence queue/collector ngừng hoạt động; không tự coi job đã tuân thủ chỉ vì không có log lỗi.

### 8.2. Mô hình phân quyền tham khảo

| Vai trò | Quyền | Giới hạn |
| --- | --- | --- |
| Spark/dbt workload | Gửi sự kiện với workload identity, tham chiếu run ID | Không sửa/xóa sự kiện lịch sử |
| Policy evaluator | Ghi quyết định policy và exception ID liên quan | Không tự phê duyệt ngoại lệ thay owner |
| Exception approver | Duyệt phạm vi được giao, ghi lý do | Không sửa bằng chứng thực thi |
| DataOps operator | Xem trạng thái, retry job và xử lý incident | Không backdate trạng thái PASS |
| Auditor/privacy steward | Xem bằng chứng cần thiết để đánh giá | Không mặc định xem toàn bộ PII gốc |
| Evidence administrator | Quản lý hạ tầng lưu trữ và retention có kiểm soát | Không có quyền lặng lẽ xóa/sửa bản ghi đã niêm phong |

Các quyền này cần được thực thi ở IAM, policy engine, hệ thống lưu trữ và nền tảng theo dõi; một bảng phân quyền trong tài liệu không tự tạo cơ chế kỹ thuật.

## 9. Chỉ số vận hành, cảnh báo và quality gate

Các chỉ số nên báo cả **việc chưa có bằng chứng** và **bằng chứng thất bại**:

| Chỉ số | Cách hiểu | Hành động khi bất thường |
| --- | --- | --- |
| **Policy-evidence coverage** | Tỷ lệ lượt chạy/chính sách cần kiểm soát có đầy đủ chuỗi decision–execution–verification | Tìm scheduler/job/collector bị mất tín hiệu |
| **Verification pass rate** | Số scope đã kiểm tra đạt / số scope được kiểm tra | Khoanh vùng vi phạm thực tế |
| **Missing evidence count** | Trường hợp expected nhưng không có evidence hoặc artifact | Coi là trạng thái UNKNOWN, điều tra trước khi kết luận |
| **Overdue exception count** | Ngoại lệ quá hạn chưa được đóng/thu hồi | Cảnh báo owner và kích hoạt bước thu hồi/remediation |
| **Mean time to remediate** | Thời gian từ khi phát hiện đến khi xác minh khắc phục | Phát hiện tồn đọng và điểm nghẽn |
| **Deletion/retention backlog** | Số asset/snapshot/backup còn chờ xử lý theo lịch | Theo dõi nghĩa vụ còn mở |
| **Evidence integrity failure** | Hash/chữ ký/quyền lưu trữ không đạt kiểm tra | Báo sự cố kiểm toán và hạn chế thay đổi liên quan |
| **Unauthorized exception** | Có hành vi lệch policy nhưng thiếu phê duyệt hợp lệ | Xử lý như violation, không báo tuân thủ |

Ví dụ: trong một đợt kiểm tra có **12 tài sản** phải tạo evidence; **10** tài sản có đầy đủ decision, action và verification, **2** tài sản chỉ có `ACTION_FINISHED` mà thiếu verification. Tỷ lệ evidence coverage đầy đủ là:

\[
\frac{10}{12}\times 100\% \approx 83{,}33\%.
\]

Không thể tuyên bố đạt 100% chỉ vì 12/12 job đều báo “success”. Hai tài sản thiếu verification phải ở trạng thái **UNKNOWN/PENDING**, dù chưa phát hiện vi phạm thực tế.

### 9.1. Cổng phát hành dữ liệu

Với một tập dữ liệu nhạy cảm, có thể định nghĩa logic DataOps:

~~~text
candidate_snapshot = kết quả sau chạy pipeline
expected_controls = các chính sách áp dụng theo asset và thời điểm

for mỗi control bắt buộc:
    kiểm tra quyết định, action, và bằng chứng verification
    nếu không có evidence hoặc verification lỗi:
        đánh dấu UNKNOWN/FAILED, chặn phát hành và cảnh báo
    nếu có exception:
        xác thực approver, scope, thời gian hiệu lực và compensating controls
        chỉ áp dụng đúng phần policy cho phép ngoại lệ

chỉ publish candidate_snapshot nếu mọi quality gate bắt buộc đạt
ghi lại snapshot ID, policy version và quyết định của release gate
~~~

Việc **fail closed** cần áp dụng theo rủi ro và kiến trúc: nếu kiểm tra quan trọng thất bại thì chặn snapshot mới. Trong trường hợp snapshot cũ vẫn được phục vụ, phải kiểm soát độ cũ và thông báo rõ cho consumer; không thay dữ liệu chưa được kiểm chứng vào đường phân tích chỉ để tránh ngắt dịch vụ.

## 10. Bộ tình huống kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Job Spark thành công nhưng không phát `VERIFICATION_PASSED` | Status UNKNOWN/PENDING, có cảnh báo; không tự động kết luận đạt |
| Xóa ở bảng Silver nhưng bảng Gold còn bản ghi cá nhân | Case vẫn mở và có evidence về downstream tồn đọng |
| Dữ liệu đến muộn tái nhập sau lệnh xóa | Cơ chế chặn/tái xử lý phát hiện, có sự kiện và kiểm chứng mới |
| Timestamp retention bị NULL | Bản ghi được cách ly/đánh dấu cần xử lý; không “qua” điều kiện SQL do NULL |
| Một partition có legal hold hợp lệ | Có bản ghi căn cứ, scope và hạn đánh giá; không xóa nhầm hoặc ẩn lý do giữ lại |
| Ngoại lệ chưa được duyệt nhưng pipeline bỏ qua policy | Violation/incident, không chuyển thành ngoại lệ hợp lệ |
| Ngoại lệ hết hạn khi chưa khắc phục | Cảnh báo, thu hồi waiver và xử lý theo enforcement/incident |
| Collector nhận cùng sự kiện ba lần | Có đối soát idempotency, không nhân ba số liệu thực thi |
| Sự kiện đến sai thứ tự hoặc trễ 10 phút | Có hai timestamp, trạng thái cuối phản ánh đúng quan hệ nguyên nhân–kết quả |
| Người vận hành sửa/xóa evidence đã ghi | Hệ thống từ chối hoặc phát hiện qua quyền/immutable store/signature kiểm chứng |
| Snapshot hiện hành đạt nhưng time travel vẫn truy được dữ liệu | Tách mốc active-path khỏi lịch sử và purge; không tuyên bố xóa vật lý |
| Backup chưa đến thời hạn loại bỏ | Nghĩa vụ có owner, retention và giới hạn restore; trạng thái còn rõ ràng |
| Evidence log chứa email khách hàng | Bị phát hiện vi phạm minimization; kiểm soát quyền và xử lý dữ liệu audit theo policy |
| Một ngoại lệ được gia hạn không có quyết định mới | Báo vi phạm workflow; không tự cộng thời hạn |

## 11. Bài tập thực hành và tự đối chiếu

### Đề bài

Một nhóm Data Engineering vận hành các bảng Bronze, Silver, Gold trong lakehouse, chạy Spark theo lô, dbt cho model SQL và orchestrator hằng ngày. Nhóm đưa ra hai chính sách **giả định nội bộ**:

- `P-RET-01`: sự kiện `bronze.customer_events` được giữ tối đa **180 ngày tính từ `collected_at_utc`**, trừ trường hợp có hold hợp lệ; dữ liệu quá hạn không được xuất hiện trong snapshot hiện hành sau đợt dọn.
- `P-DEL-02`: khi có yêu cầu xóa đã được xác thực và chấp thuận, đội vận hành có mục tiêu **72 giờ** để xác minh các đường dữ liệu đang phục vụ; nghĩa vụ purge lịch sử/backup theo lịch riêng có bằng chứng.

Trong ngày 16/12/2026, job Spark retention có `runId = R-900`. Đầu vào có 50.000 dòng, trong đó 600 dòng đủ điều kiện hết hạn, 40 dòng đang có hold hợp lệ và 10 dòng thiếu `collected_at_utc`. Job báo success, output snapshot mới không còn 600 dòng đủ điều kiện; 40 dòng hold được giữ, 10 dòng thiếu timestamp được cách ly. Tuy nhiên job kiểm chứng downstream cho `silver.customer_profiles` bị timeout.

Một operator đề nghị bỏ qua kiểm chứng Silver trong **14 ngày** để kịp phát hành Gold. Người đề nghị chưa có quyết định phê duyệt. Ngoài ra, có một yêu cầu xóa `REQ-2048` được nhận lúc **09:00 ngày 16/12/2026 giờ Việt Nam** và đã hoàn tất kiểm chứng trên ba bảng hiện hành, nhưng backup vẫn nằm trong cửa sổ lưu trữ theo chính sách.

Hãy thực hiện:

1. Liệt kê **ít nhất tám trường** nên ghi trong một `VERIFICATION_PASSED` cho bảng Bronze và các tham chiếu cần có để truy được nguồn kiểm chứng.
2. Xác định bằng chứng còn thiếu cho lần chạy `R-900`. Có thể ghi “toàn pipeline tuân thủ” ngay không? Vì sao?
3. Thiết kế bản yêu cầu ngoại lệ 14 ngày: scope, lý do, approver, giảm thiểu rủi ro, hạn, cách thu hồi và điều kiện đóng. Phân biệt bản nháp đề xuất với ngoại lệ đã có hiệu lực.
4. Tính hạn mục tiêu 72 giờ của `REQ-2048` theo múi giờ Việt Nam. Có thể tuyên bố đã xóa vật lý mọi bản sao khi backup còn lưu không?
5. Chọn ba chỉ số giám sát và hai phép kiểm thử phát hiện log/evidence không đáng tin.

### Gợi ý tự đối chiếu

- Evidence Bronze nên có `evidenceId`, `eventType`, `policyId/version`, `runId`, `assetId`, `input/outputSnapshotId`, `occurredAtUtc`, kết quả eligible/affected/remaining, `verificationRef`, `recordDigest` và danh tính workload; không chứa payload PII.
- Trên Bronze có thể chứng minh **600 dòng đủ điều kiện** đã biến mất khỏi snapshot mới, **40 dòng hold** có căn cứ và **10 dòng thiếu timestamp** đã cách ly. Nhưng Silver timeout nên kết quả toàn tuyến là **UNKNOWN/PENDING**, không phải PASS; cần retry kiểm chứng và đối soát downstream.
- Yêu cầu miễn kiểm chứng phải gắn rõ bảng, policy, thời gian, owner, phê duyệt và compensating controls, ví dụ cách ly dữ liệu chưa kiểm chứng khỏi Gold. Khi chưa được duyệt thì chưa có hiệu lực; nếu kiểm chứng bắt buộc theo quy định áp dụng, không được miễn chỉ vì chậm tiến độ.
- Từ 09:00 ngày **16/12/2026** cộng 72 giờ đến **09:00 ngày 19/12/2026** theo Asia/Ho_Chi_Minh. Ba bảng hiện hành được kiểm chứng chỉ chứng minh active-path; backup còn retention nên không được nói đã xóa vật lý toàn bộ.
- Các chỉ số có thể là evidence coverage, missing verification count, overdue exception count, downstream backlog. Thử nghiệm nên gồm: giả lập collector mất sự kiện để xem hệ thống phát hiện `UNKNOWN`; thử ghi sửa/xóa evidence để xác nhận cơ chế chống sửa và cảnh báo.

## 12. Tự kiểm tra trước khi đưa vào vận hành

Một thiết kế ghi nhận bằng chứng và ngoại lệ cần trả lời rõ:

1. Chính sách có **ID, phiên bản, phạm vi và tiêu chí kiểm tra** cụ thể chưa?
2. Mọi kích hoạt theo lịch/sự kiện đều sinh kết quả **kể cả khi thất bại hoặc thiếu dữ liệu**?
3. Evidence có liên kết tới **job, code version, snapshot, người/identity, thời điểm và kết quả verification**?
4. Có phân biệt **đã chạy lệnh**, **đã xác minh đường đọc hiện hành** và **đã xử lý các bản sao lịch sử/backup**?
5. Có cách phát hiện **thiếu log, sửa log, trùng event và sự kiện đến sai thứ tự**?
6. Ngoại lệ có **người duyệt độc lập, phạm vi tối thiểu, ngày hết hạn và hành động khắc phục**?
7. Bằng chứng và hồ sơ ngoại lệ có được **mã hóa, phân quyền và giảm tối đa thông tin nhạy cảm**?
8. Khi verification không đạt, DataOps có biết **chặn phát hành, cảnh báo, khôi phục và tái kiểm tra**?

**Kết luận:** Chính sách vòng đời và quyền riêng tư chỉ có thể được kiểm chứng khi mỗi quyết định và thao tác trên dữ liệu để lại dấu vết đúng phạm vi, liên kết được với bản quy tắc đã phê duyệt, và có kiểm tra kết quả độc lập. Ngoại lệ phải được giới hạn, theo dõi và đóng bằng bằng chứng khắc phục. Trong lakehouse, thực hành này cần kết nối Spark, dbt, orchestration, metadata/lineage, lưu trữ lịch sử, backup và cơ chế DataOps để tránh khoảng trống giữa “đã cấu hình”, “đã chạy” và “đã thực sự tuân thủ”.
