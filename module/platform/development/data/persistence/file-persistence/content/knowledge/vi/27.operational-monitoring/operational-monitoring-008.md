# Cảnh báo hỏng dữ liệu, phục hồi thất bại và không thể xác nhận ghi

Một hệ thống lưu trữ bằng tệp cần phát hiện sớm ba tình huống có ảnh hưởng lớn tới tính đúng đắn của dữ liệu: dữ liệu đã commit nhưng không còn vượt qua kiểm tra toàn vẹn; quá trình recovery không thể dựng lại một state hợp lệ; và ứng dụng không thể xác định một thao tác ghi đã commit hay chưa. Ba tình huống này có thể cùng xuất hiện dưới dạng IOException, timeout hoặc health check thất bại, nhưng cách xử lý và mức độ khẩn cấp khác nhau.

Nếu checksum của một record đã commit không khớp, hệ thống phải bảo vệ dữ liệu khỏi bị phục vụ sai. Nếu recovery thất bại, service chưa có cơ sở để mở readiness. Nếu lỗi xảy ra sau khi candidate đã được publish nhưng trước khi acknowledgement được gửi, thao tác có thể đã thành công dù caller nhận lỗi. Retry bằng một operation ID mới có thể tạo thay đổi trùng lặp.

Bài học này trình bày cách thiết kế tín hiệu, metric, log, dashboard và alert cho ba nhóm sự cố trên. Nội dung đi từ định nghĩa trạng thái và severity, nhận diện bằng chứng, thiết kế alert rule, xử lý write outcome chưa rõ, runbook phản ứng, Java incident model và kiểm thử fault injection. Mục tiêu là giúp người vận hành biết điều gì đã được xác nhận, điều gì chưa biết và bước an toàn tiếp theo là gì.

## 1. Ba sự cố cần cảnh báo riêng

| Nhóm sự cố | Điều đã biết | Điều chưa thể tự suy ra |
|---|---|---|
| Data corruption | Bytes, record, manifest hoặc invariant không vượt qua kiểm tra | Thiết bị vật lý chắc chắn hỏng |
| Recovery failure | Quy trình phục hồi không tạo được state đủ điều kiện phục vụ | Mọi bản backup đều hỏng |
| Write outcome unknown | Caller không nhận được bằng chứng commit hoặc abort cuối cùng | Thao tác chắc chắn thất bại hoặc chắc chắn thành công |

Không gộp cả ba vào một alert chung tên storage error. Alert cần cho biết failure class, phase, commit state và phạm vi ảnh hưởng để người trực chọn đúng runbook.

## 2. Định nghĩa trạng thái trước khi tạo alert

Storage service nên biểu diễn rõ trạng thái hoạt động:

| State | Ý nghĩa | Phục vụ request? |
|---|---|---|
| HEALTHY | Đọc/ghi theo contract, integrity checks đạt | Có |
| DEGRADED | Một phần chức năng bị hạn chế nhưng còn tập thao tác an toàn | Theo policy |
| RECOVERING | Đang dựng state sau restart hoặc sự cố | Không nhận write; read chỉ khi có contract riêng |
| NOT_READY | Chưa xác minh được state cần phục vụ | Không |
| INCIDENT | Có integrity/recovery issue cần điều tra | Chặn phạm vi bị ảnh hưởng |
| STOPPING | Đang drain và đóng tài nguyên | Không nhận request mới |

Liveness chỉ xác nhận process còn hoạt động. Readiness phải xác nhận storage và dữ liệu cần thiết đã qua kiểm tra. Một process có thể sống và vẫn không được phép phục vụ dữ liệu.

## 3. Observed failure và root cause là hai trường khác nhau

Alert nên mô tả điều hệ thống quan sát trực tiếp:

- CHECKSUM_MISMATCH: digest thực tế khác digest lưu trong metadata.
- RECORD_TRUNCATED: parser cần thêm bytes nhưng gặp EOF.
- COMMITTED_SEQUENCE_GAP: thiếu sequence trong vùng được xác nhận đã commit.
- RECOVERY_REPLAY_FAILED: reducer/parser không thể replay phần committed journal.
- NO_VALID_CHECKPOINT: không tìm được checkpoint/manifest hợp lệ theo policy.
- WRITE_OUTCOME_UNKNOWN: commit boundary chưa được xác minh sau lỗi.

Nguyên nhân gốc là giả thuyết cần bằng chứng bổ sung:

- Media/device failure.
- Filesystem hoặc network storage outage.
- Phần mềm serialize/codec có bug.
- Manifest bị ghi sai hoặc bị thay generation.
- Mount nhầm volume.
- Permission hoặc deployment configuration thay đổi.
- Process crash trong một commit phase.

Ví dụ checksum mismatch là bằng chứng corruption ở lớp dữ liệu; nó không tự chứng minh ổ đĩa vật lý hỏng. Giữ observed failure và root-cause hypothesis riêng trong event, dashboard và incident report.

## 4. Ma trận mức độ nghiêm trọng

Severity phải dựa trên phạm vi dữ liệu, khả năng phục vụ và mức độ chắc chắn của commit:

| Mức | Ví dụ | Phản ứng |
|---|---|---|
| SEV-1 / Critical | Corruption trong dữ liệu committed đang phục vụ; không còn checkpoint/backup đã verify; nhiều write outcome unknown trên primary store | Chặn write/read bị ảnh hưởng, gọi incident commander và storage owner |
| SEV-2 / High | Recovery thất bại ở một instance hoặc một shard; một volume không xác minh được commit | Giữ instance not-ready, failover theo runbook đã diễn tập |
| SEV-3 / Warning | Một backup verification thất bại nhưng primary và replica vẫn khỏe; orphan temp tăng | Điều tra có thời hạn, xác minh backup khác |
| SEV-4 / Info | Recovery retry transient thành công, cleanup chậm nhưng không ảnh hưởng commit | Theo dõi và ghi nhận, không paging nếu không vượt ngưỡng |

Đây là khung tham khảo. Mức thực tế phải tính RPO/RTO, loại dữ liệu, replica topology và khả năng cô lập shard. Một corruption duy nhất ở dữ liệu tài chính đã commit có thể nghiêm trọng hơn nhiều lỗi I/O transient không ảnh hưởng dữ liệu.

## 5. Nguyên tắc thiết kế alert

Một alert hữu ích cần trả lời:

1. Điều gì đã xảy ra?
2. Dữ liệu hoặc thao tác nào bị ảnh hưởng?
3. Commit state đã được xác nhận hay chưa?
4. Service còn phục vụ được phần nào?
5. Người trực cần làm gì đầu tiên?
6. Điều kiện nào cho phép đóng alert?

Alert không nên chỉ ghi “storage unhealthy”. Nó cần có category, phase, store/generation ID, object/segment đã che định danh, timestamp, error class, retry count và runbook link hoặc tên runbook.

## 6. Cảnh báo data corruption

Data corruption được phát hiện khi bytes hoặc cấu trúc không thỏa format/integrity contract. Tín hiệu có thể gồm:

- CRC/SHA checksum không khớp.
- Manifest digest sai.
- Header magic hoặc format version không hợp lệ.
- Payload length vượt giới hạn hoặc record bị truncate.
- Sequence gap trong vùng committed.
- Commit marker thiếu hoặc không đúng.
- Index trỏ tới offset/generation không tồn tại.
- Record giải mã được nhưng vi phạm invariant nghiệp vụ.
- Signature/HMAC/authentication tag không xác minh được.

Mỗi phát hiện nên ghi rõ phạm vi: một record, một segment, một generation hay toàn store. Nếu chỉ một index dẫn xuất bị hỏng và có thể rebuild từ dữ liệu nguồn đã verify, mức ảnh hưởng khác với corruption trong journal committed.

## 7. Không cảnh báo corruption từ mọi lỗi đọc

Phân biệt:

| Quan sát | Phân loại |
|---|---|
| Read trả đủ bytes, checksum sai | Integrity failure |
| Read ném IOException trước khi có đủ bytes | I/O failure; chưa kết luận corruption |
| Parser gặp EOF trong payload bắt buộc | Truncation/data format failure |
| EOF ở cuối stream khi parser đã hoàn tất | Kết thúc bình thường |
| AccessDeniedException khi open | Access failure |
| FileNotFound khi mount chưa sẵn sàng | Path/mount failure |

Không nâng mọi IOException thành DATA_CORRUPTION. Nếu I/O thất bại giữa chừng, cần retry có giới hạn hoặc kiểm tra volume; chỉ kết luận bytes sai khi đã có bằng chứng xác thực.

## 8. Corruption trong committed data và tail chưa commit

Journal append-only có thể kết thúc bằng một record chưa hoàn chỉnh sau crash. Recovery chỉ được bỏ phần tail đó nếu protocol chứng minh record chưa commit.

| Vị trí lỗi | Hành động |
|---|---|
| Tail chưa có commit marker | Bỏ tail theo protocol và ghi recovery event |
| Record committed có checksum sai | Dừng replay; integrity incident |
| Gap sequence trong vùng committed | Dừng replay; không tự nhảy qua gap |
| Index dẫn xuất sai nhưng source hợp lệ | Rebuild index candidate |
| Manifest/current pointer không nhất quán | Không chọn file theo timestamp; chạy recovery policy |

Không dùng quy tắc “bỏ qua record lỗi và tiếp tục” cho dữ liệu committed. Làm vậy có thể tạo state hợp lệ về cú pháp nhưng sai về nghiệp vụ.

## 9. Cảnh báo recovery failure

Recovery failure xảy ra khi hệ thống không thể đưa store về một state có thể xác minh theo protocol. Ví dụ:

- Không đọc được CURRENT hoặc manifest.
- Không tìm được checkpoint hợp lệ.
- Snapshot checksum sai.
- Replay committed journal gặp corruption.
- Sequence hoặc transaction chain không nhất quán.
- Dedup metadata không cùng watermark với snapshot.
- Index bắt buộc không thể rebuild.
- Recovery candidate không qua invariant validation.
- Không đủ capacity để publish checkpoint cần thiết.
- Lock/ownership không thể được xác nhận nên recovery có thể chạy đồng thời.

Recovery failure phải giữ service ở NOT_READY hoặc trạng thái degraded có contract rõ. Không tạo store rỗng để ứng dụng khởi động thành công.

## 10. Phân biệt recovery retry với recovery success

Recovery có thể gặp lỗi transient:

- Volume tạm thời chưa attach.
- Network filesystem timeout.
- Lock đang được process khác giữ.
- Storage backend tạm unavailable.

Retry có giới hạn có thể hợp lý nếu thao tác idempotent và không làm thay đổi commit point. Tuy nhiên, retry thành công không xóa dấu vết của lần thất bại: ghi recovery_attempt event và recovery_completed event có cùng recoveryRunId.

Không lặp vô hạn khi:

- Checksum committed vẫn sai.
- Format version không hỗ trợ.
- Sequence gap tái hiện ổn định.
- Manifest trỏ tới artifact thiếu.
- Recovery candidate vi phạm invariant.

Đây thường là lỗi deterministic cần điều tra hoặc restore từ nguồn đã verify.

## 11. Recovery state machine

Một recovery flow nên có state quan sát được:

~~~text
START
  |
  v
ACQUIRE OWNERSHIP
  |
  v
VERIFY CURRENT / MANIFEST
  |
  v
LOAD CHECKPOINT
  |
  v
REPLAY COMMITTED JOURNAL
  |
  v
VERIFY INVARIANTS
  |
  v
PUBLISH RECOVERED CHECKPOINT
  |
  v
READY
~~~

Mỗi phase phát event start/success/failure. Nếu failure xảy ra, ghi phase và recoveryRunId. Candidate checkpoint chưa publish không được coi là current. Readiness chỉ mở sau khi toàn bộ bước bắt buộc đạt.

## 12. Cảnh báo write outcome unknown

Đây là trường hợp khó nhất: ứng dụng không thể xác nhận thao tác ghi đã commit hay chưa.

Ví dụ:

~~~text
write temp
force temp
publish CURRENT
process/network timeout before response
~~~

Caller nhận timeout, nhưng CURRENT có thể đã trỏ generation mới. Nếu caller retry bằng operation ID mới, thay đổi có thể được áp dụng hai lần.

Write outcome unknown không có nghĩa write failed. Nó có nghĩa hệ thống chưa có bằng chứng đủ để phân loại COMMITTED hoặc ABORTED.

## 13. Những phase tạo ra kết quả chưa rõ

| Phase lỗi | Điều có thể đã xảy ra | Bước tiếp theo |
|---|---|---|
| Trước khi tạo temp | Chưa có candidate | Xác minh operation chưa bắt đầu |
| Trong lúc write temp | Temp có thể chứa một phần bytes | Không publish; xác minh và cleanup theo ownership |
| Force temp trả lỗi | Bytes có thể đã được ghi một phần hoặc toàn bộ nhưng durability chưa được xác nhận | Không publish candidate; giữ target cũ và ghi failure phase |
| Atomic move ném lỗi | Provider có thể đã thực hiện một phần hoặc báo lỗi sau khi trạng thái thay đổi tùy semantics | Đọc lại commit pointer/target và operation ID |
| Directory force thất bại sau publish | Target mới có thể đã visible; power-loss durability chưa xác nhận | Giữ write gate, kiểm tra commit metadata và backend |
| Commit thành công nhưng response mất | Dữ liệu đã commit; caller không biết | Tra cứu receipt bằng operation ID |

Không trả FAILED chung cho mọi trường hợp. Nếu commit state chưa xác định, trả hoặc ghi nhận UNKNOWN để caller và operator không tạo một transaction mới một cách mù quáng.

## 14. Commit protocol phải có operation identity

Mỗi thao tác logic nên có operation ID ổn định qua retry:

~~~text
operationId
objectId
expectedVersion
payloadDigest
targetGeneration
commitState
~~~

Operation ID phải được ghi vào record, journal hoặc manifest/receipt có cùng commit boundary với thay đổi. Payload digest giúp phát hiện cùng operation ID bị tái sử dụng với nội dung khác.

Khi caller retry:

- Cùng operation ID và cùng digest, đã commit: trả kết quả đã lưu.
- Cùng operation ID và cùng digest, chưa commit: tiếp tục hoặc retry theo protocol.
- Cùng operation ID nhưng digest khác: idempotency conflict.
- Không tìm thấy receipt và commit point chưa rõ: chạy reconciliation; không tự tạo operation ID mới.

Receipt lưu tách rời file state mà không có transaction có thể tạo ra trạng thái receipt tồn tại nhưng object chưa commit hoặc ngược lại. Cần journal, manifest generation hoặc commit protocol bảo vệ cả hai.

## 15. Phân biệt UNKNOWN, COMMITTED và ABORTED

Định nghĩa ba kết quả:

| State | Điều kiện |
|---|---|
| COMMITTED | Commit point đã được xác minh và chứa operation/generation tương ứng |
| ABORTED | Có bằng chứng operation không publish và candidate không được tham chiếu |
| UNKNOWN | Chưa thể xác minh commit hoặc abort một cách an toàn |

UNKNOWN là trạng thái vận hành thực sự, không phải lỗi logging. Nó cần metric, alert và quy trình reconciliation riêng.

Không chuyển UNKNOWN thành ABORTED chỉ vì caller timeout. Không chuyển UNKNOWN thành COMMITTED chỉ vì file tạm tồn tại hoặc timestamp mới.

## 16. Reconciliation sau write outcome unknown

Một quy trình reconciliation an toàn:

1. Chặn retry tạo operation ID mới cho cùng ý định.
2. Lấy ownership lock hoặc fencing token.
3. Đọc CURRENT/manifest theo protocol.
4. Xác minh checksum và generation.
5. Tìm operation ID trong committed journal/receipt.
6. So sánh payload digest và expected version.
7. Nếu operation đã commit, ghi nhận COMMITTED và trả receipt cũ.
8. Nếu có bằng chứng candidate chưa publish và không được tham chiếu, ghi nhận ABORTED.
9. Nếu không thể xác minh, giữ UNKNOWN và escalates incident.
10. Chỉ mở write gate khi store và operation state đã được xác định theo policy.

Không chỉ tìm file có tên chứa operation ID; commit phải được xác định từ commit point mà reader tin cậy.

## 17. Phạm vi cô lập khi có corruption hoặc unknown outcome

Không nhất thiết mọi sự cố đều phải dừng toàn bộ hệ thống. Phạm vi cô lập phụ thuộc layout và consistency boundary:

| Phạm vi | Ví dụ phản ứng |
|---|---|
| Một object độc lập | Chặn object đó, các object khác tiếp tục nếu isolation đã được chứng minh |
| Một segment trong shard | Chặn shard hoặc range phụ thuộc segment |
| Một generation | Không mở generation đó; dùng generation khác chỉ theo fallback policy |
| Toàn store | Chuyển NOT_READY và dừng write |
| Chỉ cleanup artifact | Giữ service healthy nếu commit point đã xác minh và capacity còn an toàn |

Không cô lập quá hẹp nếu các object cùng phụ thuộc một index hoặc transaction log chung. Phải hiểu consistency boundary trước khi tiếp tục phục vụ một phần.

## 18. Alert rule cho data corruption

Ví dụ rule:

~~~yaml
groups:
  - name: file-storage-integrity
    rules:
      - alert: CommittedDataChecksumMismatch
        expr: increase(storage_integrity_failures_total{scope="committed"}[5m]) > 0
        for: 0m
        labels:
          severity: critical
          category: data-integrity
        annotations:
          summary: "Committed file data failed integrity verification"
          description: "A committed record or artifact failed its checksum."
~~~

Đây là ví dụ Prometheus-style; tên metric và label phải khớp instrumentation thực tế. Với corruption committed, không cần chờ nhiều lần lặp mới paging vì một lần cũng có thể ảnh hưởng correctness.

Alert nên chứa store ID, generation, segment/record reference đã che định danh, offset, expected/actual digest reference và phase. Không đưa payload hoặc secret vào alert.

## 19. Alert rule cho recovery failure

Ví dụ:

~~~yaml
groups:
  - name: file-storage-recovery
    rules:
      - alert: StorageRecoveryFailed
        expr: increase(storage_recovery_failures_total[10m]) > 0
        for: 1m
        labels:
          severity: high
          category: recovery
        annotations:
          summary: "Storage recovery did not complete"
          description: "The instance remains not-ready; inspect recovery phase and runbook."
~~~

Nếu recovery thất bại vì integrity failure deterministic, alert có thể cần severity critical ngay lập tức. Nếu chỉ do volume chưa attach trong lúc orchestrator đang retry, dùng alert riêng cho mount unavailable và ngưỡng theo RTO.

## 20. Alert rule cho write outcome unknown

Ví dụ:

~~~yaml
groups:
  - name: file-storage-write-outcome
    rules:
      - alert: StorageWriteOutcomeUnknown
        expr: storage_write_outcome_unknown > 0
        for: 0m
        labels:
          severity: high
          category: commit-uncertain
        annotations:
          summary: "A storage write has an unconfirmed commit outcome"
          description: "Do not retry with a new operation ID; reconcile the original operation."
~~~

Metric có thể là gauge số operation đang UNKNOWN. Khi reconciliation xác định COMMITTED hoặc ABORTED, giảm gauge và ghi counter kết quả. Nếu operation unknown vượt thời hạn hoặc số lượng, tăng severity và chặn thêm write theo policy.

## 21. Alert rule không nên tạo false positive

Tránh:

- Alert corruption từ mọi IOException.
- Alert recovery failure cho mỗi retry transient thành công.
- Alert write unknown cho conflict expectedVersion bình thường.
- Alert critical cho cleanup temp thất bại sau khi commit đã xác minh.
- Alert capacity chỉ dựa vào usable bytes mà bỏ qua quota/inode.
- Alert lặp mỗi scrape cho cùng một incident.

Dùng failure category, commit phase và result state. Alert cần phản ánh một sự cố chưa được giải quyết, không phải mỗi lần một request hợp lệ bị từ chối.

## 22. Metric nền tảng

Một bộ metric có thể gồm:

| Metric | Type gợi ý | Ý nghĩa |
|---|---|---|
| storage_integrity_failures_total | Counter | Lỗi checksum/format/invariant |
| storage_committed_corruption_total | Counter | Corruption trong vùng committed |
| storage_recovery_attempts_total | Counter | Số lần bắt đầu recovery |
| storage_recovery_failures_total | Counter | Recovery không hoàn tất |
| storage_recovery_duration_seconds | Histogram | Thời gian recovery |
| storage_recovery_phase | Gauge/info | Phase hiện tại |
| storage_write_outcome_unknown | Gauge | Số operation đang UNKNOWN |
| storage_write_unknown_age_seconds | Histogram/gauge | Tuổi của operation UNKNOWN |
| storage_write_reconciliation_total | Counter | Kết quả reconciliation |
| storage_write_force_failures_total | Counter | Lỗi force |
| storage_publish_failures_total | Counter | Lỗi publish |
| storage_readiness | Gauge | 1 nếu READY, 0 nếu không |
| storage_verified_generation | Gauge/info | Generation cuối đã verify |
| storage_recovery_watermark | Gauge | Sequence cuối đã replay |

Không dùng object ID, operation ID hoặc full path làm metric label có cardinality không giới hạn. Đưa các giá trị đó vào structured log hoặc incident record.

## 23. Dashboard cho người trực

Dashboard nên có các panel:

1. Readiness theo instance, shard và store.
2. Integrity failure theo category và scope.
3. Recovery attempts, success/failure và duration.
4. Recovery phase hiện tại và watermark.
5. Số operation UNKNOWN và tuổi lớn nhất.
6. Commit/publish/force failures theo phase.
7. Volume capacity, inode/quota và I/O latency.
8. Backup verification age và restore-test status.
9. Số object/segment đang bị quarantine.
10. Replica lag hoặc generation divergence nếu có replication.

Mọi panel cần filter theo environment và store identity. Dashboard phải cho biết liệu một lỗi ảnh hưởng một object, một shard hay toàn store.

## 24. Log có cấu trúc cho integrity incident

Ví dụ event:

~~~json
{
  "event": "storage_integrity_failure",
  "failureKind": "CHECKSUM_MISMATCH",
  "scope": "COMMITTED_RECORD",
  "storeId": "store-prod-03",
  "generation": "gen-208",
  "segmentId": "segment-17",
  "recordOffset": 8192,
  "expectedDigest": "sha256:...",
  "actualDigest": "sha256:...",
  "operationPhase": "VERIFY",
  "readiness": "NOT_READY"
}
~~~

Digest có thể được ghi đầy đủ nếu policy cho phép; không ghi payload hoặc key. Record reference cần đủ để người trực tìm artifact trong bản sao/backup.

## 25. Log có cấu trúc cho recovery failure

~~~json
{
  "event": "storage_recovery_failed",
  "recoveryRunId": "recovery-2026-12-09-001",
  "storeId": "store-prod-03",
  "phase": "REPLAY_COMMITTED_JOURNAL",
  "checkpointGeneration": "gen-208",
  "lastVerifiedSequence": 99120,
  "failedSequence": 99121,
  "failureKind": "COMMITTED_SEQUENCE_GAP",
  "readiness": "NOT_READY",
  "retryable": false
}
~~~

Giữ recoveryRunId xuyên suốt retry để phân biệt nhiều attempt của cùng một recovery incident với các sự cố độc lập.

## 26. Log có cấu trúc cho write outcome unknown

~~~json
{
  "event": "storage_write_outcome_unknown",
  "operationId": "op-7a91",
  "storeId": "store-prod-03",
  "objectRef": "customer-hash:...",
  "expectedVersion": 7,
  "candidateVersion": 8,
  "phase": "AFTER_PUBLISH_BEFORE_ACK",
  "commitState": "UNKNOWN",
  "payloadDigest": "sha256:...",
  "reconciliationRequired": true
}
~~~

Log này phải được ghi bằng kênh quan sát độc lập nếu có thể. Nếu log cùng nằm trên volume đang gặp sự cố, bản thân log có thể mất; cần chuyển event quan trọng tới telemetry collector hoặc durable incident journal phù hợp.

## 27. Java: model cho storage incident

Dùng category và phase tường minh thay vì suy diễn từ message:

~~~java
enum StorageFailureKind {
    DATA_CORRUPTION,
    RECOVERY_FAILED,
    WRITE_OUTCOME_UNKNOWN,
    ACCESS_FAILURE,
    CAPACITY_FAILURE,
    STORAGE_UNAVAILABLE,
    TRANSIENT_IO,
    UNKNOWN
}

enum StoragePhase {
    OPEN,
    READ,
    PARSE,
    VERIFY,
    REPLAY,
    WRITE_TEMP,
    FORCE_TEMP,
    PUBLISH,
    FORCE_DIRECTORY,
    ACKNOWLEDGE,
    CLEANUP
}

enum CommitState {
    NOT_STARTED,
    NOT_PUBLISHED,
    COMMITTED,
    ABORTED,
    UNKNOWN
}

enum Severity {
    INFO,
    WARNING,
    HIGH,
    CRITICAL
}

record StorageIncident(
        String incidentId,
        String storeId,
        String operationId,
        StorageFailureKind failureKind,
        StoragePhase phase,
        CommitState commitState,
        Severity severity,
        String artifactRef,
        String errorClass,
        boolean retryable) {
}
~~~

Incident model không chứa payload. artifactRef là định danh đã kiểm soát như generation/segment/offset, không nhất thiết là absolute path.

## 28. Java: không phân loại IOException chung thành corruption

Ví dụ classifier tối giản:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.NoSuchFileException;

final class StorageFailureClassifier {

    static StorageFailureKind classify(
            Throwable failure,
            boolean checksumMismatch,
            boolean recoveryPhase,
            boolean commitOutcomeUnclear,
            boolean capacityFailure,
            boolean storageUnavailable,
            boolean transientIoConfirmed) {

        if (checksumMismatch) {
            return StorageFailureKind.DATA_CORRUPTION;
        }
        if (commitOutcomeUnclear) {
            return StorageFailureKind.WRITE_OUTCOME_UNKNOWN;
        }
        if (capacityFailure) {
            return StorageFailureKind.CAPACITY_FAILURE;
        }
        if (hasCause(failure, AccessDeniedException.class)
                || hasCause(failure, SecurityException.class)) {
            return StorageFailureKind.ACCESS_FAILURE;
        }
        if (storageUnavailable) {
            return StorageFailureKind.STORAGE_UNAVAILABLE;
        }
        if (hasCause(failure, NoSuchFileException.class)) {
            return StorageFailureKind.UNKNOWN;
        }
        if (transientIoConfirmed) {
            return StorageFailureKind.TRANSIENT_IO;
        }
        if (recoveryPhase) {
            return StorageFailureKind.RECOVERY_FAILED;
        }
        return StorageFailureKind.UNKNOWN;
    }

    private static boolean hasCause(
            Throwable failure,
            Class<? extends Throwable> type) {
        for (Throwable current = failure;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
            if (current.getCause() == current) {
                break;
            }
        }
        return false;
    }
}
~~~

Classifier này chỉ gán TRANSIENT_IO khi adapter/provider đã xác nhận lỗi có thể retry; IOException hoặc FileSystemException chung được giữ ở UNKNOWN. NoSuchFileException cũng là UNKNOWN vì có thể là path sai, mount thiếu, cleanup race hoặc artifact bị mất. Capacity, storage unavailable và access failure được truyền vào từ bước chẩn đoán có ngữ cảnh, không suy ra chỉ bằng cách tìm chuỗi trong exception message. Nếu recoveryPhase đúng nhưng nguyên nhân cụ thể chưa được phân loại, kết quả là RECOVERY_FAILED; event recovery vẫn nên lưu cause class và phase riêng. Trong production, adapter theo từng OS/filesystem cần ánh xạ mã lỗi có cấu trúc sang các boolean bằng chứng này.

## 29. Java: exception riêng cho outcome chưa xác định

Khi lỗi xảy ra quanh commit boundary, không ném một IOException chung khiến caller nghĩ có thể retry như chưa từng ghi. Có thể dùng exception/result riêng:

~~~java
import java.io.IOException;

final class WriteOutcomeUnknownException extends IOException {
    private final String operationId;
    private final String targetGeneration;

    WriteOutcomeUnknownException(
            String operationId,
            String targetGeneration,
            Throwable cause) {
        super("Write outcome is unknown for operation " + operationId, cause);
        this.operationId = operationId;
        this.targetGeneration = targetGeneration;
    }

    String operationId() {
        return operationId;
    }

    String targetGeneration() {
        return targetGeneration;
    }
}
~~~

Caller phải giữ operationId và gọi status/reconciliation API. Không sinh operation ID mới khi retry cùng một ý định.

## 30. Quy tắc retry theo failure class

| Failure | Retry tự động? | Điều kiện |
|---|---|---|
| Transient read I/O | Có giới hạn | Không có integrity mismatch; volume vẫn đúng identity |
| Access denied | Thường không | Cần sửa service identity/ACL/policy |
| Capacity exhausted | Không lặp vô hạn | Cần giải phóng/provision capacity theo runbook |
| Checksum mismatch committed | Không | Cách ly và điều tra nguồn độc lập |
| Recovery deterministic failure | Không | Restore/rebuild theo policy |
| Recovery lock busy | Có giới hạn | Chờ owner hiện tại hoặc xác minh stale owner |
| Write outcome unknown | Chỉ sau reconciliation | Dùng cùng operation ID |
| Expected version conflict | Không retry payload cũ | GET, merge và gửi expectedVersion mới |

Retry policy cần exponential backoff, jitter, deadline và retry budget. Nhưng backoff không biến một lỗi integrity thành lỗi transient.

## 31. Runbook: khi phát hiện data corruption

1. Xác định store, generation, segment, record và offset.
2. Xác minh failure là checksum/format/invariant mismatch hay I/O read failure.
3. Chặn phục vụ artifact bị lỗi; mở rộng phạm vi chặn nếu dữ liệu phụ thuộc cùng segment/index.
4. Giữ nguyên file, manifest, journal và log liên quan.
5. Ghi digest kỳ vọng/thực tế và thời điểm phát hiện.
6. Đọc bản replica hoặc backup độc lập ở chế độ chỉ đọc.
7. Xác minh checksum của bản sao trước khi dùng.
8. Đối chiếu OS, filesystem, volume và deployment events.
9. Chọn restore/rebuild theo runbook; không sửa checksum để khớp bytes hiện có.
10. Chạy integrity scan và smoke test trước khi mở readiness.

Không chạy repair tool hoặc rewrite artifact gốc trước khi đã giữ evidence và xác định phạm vi.

## 32. Runbook: khi recovery thất bại

1. Giữ instance NOT_READY; không nhận write.
2. Ghi recoveryRunId, phase, checkpoint generation và watermark cuối đã verify.
3. Xác định lỗi transient hay deterministic.
4. Kiểm tra ownership lock để chắc chắn không có recovery/writer khác đang hoạt động.
5. Kiểm tra volume identity, mount state, permission và capacity.
6. Nếu corruption committed, dừng retry tự động.
7. Tìm checkpoint/backup đã verify theo catalog và retention policy.
8. Restore vào volume hoặc namespace cô lập.
9. Chạy recovery và integrity verification trên bản restore.
10. Chỉ chuyển traffic sau khi state, generation và readiness đã được xác minh.

Không attach bản backup chưa verify vào production writer. Giữ nguồn lỗi để điều tra.

## 33. Runbook: khi write outcome không xác định

1. Giữ nguyên operation ID, object ID, payload digest và expected version.
2. Không retry bằng operation ID mới.
3. Xác định phase cuối cùng đã hoàn tất: write, force, publish, directory force hay acknowledgement.
4. Chặn update tiếp theo trên cùng object/store nếu có thể tạo xung đột với operation chưa rõ.
5. Lấy ownership lock/fencing token.
6. Đọc commit pointer, manifest, journal hoặc record hiện hành.
7. Xác minh generation, checksum và operation receipt.
8. Phân loại COMMITTED, ABORTED hoặc tiếp tục UNKNOWN.
9. Nếu COMMITTED, trả receipt/kết quả cũ cho caller.
10. Nếu ABORTED có bằng chứng, cho phép retry cùng operation ID theo protocol.
11. Nếu vẫn UNKNOWN, giữ write gate và escalate.

Không suy ra ABORTED từ việc không tìm thấy file temp; temp có thể đã được move hoặc cleanup.

## 34. Alert deduplication và grouping

Một corruption có thể được phát hiện bởi nhiều reader. Nếu mỗi reader tạo một alert độc lập, hệ thống paging lặp và che khuất một incident duy nhất.

Group key có thể gồm:

- environmentId.
- storeId.
- generation.
- failureKind.
- artifactRef hoặc shard.

Không group mọi sự cố của toàn hệ thống vào một alert duy nhất. Cũng không dùng raw object ID làm group key nếu tạo quá nhiều alert. Dùng artifact reference đã chuẩn hóa.

Một incident nên có lifecycle:

~~~text
OPEN -> ACKNOWLEDGED -> INVESTIGATING -> MITIGATED -> RESOLVED
~~~

Resolved chỉ khi điều kiện phục hồi đã được xác minh, không chỉ khi metric tạm thời về 0.

## 35. Suppression và maintenance window

Suppression có thể hữu ích khi:

- Một recovery job chủ động chạy trong maintenance window.
- Một alert con đã được bao phủ bởi incident volume outage lớn hơn.
- Một backup verification job đang được diễn tập có kiểm soát.

Không suppress corruption committed hoặc write outcome unknown chỉ vì đang bảo trì. Nếu maintenance dự kiến tạo alert, gắn change ID và người chịu trách nhiệm; giữ event trong log để audit.

## 36. Alert clear condition

Định nghĩa clear condition trước khi bật alert:

| Alert | Điều kiện clear |
|---|---|
| CommittedDataChecksumMismatch | Artifact được restore/rebuild và verify; phạm vi affected được xác nhận |
| StorageRecoveryFailed | Recovery hoàn tất, invariant đạt và readiness mở theo policy |
| StorageWriteOutcomeUnknown | Operation được reconciliation thành COMMITTED hoặc ABORTED |
| VolumeUnavailable | Volume identity đúng, mount usable và probe theo runbook thành công |
| BackupVerificationFailed | Có backup mới hoặc bản hiện hữu đã verify độc lập |

Không tự clear corruption alert chỉ vì process restart thành công. Process có thể đã bỏ qua artifact hoặc nạp một generation khác.

## 37. SLO và error budget

Đo lường availability cần gắn với contract:

- Read availability: tỷ lệ request đọc hợp lệ được phục vụ từ generation đã verify.
- Write availability: tỷ lệ write được commit và xác nhận trong deadline.
- Recovery time: thời gian từ khi phát hiện instance/store unavailable tới khi state được verify và readiness mở.
- Integrity coverage: tỷ lệ bytes/records hoặc artifacts được kiểm tra theo lịch.
- Backup recoverability: tỷ lệ backup đã được restore-test thành công trong cửa sổ quy định.

Không dùng tổng số request 2xx làm SLO duy nhất. Một service trả 200 từ state stale hoặc chưa verify vẫn có thể sai dù availability nhìn cao.

Ví dụ:

| SLI | Công thức minh họa |
|---|---|
| Verified read success | Successful reads from verified generation / eligible read requests |
| Confirmed write success | Writes with confirmed commit / eligible write requests |
| Recovery success | Successful verified recoveries / recovery attempts |
| Unknown write age | p95/max age of operations still UNKNOWN |
| Integrity scan coverage | Verified bytes / bytes scheduled for verification |

SLO không thay thế paging cho corruption committed; một lỗi nghiêm trọng đơn lẻ có thể cần xử lý ngay.

## 38. Theo dõi backup và restore readiness

Backup thành công về mặt copy chưa chứng minh restore được. Theo dõi:

- Thời điểm backup gần nhất đã verify.
- Source generation và watermark.
- Checksum của từng artifact.
- Backup manifest COMPLETE.
- Key/credential recovery availability.
- Thời gian restore test gần nhất.
- RPO/RTO thực đo.
- Kết quả recovery sau restore.

Alert khi backup verification quá hạn theo policy hoặc restore drill thất bại. Không xóa backup cũ chỉ vì backup mới vừa tạo; giữ retention theo yêu cầu và chỉ xóa khi có bằng chứng các bản còn lại đủ để đáp ứng RPO.

## 39. Capacity và permission có thể gây recovery failure

Recovery failure không phải lúc nào cũng là corruption:

| Dấu hiệu | Khả năng | Kiểm tra |
|---|---|---|
| ENOSPC khi ghi checkpoint | Volume đầy | Usable bytes, quota, inode |
| AccessDeniedException | ACL/UID/GID/mount policy | Service identity và parent permissions |
| NoSuchFileException | Mount/path sai hoặc artifact thiếu | Volume identity, CURRENT và manifest |
| Read-only filesystem | Filesystem chuyển read-only | Mount state và OS log |
| Lock busy | Process khác đang sở hữu store | Process/lease/lock lifecycle |

Alert recovery failure nên mang underlying failureKind để người trực không nhầm capacity/access với data corruption.

## 40. Bảo vệ telemetry khỏi chính storage failure

Nếu log incident chỉ được ghi vào volume đang lỗi, thông tin quan trọng có thể biến mất cùng dữ liệu. Nên:

- Gửi log/metric tới collector ngoài storage volume.
- Giữ một incident event nhỏ trong memory/buffer có giới hạn khi collector tạm unavailable.
- Không để logging block làm treo critical write path.
- Có counter nội bộ cho số event bị drop.
- Không log payload hoặc secret để “giữ bằng chứng”.

Với incident quan trọng, có thể dùng durable control-plane/monitoring backend độc lập. Không dùng cùng file store lỗi làm nguồn bằng chứng duy nhất.

## 41. Kiểm thử alert rule

Test alert bằng dữ liệu giả lập hoặc test volume:

- Corrupt một record committed và xác nhận critical alert.
- Corrupt tail chưa commit và xác nhận recovery xử lý theo protocol, không phát alert committed corruption sai.
- Làm manifest thiếu và xác nhận recovery failure.
- Làm volume read-only hoặc quota cạn trong môi trường test.
- Tạo lỗi force trước publish.
- Tạo lỗi sau publish nhưng trước acknowledgement.
- Xác nhận write outcome unknown tăng và reconciliation clear đúng.
- Phát cùng integrity event từ nhiều reader và xác nhận alert được group.
- Xác nhận alert không clear trước khi artifact verify.
- Xác nhận conflict expectedVersion bình thường không tạo storage incident.

Không gây corruption hoặc làm đầy volume production để kiểm thử.

## 42. Kiểm thử write outcome unknown

Tạo fault injection tại các boundary:

~~~text
before temp write
after partial temp write
after temp force
before publish
after publish
after directory force
before response acknowledgement
~~~

Sau mỗi fault:

1. Restart process.
2. Chạy reconciliation với cùng operation ID.
3. Kiểm tra operation được phân loại COMMITTED hoặc ABORTED khi có bằng chứng.
4. Kiểm tra UNKNOWN được giữ nếu chưa đủ bằng chứng.
5. Retry cùng operation ID.
6. Xác nhận payload không bị áp dụng hai lần.
7. Xác nhận receipt trả cùng kết quả nếu operation đã commit.

Kill process chỉ kiểm tra process-crash recovery; power-loss durability cần môi trường test ở tầng filesystem/device.

## 43. Kiểm thử recovery failure

Test:

- Không có CURRENT hợp lệ.
- Manifest checksum mismatch.
- Snapshot thiếu.
- Journal committed có sequence gap.
- Dedup metadata lệch watermark.
- Index bắt buộc không rebuild được.
- Không đủ dung lượng cho checkpoint.
- Lock không lấy được.
- Backup candidate không qua checksum.

Assertion:

- Readiness không mở.
- Candidate chưa verify không được publish.
- Không tạo store rỗng.
- Không xóa source evidence.
- Recovery failure event có phase và run ID.
- Retry chỉ chạy với failure class cho phép.

## 44. Kiểm thử data corruption

Test:

- Sửa một byte trong payload.
- Sửa header length.
- Sửa generation ID.
- Sửa checksum field.
- Truncate record committed.
- Corrupt index nhưng giữ source snapshot đúng.
- Corrupt manifest hoặc CURRENT.

Xác nhận hệ thống phân biệt corruption của artifact nguồn với index có thể rebuild. Không cho parser cấp phát memory theo length chưa được giới hạn. Không cho recovery bỏ qua corruption committed.

## 45. Những sai lầm thường gặp

- **Gộp mọi lỗi thành storage error:** người trực không biết runbook nào áp dụng. Phân loại theo failure kind và phase.
- **Gọi checksum mismatch là disk failure:** checksum chỉ chứng minh bytes không khớp digest. Điều tra nguyên nhân riêng.
- **Retry corruption:** lỗi deterministic không tự hết. Cách ly và xác minh bản sao.
- **Mở readiness sau recovery attempt:** chỉ mở sau recovery success và invariant verification.
- **Tạo store rỗng khi recovery thất bại:** có thể che giấu mất dữ liệu. Giữ NOT_READY.
- **Coi timeout là write abort:** publish có thể đã xảy ra. Reconcile operation ID.
- **Retry write bằng ID mới:** có thể nhân đôi thay đổi. Giữ operation ID ổn định.
- **Coi file temp là bằng chứng commit:** chỉ commit pointer/receipt xác nhận commit.
- **Clear alert khi process healthy:** process có thể đang đọc generation khác hoặc bỏ qua artifact lỗi. Verify dữ liệu trước.
- **Chỉ lưu incident log trên volume lỗi:** telemetry có thể mất cùng storage. Gửi ra backend độc lập.
- **Alert từng reader riêng lẻ:** tạo paging storm. Group theo store/generation/artifact.
- **Dùng 2xx làm SLO duy nhất:** response thành công chưa chứng minh dữ liệu đã commit và verify.

## 46. Quy trình vận hành đề xuất

Khi có storage incident:

1. Xác định category: DATA_CORRUPTION, RECOVERY_FAILED hay WRITE_OUTCOME_UNKNOWN.
2. Xác định store, generation, object/segment và operation phase.
3. Kiểm tra commit state và phạm vi dữ liệu bị ảnh hưởng.
4. Chuyển readiness/write gate theo policy an toàn.
5. Giữ nguyên source artifact, journal và metadata.
6. Kiểm tra volume, capacity, permission và OS/provider telemetry.
7. Với corruption, xác minh replica/backup độc lập.
8. Với recovery failure, ghi phase và watermark cuối đã verify.
9. Với unknown write, reconcile bằng operation ID và commit point.
10. Chỉ retry khi failure class và commit state cho phép.
11. Chạy integrity check, restore/recovery test và smoke test.
12. Mở readiness sau khi có bằng chứng state hợp lệ.
13. Đóng alert theo clear condition, lưu incident timeline và nguyên nhân đã xác minh.

## Kết luận

Cảnh báo storage phải tách dữ liệu committed bị hỏng, recovery không hoàn tất và write outcome chưa xác định. Corruption cần giữ nguyên bằng chứng và cô lập dữ liệu không còn tin cậy; recovery failure phải giữ service not-ready cho tới khi state được phục hồi và verify; write outcome unknown phải được reconciliation bằng operation ID và commit point trước khi retry. Metric, log và alert cần ghi rõ failure kind, phase, scope, generation và commit state, đồng thời gửi telemetry ra khỏi volume có thể đang lỗi. Chỉ đóng incident khi dữ liệu và thao tác đã được xác minh, không chỉ vì process khởi động lại hoặc metric tạm thời trở về bình thường.
