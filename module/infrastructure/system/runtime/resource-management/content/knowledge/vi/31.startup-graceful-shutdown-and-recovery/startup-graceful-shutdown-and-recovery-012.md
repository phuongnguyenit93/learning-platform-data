# Khôi phục tệp tạm, trạng thái dở dang và công việc cần tiếp tục

## Mục tiêu

Một process có thể dừng giữa lúc đang ghi file, cập nhật trạng thái job hoặc gọi dependency. Khi khởi động lại, service phải phân biệt dữ liệu đã commit với dữ liệu chỉ mới ghi một phần, nhận diện công việc còn hợp lệ để tiếp tục và dọn phần tạm mà không xóa nhầm dữ liệu đang được worker khác sử dụng.

Khôi phục an toàn cần phối hợp ba loại thông tin:

- **Temporary artifacts**: file hoặc object đang được tạo, chưa được công bố là kết quả hoàn chỉnh.
- **Durable job state**: trạng thái bền vững cho biết job đang ở bước nào, input nào được xử lý và checkpoint cuối cùng đã commit.
- **Ownership và idempotency**: cơ chế xác định worker nào được tiếp tục job và cách xử lý khi một bước bị chạy lại.

Sau bài học, người học có thể:

- Phân biệt temporary file, partial output, checkpoint và committed artifact.
- Thiết kế write-publish protocol an toàn khi process crash.
- Dùng manifest và checkpoint để tiếp tục công việc từ điểm đã commit.
- Nhận diện orphan temp file và dọn chúng có điều kiện.
- Thiết kế lease, fencing token và ownership cho job recovery.
- Làm cho bước xử lý có thể replay bằng idempotency key.
- Xử lý file append bị ghi dở, nhiều file liên quan và storage không có atomic rename.
- Phối hợp graceful shutdown với checkpoint và startup recovery.
- Đo recovery backlog, orphan bytes, checkpoint age và retry.

Các ví dụ dùng Java NIO, filesystem và job store giả định. Tính atomicity và durability phụ thuộc filesystem, mount, storage backend, operating system và database; phải xác minh trên môi trường triển khai.

## 1. Vì sao cần recovery protocol?

Process có thể dừng vì:

- Container bị restart hoặc node bị mất.
- JVM crash, OOM kill hoặc process bị terminate.
- Deployment thay thế Pod.
- Host mất điện hoặc storage tạm thời không khả dụng.
- Worker mất lease hoặc bị partition khỏi job store.
- Request timeout trong khi background work vẫn tiếp tục.

Nếu service chỉ lưu tiến độ trong heap, trạng thái đó mất khi process dừng. Nếu service ghi thẳng vào file cuối cùng, crash giữa write có thể để lại output không hoàn chỉnh nhưng mang tên như một kết quả hợp lệ.

Recovery protocol xác định dữ liệu nào được tin cậy, bước nào được chạy lại và tài nguyên nào được phép thu hồi.

## 2. Phân biệt temporary file và committed artifact

Một temporary file đang được tạo chưa phải kết quả có thể cho consumer đọc.

| Loại dữ liệu | Ví dụ tên | Có thể được consumer sử dụng? |
| --- | --- | --- |
| Temporary | report-42.part | Không |
| Staged/validated | report-42.ready | Chỉ sau khi protocol cho phép |
| Committed artifact | report-42.bin | Có |
| Recovery metadata | report-42.manifest | Có, để xác định artifact hợp lệ |
| Orphan temp | job-42-try-3.tmp | Không; cần xác minh trước khi dọn |

Không dùng sự tồn tại của một file đơn lẻ làm bằng chứng file đã hoàn chỉnh. Cần một commit marker, manifest hoặc atomic publication step có semantics rõ.

## 3. Những điểm crash cần xem xét

Một thao tác ghi file thường có nhiều bước:

1. Tạo file tạm.
2. Ghi payload.
3. Flush dữ liệu và metadata cần thiết.
4. Kiểm tra checksum/format.
5. Publish file sang tên chính thức.
6. Cập nhật manifest hoặc job state.
7. Báo kết quả cho caller.

Process có thể dừng giữa bất kỳ hai bước nào. Thiết kế phải trả lời:

- Nếu file tạm tồn tại nhưng chưa đủ bytes thì sao?
- Nếu file đã publish nhưng manifest chưa cập nhật thì sao?
- Nếu manifest đã cập nhật nhưng response chưa gửi thì sao?
- Nếu worker cũ quay lại sau khi lease hết hạn thì sao?
- Nếu cleanup chạy đồng thời với recovery thì sao?

## 4. Write-then-publish pattern

Một pattern phổ biến:

~~~text
Create unique temporary file
          |
          v
Write all content
          |
          v
Flush / force data
          |
          v
Validate size and checksum
          |
          v
Atomic rename to final name
          |
          v
Publish committed metadata
~~~

Consumer chỉ đọc final artifact sau khi publish. Temporary file nằm trong cùng filesystem với final path nếu cần atomic rename.

Nếu process crash trước rename, final path vẫn chưa xuất hiện. Nếu crash sau rename nhưng trước metadata update, recovery cần nhận diện artifact đã publish nhưng job state chưa hoàn tất.

## 5. Tạo tên temporary file duy nhất

Không dùng một tên temp cố định cho nhiều job hoặc nhiều attempt. Tên file nên gắn với job ID đã validate và một suffix ngẫu nhiên/attempt:

~~~java
Path temp = Files.createTempFile(
    stagingDirectory,
    "job-" + safeJobId + "-",
    ".part"
);
~~~

Không nối raw user input vào path. Chuyển job ID qua validation hoặc derive tên file từ ID nội bộ. Nếu nhiều process cùng ghi một job, mỗi attempt cần temp path riêng.

Temp file duy nhất tránh hai worker ghi đè dữ liệu của nhau và giúp recovery xác định owner/attempt.

## 6. Ghi hết ByteBuffer và force dữ liệu

FileChannel.write không bảo đảm ghi hết buffer trong một lần gọi. Phải lặp tới khi buffer cạn:

~~~java
try (FileChannel channel = FileChannel.open(
        temp,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
~~~

force(true) yêu cầu cập nhật nội dung file và metadata cần thiết theo contract của Java provider. Nó không biến mọi filesystem/network mount thành storage có durability tuyệt đối; semantics thực tế phụ thuộc hệ điều hành và thiết bị.

Nếu write/force thất bại, không publish file. Giữ hoặc xóa temp theo recovery policy, nhưng không đặt trạng thái job thành COMPLETED.

## 7. Atomic rename và giới hạn của nó

Java NIO hỗ trợ:

~~~java
Files.move(
    temp,
    target,
    StandardCopyOption.ATOMIC_MOVE
);
~~~

Atomic move thường yêu cầu source và target ở cùng filesystem. Provider có thể ném AtomicMoveNotSupportedException nếu không hỗ trợ.

Không tự động fallback sang copy rồi delete mà vẫn tuyên bố thao tác atomic. Nếu không có atomic rename, dùng immutable artifact name và một manifest/pointer được cập nhật theo cơ chế atomic hoặc conditional write của storage.

Khi target đã tồn tại, semantics kết hợp ATOMIC_MOVE và REPLACE_EXISTING có thể phụ thuộc provider. Với output bất biến, ưu tiên tên versioned duy nhất và từ chối ghi đè.

## 8. Atomicity khác durability

Atomic rename bảo đảm consumer không quan sát một trạng thái trung gian theo semantics filesystem; nó không tự bảo đảm dữ liệu sống sót sau mất điện.

Durability có thể cần:

- Force file data trước khi publish.
- Rename trong cùng filesystem.
- Sync parent directory sau khi tạo/rename để persist directory entry trên filesystem hỗ trợ.
- Lưu manifest bền vững theo protocol tương tự.

Java không cung cấp một API portable bảo đảm directory fsync trên mọi OS/provider. Nếu yêu cầu durability sau power loss, phải xác minh filesystem và dùng cơ chế native/platform-specific được hỗ trợ.

## 9. Publish manifest sau artifact

Manifest mô tả artifact đã commit:

~~~json
{
  "jobId": "job-42",
  "artifact": "job-42-v7.bin",
  "sizeBytes": 1048576,
  "sha256": "…",
  "generation": 7,
  "state": "COMMITTED"
}
~~~

Protocol:

1. Ghi artifact vào tên immutable.
2. Force và validate artifact.
3. Publish artifact.
4. Ghi manifest tạm.
5. Force manifest.
6. Atomic replace manifest hiện hành hoặc cập nhật pointer bằng compare-and-set.
7. Chỉ sau đó báo job committed.

Consumer đọc manifest để tìm artifact hợp lệ. Không quét thư mục rồi chọn file mới nhất theo timestamp làm nguồn chân lý.

## 10. Nhiều file không có một atomic transaction chung

Rename từng file riêng lẻ không làm cả nhóm file trở thành một transaction. Nếu job tạo data.bin, index.bin và metadata.json, crash có thể xảy ra sau khi chỉ một hoặc hai file được publish.

Một cách an toàn:

- Ghi từng artifact dưới một generation/version mới.
- Validate tất cả artifact.
- Ghi manifest generation chứa danh sách artifact và checksum.
- Publish manifest như commit point cuối cùng.

Consumer chỉ sử dụng generation được manifest hiện hành trỏ tới. Các generation cũ được giữ lại tới khi không còn reader tham chiếu và qua retention window.

## 11. Object storage không có filesystem rename

Object storage thường không có thao tác rename atomic tương đương POSIX. “Rename” có thể thực chất là copy object rồi delete object cũ.

Pattern phù hợp:

- Upload object với key bất biến theo job/generation.
- Xác minh size/checksum hoặc checksum do storage cung cấp.
- Publish manifest/pointer bằng conditional write, versioning hoặc transaction metadata phù hợp.
- Consumer chỉ đọc object được manifest commit tham chiếu.

Không dựa vào listing order hoặc timestamp để chọn object mới nhất. Xem consistency model và conditional request semantics của storage provider.

## 12. Job state cần được lưu bền vững

Một job record tối thiểu có thể chứa:

| Field | Mục đích |
| --- | --- |
| job_id | Định danh ổn định |
| state | Trạng thái lifecycle |
| input_ref | Input hoặc source version |
| input_checksum | Xác minh input không đổi |
| config_version | Phiên bản tham số xử lý |
| checkpoint_seq | Sequence checkpoint tăng đơn điệu |
| checkpoint_ref | Vị trí dữ liệu đã commit |
| output_generation | Generation output |
| lease_owner | Worker đang sở hữu |
| lease_until | Thời hạn lease |
| fencing_token | Generation ownership |
| attempt | Số lần chạy |
| updated_at | Thời điểm cập nhật |

Không lưu toàn bộ trạng thái chỉ trong biến Java hoặc local temp file nếu job cần sống qua restart hay reschedule sang Pod khác.

## 13. State machine cho resumable job

Một state machine đơn giản:

~~~text
CREATED
   |
   v
RUNNING <------+
   |           |
   v           |
CHECKPOINTED --+
   |
   v
COMPLETED

RUNNING / CHECKPOINTED
   |
   +----> FAILED
   |
   +----> ABANDONED
~~~

Ý nghĩa:

- CREATED: đã nhận job nhưng chưa bắt đầu.
- RUNNING: worker đang xử lý dưới một lease.
- CHECKPOINTED: đã có tiến độ bền vững để tiếp tục.
- COMPLETED: output và metadata commit đầy đủ.
- FAILED: lỗi terminal theo policy.
- ABANDONED: job bị hủy hoặc hết hạn theo business rule.

Chuyển trạng thái phải có điều kiện và version/generation để tránh worker cũ ghi đè trạng thái mới.

## 14. Checkpoint lưu điều gì?

Checkpoint phải đủ để tái lập bước tiếp theo:

- Input identity và version.
- Config/algorithm version.
- Sequence hoặc offset đã xử lý.
- Output artifact/segment đã commit.
- Checksum hoặc record count.
- State cần thiết cho bước tiếp theo.
- Fencing token/worker generation nếu liên quan ownership.

Không chỉ lưu “đã xử lý 70%” nếu không biết 70% tương ứng byte/record nào và output nào đã commit.

Checkpoint cần có schema version để code mới biết cách đọc checkpoint cũ. Khi thay đổi format, hỗ trợ migration hoặc từ chối resume có giải thích; không diễn giải sai dữ liệu cũ.

## 15. Checkpoint phải đi sau durable output

Thứ tự an toàn:

~~~text
Process chunk
     |
     v
Write chunk artifact
     |
     v
Force and validate chunk
     |
     v
Publish immutable chunk
     |
     v
Commit checkpoint referencing chunk
~~~

Nếu crash sau publish chunk nhưng trước checkpoint, lần chạy lại có thể phát hiện chunk chưa được tham chiếu và bỏ qua hoặc nhận diện để reuse theo checksum.

Nếu checkpoint được commit trước khi chunk bền vững, recovery có thể bỏ qua dữ liệu chưa từng được lưu. Vì vậy checkpoint không được đi trước artifact mà nó xác nhận.

## 16. Checkpoint theo chunk bất biến

Với công việc lớn, chia output thành các chunk bất biến:

~~~text
job-42/
  chunks/
    000001-<checksum>.bin
    000002-<checksum>.bin
    000003-<checksum>.bin
  manifest.json
~~~

Manifest chứa danh sách chunk đã commit, sequence tiếp theo và tổng checksum/record count nếu cần. Worker chỉ publish manifest sau khi chunk tương ứng hoàn chỉnh.

Ưu điểm:

- Không phải rewrite toàn bộ output khi resume.
- Chunk đã commit có thể được xác minh và reuse.
- Orphan chunk có thể được phát hiện.
- Recovery có thể bắt đầu từ sequence cuối.

Chunk size là trade-off giữa checkpoint overhead, retry cost, memory và thời gian recovery.

## 17. Resume từ offset của input

Với file hoặc stream có offset ổn định, checkpoint có thể lưu byte offset hoặc record offset.

Chỉ lưu byte offset khi:

- Source version không thay đổi.
- Encoding/record framing được xác định.
- Offset trỏ tới ranh giới record hợp lệ.
- Dữ liệu trước offset đã được xử lý và output tương ứng đã commit.

Với compressed stream, encrypted stream hoặc format có index riêng, byte offset có thể không đủ để resume. Lưu logical record ID, partition/offset hoặc checkpoint state của decoder.

## 18. Append-only output và torn tail

Nếu ghi nối vào một file duy nhất, crash có thể để lại record cuối chỉ được ghi một phần. Không nên coi EOF là bằng chứng record cuối hoàn chỉnh.

Một frame có thể chứa:

~~~text
magic | version | length | payload | checksum
~~~

Recovery scan từ đầu hoặc checkpoint cuối:

1. Đọc header và validate magic/version.
2. Kiểm tra length nằm trong giới hạn.
3. Đọc đủ payload.
4. Validate checksum.
5. Chỉ chấp nhận frame hợp lệ.
6. Dừng tại frame thiếu hoặc checksum sai.
7. Truncate phần tail không hợp lệ dưới exclusive ownership nếu format cho phép.

Không truncate file khi worker khác còn ghi hoặc reader đang dựa vào file đó.

## 19. Idempotency khi chạy lại

Recovery thường cung cấp at-least-once execution: một bước có thể chạy lại nếu process crash sau side effect nhưng trước khi checkpoint được ghi.

Để an toàn:

- Dùng idempotency key ổn định theo job và logical step.
- Ghi output theo key bất biến hoặc upsert có điều kiện.
- Dùng unique constraint/deduplication ở nơi lưu kết quả.
- Lưu kết quả side effect và checkpoint trong cùng transaction nếu cùng database.
- Với external API, gửi idempotency key nếu provider hỗ trợ.

Không tuyên bố exactly-once chỉ vì worker có checkpoint. Exactly-once effect cần transaction hoặc deduplication protocol bao phủ cả side effect và progress.

## 20. Side effect và checkpoint trong cùng transaction

Nếu output và checkpoint nằm trong cùng database, có thể commit trong một transaction:

~~~sql
BEGIN;

INSERT INTO processed_items(job_id, item_id, result)
VALUES (:job_id, :item_id, :result)
ON CONFLICT (job_id, item_id) DO NOTHING;

UPDATE jobs
SET checkpoint_seq = :next_seq,
    state = 'CHECKPOINTED',
    version = version + 1
WHERE job_id = :job_id
  AND version = :expected_version;

COMMIT;
~~~

Ví dụ cần kiểm tra row count của UPDATE. Nếu optimistic version không khớp, rollback và đọc lại state; không tiếp tục như thể checkpoint đã commit.

Nếu output ở filesystem và checkpoint ở database, không có transaction chung tự động. Dùng immutable artifact + manifest/pointer và recovery reconciliation.

## 21. Outbox/inbox cho external side effects

Nếu job gửi message hoặc gọi service ngoài, crash có thể xảy ra sau khi bên ngoài nhận side effect nhưng trước khi job store ghi checkpoint.

Các pattern:

- Transactional outbox: ghi ý định gửi trong cùng transaction với state; publisher gửi lại an toàn.
- Inbox/deduplication: consumer ghi idempotency key đã xử lý.
- Provider idempotency key: external service deduplicate theo logical operation.
- Reconciliation: truy vấn trạng thái bên ngoài trước khi quyết định replay.

Không thể bảo đảm exactly-once qua network chỉ bằng retry hoặc local checkpoint. Phải định nghĩa semantics khi response bị mất sau khi remote side effect đã thành công.

## 22. Lease để một worker sở hữu job

Job store có thể cấp lease với owner và expiration:

~~~text
job_id = job-42
lease_owner = worker-a
lease_until = 2026-12-05T10:05:00Z
fencing_token = 17
~~~

Worker chỉ được xử lý khi lease còn hiệu lực. Khi lease hết hạn, worker khác có thể claim job theo transaction/compare-and-set.

Lease giúp phục hồi khi worker chết, nhưng lease một mình chưa ngăn worker cũ tiếp tục ghi sau khi mất quyền sở hữu.

## 23. Fencing token ngăn worker cũ ghi đè

Mỗi lần claim job, tăng fencing token. Mọi commit phải mang token hiện tại:

~~~text
worker-a claims job -> token 17
worker-a pauses / network partition
lease expires
worker-b claims job -> token 18
worker-b commits with token 18
worker-a resumes and tries token 17 -> reject
~~~

Storage hoặc job store phải kiểm tra token trong chính thao tác commit. Nếu chỉ kiểm tra token ở application trước khi ghi, worker cũ vẫn có thể race giữa check và write.

Fencing token phải tăng đơn điệu và được lưu ở nơi có tính nhất quán phù hợp.

## 24. Lease time và clock

Không dựa vào clock của từng worker để quyết định ownership nếu clock có thể lệch. Ưu tiên thời gian từ job store/coordinator hoặc protocol có clock assumptions rõ.

Renew lease trước khi hết hạn với margin phù hợp. Nếu renew thất bại:

- Ngừng bắt đầu side effect mới.
- Không commit checkpoint bằng token cũ.
- Hủy operation có thể hủy.
- Giữ resource cho tới khi operation thực sự dừng.

Lease ngắn giúp recovery nhanh nhưng tăng nguy cơ false expiry khi GC pause hoặc network delay. Lease dài giảm false expiry nhưng kéo dài thời gian phục hồi.

## 25. Phát hiện job dở dang khi startup

Startup recovery không nên chạy một lệnh “xóa tất cả .tmp”. Thay vào đó:

1. Đọc job store hoặc manifest bền vững.
2. Liệt kê job ở RUNNING/CHECKPOINTED hoặc lease hết hạn.
3. Claim job bằng lease/fencing token mới.
4. Xác minh checkpoint và artifact được tham chiếu.
5. Phân loại temp file theo job, attempt và generation.
6. Resume từ checkpoint hợp lệ hoặc chuyển job sang FAILED/quarantine.
7. Publish kết quả sau khi hoàn tất.

Recovery phải có giới hạn concurrency để không làm startup tạo một đợt I/O hoặc downstream spike.

## 26. Recovery scanner và consistency

Scanner có thể chạy nhiều lần mà không gây hại nếu thao tác idempotent:

- Đọc state hiện tại.
- Kiểm tra lease.
- Claim bằng compare-and-set.
- Validate manifest/checksum.
- Lập kế hoạch resume.
- Ghi trạng thái recovery attempt.

Không giữ một global lock dài cho toàn thư mục. Dùng partition, per-job lease hoặc claim queue để nhiều worker xử lý song song mà không claim cùng một job.

Scanner cần xử lý trường hợp job store và filesystem tạm thời không đồng bộ; không suy ra job orphan chỉ vì một trong hai phía chưa đọc được.

## 27. Phân loại temporary file

Một temp file có thể thuộc các nhóm:

| Nhóm | Dấu hiệu | Hành động |
| --- | --- | --- |
| Active | Lease còn hạn, worker heartbeat mới | Giữ nguyên |
| Recoverable | Job dở dang, checkpoint hợp lệ | Resume/reuse theo protocol |
| Orphan | Không có owner/job tham chiếu sau reconciliation | Quarantine hoặc xóa theo policy |
| Corrupt | Checksum/format sai | Cách ly, báo lỗi hoặc tạo lại |
| Committed old generation | Manifest mới không còn tham chiếu, reader đã hết | Dọn sau retention window |
| Unknown | Không xác định được owner | Không xóa ngay; đưa vào quarantine/điều tra |

Tuổi file chỉ là một tín hiệu. Không xóa file chỉ vì timestamp cũ nếu lease hoặc job state vẫn hợp lệ.

## 28. Cleanup an toàn

Cleanup nên:

- Chạy trên đúng staging root đã cấu hình.
- Xác minh file nằm dưới root sau khi resolve path.
- Không theo symlink ra ngoài staging root.
- Kiểm tra job/lease/generation trước khi xóa.
- Dùng grace period lớn hơn thời gian xử lý và heartbeat tolerance.
- Quarantine trước khi delete nếu có rủi ro.
- Ghi metric và audit event cho file đã xóa.

Không ghép path từ raw job ID. Validate ID và kiểm tra path traversal. Nếu thư mục có thể bị user khác sửa, cần chống symlink race bằng API/permission phù hợp với OS.

## 29. Quarantine trước khi xóa

Đối với file không rõ trạng thái:

1. Chuyển file vào quarantine namespace cùng filesystem nếu rename an toàn.
2. Ghi metadata về source path, size, modified time và reason.
3. Giữ file trong retention window.
4. Kiểm tra job store và manifest lần cuối.
5. Xóa sau khi policy xác nhận không còn tham chiếu.

Quarantine giảm rủi ro xóa nhầm nhưng cũng chiếm disk. Phải có quota, retention và alert cho quarantine bytes.

## 30. Disk budget và temp file exhaustion

Temporary file có thể làm đầy disk dù heap và CPU bình thường.

Theo dõi:

- Staging bytes.
- Temp file count.
- Orphan bytes.
- Quarantine bytes.
- Free bytes/inodes.
- Per-job maximum output.
- Concurrent writer count.
- Cleanup throughput và oldest orphan age.

Đặt budget:

\[
B_{\text{staging}} \leq
B_{\text{filesystem available}} -
B_{\text{reserve}}
\]

Admission control phải từ chối hoặc trì hoãn job mới nếu không đủ disk headroom để hoàn tất job đang nhận. Chừa reserve cho log, metadata, recovery và process shutdown.

## 31. Temp directory và filesystem boundary

Đặt staging directory rõ ràng, có permission tối thiểu và cùng filesystem với final artifact nếu cần atomic rename.

Tránh:

- Dùng thư mục chung cho nhiều service không có namespace.
- Dùng predictable temp filename.
- Lưu secret hoặc plaintext nhạy cảm trong temp mà không có policy.
- Để temp file tồn tại vô hạn.
- Đặt staging trên filesystem ephemeral khi job phải sống qua reschedule.

Nếu container dùng ephemeral storage, restart có thể làm mất temp file. Job state phải biết temp artifact có thể biến mất và có đường tạo lại từ input/checkpoint.

## 32. Local temp file và distributed worker

File trong local disk của Pod không tự xuất hiện trên Pod khác. Nếu job được resume ở worker khác:

- Artifact cần nằm trên shared durable storage; hoặc
- Chunk đã commit cần upload tới object storage; hoặc
- Job phải tái tạo local temp từ checkpoint và source bền vững.

Không lưu checkpoint tham chiếu tới đường dẫn local của Pod rồi kỳ vọng Pod khác đọc được.

Nếu dùng shared filesystem, xác minh locking, rename, cache coherence và durability semantics. Network filesystem có thể khác local POSIX filesystem.

## 33. Trạng thái dở dang sau graceful shutdown

Khi nhận SIGTERM:

1. Ngừng nhận job mới.
2. Ngừng claim job mới.
3. Để operation hiện tại hoàn tất trong grace period nếu có thể.
4. Commit checkpoint sau khi output tương ứng đã bền vững.
5. Release lease hoặc để lease hết hạn theo protocol.
6. Flush/close file, channel, connection và executor.
7. Để job ở CHECKPOINTED/RETRYABLE nếu chưa hoàn tất.
8. Kết thúc trước termination deadline.

Không đánh dấu COMPLETED chỉ vì shutdown handler đã chạy. Job chỉ completed khi output và state commit đầy đủ.

## 34. Shutdown deadline và checkpoint cadence

Checkpoint quá thường xuyên làm tăng I/O và metadata contention; checkpoint quá thưa làm tăng lượng công việc phải replay.

Chọn checkpoint interval theo:

- Thời gian xử lý mỗi chunk.
- Chi phí ghi/force/commit checkpoint.
- Thời gian graceful shutdown.
- Retry cost.
- Kích thước dữ liệu có thể tái tạo.
- Tính idempotent của side effect.

Khi nhận shutdown signal, có thể yêu cầu worker tạo checkpoint sớm nếu còn đủ thời gian. Nếu không đủ, dừng nhận việc mới và để recovery replay từ checkpoint cũ.

## 35. Recovery không nên chạy hết trước khi service sẵn sàng

Một startup có hàng nghìn job dở dang không nên block mọi traffic chỉ để phục hồi toàn bộ backlog.

Phân biệt:

- **Process readiness**: service có thể nhận loại traffic cơ bản.
- **Recovery readiness**: khả năng xử lý một nhóm job cụ thể.
- **Dependency readiness**: các dependency bắt buộc có thể sử dụng.

Có thể cho service phục vụ request mới trong khi recovery worker xử lý backlog có giới hạn, miễn là không vi phạm capacity và consistency. Với job cần exclusive state, chỉ job đó bị khóa cho tới khi recovery claim xong.

## 36. Recovery concurrency và backpressure

Resume quá nhiều job cùng lúc có thể tạo:

- Disk read/write burst.
- Object storage request burst.
- Database connection pressure.
- CPU/GC pressure.
- Network egress spike.

Đặt recovery worker cap, queue cap và per-dependency concurrency cap. Ưu tiên job theo deadline/business priority và age; không để job cũ nhất chiếm hết capacity nếu nó cần một dependency đang lỗi.

Recovery là workload thật và phải nằm trong resource budget của service.

## 37. Versioning checkpoint và backward compatibility

Checkpoint là dữ liệu tồn tại qua nhiều lần deploy. Code mới có thể phải đọc checkpoint do code cũ tạo.

Lưu:

- checkpoint_schema_version.
- application/algorithm version nếu ảnh hưởng semantics.
- input format/version.
- output format/version.
- config fingerprint.

Khi version không tương thích:

- Dùng migration có kiểm soát.
- Resume bằng compatibility handler.
- Reprocess từ input bền vững nếu chi phí cho phép.
- Đưa job vào FAILED/NEEDS_REVIEW với lý do cụ thể.

Không âm thầm diễn giải checkpoint cũ theo schema mới.

## 38. Reconciliation giữa manifest và job state

Các trạng thái có thể lệch sau crash:

| Job state | Artifact/manifest | Cách xử lý |
| --- | --- | --- |
| RUNNING | Chỉ có temp | Claim lease rồi resume hoặc bỏ attempt cũ |
| CHECKPOINTED | Chunk được manifest tham chiếu | Resume từ checkpoint |
| RUNNING | Artifact immutable đã publish nhưng manifest chưa trỏ tới | Verify checksum rồi reuse hoặc dọn orphan |
| COMPLETED | Manifest thiếu hoặc checksum sai | Đánh dấu inconsistent, không trả kết quả như hợp lệ |
| CHECKPOINTED | Artifact được tham chiếu nhưng bị mất | Rebuild chunk hoặc fail có kiểm soát |
| COMPLETED | Manifest hợp lệ | Giữ kết quả, cleanup temp không được tham chiếu |

Reconciliation phải có rule xác định; không sửa state theo suy đoán từ timestamp.

## 39. Recovery với append log hoặc journal

Với workload ghi nhiều event, append-only journal có thể giúp phục hồi:

- Mỗi record có sequence tăng đơn điệu.
- Record có length và checksum.
- Commit marker hoặc transaction boundary được ghi rõ.
- Recovery scan từ checkpoint gần nhất.
- Record cuối chưa đầy đủ bị bỏ qua/truncate theo policy.

Journal cần rotation và retention. Nếu một record lớn hoặc scan toàn file tốn thời gian, tạo snapshot/checkpoint định kỳ.

Không dùng journal local ephemeral làm nguồn chân lý duy nhất nếu job cần tiếp tục trên Pod khác.

## 40. Durable queue và công việc cần tiếp tục

Nếu job được nhận qua queue:

- Ack message sau khi side effect và checkpoint đã commit theo semantics.
- Nếu crash trước ack, message có thể redeliver.
- Consumer phải idempotent.
- Visibility timeout/lease phải lớn hơn hoặc được renew trong processing.
- Poison message cần dead-letter policy và retry cap.

Không ack trước khi durable state được commit nếu mất message là không chấp nhận được. Ngược lại, ack quá muộn mà không có idempotency có thể tạo duplicate side effects khi redelivery.

## 41. Retry policy cho recovery

Không retry vô hạn và ngay lập tức. Ghi:

- Attempt count.
- Last failure category.
- Last failure time.
- Next eligible retry time.
- Retry budget.
- Permanent/transient classification.

Dùng exponential backoff và jitter cho lỗi transient. Lỗi checksum, schema không tương thích hoặc input mất có thể cần quarantine/manual intervention thay vì retry liên tục.

## 42. Observability cho recovery

Metric gợi ý:

| Metric | Ý nghĩa |
| --- | --- |
| recovery_jobs_pending | Job chờ recovery |
| recovery_jobs_active | Job đang được resume |
| recovery_jobs_completed_total | Job recovery thành công |
| recovery_jobs_failed_total | Job recovery thất bại |
| recovery_attempts_total | Tổng attempt |
| recovery_duration_seconds | Thời gian resume |
| checkpoint_age_seconds | Tuổi checkpoint cuối |
| checkpoint_lag_records | Số record/chunk chưa checkpoint |
| temp_files_count | Số temp file |
| temp_bytes | Tổng byte temp |
| orphan_temp_bytes | Byte temp không có owner |
| quarantine_bytes | Byte trong quarantine |
| recovery_queue_age_seconds | Tuổi job chờ recovery |
| lease_expirations_total | Số lease hết hạn |
| stale_commit_rejections_total | Commit bị fencing token từ chối |

Metric label nên dùng job type, state và failure category có cardinality thấp. Không dùng job ID hoặc raw file path làm label không giới hạn.

## 43. Alert và recovery SLO

Alert theo:

- Recovery backlog tăng liên tục.
- Oldest pending job vượt recovery SLO.
- Orphan temp bytes tăng hoặc vượt disk budget.
- Checkpoint age vượt ngưỡng.
- Lease expiration tăng bất thường.
- Stale commit bị reject tăng đột biến.
- Checksum failure hoặc manifest inconsistency xuất hiện.
- Free disk/inodes thấp.
- Recovery worker saturation hoặc dependency errors tăng.

Không alert chỉ vì có temp file. Temp file đang được job active giữ là bình thường; cần phân biệt active, recoverable, orphan và unknown.

## 44. Runbook khi service restart có nhiều temp file

1. Xác định staging root và filesystem còn bao nhiêu bytes/inodes.
2. Đếm temp file/bytes theo prefix và age.
3. Đọc job store/manifest để xác định owner và generation.
4. Kiểm tra lease còn hạn và worker heartbeat.
5. Phân loại active, recoverable, orphan, corrupt và unknown.
6. Claim job bằng lease/fencing token mới trước khi resume.
7. Verify checkpoint, artifact size và checksum.
8. Resume từ checkpoint đã commit.
9. Quarantine file không xác định được owner.
10. Chỉ cleanup orphan sau grace period và reconciliation.
11. Theo dõi disk headroom, recovery duration và error rate.

Không xóa toàn bộ *.tmp theo wildcard trong lúc chưa biết job nào đang active.

## 45. Runbook khi checkpoint và output không khớp

1. Dừng consumer của job bị inconsistent.
2. Đọc job version, checkpoint sequence và fencing token.
3. Xác minh manifest và checksum của artifact.
4. Xác định artifact được publish trước hay sau checkpoint.
5. Kiểm tra generation và worker attempt.
6. Nếu artifact hợp lệ nhưng chưa được tham chiếu, reuse theo rule hoặc quarantine.
7. Nếu checkpoint trỏ tới artifact thiếu/hỏng, rebuild từ checkpoint trước hoặc input bền vững.
8. Commit state mới bằng compare-and-set.
9. Ghi audit record và kiểm tra side effect đã xảy ra hay chưa.

Không sửa checkpoint thủ công để “nhảy qua” dữ liệu nếu chưa xác định side effect và output tương ứng.

## 46. Kiểm thử crash recovery

Tạo fault injection tại từng điểm:

- Sau khi tạo temp file.
- Giữa lúc ghi payload.
- Sau write nhưng trước force.
- Sau force nhưng trước rename.
- Sau rename nhưng trước manifest.
- Sau manifest nhưng trước job state update.
- Sau side effect nhưng trước checkpoint.
- Sau lease expiry khi worker cũ vẫn chạy.
- Trong lúc cleanup scanner đang quét.
- Trong lúc graceful shutdown drain.

Với mỗi điểm, xác minh:

- Consumer không đọc partial artifact.
- Checkpoint không vượt output đã commit.
- Replay không tạo duplicate side effect ngoài semantics đã định.
- Worker cũ không commit sau fencing token mới.
- Cleanup không xóa active artifact.
- Recovery cuối cùng hoàn tất hoặc báo trạng thái terminal rõ ràng.

## 47. Kiểm thử durability và filesystem semantics

Kiểm thử trên cùng loại filesystem/storage với production:

- Atomic move có được hỗ trợ không?
- Rename có cùng filesystem không?
- File force và directory sync có semantics gì?
- Container restart có giữ staging volume không?
- Node loss có làm mất local disk không?
- Shared filesystem có lock/rename consistency ra sao?
- Object storage conditional write/versioning hoạt động thế nào?

Process kill không mô phỏng đầy đủ power loss hoặc storage controller cache loss. Với yêu cầu durability cao, cần test/failure model phù hợp và hiểu guarantees của storage.

## 48. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Ghi thẳng vào final path | Consumer đọc partial output | Temp + validate + publish |
| Checkpoint trước output | Resume bỏ qua dữ liệu chưa commit | Publish artifact rồi checkpoint |
| Dùng timestamp để chọn file mới nhất | Chọn nhầm attempt hoặc file dở dang | Manifest/generation rõ ràng |
| Xóa mọi temp file khi startup | Xóa file worker còn dùng | Job state, lease và grace period |
| Lease không có fencing token | Worker cũ ghi đè worker mới | Token tăng đơn điệu, kiểm tra lúc commit |
| Retry side effect không idempotent | Duplicate payment/message/output | Idempotency key, transaction, dedupe |
| Giả định rename atomic trên mọi storage | Partial publication | Kiểm tra provider, dùng manifest |
| Coi atomic là durable | Mất dữ liệu sau power loss | Force file và directory theo platform |
| Lưu checkpoint path local của Pod | Worker khác không resume được | Shared durable artifact hoặc rebuild |
| Resume với config/schema mới tùy tiện | Kết quả không nhất quán | Version checkpoint/input/config |
| Cleanup theo age đơn lẻ | Xóa nhầm job đang chạy lâu | Reconcile state và ownership |
| Recovery chạy không giới hạn | Startup gây overload | Bounded recovery concurrency |

## 49. Checklist khôi phục tệp tạm và công việc dở dang

- [ ] Temporary artifact không được consumer coi là committed.
- [ ] Temp file có tên duy nhất và nằm trong staging root an toàn.
- [ ] Write loop xử lý partial writes.
- [ ] Data được force/validate trước khi publish.
- [ ] Atomic move chỉ được dùng khi provider/filesystem hỗ trợ.
- [ ] Manifest/pointer là commit point rõ ràng.
- [ ] Multi-file output dùng generation/manifest.
- [ ] Checkpoint chỉ tham chiếu output đã commit.
- [ ] Checkpoint có schema/input/config version và sequence.
- [ ] Resume dùng idempotency key cho side effect có thể replay.
- [ ] External side effect có outbox/inbox/provider dedup hoặc reconciliation.
- [ ] Job ownership có lease và fencing token.
- [ ] Stale worker không thể commit bằng token cũ.
- [ ] Recovery scanner claim job bằng compare-and-set.
- [ ] Cleanup phân biệt active/recoverable/orphan/corrupt/unknown.
- [ ] Không xóa temp chỉ dựa vào age hoặc filename.
- [ ] Quarantine có quota và retention.
- [ ] Disk/inode budget có reserve.
- [ ] Local temp không bị nhầm là shared durable artifact.
- [ ] Graceful shutdown ngừng admission, checkpoint và release ownership đúng thứ tự.
- [ ] Recovery concurrency có giới hạn và backpressure.
- [ ] Metrics/alerts theo dõi backlog, checkpoint age, orphan bytes và lease.
- [ ] Crash tests bao phủ mọi điểm giữa write, publish, checkpoint và side effect.
- [ ] Filesystem/object storage guarantees đã được xác minh.

Khôi phục tệp tạm và công việc dở dang cần một commit protocol có thể kiểm chứng. Ghi artifact vào tên tạm hoặc generation bất biến, hoàn tất và xác minh dữ liệu rồi mới publish manifest/checkpoint. Khi resume, chỉ tiếp tục từ checkpoint tham chiếu dữ liệu đã commit; mọi bước có thể chạy lại phải idempotent hoặc có deduplication cho side effect. Lease xác định owner hiện tại, fencing token chặn worker cũ ghi muộn, còn cleanup phải đối chiếu job state và ownership thay vì xóa file theo tuổi. Graceful shutdown tạo checkpoint trong thời hạn cho phép; startup recovery xử lý backlog với concurrency giới hạn và quan sát được.
