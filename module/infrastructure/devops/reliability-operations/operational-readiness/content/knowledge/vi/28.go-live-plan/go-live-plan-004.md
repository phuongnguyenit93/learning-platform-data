# Chuẩn bị chuyển lưu lượng, nạp dữ liệu và kiểm tra sau từng bước

Đưa một dịch vụ vào production là một chuỗi thay đổi có thứ tự. Nhóm có thể triển khai artifact thành công nhưng vẫn gây gián đoạn khi chuyển traffic, nạp dữ liệu ban đầu, chạy backfill hoặc bật consumer. Một bước migration có thể làm phiên bản cũ không còn đọc được schema; traffic có thể chuyển nhanh hơn capacity của database; dữ liệu đã nạp có thể thiếu hoặc trùng; dashboard có thể xanh trong khi workflow nghiệp vụ chưa hoàn tất. Vì vậy, kế hoạch go-live cần chia quá trình thành các bước nhỏ, có điều kiện vào, kiểm tra sau bước, người chịu trách nhiệm và tiêu chí dừng rõ ràng.

**Chuẩn bị chuyển lưu lượng, nạp dữ liệu và kiểm tra sau từng bước** là việc thiết kế trình tự đưa workload và dữ liệu sang phiên bản/môi trường production mới, kiểm soát lượng traffic và tốc độ thay đổi, rồi xác minh kết quả trước khi tiếp tục. Kế hoạch phải làm rõ thứ tự deploy, schema/config change, data load/backfill, enable worker, traffic shift, business validation và mở rộng rollout. Mỗi bước cần có expected result, evidence, guardrail, owner và phương án xử lý nếu kết quả không đạt.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, go-live là thời điểm các năng lực đã chuẩn bị được đưa vào vận hành thật. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; do đó kế hoạch go-live phải gắn với service owner, on-call, dependency, capacity, data correctness, alerting, rollback/recovery và quyết định chấp nhận rủi ro. Operational Readiness Review (ORR) cần xác nhận trình tự triển khai có thể thực hiện, đo lường, dừng và tiếp tục một cách có kiểm soát.

## 1. Mục tiêu của kế hoạch go-live

Một kế hoạch go-live tốt cần đạt các mục tiêu:

- Chuyển workload sang phiên bản mới theo tốc độ phù hợp với capacity và mức rủi ro.
- Nạp hoặc đồng bộ dữ liệu đầy đủ, đúng thứ tự và có thể đối soát.
- Duy trì khả năng tương thích giữa các phiên bản ứng dụng trong giai đoạn chuyển tiếp.
- Phát hiện sớm regression qua SLI, technical metrics và business checks.
- Giới hạn blast radius bằng cohort, canary, region hoặc traffic percentage.
- Xác định điểm có thể pause, abort, rollback hoặc roll-forward.
- Biết khi nào dữ liệu đã vượt qua điểm không thể rollback đơn giản.
- Đảm bảo on-call và stakeholder có thông tin, quyền và runbook cần thiết.
- Lưu evidence cho từng gate để quyết định tiếp tục dựa trên kết quả thực tế.

Go-live không chỉ là thời điểm bật DNS hoặc mở feature flag. Nó có thể kéo dài qua nhiều giờ/ngày khi dữ liệu cần backfill, traffic tăng dần, queue drain hoặc các tenant được chuyển theo đợt.

### 1.1. Phân biệt deploy, cutover và go-live

| Hoạt động | Ý nghĩa | Ví dụ |
|---|---|---|
| Deploy | Đưa artifact/config vào môi trường đích | Cài version mới nhưng chưa nhận production traffic |
| Data migration/load | Chuẩn bị dữ liệu cho phiên bản hoặc hệ thống mới | Copy snapshot, backfill hoặc reconcile |
| Traffic shift | Thay đổi tỷ lệ request/workload tới phiên bản hoặc site mới | Canary 1%, sau đó 5%, 25%, 50%, 100% |
| Cutover | Chuyển một workload hoặc nguồn authority sang đích mới | Chuyển writer hoặc tenant sang database mới |
| Go-live | Bắt đầu vận hành capability trong phạm vi production đã duyệt | Mở feature cho tenant đầu tiên và trực theo dõi |
| Stabilization | Theo dõi sau go-live cho đến khi đạt tiêu chí ổn định | Kiểm tra SLI, backlog, data correctness và support load |

Các hoạt động có thể diễn ra đan xen, nhưng kế hoạch cần nêu rõ điều kiện của từng hoạt động. Deploy thành công không đồng nghĩa cutover hoặc go-live đã hoàn tất.

## 2. Xác định scope và chiến lược chuyển đổi

Trước khi chọn cách chuyển traffic, xác định chính xác đối tượng sẽ được chuyển.

### 2.1. Các chiều scope

- Service, API, worker, scheduled job hoặc data pipeline.
- Environment và production region/zone.
- Tenant, customer segment hoặc account cohort.
- Operation/endpoint và critical user journey.
- Version hiện tại và version đích.
- Data store, schema, partition, object prefix hoặc message topic.
- Traffic type: read, write, async event, batch và admin operation.
- External dependency và vendor integration.

Không dùng một tỷ lệ traffic chung cho tất cả operation nếu các luồng có rủi ro khác nhau. Có thể chuyển read traffic trước, giữ write path cũ cho đến khi data consistency được xác minh, hoặc chuyển từng tenant có giới hạn.

### 2.2. Chọn chiến lược

| Chiến lược | Cách hoạt động | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| Big-bang cutover | Chuyển toàn bộ traffic tại một thời điểm | Hệ thống nhỏ, downtime được chấp nhận và rollback đơn giản | Blast radius lớn, ít cơ hội quan sát theo cohort |
| Canary | Chuyển một tỷ lệ nhỏ sang version mới rồi tăng dần | Muốn kiểm tra bằng traffic production giới hạn | Sample quá nhỏ hoặc không đại diện |
| Blue-green | Duy trì hai môi trường, chuyển routing từ blue sang green | Có thể chạy song song và kiểm soát data compatibility | Chi phí capacity và shared-state consistency |
| Rolling deployment | Thay instance theo từng batch | Service stateless hoặc hỗ trợ mixed version | Các version phải tương thích trong suốt rollout |
| Tenant-by-tenant | Chuyển từng tenant/account | Multi-tenant và cần giới hạn blast radius | Tenant traffic/data không đồng đều |
| Region-by-region | Chuyển theo region/failure domain | Có regional deployment và data replication phù hợp | Dependency, residency và routing khác nhau |
| Shadow/traffic mirroring | Gửi bản sao request để so sánh, không dùng kết quả mới làm response | Kiểm tra read/compute behavior trước cutover | Side effect, tải kép và dữ liệu nhạy cảm |

Không có chiến lược tốt nhất cho mọi hệ thống. Chọn dựa trên kiến trúc, khả năng tương thích dữ liệu, yêu cầu downtime, RTO/RPO, capacity, traffic profile và khả năng rollback.

### 2.3. Phân biệt traffic shift với write authority

Chuyển request tới application version mới không nhất thiết đồng nghĩa chuyển quyền ghi dữ liệu. Trong migration database hoặc multi-region, cần chỉ rõ writer authority ở từng thời điểm. Nếu hai phiên bản hoặc hai site cùng ghi mà không có cơ chế consistency/fencing được thiết kế, có thể tạo dual-write conflict, lost update hoặc split brain.

## 3. Xác định thứ tự các bước và dependency

Một go-live plan nên biểu diễn thứ tự thực hiện và điều kiện phụ thuộc. Các bước thường gồm:

1. Xác nhận readiness, owner, approval và change window.
2. Kiểm tra backup/restore point, data snapshot và rollback material.
3. Chuẩn bị capacity, network, secrets, identity và observability.
4. Triển khai schema/configuration tương thích ngược.
5. Deploy application version mới ở trạng thái chưa nhận traffic hoặc chỉ nhận test traffic.
6. Nạp baseline data hoặc snapshot vào đích.
7. Chạy incremental sync/backfill và kiểm tra completeness.
8. Chạy smoke test, synthetic test và business validation trên đích.
9. Bật worker/consumer hoặc scheduled job theo thứ tự đã định.
10. Chuyển traffic theo cohort/weight/region.
11. Kiểm tra SLI, data correctness, queue, dependency và capacity sau từng bước.
12. Mở rộng traffic hoặc dừng/rollback theo gate.
13. Chuyển writer/authority nếu có, sau khi consistency và fencing đạt.
14. Theo dõi stabilization, đối soát và đóng change khi tiêu chí hoàn thành.

Thứ tự chính xác phụ thuộc kiến trúc. Ví dụ, một hệ thống cần schema expand trước khi deploy mixed version; hệ thống khác cần nạp snapshot trước khi mở read traffic. Kế hoạch phải ghi dependency cụ thể thay vì dùng checklist chung.

### 3.1. Dependency graph

```mermaid
flowchart TD
    A[Readiness and change approval] --> B[Backup and recovery point]
    B --> C[Capacity, network, identity and observability]
    C --> D[Expand schema and compatible config]
    D --> E[Deploy target version]
    E --> F[Load baseline data]
    F --> G[Incremental sync and reconciliation]
    G --> H[Smoke and business validation]
    H --> I[Enable workers and scheduled jobs]
    I --> J[Shift traffic by cohort]
    J --> K[Validate SLI, data and capacity]
    K --> L{Gate passed?}
    L -->|Yes| M[Increase traffic / complete cutover]
    L -->|No| N[Pause, abort, rollback or roll forward]
    M --> O[Stabilization and final sign-off]
```

### 3.2. Ghi rõ step owner và gate owner

Mỗi bước cần một người/team thực hiện và một người có quyền xác nhận gate. Người chạy data load không nên tự xác nhận data correctness nếu policy yêu cầu Data Owner độc lập. Người tăng traffic cần biết ai được phép ra quyết định pause/rollback.

## 4. Chuẩn bị trước go-live

### 4.1. Readiness và ownership

Xác nhận:

- Service Owner và Technical Lead.
- Data Owner/DBA và owner của migration.
- Platform/network/security owner.
- Incident Commander hoặc người điều phối launch.
- Primary/secondary on-call và vendor escalation contact.
- Change approver và người có quyền dừng rollout.
- Business owner có thể xác nhận workflow và customer impact.

Danh sách liên hệ phải hoạt động trong change window, có timezone và kênh dự phòng.

### 4.2. Baseline và recovery point

Trước thay đổi, lưu baseline:

- SLI availability, latency, error rate và completion.
- Traffic rate, concurrency, payload size và workload mix.
- CPU, memory, storage IOPS, network và connection pool.
- Queue depth, consumer lag, oldest age và DLQ.
- Database sessions, replication lag, lock wait và storage usage.
- Business counts, reconciliation totals và data watermark.
- Current version/config/schema revision.

Xác nhận backup/snapshot có thể dùng, recovery point và cách restore. Backup job success không thay thế restore evidence nếu khả năng phục hồi là gate của service.

### 4.3. Capacity và dependency

Kiểm tra target có đủ headroom cho:

- Production traffic và traffic tăng thêm trong giai đoạn chuyển.
- Data load/backfill song song với request serving.
- Connection/cache warm-up và retry burst.
- Replication, indexing và downstream processing.
- Queue drain sau khi worker được bật.
- Traffic quay lại source nếu cần rollback.

Đánh giá shared dependency. Nếu source và target cùng dùng một database, broker, DNS hoặc provider, việc tạo thêm target không làm giảm mọi failure mode.

### 4.4. Access, secrets và configuration

- Người thực hiện có quyền đúng scope và thời hạn.
- Workload identity, secret, certificate và key có sẵn ở target.
- Config/feature flag được version hóa và kiểm tra.
- Không dùng secret hard-coded trong plan hoặc log.
- Có thể truy cập dashboard, logs, traces và change tooling trong incident.
- Break-glass và approval path sẵn sàng nếu thao tác high-impact.

### 4.5. Observability và alerting

Dashboard phải phân biệt source và target, version/cohort, region và operation. Alert cần route tới đúng on-call. Trước go-live, kiểm tra notification, runbook, synthetic checks và telemetry freshness. Nếu telemetry của target không hoạt động, không được coi không có alert là trạng thái healthy.

## 5. Tương thích schema và phiên bản ứng dụng

Trong giai đoạn rollout, nhiều phiên bản có thể cùng tồn tại. Database/schema và event format phải tương thích trong khoảng đó.

### 5.1. Expand-and-contract migration

Một pattern phổ biến:

1. **Expand:** thêm cột/table/index hoặc field mới theo cách version cũ vẫn hoạt động.
2. Deploy code có thể đọc/ghi theo compatibility plan.
3. Backfill dữ liệu cũ sang format mới.
4. Xác minh mọi consumer đã chuyển sang schema/field mới.
5. **Contract:** chỉ loại bỏ field/schema cũ sau khi không còn consumer phụ thuộc và có approval.

Không xóa hoặc đổi semantics của cột ngay trước khi toàn bộ application version cũ đã ngừng sử dụng. Với event/message schema, cần giữ backward/forward compatibility theo contract của producer và consumer.

### 5.2. Compatibility matrix

| Application | Schema cũ | Schema expand | Schema contract |
|---|---|---|---|
| Version cũ | Hỗ trợ | Phải tiếp tục hoạt động | Có thể không tương thích |
| Version mới | Có thể đọc trong giai đoạn chuyển | Hỗ trợ mục tiêu | Hỗ trợ sau cutover |
| Worker cũ | Phải xử lý event cũ | Phải đọc format tương thích | Chỉ dừng sau khi backlog cũ hết |
| Worker mới | Có thể đọc dữ liệu cũ theo plan | Hỗ trợ cả hai nếu thiết kế yêu cầu | Hỗ trợ format mới |

Điền ma trận theo ứng dụng thực tế và kiểm thử các cặp version có thể chạy đồng thời. Không chỉ kiểm tra version mới với schema mới nếu rolling deployment tạo giai đoạn mixed-version.

### 5.3. Feature flag và config compatibility

Feature flag cho phép deploy code trước rồi bật behavior sau. Nhưng cần xác định default state, owner, target cohort, expiry/cleanup và cách tắt. Config mới cũng cần tương thích với version cũ trong khoảng rollout. Không để feature flag tạm thời tồn tại mãi mà không có owner.

## 6. Lập kế hoạch nạp dữ liệu

Data load có thể gồm snapshot restore, bulk import, backfill, incremental replication hoặc replay event. Cần chọn phương pháp phù hợp với data volume, consistency requirement và downtime.

### 6.1. Phân loại dữ liệu

- **Reference/configuration data:** danh mục, cấu hình, mapping và metadata.
- **Transactional data:** order, payment, ledger hoặc trạng thái workflow.
- **Derived/projection data:** search index, cache, materialized view hoặc report.
- **Event history:** event log, audit record hoặc message archive.
- **User-uploaded/object data:** file, media, object storage và metadata.
- **Ephemeral state:** cache, session hoặc state có thể tái tạo.

Mỗi loại có yêu cầu khác nhau về completeness, ordering, deduplication, retention và recovery. Không dùng cùng một tiêu chí “số record bằng nhau” cho mọi data type.

### 6.2. Chọn phương pháp load

| Phương pháp | Mô tả | Điểm cần kiểm tra |
|---|---|---|
| Snapshot/backup restore | Nạp một điểm dữ liệu đã chụp | Snapshot timestamp, consistency, encryption và restore validation |
| Bulk export/import | Export source rồi import target | Format, encoding, schema mapping, throughput và partial failure |
| Incremental sync/CDC | Đồng bộ thay đổi phát sinh sau snapshot | Offset/LSN, ordering, lag, duplicate và cutover watermark |
| Backfill/recompute | Tính lại dữ liệu từ source of truth | Idempotency, deterministic result, resource cost và version logic |
| Event replay | Phát lại event để dựng trạng thái | Ordering, deduplication, side effect và replay boundary |
| Dual-write | Ghi vào hai đích trong một giai đoạn | Partial success, consistency, retry và reconciliation; chỉ dùng khi kiến trúc hỗ trợ rõ |

### 6.3. Xác định source of truth

Trước khi load, ghi nguồn nào là authority cho từng data domain. Trong giai đoạn chuyển, source cũ có thể tiếp tục nhận write; target nhận CDC hoặc event. Khi cutover, cần một thời điểm/offset rõ để chuyển authority. Không để hai hệ thống cùng được coi là source of truth cho cùng một record nếu không có conflict resolution đã thiết kế.

### 6.4. Kiểm soát data load

Mỗi load job cần:

- Input snapshot/source reference và timestamp.
- Schema/version và mapping rules.
- Data range, partition, tenant hoặc key range.
- Expected record/object count hoặc aggregate.
- Checksum/hash hoặc validation phù hợp.
- Idempotency key, checkpoint và retry policy.
- Batch size, concurrency, rate limit và pause control.
- Error/quarantine handling.
- Output reference, completion marker và owner.

### 6.5. Load theo batch và checkpoint

Với dữ liệu lớn, chia batch theo partition/key/time range. Sau mỗi batch, lưu checkpoint và kiểm tra số lượng, lỗi, thời gian xử lý, resource utilization và consistency. Retry phải không tạo duplicate hoặc overwrite sai. Nếu job dừng giữa chừng, cần biết batch nào đã commit và batch nào có thể chạy lại.

## 7. Backfill, replay và đồng bộ incremental

Backfill có thể cạnh tranh tài nguyên với production traffic. Replay có thể lặp side effect nếu consumer không idempotent.

### 7.1. Backfill safety

- Ưu tiên source of truth và version logic đã xác định.
- Chạy thử trên sample có đại diện.
- Giới hạn throughput/concurrency.
- Theo dõi CPU, IO, locks, replication lag và queue.
- Có pause/resume và checkpoint.
- Không ghi đè dữ liệu mới hơn bằng snapshot cũ.
- Tách lỗi dữ liệu để xử lý thay vì bỏ qua âm thầm.

### 7.2. CDC và watermark

Ghi lại snapshot point và CDC start position. Theo dõi source log position, target applied position, lag và error. Trước cutover, xác nhận target đã áp dụng đến watermark cần thiết. Nếu event đến muộn hoặc thứ tự không được bảo đảm, cần logic xử lý late arrival và reconciliation.

### 7.3. Idempotency và duplicate protection

Mỗi logical operation cần key ổn định hoặc deduplication mechanism. Với event replay, kiểm tra consumer có thể nhận lại message mà không tạo side effect trùng. Với payment/order hoặc external API, trạng thái `UNKNOWN` cần được đối soát trước khi retry.

### 7.4. Không replay mù

Trước replay, xác định event range, consumer offset, commit state, DLQ và side effect đã xảy ra. Chạy replay ở batch nhỏ, quan sát kết quả rồi mới mở rộng. Nếu không xác định được boundary, dừng và nhờ Data Owner/Technical Lead xác minh.

## 8. Kiểm tra data correctness sau mỗi đợt load

Data load job exit code 0 chỉ chứng minh chương trình kết thúc theo logic của nó. Cần kiểm tra dữ liệu theo các invariant của domain.

### 8.1. Kiểm tra completeness

- Record/object count theo partition/tenant/time range.
- Tổng amount/quantity hoặc aggregate nghiệp vụ.
- Min/max timestamp và watermark.
- Missing key/reference và orphan record.
- File/object count và size distribution.
- CDC offset/LSN đã apply.

### 8.2. Kiểm tra consistency

- Referential integrity và foreign key.
- Unique key/idempotency invariant.
- Ledger debit/credit balance hoặc business invariant tương đương.
- Parent/child relation và state transition hợp lệ.
- Schema mapping và null/default semantics.
- Version/ordering của event.

### 8.3. Reconciliation

So sánh source và target theo cùng snapshot/watermark, không so hai hệ thống tại hai thời điểm khác nhau khi source vẫn đang thay đổi. Ghi số lượng matched, missing, extra, mismatched và unresolved. Với transaction quan trọng, đối chiếu cả external provider hoặc ledger độc lập nếu có.

### 8.4. Kiểm tra sample và edge cases

Ngoài aggregate, lấy mẫu có chủ đích cho:

- Record mới nhất và cũ nhất.
- Tenant/partition có volume lớn hoặc bất thường.
- Unicode, timezone, decimal precision và null value.
- Record có quan hệ nhiều cấp.
- Trạng thái nghiệp vụ hiếm hoặc pending.
- Dữ liệu đã được sửa/xóa trong giai đoạn migration.

Không chỉ kiểm tra vài record thuận lợi rồi kết luận toàn bộ dữ liệu đúng.

## 9. Chuẩn bị chuyển traffic

Traffic shifting cần được định lượng và có thể điều khiển.

### 9.1. Xác định đơn vị chuyển

Có thể chuyển theo:

- Tỷ lệ request (1%, 5%, 10%, 25%, 50%, 100%).
- Tenant/account cohort.
- Region hoặc availability zone.
- Operation/API route.
- Read traffic trước, write traffic sau.
- Worker/consumer group hoặc scheduled job.

Chọn dimension giúp giới hạn blast radius và phân tích được kết quả. Với multi-tenant, tenant size và workload mix cần được xem xét; 5% tenant không nhất thiết tương đương 5% traffic.

### 9.2. Canary

Canary đưa một phần traffic nhỏ đến target. Trước khi tăng tỷ lệ:

- Đủ request/sample để đánh giá.
- So sánh với control/stable cohort cùng workload và time window.
- SLI không regression vượt threshold.
- Error class, latency tail và business completion đạt.
- Capacity và dependency còn headroom.
- Không có data inconsistency hoặc duplicate.
- Alert và on-call path hoạt động.

Nếu traffic quá thấp để tạo sample đáng tin, kết hợp synthetic checks hoặc giữ canary lâu hơn. Không tăng traffic chỉ vì đã hết thời gian chờ nếu evidence chưa đạt.

### 9.3. Blue-green

Blue-green cần xác định:

- Môi trường blue/green có config, secret và dependency tương đương không.
- Data store dùng chung hay riêng.
- Nếu riêng, replication/cutover consistency thế nào.
- Sticky session, connection và background job được xử lý ra sao.
- Sau switch, blue có tiếp tục nhận write hoặc chạy scheduler không.
- Khi rollback, data được đồng bộ ngược hay phải roll-forward.

Không mặc định blue-green cho phép rollback dữ liệu đơn giản. Nếu green đã nhận write mới, chuyển traffic về blue có thể làm mất hoặc phân nhánh dữ liệu.

### 9.4. Traffic mirroring/shadow

Shadow traffic giúp so sánh output nhưng phải ngăn side effect ở target. Cần loại bỏ hoặc sandbox các thao tác write, email, payment, notification và external API. Dữ liệu được mirror cần tuân thủ policy privacy/security và không làm tăng tải vượt headroom.

## 10. Thứ tự chuyển read, write và background workload

Không phải mọi loại traffic nên chuyển cùng lúc.

### 10.1. Read path

Có thể chuyển read trước nếu target có dữ liệu đủ mới và semantics tương thích. Kiểm tra cache, replica lag, query plan, pagination, sort order và tenant isolation. Nếu read target stale, quyết định liệu stale read có được chấp nhận cho operation đó không.

### 10.2. Write path

Trước khi chuyển write:

- Xác định writer authority duy nhất.
- Kiểm tra schema/version tương thích.
- Định nghĩa idempotency và conflict handling.
- Xác minh target đã đồng bộ tới cutover watermark.
- Có fencing hoặc cơ chế ngăn writer cũ tiếp tục commit.
- Xác định transaction in-flight và cách drain.
- Có reconciliation plan cho write trong cửa sổ chuyển đổi.

### 10.3. Background worker và scheduled job

Chỉ bật worker mới khi:

- Queue/topic/offset và consumer group đã được chuẩn bị.
- Không có hai consumer cùng xử lý side effect ngoài thiết kế.
- Idempotency/deduplication được kiểm tra.
- Concurrency và downstream rate limit được đặt.
- Backlog age và DLQ được theo dõi.
- Scheduler lease/leader election tránh chạy job trùng.

Nếu worker cũ và mới cùng chạy trong giai đoạn mixed version, cần xác định cơ chế ownership và compatibility. Không chỉ scale worker mới lên rồi để worker cũ tiếp tục chạy cùng job không có coordination.

## 11. Kiểm tra sau từng bước: step gate

Mỗi bước go-live phải có một gate. Gate là điều kiện để tiếp tục, pause hoặc quay lại trạng thái an toàn.

### 11.1. Cấu trúc một gate

Một gate nên có:

- Step ID và mục tiêu.
- Preconditions và dependencies.
- Người thực hiện và người xác nhận.
- Expected result có thể đo.
- Dashboard/query/test evidence.
- Guardrail và threshold.
- Observation window/sample requirement.
- Quyết định: continue, hold, abort, rollback hoặc escalate.
- Thời điểm và người ghi nhận quyết định.

### 11.2. Ví dụ gate theo giai đoạn

| Giai đoạn | Kiểm tra sau bước | Điều kiện tiếp tục |
|---|---|---|
| Deploy target | Version, health, config, secret, startup | Target healthy, không lỗi config/security |
| Schema expand | Migration result, lock/latency, compatibility | Version cũ và mới cùng hoạt động |
| Baseline load | Count, checksum/aggregate, error batch | Data completeness và consistency đạt |
| Incremental sync | Lag, watermark, duplicate/missing | Target bắt kịp trong giới hạn |
| Enable worker | Processing rate, oldest age, DLQ, side effect | Không duplicate, backlog trong guardrail |
| Canary 1–5% | SLI, latency, error, business completion | Không regression vượt threshold |
| Increase 25–50% | Capacity, dependency, data consistency | Headroom và SLI vẫn đạt |
| Full cutover | Write authority, traffic share, workflow | Một writer, traffic đúng đích, invariant đạt |
| Stabilization | SLO, backlog, support ticket, incident | Observation window hoàn tất và owner sign-off |

### 11.3. Không bỏ gate vì áp lực thời gian

Nếu gate chưa có evidence, trạng thái là `HOLD` hoặc `BLOCKED`. Không tự coi việc không thấy lỗi là pass nếu telemetry thiếu hoặc sample không đủ. Người có thẩm quyền có thể quyết định acceptance theo governance riêng, nhưng cần lưu risk record và điều kiện rõ.

## 12. Guardrail và tiêu chí pause/abort

Guardrail phải được chọn theo service SLO, business invariant và capacity. Ví dụ:

- Error rate tăng vượt baseline/threshold trong cửa sổ đã định.
- p95/p99 latency vượt SLO hoặc tăng đáng kể so với control cohort.
- Success/completion rate giảm.
- Database connection, CPU, memory, IOPS hoặc network gần saturation.
- Queue oldest age/backlog vượt deadline.
- Replication lag vượt RPO budget.
- Reconciliation mismatch hoặc duplicate tăng.
- Vendor/API 429/5xx tăng hoặc quota cạn.
- Alert delivery/on-call acknowledgement không hoạt động.
- Security/authentication error hoặc tenant isolation violation.

Mỗi guardrail cần threshold, window, owner, source và hành động. Threshold phải lấy từ SLO/capacity/business requirement thực tế; không dùng số minh họa như production policy.

### 12.1. Pause

Pause khi cần ngừng tăng traffic hoặc data load để thu thập thêm evidence, trong khi trạng thái hiện tại còn ổn định. Ví dụ, canary latency tăng nhẹ nhưng chưa vượt abort threshold; cần giữ tỷ lệ hiện tại và điều tra.

### 12.2. Abort

Abort khi precondition không còn đúng, safety guardrail bị vi phạm hoặc không thể tiếp tục trong phạm vi được phê duyệt. Abort có thể chỉ dừng experiment/data load, hoặc kích hoạt quy trình rollback tùy tình trạng.

### 12.3. Rollback và roll-forward

Rollback phù hợp khi trạng thái cũ còn tương thích và dữ liệu có thể quay lại an toàn. Roll-forward phù hợp khi schema/data đã thay đổi theo hướng không thể đảo ngược đơn giản, nhưng có thể sửa lỗi bằng version mới hoặc corrective migration. Kế hoạch phải chọn trước điều kiện và người có quyền quyết định; không mặc định rollback luôn an toàn.

## 13. Thiết kế rollback và điểm không thể quay lại

Trước go-live, xác định point of no return cho từng loại thay đổi.

### 13.1. Các câu hỏi rollback

- Artifact cũ còn deploy được không?
- Schema mới có tương thích với code cũ không?
- Data đã được ghi ở target chưa?
- Có thể đồng bộ write ngược về source không?
- External side effect nào đã xảy ra?
- Queue offset/message đã commit hay ack chưa?
- Feature flag có thể tắt mà không làm mất dữ liệu không?
- Traffic có thể chuyển về source mà không tạo dual writer không?
- Backup/restore point có đủ mới và restore time có nằm trong RTO không?

### 13.2. Migration dữ liệu có thể không rollback được

Ví dụ, target đã nhận write mới hoặc schema contract đã xóa field cũ. Quay về code cũ có thể không đọc được dữ liệu mới. Khi đó cần roll-forward, compatibility adapter hoặc data repair. Phải ghi rõ điểm này trước cutover và trình bày với người có thẩm quyền.

### 13.3. Rollback runbook

Runbook cần có:

1. Trigger và authority để rollback.
2. Trạng thái/traffic/data snapshot tại thời điểm quyết định.
3. Cách pause write/job và drain in-flight request.
4. Cách fence writer hoặc xác định nguồn authority.
5. Cách chuyển routing/feature flag.
6. Cách xử lý data delta và transaction unknown.
7. Smoke test/SLI sau rollback.
8. Stop condition nếu rollback tạo lỗi mới.
9. Owner và communication plan.

## 14. Runbook go-live theo trình tự

### 14.1. Trước change window

1. Xác nhận ORR sign-off và approval/change ID.
2. Xác nhận service owner, data owner, on-call, incident commander và approver.
3. Kiểm tra backup/recovery point và restore evidence.
4. Kiểm tra source/target version, schema compatibility và config.
5. Xác nhận capacity, quota, network, secrets và dependency.
6. Xác minh dashboard, alert, paging và runbook.
7. Chuẩn bị test data, data load plan, checksum/reconciliation query.
8. Xác nhận traffic routing, cohort và rollback/roll-forward plan.
9. Mở incident/change bridge và ghi baseline.

### 14.2. Deploy và chuẩn bị target

1. Áp dụng schema/config expand theo thứ tự.
2. Deploy target version nhưng giữ traffic ở mức đã định.
3. Kiểm tra startup, readiness, authentication và dependency.
4. Chạy smoke/synthetic test không gây side effect.
5. Kiểm tra dashboard/alert labels và target telemetry.
6. Ghi gate result trước khi nạp dữ liệu hoặc mở traffic.

### 14.3. Nạp và đồng bộ dữ liệu

1. Chụp/ghi snapshot reference và source watermark.
2. Chạy baseline load theo batch/checkpoint.
3. Kiểm tra count, aggregate, checksum và error records.
4. Chạy incremental sync/CDC.
5. Đo lag và xác nhận target bắt kịp.
6. Chạy reconciliation và sample edge cases.
7. Data Owner xác nhận gate dữ liệu.

### 14.4. Chuyển workload

1. Bật worker/job theo concurrency đã định.
2. Kiểm tra queue, duplicate, DLQ và downstream capacity.
3. Chuyển canary/cohort đầu tiên.
4. Quan sát SLI và business workflow đủ cửa sổ.
5. Đánh giá gate và ghi quyết định.
6. Tăng traffic theo từng mức đã duyệt.
7. Trước write cutover, xác nhận watermark, fencing và single-writer authority.
8. Chuyển phần traffic còn lại sau khi gate đạt.

### 14.5. Stabilization và đóng change

1. Theo dõi SLI, error budget, capacity và dependency.
2. Xác nhận business transaction, data reconciliation và backlog.
3. Kiểm tra alert/resolved state và support ticket.
4. Hoàn tất data cleanup/old resource retirement chỉ sau khi retention/rollback window kết thúc.
5. Service Owner và Business Owner xác nhận go-live criteria.
6. Ghi remaining risk, exception, owner và deadline.
7. Đóng change theo policy và chuyển sang vận hành thường nhật.

## 15. Theo dõi sau từng bước

Một dashboard go-live nên có view source/target và so sánh cohort.

| Nhóm | Chỉ báo | Câu hỏi |
|---|---|---|
| Traffic | Request rate, traffic share, concurrency | Traffic đã chuyển đúng tỷ lệ và đúng cohort chưa? |
| Service SLI | Availability, success/completion, p95/p99 latency | Trải nghiệm người dùng có regression không? |
| Errors | 4xx/5xx, timeout, exception class | Lỗi nào tăng và ở operation nào? |
| Capacity | CPU, memory, GC, IOPS, network, connection pool | Target có đủ headroom không? |
| Data load | Batch progress, count, checksum, rejected records | Dữ liệu đã nạp đủ và đúng chưa? |
| Consistency | CDC lag, watermark, mismatch, duplicate | Target có nhất quán với source không? |
| Async work | Queue depth, oldest age, consumer lag, DLQ | Worker có xử lý kịp và đúng không? |
| Dependency | Provider latency/error/quota, DB health | Downstream có chịu được tải mới không? |
| Business | Order/payment/job completion, reconciliation totals | Workflow nghiệp vụ có hoàn tất đúng không? |
| Operations | Alert firing, notification, on-call ack, open incidents | Nhóm vận hành có phát hiện và phản ứng được không? |

### 15.1. So sánh control và canary cohort

So sánh cùng operation, region, time window, client version và workload class. Không so canary traffic thấp vào giờ thấp điểm với stable traffic peak. Ghi sample size và confidence/limitation.

### 15.2. Observation window

Chọn cửa sổ đủ để thấy pattern phù hợp với workload: peak cycle, scheduled job, async completion hoặc SLA window. Một vài phút xanh không đủ chứng minh một batch chạy theo giờ hoặc một chu kỳ thanh toán đã hoạt động.

### 15.3. Alert cho go-live

Có thể dùng alert tạm thời cho rollout, ví dụ canary regression, data mismatch, CDC lag, queue age hoặc target capacity. Alert phải có owner, threshold, expiry và cleanup plan sau go-live. Không để temporary alert/silence tồn tại ngoài thời hạn.

## 16. Quản lý giao dịch và side effect trong cửa sổ cutover

Trong lúc traffic chuyển, một request có thể bắt đầu ở source nhưng kết thúc ở target, hoặc timeout sau khi side effect đã commit.

### 16.1. In-flight request

- Dùng connection draining/graceful shutdown khi có thể.
- Xác định timeout và deadline của request.
- Không cắt connection đang ghi dữ liệu nếu không có recovery plan.
- Theo dõi request pending và transaction chưa rõ trạng thái.

### 16.2. Retry và idempotency

Client retry có thể gửi cùng logical operation tới hai version khác nhau. Dùng idempotency key, deduplication hoặc operation ledger. Không retry payment/order chỉ dựa trên timeout mà chưa kiểm tra trạng thái commit.

### 16.3. External side effects

Email, SMS, payment, webhook và partner API có thể không rollback được. Dùng sandbox/test provider cho diễn tập, idempotency và reconciliation cho cutover thật. Ghi rõ side effect nào đã xảy ra trước khi quyết định rollback.

## 17. Truyền thông và điều phối change window

Go-live cần một kênh điều phối rõ để tránh nhiều người thay đổi cùng resource.

### 17.1. Vai trò trong change window

- **Launch/Change Lead:** điều phối trình tự và thời gian.
- **Incident Commander:** tiếp nhận và điều phối khi có incident.
- **Service/Technical Owner:** đánh giá ứng dụng, SLI và dependency.
- **Data Owner/DBA:** xác nhận data load, consistency và writer authority.
- **Platform/Network Owner:** thực hiện routing/capacity/network change.
- **On-call:** theo dõi alert và thực hiện runbook.
- **Business Owner:** xác nhận business workflow và customer impact.
- **Authorized Approver:** quyết định tiếp tục, rollback hoặc chấp nhận risk theo authority.
- **Scribe/Communications Lead:** ghi timeline, gate result và stakeholder update.

### 17.2. Update sau mỗi gate

Thông báo ngắn gọn:

- Step vừa hoàn tất và timestamp.
- Traffic/data scope hiện tại.
- SLI/capacity/data validation result.
- Gate decision: continue/hold/abort.
- Risk hoặc limitation còn lại.
- Step tiếp theo, owner và thời điểm dự kiến.

Không thông báo “go-live thành công” chỉ vì traffic đã chuyển. Cần xác nhận tiêu chí phục hồi, dữ liệu và workflow.

## 18. Mẫu go-live plan

```yaml
go_live:
  change_id: "CHG-[identifier]"
  service: "[service name]"
  release: "[version]"
  environment: production
  strategy: canary_then_cohort
  owners:
    launch_lead: "[role/team]"
    service_owner: "[role/team]"
    data_owner: "[role/team]"
    incident_commander: "[role/team]"
    on_call: "[schedule/reference]"
    authorized_approver: "[role/authority reference]"
  scope:
    regions: ["[region list]"]
    cohorts: ["[tenant/cohort definition]"]
    operations: ["[critical operations]"]
  recovery:
    backup_reference: "[restricted reference]"
    recovery_point: "[timestamp/LSN/watermark]"
    rollback_strategy: "[rollback or roll-forward]"
    point_of_no_return: "[condition]"
  data:
    source_of_truth: "[source]"
    baseline_snapshot: "[snapshot reference]"
    schema_version: "[version]"
    load_method: "[snapshot/import/CDC/backfill]"
    validation: [record_count, aggregate, checksum, reconciliation]
  traffic_steps:
    - id: step-01
      target_share: "[approved percentage or cohort]"
      preconditions: ["[precondition]"]
      checks: ["[SLI/data/capacity checks]"]
      observation_window: "[duration/workload cycle]"
      continue_if: ["[measurable gate] "]
      stop_if: ["[guardrail breach]"]
      owner: "[operator/team]"
      approver: "[gate authority]"
      result: pending
  communications:
    bridge: "[change/incident channel reference]"
    update_cadence: "[cadence]"
  stabilization:
    criteria: ["[SLI and business recovery criteria]"]
    duration: "[approved observation period]"
  evidence:
    dashboard: "[dashboard reference]"
    runbook: "[runbook reference]"
    data_reconciliation: "[report reference]"
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Thay placeholder bằng giá trị đã xác minh; không đưa secret, credential hoặc dữ liệu khách hàng vào plan. Mỗi step cần có kết quả và evidence được cập nhật trong hệ thống change/incident có kiểm soát.

## 19. Mẫu step-gate record

| Trường | Nội dung |
|---|---|
| Step ID | Định danh bước |
| Start/end time | Thời điểm bắt đầu/kết thúc và timezone |
| Target scope | Version, region, tenant, traffic share hoặc data range |
| Preconditions | Điều kiện trước khi thực hiện |
| Action | Lệnh/change/job đã chạy và version của runbook |
| Expected result | Kết quả định lượng cần đạt |
| Actual result | Số liệu và trạng thái quan sát được |
| Evidence | Dashboard/query, job ID, checksum, alert và test reference |
| Guardrail | Threshold và observation window |
| Decision | Continue, hold, abort, rollback, roll-forward hoặc escalate |
| Decision owner | Người xác nhận và authority |
| Follow-up | Gap, action owner và deadline |

## 20. Ví dụ thực hành: chuyển tenant sang phiên bản mới

Một nền tảng multi-tenant đưa `order-service` version mới vào production. Database dùng schema mở rộng tương thích với version cũ; dữ liệu tenant được đồng bộ sang target partition trước khi chuyển write.

### 20.1. Chuẩn bị

- Triển khai schema expand và kiểm tra version cũ vẫn hoạt động.
- Deploy version mới nhưng giữ feature flag tắt.
- Nạp baseline data cho tenant thử nghiệm.
- Chạy CDC và xác nhận watermark.
- Đối chiếu record count, aggregate và order state.
- Kiểm tra idempotency, alert, dashboard và rollback path.

### 20.2. Chuyển từng cohort

1. Chuyển read traffic của một tenant test.
2. Kiểm tra query result, freshness và tenant isolation.
3. Chuyển write authority cho tenant đó sau khi fencing/source-of-truth gate đạt.
4. Kiểm tra order create/update/cancel và reconciliation.
5. Theo dõi latency, error rate, DB pool và queue.
6. Nếu gate đạt, chuyển thêm cohort theo traffic/workload size.
7. Chỉ contract schema cũ sau khi toàn bộ consumer đã chuyển và rollback window kết thúc.

### 20.3. Điều kiện dừng

Dừng mở rộng nếu order duplicate tăng, CDC lag vượt budget, tenant isolation test fail, p99 latency regression hoặc reconciliation mismatch vượt ngưỡng. Nếu target đã nhận write mới và không thể sync ngược an toàn, dùng roll-forward/data repair theo kế hoạch đã phê duyệt thay vì chuyển traffic về source một cách mù quáng.

## 21. Ví dụ thực hành: nạp dữ liệu và bật worker

Một notification platform cần nạp template và subscription data trước khi bật worker mới.

Trình tự:

1. Deploy worker ở trạng thái paused.
2. Nạp reference data theo batch và checkpoint.
3. Đối chiếu template count, tenant mapping và version.
4. Đồng bộ subscription update phát sinh trong lúc load.
5. Kiểm tra queue/topic, offset và consumer group.
6. Bật một worker với concurrency thấp.
7. Kiểm tra oldest age, delivery success, DLQ và provider quota.
8. Tăng worker concurrency theo gate.
9. Bật scheduled job sau khi xác minh leader/lease và không chạy trùng.
10. Kiểm tra business completion và duplicate notification.

Không bật toàn bộ worker trước khi dữ liệu reference và consumer offset sẵn sàng. Nếu message được nhận trước khi subscription data có mặt, worker có thể xử lý sai hoặc đưa nhiều message vào DLQ.

## 22. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chuyển 100% traffic ngay | Blast radius lớn và khó cô lập regression | Canary/cohort/region với step gate |
| Deploy rồi chuyển traffic mà chưa kiểm tra target | Request tới target lỗi config/dependency | Health, smoke và synthetic test trước |
| Nạp dữ liệu khi source vẫn thay đổi nhưng không có CDC | Target bị stale hoặc thiếu update | Snapshot point và incremental sync/watermark |
| Chỉ so record count | Bỏ sót sai nội dung hoặc duplicate | Aggregate, checksum, invariant và reconciliation |
| Backfill không giới hạn | Làm database/replica bão hòa | Batch, rate limit, checkpoint và pause |
| Replay không idempotent | Duplicate side effect | Deduplication và transaction state check |
| Bật worker cũ và mới cùng lúc | Xử lý trùng hoặc sai thứ tự | Consumer ownership/lease và compatibility plan |
| Contract schema quá sớm | Version cũ không hoạt động hoặc rollback khó | Expand-and-contract và consumer inventory |
| Chỉ nhìn pod health | Business workflow vẫn lỗi | SLI và business validation sau từng bước |
| Không định nghĩa point of no return | Rollback gây mất dữ liệu | Ghi write authority, data delta và roll-forward plan |
| Không có người quyết định gate | Tiếp tục theo quán tính khi evidence chưa đạt | Gán gate owner/approver trước change window |
| Không dọn temporary flag/alert | Trạng thái vận hành lệch và cảnh báo nhiễu | Cleanup task, owner và expiry |

## 23. Checklist ORR cho go-live plan

Reviewer cần xác nhận:

1. Scope service, version, environment, region, tenant và operation rõ ràng.
2. Chiến lược chuyển đổi phù hợp với downtime, RTO/RPO, capacity và data consistency.
3. Trình tự deploy, schema/config, data load, worker enable và traffic shift có dependency rõ.
4. Service Owner, Data Owner, Launch Lead, on-call, approver và người dừng rollout được chỉ định.
5. Baseline SLI, traffic, capacity, dependency và business data được lưu.
6. Backup/recovery point và rollback/roll-forward strategy được xác minh.
7. Mixed-version/schema/event compatibility được kiểm thử.
8. Data source of truth, snapshot, CDC/backfill, watermark và idempotency được xác định.
9. Data load có batch/checkpoint, error handling và reconciliation evidence.
10. Read/write/background workload có thứ tự chuyển đổi và single-writer control khi cần.
11. Canary/cohort/region step có tỷ lệ, sample, observation window và gate rõ.
12. Mỗi bước có expected result, dashboard/query, owner và decision authority.
13. Guardrail/pause/abort/rollback/roll-forward criteria đo được.
14. On-call, alert routing, runbook, incident bridge và vendor escalation sẵn sàng.
15. Business workflow, data correctness, backlog và side effect được kiểm tra sau từng bước.
16. Point of no return và các thay đổi không thể rollback đơn giản được nêu.
17. Stabilization window, final sign-off và cleanup/retirement plan được định nghĩa.
18. Evidence, remaining risks và follow-up owner/deadline được lưu.

Các thiếu sót có thể chặn go-live gồm: không có owner/approver; không xác định nguồn dữ liệu hoặc writer authority; data load không thể đối soát; mixed-version không tương thích; không có guardrail hoặc phương án dừng; target không đủ capacity/observability; hoặc không có recovery plan sau khi dữ liệu mới được ghi. Ngoại lệ cần risk owner đúng thẩm quyền, điều kiện và thời hạn theo quy trình chấp nhận rủi ro.

## 24. Tiêu chí hoàn thành

Kế hoạch chuyển traffic và nạp dữ liệu sẵn sàng cho production khi nhóm có thể trả lời và chứng minh:

- Sẽ chuyển thành phần, tenant, region và operation nào, theo thứ tự nào?
- Vì sao chọn canary, blue-green, rolling, tenant-by-tenant hoặc cutover khác?
- Version/schema cũ và mới tương thích trong giai đoạn mixed deployment ra sao?
- Data source of truth, snapshot point, CDC watermark và reconciliation criteria là gì?
- Ai thực hiện và ai xác nhận từng step gate?
- SLI, capacity, data và business checks nào quyết định tiếp tục hoặc dừng?
- Điều kiện pause, abort, rollback và roll-forward là gì?
- Point of no return và side effect không thể đảo ngược được xử lý thế nào?
- Người trực có dashboard, alert, runbook, quyền và escalation path phù hợp không?
- Bằng chứng nào chứng minh service, dữ liệu và workflow ổn định sau cutover?
- Ai chấp nhận residual risk còn lại và khi nào phải đánh giá lại?

Go-live an toàn là một chuỗi thay đổi có kiểm soát, trong đó mỗi bước tạo ra bằng chứng trước khi mở rộng phạm vi. Khi traffic được chuyển theo cohort, dữ liệu được nạp và đối soát, compatibility được giữ trong giai đoạn mixed version, guardrail có thể dừng rollout và recovery được xác minh sau từng bước, nhóm có thể đưa dịch vụ vào production với blast radius được giới hạn và trách nhiệm vận hành rõ ràng.
