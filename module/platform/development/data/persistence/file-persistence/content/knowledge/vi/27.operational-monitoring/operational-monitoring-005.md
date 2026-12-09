# Theo dõi tiến độ tạo bản chụp, hợp nhất và sao lưu

Snapshot, compaction và backup thường chạy lâu hơn một request thông thường. Chúng có thể đọc hàng trăm gigabyte, tạo nhiều file mới, chờ khóa, xác minh checksum và giữ đồng thời cả dữ liệu cũ lẫn dữ liệu mới. Nếu chỉ ghi một dòng “job started” rồi nhiều giờ sau ghi “job completed”, người vận hành không biết công việc đang tiến triển, bị kẹt, thiếu dung lượng hay đã hoàn thành phần dữ liệu nhưng chưa công bố kết quả.

Theo dõi tiến độ cần cho biết một job đang ở giai đoạn nào, đã xử lý bao nhiêu công việc, còn bao nhiêu, tốc độ hiện tại, thời gian dự kiến, checkpoint có thể tiếp tục sau restart và kết quả đã được công bố hay chưa. Với file persistence trong Java, thông tin này phải gắn với generation, sequence/watermark, file inventory và commit protocol của storage.

Bài viết trình bày cách thiết kế trạng thái job và progress counters cho snapshot, compaction và backup; cách đo throughput/ETA mà không gây hiểu nhầm; cách lưu checkpoint bền vững; cách phát metric, log và trace; cùng ví dụ Java để instrument một job dài hạn. Nguyên tắc quan trọng là tiến độ xử lý và việc công bố dữ liệu là hai mốc riêng: đọc/ghi xong chưa có nghĩa snapshot, compaction hoặc backup đã trở thành kết quả hợp lệ.

## 1. Theo dõi một job dài hạn cần trả lời điều gì?

Một dashboard hữu ích phải giúp người vận hành trả lời nhanh:

- Job nào đang chạy, thuộc storage root/generation nào?
- Job đang ở stage nào và đã ở stage đó bao lâu?
- Đơn vị công việc là byte, record, file, partition hay sequence?
- Đã xử lý bao nhiêu và tổng khối lượng được xác định bằng cách nào?
- Tốc độ đọc, ghi, verify và publish hiện tại là bao nhiêu?
- Job có tiến triển trong khoảng thời gian gần đây không?
- Job đang chờ lock, I/O, disk space, KMS hay remote backup target?
- Checkpoint cuối cùng ở đâu và có thể resume sau crash không?
- Đầu ra đã được force, verify và publish chưa?
- Job thất bại có để lại temp/orphan data cần cleanup không?

Không nên chỉ có một phần trăm tổng thể. Job có thể hoàn thành 100% copy nhưng chưa verify checksum; compaction có thể đã ghi xong output nhưng chưa thay manifest; backup có thể đã upload đủ file nhưng chưa publish backup catalog. Dashboard phải thể hiện các stage này riêng.

## 2. Xây dựng lifecycle cho snapshot, compaction và backup

Ba loại job có các bước khác nhau, nhưng có thể dùng một state machine chung:

| Trạng thái | Ý nghĩa |
|---|---|
| CREATED | Job đã được tạo và có job ID. |
| QUEUED | Job chờ worker hoặc tài nguyên. |
| WAITING | Worker đã chạy nhưng đang chờ một dependency có chủ đích như lock, KMS, remote target hoặc disk capacity. |
| RUNNING | Đang thực hiện một stage. |
| PAUSING | Đang dừng tại checkpoint an toàn. |
| PAUSED | Đã lưu checkpoint và có thể resume. |
| VERIFYING | Đang kiểm tra checksum, sequence, inventory hoặc invariant. |
| PUBLISHING | Đang công bố manifest/pointer/catalog. |
| SUCCEEDED | Đầu ra đã được publish và xác minh theo contract. |
| FAILED | Job không thể tiếp tục tự động hoặc đã hết retry policy. |
| CANCELLED | Job được hủy theo quy trình có kiểm soát. |
| NEEDS_ATTENTION | Có thể tiếp tục nhưng cần người vận hành xử lý điều kiện bên ngoài. |

Không đánh dấu SUCCEEDED ngay khi vòng lặp copy/merge kết thúc. Với snapshot hoặc compaction, job chỉ thành công khi generation mới được verify và manifest commit hoàn tất. Với backup, job chỉ thành công khi toàn bộ file required được verify và backup manifest/catalog đã publish.

### 2.1. Các stage thường gặp

| Snapshot | Compaction | Backup |
|---|---|---|
| ACQUIRE_BARRIER | SELECT_INPUTS | PIN_SOURCE |
| PIN_SOURCE | READ_INPUTS | ENUMERATE_FILES |
| SCAN_OR_COPY | MERGE_RECORDS | COPY_OR_UPLOAD |
| WRITE_SNAPSHOT | WRITE_OUTPUT | VERIFY_CHECKSUMS |
| BUILD_INDEX | BUILD_INDEX | WRITE_BACKUP_MANIFEST |
| VERIFY_OUTPUT | VERIFY_OUTPUT | PUBLISH_CATALOG |
| PUBLISH_MANIFEST | PUBLISH_MANIFEST | RELEASE_SOURCE_PIN |
| RELEASE_OLD_SOURCE | CLEANUP_OLD_RUNS | RETENTION_HANDOFF |

Stage names nên ổn định qua các phiên bản để dashboard, alert và automation không bị hỏng mỗi khi đổi implementation. Có thể thêm stage mới, nhưng không tái sử dụng tên cũ cho ý nghĩa khác.

### 2.2. State của job và state của output

Job có thể FAILED trong khi output tạm vẫn tồn tại; job có thể SUCCEEDED nhưng cleanup file cũ vẫn đang chờ một job khác. Vì vậy, phân biệt:

- **Job state:** trạng thái thực thi của worker.
- **Artifact state:** trạng thái của snapshot/generation/backup artifact.
- **Storage state:** generation hiện hành và committed watermark.
- **Cleanup state:** file cũ/orphan còn cần xử lý hay không.

Ví dụ compaction job có thể tạo output generation G52, verify thành công và publish manifest G52. Sau đó cleanup G51 bị trì hoãn do reader lease. Compaction đã SUCCEEDED; cleanup backlog vẫn là metric riêng. Không giữ job ở RUNNING vô hạn chỉ vì file cũ chưa thể xóa.

## 3. Chọn đơn vị đo tiến độ đúng

Tiến độ chỉ có ý nghĩa khi biết mẫu số và đơn vị. Dùng sai đơn vị có thể khiến dashboard báo 99% trong nhiều giờ hoặc báo 100% dù còn việc quan trọng.

### 3.1. Snapshot

Có thể đo:

- Số partition/shard đã scan.
- Số byte source đã đọc.
- Số byte snapshot output đã ghi.
- Số record đã encode.
- Số file đã force và verify.
- Số index segment đã tạo.
- Committed sequence đã bao phủ.

Nếu snapshot scan dữ liệu thay đổi trong lúc chạy, mẫu số phải được đóng băng tại source generation/watermark đã pin. Không tính phần trăm dựa trên tổng dung lượng storage hiện tại đang tăng.

### 3.2. Compaction

Có thể đo:

- Số input run/segment đã chọn.
- Số byte input đã đọc.
- Số record đã xét.
- Số record live được giữ.
- Số tombstone/old version được loại.
- Số byte output đã ghi.
- Số output file đã verify.
- Key range/partition đã hoàn tất.

Không dùng output bytes chia input bytes làm phần trăm hoàn thành. Compression, tombstone elimination và duplicate version removal làm output nhỏ hơn input; output bytes có thể thấp hơn nhiều dù job đã gần xong. Ngược lại, dữ liệu nén kém có thể khiến output lớn hơn input.

### 3.3. Backup

Có thể đo:

- Số file được enumerate.
- Số file đã copy/upload.
- Số byte source và destination.
- Số file/byte đã checksum verify.
- Số journal segment và sequence range đã lưu.
- Số dependency/key reference đã xác minh.
- Backup manifest đã publish hay chưa.

File nhỏ và file lớn có chi phí khác nhau. Báo cả file count và byte count. Phần trăm theo số file có thể gây hiểu nhầm nếu một file chiếm 90% dung lượng; phần trăm theo byte cũng có thể che giấu nhiều file nhỏ còn cần verify. Dashboard nên hiển thị hai chỉ số.

## 4. Định nghĩa progress để không gây hiểu nhầm

Một progress event tối thiểu nên có:

| Trường | Ý nghĩa |
|---|---|
| jobId | ID duy nhất của một lần chạy. |
| jobType | SNAPSHOT, COMPACTION hoặc BACKUP. |
| state | Trạng thái lifecycle hiện tại. |
| stage | Stage cụ thể đang chạy. |
| sourceGeneration | Generation/manifest đã pin. |
| sourceWatermark | Sequence/checkpoint của source view. |
| completedUnits | Số đơn vị đã xử lý trong stage. |
| totalUnits | Tổng số đơn vị đã biết; null nếu chưa xác định. |
| bytesRead/bytesWritten | I/O đã thực hiện. |
| filesCompleted/filesTotal | Tiến độ file inventory nếu có. |
| startedAt/updatedAt | Thời điểm bắt đầu và cập nhật gần nhất. |
| checkpointId | Điểm có thể resume gần nhất. |
| attempt | Số lần thử hoặc resume. |
| workerEpoch | Fencing token/epoch của worker sở hữu job. |

Phần trăm của một stage:

\[
progress = \frac{completedUnits}{totalUnits} \times 100
\]

Chỉ hiển thị khi totalUnits đã biết và lớn hơn 0. Nếu tổng chưa biết, hiển thị “đang xác định” hoặc số byte/record đã xử lý, không bịa ra phần trăm.

### 4.1. Không để mẫu số thay đổi tùy tiện

Nếu job liên tục phát hiện thêm file hoặc partition trong khi scan, totalUnits tăng và phần trăm có thể giảm. Có hai lựa chọn:

- Đóng băng inventory/source view trước khi bắt đầu xử lý.
- Hiển thị tổng tạm thời và đánh dấu estimate; khi inventory chốt, bắt đầu một progress phase có mẫu số ổn định.

Với backup, hãy enumerate từ manifest đã pin rồi đóng băng file list. Với compaction, input run set phải được chốt trước khi tính tổng. Với snapshot, committed watermark và source generation xác định tập dữ liệu đầu vào.

### 4.2. Progress tổng thể có trọng số

Có thể hiển thị một phần trăm tổng thể từ các stage:

\[
P = \sum_{i=1}^{n} w_i p_i
\]

Trong đó \(p_i\) là tiến độ stage i từ 0 đến 1, \(w_i\) là trọng số stage và tổng trọng số bằng 1. Trọng số phải dựa trên dữ liệu đo thực tế hoặc được ghi rõ là ước lượng.

Ví dụ backup có các stage enumerate, copy, verify và publish. Nếu copy chiếm phần lớn thời gian, trọng số copy có thể cao hơn. Tuy nhiên, progress tổng thể không thay thế state: khi copy đạt 100% nhưng verify chưa xong, job vẫn ở VERIFYING. Khi manifest chưa publish, backup chưa phải restore point hợp lệ.

Không dùng một trọng số cố định cho mọi kích thước/workload nếu thời gian từng stage thay đổi lớn. Có thể hiển thị stage progress là chỉ số chính và tổng thể là estimate phụ.

## 5. Theo dõi snapshot từ barrier đến publish

Snapshot thường bắt đầu bằng việc chọn một source view nhất quán. Đó có thể là manifest generation đã pin và committed sequence C, hoặc snapshot barrier được storage protocol cấp.

### 5.1. Các mốc nên ghi nhận

1. Job được tạo và xếp hàng.
2. Writer barrier/sequence C được lấy.
3. Source generation được pin.
4. Input inventory/partition list được chốt.
5. Scan/copy/serialize bắt đầu.
6. Snapshot data files được ghi.
7. Index hoặc metadata phụ trợ được tạo.
8. Output được force và checksum verify.
9. Snapshot manifest được ghi và publish.
10. Source pin được release; cleanup cũ được lên lịch nếu phù hợp.

Các timestamp này giúp phân biệt thời gian chờ barrier với thời gian I/O. Nếu snapshot mất 40 phút nhưng 35 phút nằm ở ACQUIRE_BARRIER, tối ưu tốc độ serialize không giải quyết vấn đề chính.

### 5.2. Chỉ số snapshot

| Metric | Loại | Dùng để |
|---|---|---|
| snapshot_jobs_active | Gauge | Số job đang chạy. |
| snapshot_stage_duration_seconds | Histogram | Thời gian từng stage. |
| snapshot_bytes_scanned_total | Counter | Tổng byte đã scan. |
| snapshot_bytes_written_total | Counter | Tổng byte snapshot đã ghi. |
| snapshot_records_written_total | Counter | Số record đã encode. |
| snapshot_partitions_completed_total | Counter | Tổng partition đã hoàn tất qua các job. |
| snapshot_last_success_timestamp | Gauge | Thời điểm snapshot thành công gần nhất. |
| snapshot_source_watermark | Gauge | Sequence snapshot đã bao phủ. |
| snapshot_oldest_pending_age_seconds | Gauge | Tuổi yêu cầu snapshot đang chờ. |

Counter nên tăng đơn điệu trong một process lifetime. Khi process restart, counter exporter có thể reset; job progress bền vững phải lấy từ checkpoint store, không suy ra từ metric counter đã reset.

### 5.3. Kiểm tra freshness của snapshot

Một snapshot có thể hoàn thành đúng kỹ thuật nhưng đã quá cũ so với tốc độ update. Theo dõi:

\[
snapshot\_lag = currentCommittedSequence - snapshotSequence
\]

Nếu sequence không cùng một miền hoặc có partition riêng, tính lag theo partition hoặc thời gian/commit watermark tương ứng. Không trừ hai sequence thuộc generation khác nhau nếu không có mapping.

Theo dõi cả thời gian từ lần snapshot thành công gần nhất và khoảng cách sequence. Nếu workload thấp, sequence lag nhỏ không có nghĩa backup/snapshot mới gần đây; ngược lại, workload cao có thể làm sequence lag lớn trong vài phút.

## 6. Theo dõi compaction và merge

Compaction có hai nhóm tiến độ: đọc/merge input và publish output. Đây là điểm thường bị đo sai vì số byte output phụ thuộc compression, tombstone và version elimination.

### 6.1. Chốt input set

Trước khi merge, job nên lưu:

- Input run/segment IDs.
- Source manifest generation.
- Sequence range/watermark.
- Key range hoặc partition.
- Kích thước input dự kiến.
- Reader/snapshot low watermark dùng cho retention.

Input set đóng băng giúp progress có mẫu số ổn định. Nếu writer tạo run mới sau khi compaction bắt đầu, run mới thuộc job sau hoặc delta tail riêng; không âm thầm cộng chúng vào tổng hiện tại.

### 6.2. Chỉ số compaction

| Metric | Ý nghĩa |
|---|---|
| compaction_input_bytes_total | Byte đã đọc từ input runs. |
| compaction_output_bytes_total | Byte đã ghi vào output. |
| compaction_records_examined_total | Record đã xét. |
| compaction_records_retained_total | Record được giữ. |
| compaction_tombstones_dropped_total | Tombstone được phép loại. |
| compaction_runs_pending | Số run chờ compaction. |
| compaction_backlog_bytes | Byte ước lượng đang chờ merge. |
| compaction_oldest_run_age_seconds | Tuổi run cũ nhất. |
| compaction_publish_duration_seconds | Thời gian verify và publish. |
| compaction_last_success_timestamp | Lần compaction thành công gần nhất. |

Các counter records retained/dropped có thể chỉ được biết chính xác sau khi scan hết input. Trong lúc chạy, hiển thị số hiện tại và đánh dấu chưa final.

### 6.3. Đo tốc độ xử lý và backlog

Compaction throughput:

\[
throughput_{read} = \frac{\Delta inputBytes}{\Delta time}
\]

Backlog chỉ giảm khi compaction xử lý nhanh hơn tốc độ ingest tạo run mới. Theo dõi:

- Input bytes/second.
- Output bytes/second.
- Ingest bytes/second.
- Backlog bytes và số run.
- Tuổi run cũ nhất.
- Read amplification của lookup.
- Disk free space và compaction temporary space.

Nếu backlog tăng liên tục dù từng job báo tiến độ đều, compaction capacity đang thấp hơn tốc độ tạo dữ liệu. Đây là vấn đề capacity, không phải chỉ là một job bị kẹt.

### 6.4. Tiến độ publish khác tiến độ merge

Khi merge record xong, compaction còn phải:

1. Force output files.
2. Verify checksum, key range, sequence và transaction boundaries.
3. Build/verify index.
4. Tạo manifest generation mới.
5. Force manifest và publish current pointer.
6. Chờ reader cũ rời generation trước khi cleanup source.

Dashboard nên hiển thị MERGING 100%, VERIFYING, PUBLISHING hoặc CLEANUP_PENDING theo từng trạng thái. Không báo job hoàn tất ở cuối vòng lặp merge.

## 7. Theo dõi backup và khả năng phục hồi

Backup progress cần phản ánh cả dữ liệu đã chuyển và khả năng restore. Upload hoàn tất không chứng minh backup usable.

### 7.1. Các stage backup

1. PIN_SOURCE: pin manifest/generation và committed watermark.
2. ENUMERATE_FILES: tạo inventory từ manifest.
3. COPY_OR_UPLOAD: chuyển file sang backup target.
4. VERIFY_CHECKSUMS: xác minh size/checksum và sequence range.
5. WRITE_BACKUP_MANIFEST: ghi manifest artifact.
6. PUBLISH_CATALOG: công bố backup ID/restore point.
7. RELEASE_SOURCE_PIN: giải phóng nguồn đã pin.

Nếu backup dùng incremental chain, cần xác minh parent backup còn tồn tại và chuỗi sequence không có gap. Backup mới có thể upload đủ file nhưng không thể restore độc lập nếu parent đã bị xóa.

### 7.2. Chỉ số backup

| Metric | Loại | Ý nghĩa |
|---|---|---|
| backup_jobs_active | Gauge | Số backup job đang chạy. |
| backup_files_total | Gauge | Tổng số file trong inventory đã đóng băng của các job đang hoạt động. |
| backup_file_transfer_completions_total | Counter | Số sự kiện hoàn tất chuyển file qua các job; retry có thể tạo thêm completion event. |
| backup_bytes_total | Gauge | Tổng byte dự kiến trong inventory của các job đang hoạt động. |
| backup_bytes_copied_total | Counter | Tổng byte đã copy/upload qua các lần thử. |
| backup_bytes_verified_total | Counter | Tổng byte đã checksum verify qua các lần thử. |
| backup_transfer_bytes_per_second | Gauge | Throughput chuyển dữ liệu hiện tại. |
| backup_verify_duration_seconds | Histogram | Thời gian verify. |
| backup_last_success_timestamp | Gauge | Thời điểm backup hợp lệ gần nhất. |
| backup_committed_sequence | Gauge | Watermark của restore point gần nhất. |
| backup_chain_depth | Gauge | Số incremental phụ thuộc full backup. |
| backup_oldest_unarchived_segment_age_seconds | Gauge | Tuổi journal chưa archive. |
| backup_restore_test_last_success_timestamp | Gauge | Lần restore drill thành công gần nhất. |

Phải phân biệt bytes copied và bytes verified. Nếu copy đạt 100% nhưng verify chỉ 20%, chưa thể coi backup là hoàn tất. Backup chỉ trở thành restore point sau khi backup manifest/catalog được publish.

### 7.3. RPO và RTO từ metric vận hành

RPO quan sát được có thể ước lượng bằng khoảng cách từ committed watermark hiện tại đến watermark của backup hợp lệ gần nhất. RTO được đo qua restore drill:

- Thời gian lấy artifact.
- Thời gian kiểm tra checksum.
- Thời gian giải mã/khôi phục key.
- Thời gian restore snapshot.
- Thời gian replay journal.
- Thời gian rebuild index.
- Thời gian validate và publish restored generation.

Không suy ra RTO chỉ từ tốc độ backup. Một backup tạo nhanh vẫn có thể restore chậm do journal dài, index rebuild hoặc KMS access.

## 8. Ước lượng throughput và thời gian còn lại

Với stage có tổng công việc cố định:

\[
rate = \frac{completedUnits(t_2)-completedUnits(t_1)}{t_2-t_1}
\]

Nếu remainingUnits đã biết:

\[
ETA = \frac{remainingUnits}{rate}
\]

Không hiển thị ETA khi rate bằng 0, âm hoặc chưa đủ mẫu. Nếu job đang chờ lock/KMS/remote endpoint, hiển thị WAITING với lý do thay vì ETA bằng vô cực.

### 8.1. Dùng cửa sổ đo hoặc smoothing

Tốc độ I/O dao động do page cache, compaction cạnh tranh, network congestion và file size khác nhau. Tính rate trên cửa sổ ngắn có thể làm ETA nhảy liên tục. Có thể dùng exponential moving average:

\[
R_t = \alpha r_t + (1-\alpha)R_{t-1}
\]

Trong đó \(r_t\) là rate vừa đo và \(\alpha\) điều chỉnh mức phản ứng. Hiển thị ETA làm estimate, cập nhật định kỳ và không hứa một thời điểm chính xác.

### 8.2. Không tính ETA xuyên qua stage khác nhau

Copy, checksum verify và manifest publish có throughput khác nhau. Khi chuyển stage, reset rate window và ETA cho stage mới. Tổng ETA có thể là tổng các estimate stage còn lại nếu có mô hình lịch sử đủ tin cậy; nếu không, hiển thị “chưa đủ dữ liệu”.

### 8.3. Phát hiện job không tiến triển

Một job có thể không tăng bytes nhưng vẫn đang chờ barrier, lock, retry remote upload hoặc kiểm tra một file rất lớn. Theo dõi:

- lastProgressAt: lần cuối counter tiến triển.
- lastStateChangeAt: lần cuối state/stage thay đổi.
- lastHeartbeatAt: worker còn sống hay không.
- waitReason: lý do đang chờ.
- retryCount và lastErrorClass.

Phân biệt STALLED với WAITING. STALLED là không có heartbeat hoặc không có tiến triển ngoài ngưỡng mà không có lý do hợp lệ. WAITING là trạng thái đã biết và có timeout/retry policy.

## 9. Metrics, logs và traces bổ trợ nhau

Không có một loại telemetry nào đủ cho mọi câu hỏi.

| Loại | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Có bao nhiêu job, backlog lớn không, tốc độ ra sao? | Bytes/sec, queue depth, duration, last success. |
| Structured logs | Job cụ thể chuyển stage nào, lỗi gì? | jobId, generation, checkpointId, errorCode. |
| Traces | Thời gian nằm ở component nào? | Acquire lock, read file, upload object, KMS call. |
| Durable job state | Restart có thể resume từ đâu? | Stage, input IDs, watermark, cursor, output IDs. |

### 9.1. Metrics không nên dùng job ID làm label

Job ID thay đổi liên tục. Nếu gắn jobId, file path hoặc entity key vào metric label, số time series có thể tăng không giới hạn. Dùng label có cardinality thấp:

- job_type: snapshot/compaction/backup.
- stage: tập stage hữu hạn.
- result: success/failure/cancelled.
- storage_tier hoặc target_class nếu tập giá trị được giới hạn.

Đưa jobId, file path và transaction ID vào structured log/trace để điều tra từng lần chạy.

### 9.2. Structured log cho stage transition

Mỗi event chuyển stage nên có:

- timestamp.
- job_id.
- job_type.
- state và stage trước/sau.
- source_generation và watermark.
- checkpoint_id.
- attempt và worker_epoch.
- completed_units/total_units nếu đã biết.
- bytes_read/bytes_written.
- duration_ms.
- reason/error_code nếu có.

Không ghi payload nghiệp vụ, encryption key, secret, đường dẫn có thông tin nhạy cảm hoặc toàn bộ record vào log. Dùng relative file ID hoặc segment ID đã được kiểm soát.

### 9.3. Trace cho một job dài hạn

Có thể tạo một trace cho job và span cho từng stage. Job kéo dài hàng giờ có thể vượt retention/giới hạn backend tracing; khi đó chia trace theo stage hoặc checkpoint và liên kết bằng jobId trong log. Không giữ một span mở vô hạn nếu backend không hỗ trợ.

Span hữu ích:

- acquire-writer-barrier.
- pin-source-generation.
- scan-input.
- write-output.
- force-output.
- verify-checksums.
- publish-manifest.
- release-reader-pin.
- cleanup-old-generation.

Trace giúp xác định stage chậm, metrics cho thấy xu hướng tổng thể, còn durable job state giúp resume.

## 10. Lưu checkpoint tiến độ bền vững

Metrics trong bộ nhớ mất khi process restart. Muốn resume, job cần checkpoint bền vững mô tả chính xác những gì đã hoàn tất và nguồn nào đang được xử lý.

Một checkpoint nên chứa:

| Trường | Ý nghĩa |
|---|---|
| jobId/jobType | Nhận diện job. |
| checkpointVersion | Version format checkpoint. |
| state/stage | Vị trí workflow. |
| sourceGeneration | Nguồn đã pin. |
| sourceManifestHash | Chứng minh source manifest không đổi. |
| sourceWatermark | Sequence/checkpoint đã chọn. |
| inputSetHash | Fingerprint danh sách input đã chốt. |
| cursor/partition | Vị trí scan/merge tiếp theo. |
| completedUnits | Tiến độ đã commit. |
| outputFileIds | Output đã tạo và xác minh. |
| outputChecksums | Checksum của output đã hoàn tất. |
| workerEpoch | Fencing token của worker. |
| updatedAt/attempt | Thời điểm và số lần chạy. |

### 10.1. Chỉ checkpoint ở ranh giới an toàn

Nếu checkpoint nói đã xử lý 10.000 record nhưng output chỉ force được 9.500 record, resume có thể bỏ mất 500 record. Thứ tự an toàn thường là:

1. Ghi batch output.
2. Force output hoặc commit batch theo durability contract.
3. Ghi checkpoint mô tả batch đã hoàn tất.
4. Force và atomic replace checkpoint.

Nếu crash giữa bước 2 và 3, resume có thể xử lý lại batch; output phải có thể deduplicate hoặc ghi vào segment tạm có identity. Nếu checkpoint được ghi trước output durable, job có thể skip dữ liệu chưa bền vững.

### 10.2. Checkpoint update không cần ghi mỗi record

Ghi checkpoint sau từng record có thể tạo write amplification lớn. Chọn checkpoint interval theo:

- Kích thước batch.
- Thời gian xử lý lại tối đa chấp nhận được.
- Chi phí ghi/force checkpoint.
- Kích thước output đang buffered.
- Rủi ro retry/duplicate và khả năng idempotent.

Có thể checkpoint theo mỗi partition, mỗi segment hoặc mỗi batch đủ lớn. Với job không thể resume chính xác, hãy ghi rõ rằng restart sẽ bắt đầu lại từ đầu và cleanup output tạm trước khi chạy lại.

### 10.3. Resume phải xác minh source identity

Không resume bằng cursor cũ nếu source generation đã đổi hoặc input run đã bị cleanup. So sánh sourceGeneration, manifest hash, watermark và inputSetHash. Nếu không khớp, job phải chuyển NEEDS_ATTENTION hoặc restart từ một input set mới theo policy; không tiếp tục với cursor không còn ý nghĩa.

### 10.4. Job lease và fencing

Khi worker chết, worker khác có thể tiếp quản job. Mỗi lần claim cần tăng workerEpoch/fencing token. Mọi checkpoint/output publication phải kiểm tra epoch hiện tại. Worker cũ sống lại sau pause không được phép ghi tiếp bằng token cũ.

Không chỉ dùng heartbeat để quyết định quyền sở hữu. Heartbeat cho biết worker có vẻ còn sống; fencing token bảo vệ storage khi hai worker cùng nghĩ mình đang sở hữu job.

## 11. Java: instrument progress theo stage

Ví dụ dưới đây dùng Java 17 và không phụ thuộc thư viện metrics cụ thể. ProgressSink là adapter để gửi sự kiện sang JMX, Micrometer, OpenTelemetry hoặc structured log tùy hệ thống.

~~~java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

record JobProgress(
        String jobId,
        String jobType,
        String state,
        String stage,
        String sourceGeneration,
        long sourceWatermark,
        long completedUnits,
        long totalUnits,
        long bytesRead,
        long bytesWritten,
        Instant updatedAt) {

    boolean hasKnownTotal() {
        return totalUnits > 0;
    }

    double stagePercent() {
        if (!hasKnownTotal()) {
            return Double.NaN;
        }
        double ratio = (double) completedUnits / totalUnits;
        return Math.max(0.0, Math.min(100.0, ratio * 100.0));
    }
}

interface ProgressSink {
    void publish(JobProgress progress);
}

final class ProgressTracker {
    private final String jobId;
    private final String jobType;
    private final String sourceGeneration;
    private final long sourceWatermark;
    private final ProgressSink sink;
    private final AtomicLong completedUnits = new AtomicLong();
    private final AtomicLong bytesRead = new AtomicLong();
    private final AtomicLong bytesWritten = new AtomicLong();

    private volatile String state = "RUNNING";
    private volatile String stage = "INITIALIZING";
    private volatile long totalUnits = -1;

    ProgressTracker(String jobId, String jobType,
                    String sourceGeneration, long sourceWatermark,
                    ProgressSink sink) {
        this.jobId = jobId;
        this.jobType = jobType;
        this.sourceGeneration = sourceGeneration;
        this.sourceWatermark = sourceWatermark;
        this.sink = sink;
    }

    synchronized void beginStage(String nextStage, long expectedUnits) {
        stage = nextStage;
        totalUnits = expectedUnits > 0 ? expectedUnits : -1;
        completedUnits.set(0);
        publish();
    }

    void addWork(long units, long readBytes, long writtenBytes) {
        if (units < 0 || readBytes < 0 || writtenBytes < 0) {
            throw new IllegalArgumentException("Progress values must be non-negative");
        }
        completedUnits.addAndGet(units);
        bytesRead.addAndGet(readBytes);
        bytesWritten.addAndGet(writtenBytes);
        publish();
    }

    synchronized void changeState(String nextState) {
        state = nextState;
        publish();
    }

    private void publish() {
        sink.publish(new JobProgress(
                jobId,
                jobType,
                state,
                stage,
                sourceGeneration,
                sourceWatermark,
                completedUnits.get(),
                totalUnits,
                bytesRead.get(),
                bytesWritten.get(),
                Instant.now()));
    }
}
~~~

Đây là bộ đếm trong process để minh họa instrumentation. Implementation thực tế nên phát event theo batch hoặc theo khoảng thời gian, không gửi telemetry cho từng record. ProgressSink nên đưa event vào một queue có giới hạn và không chặn luồng storage; lỗi exporter phải được xử lý trong adapter và tăng telemetry-error counter, không làm transaction lưu trữ thất bại. Nếu queue đầy, có thể gộp/drop progress event trung gian vì checkpoint bền vững mới là nguồn resume. Nếu nhiều thread gọi addWork, AtomicLong bảo vệ counter; tuy nhiên stage transition phải được điều phối để không cộng work của stage cũ vào stage mới. Có thể dùng một worker duy nhất cho mỗi job hoặc gắn stage epoch vào event.

Giá trị totalUnits bằng -1 nghĩa là chưa biết tổng; adapter không được biến nó thành 0% hoặc 100%. Với stage có total bằng 0 vì không có input, chuyển stage hoàn tất bằng state transition tường minh thay vì chia cho 0. Trong ví dụ, bytesRead và bytesWritten là counter cộng dồn của cả job, còn completedUnits được reset theo stage. Job state và stage phải được lưu bền vững riêng nếu cần resume sau process restart.

## 12. Java: ghi checkpoint nguyên tử

Checkpoint là dữ liệu vận hành nhưng ảnh hưởng correctness khi resume. Ghi nó bằng temp file cùng directory, force nội dung, rồi atomic replace theo filesystem/provider đã kiểm chứng. Ví dụ dưới đây minh họa khung ghi byte đã serialize:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void writeCheckpoint(Path checkpointPath, byte[] encoded)
        throws IOException {
    Path parent = checkpointPath.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temporary = parent.resolve(
            checkpointPath.getFileName() + ".tmp-" + UUID.randomUUID());

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Checkpoint write made no progress");
                }
            }
            channel.force(true);
        }

        Files.move(temporary, checkpointPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        // Directory metadata durability phải được xử lý theo platform.
    } catch (IOException failure) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Đoạn code giả định checkpointPath nằm trong storage directory được kiểm soát và mọi writer checkpoint được serialize bằng lock/epoch. Nó chưa thực hiện directory sync vì Java NIO không hỗ trợ thao tác đó portable trên mọi provider. Nếu atomic move không được hỗ trợ, cần protocol thay thế đã được test; không tự fallback sang copy đè file đang dùng mà vẫn tuyên bố atomic.

Checkpoint phải có version, checksum và source identity. Khi đọc, validate trước khi resume. Nếu checkpoint hỏng, dùng checkpoint trước đó hoặc restart stage từ đầu theo policy; không đoán cursor dựa trên file size.

## 13. Alerting: phát hiện chậm, kẹt và nguy cơ hết dung lượng

Alert nên gắn với tác động vận hành thay vì chỉ cảnh báo một counter đứng yên.

### 13.1. Job không tiến triển

Điều kiện có thể cảnh báo:

- Không có heartbeat quá thời hạn.
- completedUnits và bytes counters không đổi lâu hơn ngưỡng, trong khi job không ở WAITING.
- Stage RUNNING vượt p95/p99 lịch sử.
- Retry count tăng liên tục.
- Job ở PUBLISHING quá lâu.

Ngưỡng cần dựa trên workload và loại stage. Verify checksum của một file lớn có thể lâu mà không cập nhật record count; khi đó bytes verified hoặc heartbeat phải tiếp tục tăng.

### 13.2. Snapshot quá cũ

Alert khi:

- Thời gian từ snapshot success gần nhất vượt policy.
- Sequence/time lag vượt ngưỡng.
- Snapshot queue age tăng.
- Snapshot liên tục fail ở cùng stage.

Snapshot freshness là tín hiệu riêng với job duration. Một snapshot job nhanh nhưng chỉ chạy mỗi tuần vẫn không đáp ứng policy hàng ngày.

### 13.3. Compaction backlog

Alert khi:

- Backlog bytes hoặc run count tăng liên tục.
- Oldest run age vượt retention/latency budget.
- Compaction throughput thấp hơn ingest throughput trong một khoảng dài.
- Read amplification hoặc lookup p99 tăng.
- Disk free space không đủ cho compaction output và source coexistence.

Đừng chỉ alert theo số job compaction active. Một job lớn có thể làm backlog giảm tốt; nhiều job nhỏ có thể cạnh tranh I/O và làm hệ thống chậm hơn.

### 13.4. Backup freshness và integrity

Alert khi:

- Không có backup SUCCEEDED trong khoảng thời gian policy.
- Backup committed watermark tụt xa current watermark.
- Journal archive có gap hoặc segment chưa upload quá lâu.
- Copy xong nhưng verify thất bại.
- Backup manifest chưa publish.
- KMS/key version không truy cập được.
- Restore drill quá hạn hoặc thất bại.

Backup thành công về mặt upload mà chưa có restore test định kỳ vẫn để lại rủi ro chưa được kiểm chứng.

### 13.5. Disk headroom

Snapshot/compaction thường cần giữ source và output cùng lúc. Theo dõi:

- Disk free bytes.
- Snapshot temporary bytes.
- Compaction output bytes pending.
- Backup staging bytes.
- Orphan/temp bytes.
- Retained old generation bytes đang chờ reader release.

Alert trước khi dung lượng xuống mức không thể hoàn thành publish. Nếu thiếu chỗ, job nên chuyển NEEDS_ATTENTION/PAUSED có checkpoint; không xóa source để giải phóng dung lượng trước commit.

## 14. Dashboard và runbook vận hành

Một dashboard có thể chia thành bốn vùng:

### 14.1. Job đang chạy

Hiển thị job ID, loại job, state, stage, source generation, watermark, thời gian chạy, last progress time, bytes/units completed và ETA. Job ID có thể link sang log/trace thay vì làm metric label.

### 14.2. Freshness và backlog

Hiển thị:

- Snapshot age và sequence lag.
- Backup age và committed watermark.
- Oldest journal segment chưa archive.
- Compaction backlog bytes/run count.
- Oldest run age.
- Reader-pinned generations đang chặn cleanup.

### 14.3. Resource pressure

Hiển thị disk free, I/O throughput, queue bytes, worker concurrency, remote upload throughput, KMS latency và retry count. Cần đặt dashboard resource cạnh job progress để biết job chậm do storage hay do dependency.

### 14.4. Kết quả gần đây

Liệt kê job success/failure gần nhất, duration theo stage, error class, artifact ID, committed watermark và checkpoint. Tránh ghi payload hoặc secret.

### 14.5. Runbook khi job đứng yên

1. Kiểm tra heartbeat và workerEpoch để biết worker còn sở hữu job không.
2. Kiểm tra stage và waitReason: lock, disk, remote target, KMS hay I/O.
3. Xem lastProgressAt và counters theo cửa sổ thời gian.
4. Kiểm tra disk free và staging usage.
5. Kiểm tra reader lease/manifest pin nếu publish hoặc cleanup đang chờ.
6. Xem lỗi gần nhất và retry count.
7. Nếu worker chết, xác minh lease/fencing rồi resume từ checkpoint hợp lệ.
8. Sau resume, xác minh source generation/input hash trước khi tiếp tục.
9. Chỉ cleanup orphan sau khi kiểm tra manifest, backup catalog và reader references.

Không xóa temp file hoặc lock file thủ công chỉ vì dashboard báo job cũ. Trước hết xác định job ownership, checkpoint và file reference.

## 15. Kiểm thử hệ thống theo dõi tiến độ

Monitoring cũng cần test. Counter sai có thể làm người vận hành ra quyết định nguy hiểm dù storage data vẫn đúng.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Job bắt đầu | Có job ID, state, stage và source watermark. |
| Total chưa biết | UI hiển thị indeterminate; không chia cho 0. |
| Stage đổi | Stage progress reset theo mẫu số mới; job overall không báo success. |
| Job restart | Progress lấy từ checkpoint; attempt tăng và counter không bị cộng trùng. |
| Worker cũ sống lại | Fencing token cũ không được ghi checkpoint/output. |
| Copy xong, verify chưa xong | Job ở VERIFYING; backup chưa SUCCEEDED. |
| Merge xong, publish chưa xong | Job ở PUBLISHING; manifest cũ vẫn là current. |
| Publish xong, cleanup còn chờ | Artifact thành công; cleanup backlog hiển thị riêng. |
| Counter exporter reset | Durable job progress không mất. |
| ETA rate bằng 0 | Không hiển thị ETA sai; thể hiện WAITING/STALLED. |
| Thêm file vào storage sau khi pin source | Không thay đổi input set của job đang chạy. |
| Checkpoint bị hỏng | Không resume từ cursor không xác minh được. |
| Metrics có nhiều job | Không tạo label cardinality vô hạn từ jobId/path. |
| Backup chain thiếu parent | Không publish restore point hợp lệ. |

### 15.1. Fault injection

Đặt điểm dừng:

- Sau khi ghi output batch nhưng trước checkpoint.
- Sau checkpoint nhưng trước publish stage state.
- Sau verify nhưng trước manifest/catalog publish.
- Sau publish nhưng trước ghi job SUCCEEDED.
- Sau khi job state thành công nhưng trước release source pin.

Sau restart, job manager phải xác định trạng thái từ durable artifact/manifest và checkpoint. Không tin một dòng log “success” nếu manifest commit chưa xảy ra; cũng không chạy lại toàn bộ job mù quáng nếu artifact đã publish nhưng status file chưa cập nhật.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ ghi start và finish log | Không biết job đang làm gì. | State, stage, counters và heartbeat. |
| Dùng file size làm committed progress | Bao gồm byte chưa commit hoặc file đang đổi. | Dùng source watermark và completed work units. |
| Output bytes/input bytes là compaction percent | Compression/tombstone làm mẫu số sai. | Đo input records/bytes processed và stage riêng. |
| Copy 100% nghĩa là backup xong | Chưa verify hoặc publish manifest. | Chỉ SUCCEEDED sau verify và catalog commit. |
| Ghi checkpoint trước khi output durable | Resume có thể bỏ qua dữ liệu chưa ghi. | Force output rồi mới checkpoint. |
| Checkpoint mỗi record | Write amplification và latency cao. | Checkpoint theo batch/segment an toàn. |
| ETA luôn hiển thị | Rate bằng 0 hoặc stage thay đổi làm estimate vô nghĩa. | ETA theo stage, có smoothing và trạng thái unknown. |
| Job ID làm metric label | Cardinality tăng không giới hạn. | Job ID trong log/trace, metrics label hữu hạn. |
| Heartbeat đồng nghĩa quyền sở hữu | Worker cũ có thể sống lại và ghi song song. | Lease kết hợp fencing epoch. |
| Job FAILED đồng nghĩa không có output | Có thể output đã publish trước khi status update. | Recovery đối chiếu manifest/artifact và job state. |
| Cleanup bị gộp vào compaction success | Một reader cũ có thể giữ file lâu. | Theo dõi cleanup backlog riêng. |

## 17. Checklist theo dõi snapshot, compaction và backup

- [ ] Mỗi job có jobId ổn định, jobType, attempt và workerEpoch.
- [ ] Lifecycle state và stage được định nghĩa rõ, có WAITING/PAUSED/VERIFYING/PUBLISHING.
- [ ] Source generation, manifest hash và committed watermark được ghi nhận.
- [ ] Input set được pin/đóng băng trước khi tính tổng.
- [ ] Progress dùng units phù hợp: bytes, records, files, partitions hoặc sequence.
- [ ] Total chưa biết được biểu diễn là unknown, không tạo phần trăm giả.
- [ ] Snapshot progress tách barrier, scan/write, verify và publish.
- [ ] Compaction đo input bytes/records, output bytes, backlog và oldest run age.
- [ ] Backup tách copied bytes khỏi verified bytes và catalog publication.
- [ ] Job chỉ SUCCEEDED sau commit/publish theo durability contract.
- [ ] Throughput/ETA dùng cửa sổ đo và reset theo stage.
- [ ] Heartbeat, lastProgressAt, waitReason và retry count được theo dõi.
- [ ] Checkpoint lưu source identity, cursor, outputs và fencing epoch.
- [ ] Output được force/commit trước khi checkpoint xác nhận đã hoàn tất.
- [ ] Resume xác minh source generation và input set hash.
- [ ] Metrics dùng label cardinality thấp; job ID nằm trong log/trace.
- [ ] Structured logs có stage transition và error class, không chứa secret/payload.
- [ ] Có alert cho snapshot freshness, compaction backlog, backup freshness và disk headroom.
- [ ] Cleanup backlog và reader-pinned generations được hiển thị riêng.
- [ ] Có test restart, stale worker, checkpoint corruption và crash giữa verify/publish.
- [ ] Restore drill được theo dõi như một chỉ số backup reliability.

## Kết luận

Theo dõi tiến độ snapshot, compaction và backup cần kết hợp lifecycle state, stage, work units, watermark, throughput, checkpoint và trạng thái publish. Snapshot phải cho biết source view nào đã được chụp; compaction phải phân biệt input đã merge với output đã verify/publish; backup phải tách bytes đã copy khỏi bytes đã verify và restore point đã công bố.

Metrics cho biết xu hướng và backlog, structured logs/traces giải thích một job cụ thể, còn checkpoint bền vững cho phép resume sau restart. Hãy chốt input set trước khi tính progress, không dùng file size hoặc output bytes làm mẫu số tùy tiện, và chỉ đánh dấu SUCCEEDED sau commit point. Khi job không tiến triển, dashboard phải giúp phân biệt worker chết, đang chờ tài nguyên, bị chặn bởi reader lease hay đang ở bước verify/publish. Nhờ vậy, người vận hành có thể can thiệp đúng chỗ mà không làm hỏng dữ liệu hoặc xóa nhầm file còn được tham chiếu.
