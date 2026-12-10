# Khôi phục dữ liệu chưa hoàn thành sau khi khởi động

Một process có thể dừng khi đang xử lý request, ghi file, cập nhật database hoặc chuyển message qua queue. Sau khi khởi động lại, ứng dụng phải xác định công việc nào đã hoàn tất, công việc nào chưa bắt đầu và công việc nào có kết quả chưa rõ. Nếu bỏ qua bước này, hệ thống có thể mất dữ liệu đã xác nhận, xử lý trùng một side effect hoặc đọc một file dở dang như thể nó đã hoàn chỉnh.

Khôi phục sau restart là một phần của reliability, không chỉ là thao tác đưa process về trạng thái running. Bài kiểm thử cần chứng minh dữ liệu và operation state trở lại trạng thái hợp lệ trước khi nhận traffic bình thường. Cần đo thời gian phục hồi, kiểm tra invariant và giữ bằng chứng để phân biệt replay an toàn với xử lý trùng hoặc mất dữ liệu.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, trong phạm vi tiến trình và khởi động lại. Nội dung tập trung vào dữ liệu chưa hoàn thành sau khi khởi động, checkpoint, journal, transaction boundary, operation identity, replay, reconciliation và bằng chứng theo SLI/SLO, RTO/RPO.

## 1. Vì sao restart tạo ra trạng thái chưa hoàn thành

Một operation thường đi qua nhiều bước: nhận request, kiểm tra đầu vào, ghi trạng thái, gọi dependency, commit side effect và trả response. Process có thể dừng giữa bất kỳ hai bước nào. Restart không cho biết bước cuối cùng đã thực sự commit hay chưa.

Ví dụ, một service nhận yêu cầu tạo đơn hàng:

1. Nhận request và tạo `operation_id`.
2. Ghi trạng thái `PENDING`.
3. Gọi Inventory để giữ hàng.
4. Ghi reservation ID và chuyển đơn sang `CONFIRMED`.
5. Phát event `OrderCreated`.
6. Trả response thành công.

Nếu process chết sau bước 3, Inventory có thể đã tạo reservation nhưng service chưa lưu reservation ID. Nếu process chết sau bước 4 nhưng trước bước 5, đơn đã được xác nhận nhưng event chưa được phát. Nếu process chết sau bước 5 nhưng trước response, caller có thể retry dù operation đã hoàn tất.

Đây là các trạng thái khác nhau và cần recovery policy tương ứng. Không thể giải quyết tất cả bằng cách chạy lại toàn bộ request hoặc xóa mọi record còn `PENDING`.

## 2. Phân biệt graceful shutdown, process crash và host crash

Các kiểu dừng tạo ra failure window khác nhau:

| Kiểu dừng | Điều có thể xảy ra | Điều cần kiểm chứng |
|---|---|---|
| Graceful shutdown | Process nhận tín hiệu, ngừng nhận việc mới và có thời gian hoàn tất/flush | Shutdown hook, drain timeout, commit và close resource đúng thứ tự |
| Forced process termination | Process bị kill trước khi cleanup hoàn tất | Journal/checkpoint đủ để phục hồi mà không cần cleanup hook |
| Runtime/JVM crash | Process dừng đột ngột do lỗi runtime/native code | Transaction rollback/replay và tính toàn vẹn file/state |
| Container restart | Container bị thay thế; volume có thể được giữ hoặc tạo mới theo cấu hình | Persistent volume, ephemeral data và startup ordering |
| Host/node restart | Process và OS cùng dừng; dữ liệu cache/buffer có thể mất | Storage durability, filesystem recovery và database recovery |
| Power/storage failure | Có thể mất write chưa đạt durability boundary hoặc gặp lỗi thiết bị | RPO, integrity check, replica/backup recovery và reconciliation |

Một process crash không đồng nghĩa với mất điện. OS page cache hoặc storage controller có thể vẫn hoạt động sau khi process chết. Ngược lại, host/power failure có thể làm mất dữ liệu chưa được flush theo durability contract. Test cần ghi rõ failure mode thay vì gọi chung là “restart”.

Graceful shutdown là tối ưu hóa giúp giảm lượng việc dở dang. Correctness không được phụ thuộc hoàn toàn vào shutdown hook vì forced termination, host failure hoặc timeout có thể ngăn hook chạy xong.

## 3. Xác định nguồn dữ liệu có thẩm quyền

Trước khi thiết kế recovery, xác định nguồn nào là nguồn chuẩn cho từng loại trạng thái:

- Database transaction/row là nguồn chuẩn cho trạng thái nghiệp vụ.
- Write-ahead log (WAL), redo log hoặc transaction log hỗ trợ database tự phục hồi theo engine.
- Durable queue/outbox là nguồn chuẩn cho công việc chưa được chuyển giao.
- Consumer offset/checkpoint biểu diễn tiến độ đọc theo semantics của broker.
- File manifest và checksum mô tả file hoàn chỉnh cần được sử dụng.
- Object store version hoặc metadata record xác định artifact đã publish.
- Operation ledger ghi nhận ý định, trạng thái và idempotency key.

Không dùng một bản cache hoặc file tạm làm nguồn chuẩn nếu nó có thể bị tạo lại. Không tự đọc/sửa WAL nội bộ của database bằng logic ứng dụng; database engine phải quản lý recovery log của chính nó. Ứng dụng cần lưu operation state và gọi API/transaction của database theo contract.

Với mỗi dữ liệu, ghi rõ:

1. Ai tạo và ai sở hữu?
2. Khi nào được xem là durable?
3. Commit boundary nằm ở đâu?
4. Có thể replay từ đâu?
5. Có ID để phát hiện duplicate không?
6. Nguồn nào dùng để đối soát sau restart?

## 4. Mô hình trạng thái cho operation dài nhiều bước

Một operation nhiều bước nên có trạng thái bền vững, thay vì chỉ dựa vào việc process còn giữ biến trong memory.

Ví dụ state machine:

```text
PENDING
   |
   v
IN_PROGRESS -----> COMPLETED
   |
   +-------------> RETRYABLE
   |
   +-------------> FAILED_FINAL
   |
   +-------------> REQUIRES_RECONCILIATION
```

Ý nghĩa:

- `PENDING`: đã ghi nhận ý định nhưng chưa bắt đầu side effect.
- `IN_PROGRESS`: worker đã nhận quyền xử lý; operation có thể đang ở giữa các bước.
- `COMPLETED`: side effect và trạng thái hoàn tất đã commit theo contract.
- `RETRYABLE`: có bằng chứng operation chưa hoàn tất và có thể thử lại.
- `FAILED_FINAL`: lỗi nghiệp vụ/kỹ thuật không thể tự retry.
- `REQUIRES_RECONCILIATION`: kết quả bên ngoài chưa rõ; cần tra cứu trước khi replay.

Chuyển trạng thái cần có điều kiện và version để tránh hai worker cùng cập nhật. Ví dụ dùng compare-and-set hoặc optimistic concurrency:

```sql
UPDATE operations
SET state = 'IN_PROGRESS', version = version + 1,
    owner_id = :worker_id
WHERE operation_id = :operation_id
  AND state IN ('PENDING', 'RETRYABLE')
  AND version = :expected_version;
```

Worker chỉ được xử lý khi cập nhật thành công đúng một record. Cần có lease/timeout để thu hồi operation bị bỏ lại khi worker chết, nhưng lease không thay thế idempotency hoặc fencing nếu worker cũ có thể tiếp tục chạy.

## 5. Checkpoint và journal

Checkpoint ghi lại tiến độ đã hoàn thành tại một điểm có thể phục hồi. Journal ghi lại các ý định/sự kiện thay đổi trạng thái theo thứ tự để có thể replay hoặc xác định operation còn dang dở.

### 5.1. Checkpoint

Checkpoint hữu ích với job dài, stream processor hoặc batch lớn. Nó có thể chứa:

- Input offset/sequence đã xử lý.
- Partition/shard đang xử lý.
- Version của state snapshot.
- Các operation đã commit tới checkpoint.
- Schema/version của dữ liệu checkpoint.
- Checksum và thời điểm tạo.

Checkpoint phải được ghi sau khi những side effect mà nó đại diện đã đạt durability boundary. Nếu checkpoint được commit trước side effect, restart có thể bỏ qua dữ liệu chưa được xử lý. Nếu side effect commit trước checkpoint, restart có thể replay và cần idempotency.

### 5.2. Journal/WAL

Journal có thể lưu ý định hoặc event trước khi áp dụng state. Khi restart, recovery đọc journal, xác định record hoàn chỉnh, replay record hợp lệ và bỏ qua/đưa vào xử lý riêng record chưa commit theo protocol.

Một record journal thường cần:

- Sequence tăng đơn điệu trong phạm vi được định nghĩa.
- Operation/event ID duy nhất.
- Record type và schema version.
- Payload hoặc reference tới payload bền vững.
- Length/checksum để phát hiện record ghi dở.
- Commit marker hoặc trạng thái transaction theo protocol.
- Timestamp/causation/correlation metadata.

Không tự chế WAL cho database đã có transaction log. Journal ứng dụng chỉ nên quản lý operation/application state mà database engine không bao quát.

## 6. File tạm, atomic publish và file ghi dở

Ứng dụng thường ghi file theo quy trình: tạo file tạm, ghi nội dung, flush/sync theo durability requirement, xác minh checksum rồi publish bằng rename hoặc metadata update. File tạm chưa được publish không nên được consumer coi là artifact hoàn chỉnh.

Một mẫu khái niệm:

```text
1. Create unique temporary file in target filesystem.
2. Write content and metadata.
3. Flush/force according to durability contract.
4. Verify length/checksum/schema.
5. Atomically publish the file or commit its manifest.
6. Persist directory/metadata changes as required by platform.
7. Mark operation COMPLETED in the authoritative store.
```

Atomic rename thường chỉ có semantics mong muốn trong cùng filesystem và phụ thuộc nền tảng. Nó không tự bảo đảm dữ liệu đã được lưu bền vững qua power loss. Với Java, `FileChannel.force(...)` có thể yêu cầu ghi nội dung/metadata xuống storage theo semantics của provider, nhưng behavior cuối cùng vẫn phụ thuộc filesystem, OS và storage backend. Cần dùng durability contract của môi trường thực tế.

Sau restart, phân loại file:

- File đã publish và manifest/checksum hợp lệ.
- File tạm chưa hoàn tất.
- File đã ghi xong nhưng chưa publish.
- File publish xong nhưng operation metadata chưa cập nhật.
- File thiếu hoặc checksum không hợp lệ.

Cleanup chỉ được xóa file tạm khi xác minh được owner/operation đã hết hiệu lực và file không còn được tham chiếu. Không xóa file chỉ dựa trên tuổi nếu một job hợp lệ có thể chạy lâu hơn ngưỡng đó.

## 7. Transaction boundary và side effect bên ngoài

Database transaction có thể bảo đảm atomicity cho các thay đổi nằm trong cùng database. Nó không tự động bao trùm HTTP call, email, payment gateway, broker hoặc object storage.

Ví dụ một operation:

1. Insert order vào database.
2. Gọi payment provider.
3. Ghi payment reference vào database.
4. Publish event.

Nếu process chết sau bước 2, payment có thể đã thành công nhưng database chưa có reference. Recovery không nên gọi payment lần nữa với request mới. Cần dùng idempotency key ổn định, truy vấn provider theo key/reference và chuyển operation sang `REQUIRES_RECONCILIATION` khi chưa xác định được kết quả.

Các mẫu thiết kế thường dùng:

- **Transactional outbox:** commit business state và event intent trong cùng transaction; relay publish sau.
- **Inbox/deduplication:** consumer ghi nhận event ID đã xử lý trong transaction với side effect nội bộ.
- **Idempotency key:** nhiều lần gọi cùng logical operation cho cùng kết quả nghiệp vụ.
- **Saga/compensation:** xử lý chuỗi side effect ngoài transaction bằng hành động bù khi cần.
- **Reconciliation job:** đối chiếu nguồn chuẩn với provider/broker để xử lý trạng thái unknown.

Không tuyên bố exactly-once chỉ vì broker có transaction hoặc producer có idempotence. Correctness boundary phải bao phủ cả nơi side effect được commit.

## 8. Queue offset và replay sau restart

Với consumer, thứ tự giữa side effect và offset/ACK quyết định rủi ro:

- Commit offset trước side effect: crash sau commit có thể làm mất xử lý.
- Commit side effect trước offset: crash trước offset commit có thể gây redelivery.
- Transactional processing: có thể gộp output và offset trong transaction nếu broker hỗ trợ trong phạm vi đó.
- External database side effect: cần idempotency, inbox/outbox hoặc cơ chế phối hợp phù hợp.

Checkpoint/offset chỉ nên tiến lên khi operation đã đạt commit boundary được định nghĩa. Khi restart, consumer phải biết offset nào an toàn để tiếp tục, record nào có thể replay và cách deduplicate redelivery.

Đối với partitioned queue, lưu offset theo partition. Không dùng một global counter nếu thứ tự chỉ được bảo đảm trong từng partition. Nếu có rebalance, lease hoặc ownership thay đổi, worker cũ cần bị fencing để không commit tiến độ sau khi mất quyền.

## 9. Phân loại công việc chưa hoàn thành khi startup

Startup recovery nên quét và phân loại trạng thái theo protocol thay vì tự động retry tất cả record không phải `COMPLETED`.

| Trạng thái phát hiện | Câu hỏi | Hành động recovery |
|---|---|---|
| `PENDING` | Operation đã được claim chưa? | Claim bằng atomic transition rồi bắt đầu |
| `IN_PROGRESS` với lease còn hạn | Worker cũ còn hợp lệ không? | Chờ/quan sát hoặc xác minh owner; không chạy song song |
| `IN_PROGRESS` với lease hết hạn | Worker cũ đã chết hay chỉ mất kết nối? | Thu hồi có fencing, sau đó xác minh side effect trước replay |
| `RETRYABLE` | Lỗi trước đó có còn tạm thời không? | Retry theo budget/backoff và cùng operation ID |
| `REQUIRES_RECONCILIATION` | External side effect có thể đã xảy ra? | Tra cứu nguồn ngoài theo idempotency/reference trước khi hành động |
| `COMPLETED` | Kết quả và artifact có hợp lệ không? | Giữ nguyên; kiểm tra consistency nếu scenario yêu cầu |
| Corrupt/unknown schema | Có thể đọc record an toàn không? | Cách ly, giữ evidence và yêu cầu xử lý theo runbook |

Không coi `IN_PROGRESS` là bằng chứng operation chưa có side effect. Process có thể chết sau khi provider commit nhưng trước khi cập nhật trạng thái local.

## 10. Startup recovery gate trước khi nhận traffic

Nếu service nhận request bình thường trước khi recovery hoàn tất, request mới có thể cạnh tranh với replay và tạo dữ liệu sai. Nên định nghĩa readiness gate theo các điều kiện thực sự cần thiết.

Một startup sequence có thể gồm:

1. Load config, schema và dependency identity.
2. Mở nguồn dữ liệu authoritative và kiểm tra version/compatibility.
3. Acquire recovery ownership/lease nếu chỉ một instance được phép chạy recovery.
4. Đọc journal/checkpoint và xác minh checksum/sequence.
5. Phân loại incomplete operations.
6. Replay phần chắc chắn an toàn; chuyển phần unknown sang reconciliation.
7. Xác minh invariant và checkpoint mới.
8. Khôi phục consumer/worker theo partition ownership.
9. Đánh giá dependency capacity và backlog.
10. Mở readiness cho traffic theo mức phục vụ được phép.

Không phải service nào cũng cần chặn toàn bộ traffic trong suốt recovery. Có thể cho phép read-only hoặc một số hành trình độc lập, nhưng phải nêu rõ readiness predicate và dữ liệu nào đã sẵn sàng. Health liveness chỉ cho biết process còn chạy; readiness cần thể hiện service có thể phục vụ loại request được công bố.

## 11. Tránh nhiều instance cùng replay

Trong môi trường nhiều replica, nhiều instance có thể khởi động cùng lúc và cùng thấy operation dở dang. Nếu cả hai replay, side effect có thể trùng.

Các cơ chế kiểm soát:

- Atomic claim/compare-and-set trên operation record.
- Lease có thời hạn và owner identity.
- Fencing token/generation tăng đơn điệu để chặn worker cũ.
- Partition ownership hoặc consumer group coordination.
- Unique constraint/idempotency record tại nơi commit side effect.
- Recovery coordinator có quorum/leader semantics rõ ràng nếu cần.

Lease chỉ giúp thu hồi ownership khi worker mất liên lạc. Nếu worker cũ resume sau khi lease hết hạn, fencing hoặc resource-side validation phải ngăn nó tiếp tục ghi. Không dựa vào local clock hoặc một cờ trong memory để quyết định quyền sở hữu trong hệ thống phân tán.

## 12. Replay an toàn và idempotency

Replay có nghĩa là chạy lại một phần công việc từ journal, queue hoặc checkpoint. Replay an toàn khi lặp lại cùng logical operation không tạo side effect mới ngoài contract.

Một operation replayable cần:

- Stable operation/event ID.
- Idempotency key được giữ qua restart và retry.
- Side effect có deduplication bền vững hoặc transaction boundary.
- Thứ tự replay được xác định theo partition/aggregate/version nếu cần.
- Retry budget và backoff.
- Cơ chế xử lý record poison hoặc schema không tương thích.
- Evidence cho biết operation đã được replay bao nhiêu lần và kết quả cuối.

Ví dụ pseudo-code:

```text
recover(operation):
    state = load_authoritative_state(operation.id)

    if state == COMPLETED:
        return state.result

    if state == REQUIRES_RECONCILIATION:
        result = query_external_system(operation.idempotency_key)
        if result.is_committed:
            persist_completed(result.reference)
            return result
        if result.is_unknown:
            keep_for_manual_or_delayed_reconciliation()
            return UNKNOWN

    claim = acquire_with_fencing(operation.id)
    if not claim.acquired:
        return OWNED_BY_ANOTHER_WORKER

    result = execute_idempotently(operation)
    persist_result_and_completed_state(result)
    return result
```

Đây là mô hình khái niệm. Việc claim, side effect và ghi `COMPLETED` cần transaction/atomicity phù hợp với các hệ thống tham gia; không thể giả định nhiều hệ thống ngoài cùng một transaction.

## 13. Record dở dang, corruption và poison data

Không phải mọi record chưa hoàn tất đều có thể replay. Một số record có thể bị truncate, checksum sai, schema không còn tương thích hoặc payload bị hỏng.

Recovery cần phân biệt:

- **Incomplete tail:** phần cuối journal bị ghi dở theo format hỗ trợ nhận diện; có thể bỏ qua/truncate theo recovery protocol.
- **Corrupt committed record:** record được đánh dấu commit nhưng checksum/format sai; cần dừng hoặc cách ly vì có thể mất dữ liệu.
- **Unknown schema version:** record hợp lệ nhưng ứng dụng hiện tại không hiểu; cần migration/compatibility handler.
- **Poison operation:** cùng một operation luôn thất bại do dữ liệu hoặc logic; retry vô hạn không giúp.
- **Missing referenced artifact:** metadata trỏ tới file/object không còn tồn tại.

Không tự động xóa record lỗi chỉ để startup thành công. Cần giữ nguyên evidence, cách ly record theo policy, phát cảnh báo và xác định liệu operation có thể được phục hồi thủ công hay không.

## 14. Thứ tự và dependency khi phục hồi

Một operation có thể phụ thuộc vào dữ liệu hoặc event được tạo trước đó. Replay sai thứ tự có thể tạo trạng thái không hợp lệ.

Các nguyên tắc:

- Giữ thứ tự trong partition/aggregate nếu contract yêu cầu.
- Không replay consumer event trước khi schema/migration tương thích.
- Phục hồi nguồn dữ liệu authoritative trước projection/cache phụ thuộc.
- Không phát event `COMPLETED` trước khi side effect commit.
- Rebuild read model từ sequence/checkpoint rõ ràng.
- Ghi version/checkpoint mới sau khi replay hoàn tất.
- Với dependency ngoài, xác minh endpoint và idempotency semantics trước khi replay.

Nếu có thể xử lý song song, chia theo key/partition độc lập và đo contention. Không parallelize một cách tùy tiện các operation có quan hệ thứ tự.

## 15. Fault injection matrix cho process restart

Test cần gây dừng ở các điểm khác nhau của operation lifecycle. Dùng process/container test riêng, dữ liệu có thể tái tạo và fault injector đã xác minh.

| Điểm dừng | Trạng thái có thể còn lại | Kết quả mong đợi sau restart |
|---|---|---|
| Sau khi nhận request, trước khi ghi intent | Chưa có durable operation | Caller có thể retry; không có side effect |
| Sau khi ghi `PENDING` | Intent tồn tại, chưa side effect | Recovery claim và bắt đầu đúng một lần |
| Sau khi claim `IN_PROGRESS` | Ownership có thể còn lease | Lease/fencing cho phép thu hồi an toàn |
| Sau khi gọi dependency, trước khi lưu response | External outcome unknown | Tra cứu bằng idempotency key trước replay |
| Sau database commit, trước publish event | Business state đã commit, event intent có thể chưa phát | Outbox relay tiếp tục publish |
| Sau publish, trước khi đánh dấu outbox sent | Event có thể đã được broker nhận | Retry với stable event ID; consumer deduplicate |
| Sau file write, trước flush/force | File có thể chưa bền vững | File không được coi là complete; phục hồi theo manifest/checksum |
| Sau flush, trước atomic publish | File hoàn chỉnh nhưng chưa visible theo protocol | Recovery có thể xác minh và publish lại an toàn |
| Sau publish, trước update metadata | File có thể tồn tại nhưng metadata chưa cập nhật | Reconcile file/manifest và operation record |
| Sau side effect, trước consumer ACK/offset | Message có thể redeliver | Idempotent side effect hoặc deduplication |
| Sau ACK/offset, trước side effect | Có thể mất xử lý | Test phải phát hiện vi phạm ordering contract |
| Trong lúc replay | Một phần operation đã hoàn tất | Replay tiếp tục mà không lặp side effect |

Fault cần được xác minh bằng process exit/container event, injector log và timestamp. Nếu chỉ gửi tín hiệu nhưng process không dừng, test không chứng minh crash recovery.

## 16. Đo thời gian phục hồi và backlog

Recovery time cần chia thành các mốc:

- `time_to_process_started`: process mới bắt đầu.
- `time_to_data_source_ready`: nguồn dữ liệu authoritative mở được.
- `time_to_recovery_scan_complete`: scan journal/operation state hoàn tất.
- `time_to_replay_complete`: replay phần an toàn hoàn tất.
- `time_to_reconciliation_complete`: trạng thái unknown được giải quyết theo policy.
- `time_to_service_ready`: readiness predicate đạt.
- `time_to_sli_restore`: hành trình người dùng đạt lại SLO ổn định.

Không dùng process start time làm RTO nếu service chưa sẵn sàng. RTO cần có start predicate và end predicate theo business contract. RPO được đánh giá từ operation/write đã ACK và điểm dữ liệu có thể phục hồi, không chỉ từ số record đọc được sau restart.

Với backlog (B), tốc độ xử lý recovery μ và tốc độ công việc mới đến λ, nếu μ lớn hơn λ thì thời gian drain xấp xỉ:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

Đây là ước lượng đơn giản; partition skew, payload size, retry, dependency capacity và contention có thể làm thời gian thực tế khác đáng kể. Nếu recovery throughput không vượt arrival rate, backlog sẽ không giảm bền vững.

## 17. Metric và bằng chứng cần thu

### 17.1. Operation/recovery metrics

- Count theo state: pending, in-progress, retryable, completed, reconciliation, failed.
- Số operation được claim, replay, retry, deduplicate và dead-letter.
- Recovery scan duration và replay throughput.
- Lease expiry, fencing rejection và ownership conflict.
- Checkpoint/offset trước và sau restart.
- Journal sequence, incomplete tail và checksum failure.
- Backlog depth, oldest age và drain rate.

### 17.2. Service/dependency SLI

- Request success/error/timeout và p95/p99.
- Time to readiness và time to SLO restoration.
- Dependency reconnect/connection pool wait.
- Consumer lag, event delivery và side-effect completion.
- Missing/duplicate operation và invariant violation.
- RTO/RPO theo predicate đã định.

### 17.3. Artifact

Mỗi run nên có `test_run_id`, `fault_id`, `operation_id`, `event_id`, `checkpoint_id` và `instance_id` để liên kết:

- Application startup/recovery log.
- Process/container termination event.
- Journal/checkpoint manifest và checksum.
- Database transaction/commit evidence.
- Queue publish/consumer offset evidence.
- Operation ledger trước/sau recovery.
- Metrics, traces và timeline.
- Reconciliation report và final status.

Không ghi secret hoặc toàn bộ payload nhạy cảm vào artifact. Dùng ID, checksum, metadata đã redaction và nguồn tham chiếu có quyền truy cập phù hợp. Giữ artifact ở storage độc lập với volume đang được test.

## 18. SLI/SLO và tiêu chí correctness

Một số SLI phù hợp:

| SLI | Cách đo | Điều chứng minh |
|---|---|---|
| Recovery readiness time | Từ restart đến readiness predicate | Service sẵn sàng nhận loại traffic được công bố |
| Business SLI restoration | Từ fault đến khi success/latency đạt SLO | Hành trình người dùng phục hồi |
| Replay throughput | Operation hợp lệ hoàn tất mỗi giây | Capacity của recovery path |
| Backlog oldest age | Tuổi operation/message cũ nhất còn pending | Công việc tồn đọng có được xử lý kịp không |
| Incomplete operation resolution | Tỷ lệ operation dở dang được phân loại và giải quyết | Recovery scan có bao phủ dữ liệu chưa hoàn thành không |
| Duplicate side-effect rate | Logical operation tạo side effect nhiều lần | Idempotency/deduplication có hiệu quả không |
| Acknowledged data survival | Operation đã ACK còn tồn tại sau restart | Durability theo contract |
| Reconciliation mismatch | Missing, duplicate, corrupt hoặc state conflict | Tính đúng đắn dữ liệu cuối |

SLO cần xác định denominator, time window, operation class và điều kiện loại trừ. Ví dụ minh họa: 100% operation đã ACK được bảo toàn theo durability contract; không có side effect trùng; 99% backlog an toàn được drain trong thời hạn đã duyệt; business SLI trở lại mục tiêu trong RTO. Giá trị thực tế phải lấy từ yêu cầu dịch vụ.

Không gộp correctness vào một tỷ lệ thành công trung bình. Một operation mất có thể rất hiếm nhưng vẫn vi phạm invariant bắt buộc.

## 19. Ví dụ thực hành: xử lý file upload bị restart giữa chừng

Một service nhận file upload lớn, ghi vào object staging rồi cập nhật metadata trong database. Process có thể bị kill trong lúc upload hoặc sau khi object được ghi nhưng trước khi metadata chuyển sang `COMPLETED`.

**Thiết kế operation:** tạo `upload_id` ổn định; ghi trạng thái `PENDING`; ghi object vào key staging riêng; lưu checksum, size và schema; xác minh object; publish object/manifest theo protocol; cuối cùng cập nhật metadata `COMPLETED`.

**Giả thuyết:** sau restart, upload chưa hoàn tất không được hiển thị như file hoàn chỉnh; upload đã commit được giữ nguyên; object staging có thể được tiếp tục hoặc dọn theo ownership; retry cùng `upload_id` không tạo file nghiệp vụ trùng.

**Kịch bản fault:**

1. Kill process sau khi tạo operation record nhưng trước khi ghi object.
2. Restart và xác minh operation được tiếp tục hoặc đánh dấu retryable.
3. Chạy lại và kill sau khi ghi một phần object.
4. Restart, xác minh checksum/size không đạt nên object chưa được publish.
5. Chạy lại và kill sau khi object hoàn chỉnh nhưng trước khi cập nhật metadata.
6. Restart, đối chiếu object/manifest rồi hoàn tất metadata mà không upload trùng.
7. Kill sau khi metadata hoàn tất nhưng trước response client.
8. Retry cùng upload ID và xác minh kết quả trả về cùng object đã hoàn tất.

**Bằng chứng:** operation ledger, object version, checksum, metadata state, process event, request/response và reconciliation report. PASS khi file đã ACK/COMPLETED tồn tại đầy đủ, file dở dang không bị công bố, không có duplicate và SLI/RTO đạt mục tiêu.

## 20. Mẫu kế hoạch kiểm thử recovery sau restart

```yaml
restart_recovery_experiment:
  experiment_id: upload-restart-recovery-01
  scope:
    environment: isolated_test
    service: approved_test_service
    operation_type: file_upload
  contract:
    durable_ack_point: approved_commit_boundary
    rto_target: approved_duration
    rpo_target: approved_loss_window
    invariants:
      - completed_upload_has_valid_object_and_metadata
      - incomplete_upload_is_not_published
      - no_duplicate_logical_upload
  state_model:
    states:
      - PENDING
      - IN_PROGRESS
      - RETRYABLE
      - REQUIRES_RECONCILIATION
      - COMPLETED
      - FAILED_FINAL
    operation_identity: stable_upload_id
  recovery:
    startup_gate: validate_journal_and_reconcile_before_full_readiness
    ownership: lease_with_fencing_or_atomic_claim
    replay: idempotent_by_operation_id
    corrupt_record_policy: quarantine_and_preserve_evidence
  workload:
    model: open_loop
    offered_rate: approved_rate
    continue_during_recovery: approved_setting
  faults:
    - after_intent_commit
    - during_partial_write
    - after_data_flush_before_publish
    - after_publish_before_metadata_commit
    - after_completion_before_client_response
  measurements:
    - recovery_scan_duration
    - replay_throughput
    - time_to_service_ready
    - time_to_sli_restore
    - backlog_oldest_age_and_drain
    - acknowledged_operation_survival
    - missing_duplicate_corrupt_record_count
  acceptance:
    all_acknowledged_operations_preserved: true
    incomplete_data_not_published: true
    no_duplicate_side_effect: true
    rto_rpo_within_target: true
  stop_conditions:
    - out_of_scope_data_impact
    - integrity_violation
    - multiple_unfenced_recovery_owners
    - evidence_collection_failure
```

Các giá trị `approved_*` là placeholder phải thay bằng contract và giới hạn thực tế. Template không phải cấu hình production mặc định.

## 21. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Failure mode và điểm dừng process được xác minh.
- Recovery xác định đúng trạng thái operation và nguồn dữ liệu authoritative.
- Operation đã ACK/COMPLETED được bảo toàn theo contract.
- Operation chưa hoàn tất được replay hoặc đưa vào reconciliation an toàn.
- Không có side effect trùng, mất hoặc file dở dang được công bố như hoàn chỉnh.
- Recovery ownership không tạo hai worker cùng ghi; worker cũ bị fencing khi mất quyền.
- Readiness chỉ mở theo predicate đã định.
- SLI/SLO, RTO/RPO, backlog và invariant cuối cùng đạt.
- Artifact đủ để truy lại fault, state transition và reconciliation.

**FAIL** khi:

- Operation đã ACK bị mất sau restart vượt durability contract.
- Replay tạo duplicate side effect hoặc bỏ qua operation chưa hoàn tất.
- Checkpoint/offset tiến lên trước commit boundary và làm mất công việc.
- File/record partial được đánh dấu completed.
- Hai instance cùng recovery một operation mà không có idempotency/fencing.
- Startup mở traffic trước khi dữ liệu bắt buộc sẵn sàng.
- Recovery vượt RTO hoặc dữ liệu mất vượt RPO.
- Invariant cuối cùng không đạt.

**INCONCLUSIVE** khi:

- Fault injector không dừng đúng process/đúng failure window.
- Không có operation ledger hoặc nguồn chuẩn để xác minh kết quả.
- Journal/checkpoint artifact bị thiếu do collector lỗi.
- Workload không đạt mục tiêu hoặc môi trường drift ngoài kiểm soát.
- Không thể phân biệt operation chưa commit với external side effect đã commit.

Không kết luận PASS chỉ vì process khởi động thành công hoặc health check xanh. Cần chứng minh dữ liệu dở dang được phân loại, replay/reconcile đúng và service đạt lại SLO.

## 22. Điều kiện dừng và an toàn

Restart recovery test cần chạy trong môi trường có dữ liệu cô lập hoặc có thể tái tạo. Stop condition nên gồm:

- Fault tác động nhầm process, volume, tenant hoặc môi trường.
- Có dấu hiệu mất dữ liệu ngoài fixture hoặc side effect không thể đảo ngược.
- Hai recovery owner cùng hoạt động mà không có fencing.
- Journal/checkpoint corruption vượt khả năng xử lý của test.
- Dependency hoặc backlog vượt ngưỡng an toàn.
- Recovery loop lặp vô hạn hoặc startup không thể đạt readiness.
- Không thể giữ bằng chứng độc lập.
- Không có runbook rollback/recovery được xác nhận.

Khi dừng, ngừng fault, giữ operation ledger và artifact, bảo vệ nguồn dữ liệu authoritative và chạy reconciliation theo runbook. Không xóa journal, checkpoint, queue hoặc file tạm để làm startup thành công nếu chưa xác định ý nghĩa của chúng.

## 23. Những sai lầm thường gặp

- **Dựa vào shutdown hook.** Hook không chạy hoặc không hoàn tất khi process bị kill/host crash.
- **Retry tất cả trạng thái `IN_PROGRESS`.** Side effect bên ngoài có thể đã commit.
- **Checkpoint trước side effect.** Restart có thể bỏ qua công việc chưa hoàn tất.
- **Side effect trước checkpoint mà không idempotency.** Replay có thể tạo duplicate.
- **Coi producer/consumer ACK là cùng một ranh giới.** Message accepted không đồng nghĩa nghiệp vụ hoàn tất.
- **Mở readiness ngay sau process start.** Recovery scan hoặc replay có thể chưa xong.
- **Dùng lease mà không fencing.** Worker cũ có thể resume và ghi sau khi mất quyền.
- **Xóa file tạm theo tuổi.** Job hợp lệ có thể vẫn đang sử dụng file.
- **Đọc/sửa WAL database bằng code ứng dụng.** Có thể phá recovery protocol của engine.
- **Chỉ so sánh row count.** Không phát hiện một record mất và một record trùng.
- **Không lưu operation ID.** Không thể phân loại timeout/unknown hoặc đối chiếu retry.
- **Coi process ready là RTO đạt.** Business SLI, backlog và data convergence có thể chưa phục hồi.
- **Bỏ qua schema version của checkpoint/journal.** Binary mới có thể đọc sai state cũ.

Khôi phục dữ liệu chưa hoàn thành sau khi khởi động đòi hỏi một nguồn trạng thái bền vững, operation identity ổn định và quy tắc rõ cho commit, replay, reconciliation. Checkpoint/journal giúp xác định tiến độ; idempotency và fencing ngăn side effect trùng; startup recovery gate bảo đảm traffic chỉ mở khi dữ liệu cần thiết đã sẵn sàng. Reliability test phải dừng process ở nhiều failure window, tiếp tục workload có kiểm soát, đối chiếu từng operation đã ACK và đo thời gian tới SLI/SLO ổn định. Chỉ khi dữ liệu cuối cùng thỏa invariant và RTO/RPO theo contract, restart mới được xem là phục hồi thành công.
