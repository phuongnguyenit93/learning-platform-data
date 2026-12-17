# Lưu tiến độ, checkpoint và trạng thái công việc qua process death

> **Chương:** Tác vụ nền  
> **Bối cảnh kỹ thuật:** Thiết kế, kiểm thử và phát hành ứng dụng Android/iOS có lưu trữ ngoại tuyến, đồng bộ nền và những nhiệm vụ dài hơn vòng đời một màn hình hoặc một tiến trình. Bài minh họa cơ chế của Android WorkManager/Room và iOS BGTaskScheduler, Core Data/SQLite, background URLSession; mỗi cơ chế có hợp đồng và giới hạn riêng.

Một kỹ thuật viên dùng ứng dụng FieldNotes để đồng bộ 12 mục kiểm tra của một biên bản hiện trường. Ứng dụng đã nhập được bảy mục, rồi hệ điều hành kết thúc tiến trình để thu hồi tài nguyên. Khi người dùng mở lại ứng dụng, nếu toàn bộ tiến độ chỉ tồn tại trong biến `processedCount = 7` ở bộ nhớ, tiến độ đã mất. Nếu ứng dụng thử làm lại từ đầu mà không có cơ chế khử trùng, bảy mục đầu có thể bị xử lý hoặc ghi lên server lần thứ hai. Nếu ứng dụng ghi `nextPage = 3` **trước** khi lưu mục ở trang thứ hai, phần dữ liệu chưa ghi có thể bị bỏ qua vĩnh viễn.

Vấn đề cốt lõi không phải “làm sao để tiến trình sống mãi”, mà là **thiết kế công việc có thể bị dừng ở bất kỳ ranh giới nào, có điểm tiếp tục bền vững và thực hiện lại an toàn**. Android và iOS đều có bộ lập lịch riêng cho tác vụ nền, nhưng không bên nào bảo đảm một task luôn chạy liên tục, sẽ được chạy ngay đúng giờ, hay mỗi lệnh có side effect sẽ chạy **đúng một lần** chỉ vì được đặt trong worker.

Ta cần phân biệt ba điều:

1. **Trạng thái của bộ lập lịch:** Nhiệm vụ đang được xếp hàng, chạy, retry, hoàn tất hay hủy theo cơ chế OS/framework.
2. **Trạng thái nghiệp vụ bền vững:** Đã xử lý những mục nào, commit đến checkpoint nào, còn công đoạn nào, dữ liệu đã được server xác nhận chưa.
3. **Tiến độ trình bày UI:** `7/12`, 58%, nhãn “đang chờ mạng”, “đã tải lên” hoặc “cần người dùng đăng nhập lại” — chỉ được suy từ các bằng chứng tương ứng.

**Trạng thái bộ lập lịch không thay thế trạng thái nghiệp vụ.** Một `WorkInfo.State.SUCCEEDED` nói một lần thực thi WorkManager kết thúc thành công theo worker; nó chưa chắc chứng minh toàn bộ batch nghiệp vụ đã được server chấp nhận nếu worker không lập trình kiểm tra acknowledgement. Trên iOS, việc `BGTask` kết thúc không tự có nghĩa toàn bộ các mục đã được đồng bộ.

## Mục tiêu học tập

Sau khi học, người học có thể:

- Giải thích **process death**, app background/suspension, Activity/scene recreation, force-stop/force-quit, reboot và OS task expiration khác nhau ra sao, và chúng ảnh hưởng thế nào tới công việc đang chạy.
- Thiết kế **checkpoint** bền vững, **monotonic progress**, `jobId`, `attemptId`, `ownerScope`, cursor và `policyVersion` cho một công việc có thể tiếp tục.
- Phân biệt **in-memory progress**, **WorkManager `setProgress`**, **trạng thái `WorkInfo`**, **checkpoint trong Room/SQLite/Core Data** và **ack từ server**.
- Chọn **ranh giới commit** đúng, ghi dữ liệu đã xử lý và bước tiếp theo bằng **cùng transaction** hoặc protocol bù trừ, tránh both skip và double count.
- Nhận biết những cửa sổ lỗi khi app chết **trước/sau local commit, trước/sau remote side effect, trong lúc cập nhật UI hoặc scheduler**.
- Xây pipeline **idempotent** với unique key, upsert có điều kiện, outbox, request idempotency key và server-side dedup/versioning.
- Dùng WorkManager với constraints, retry/backoff, unique work và `CoroutineWorker`, nhưng không dựa `setProgress` làm nguồn sự thật duy nhất.
- Dùng BGTaskScheduler và background URLSession trên iOS trong phạm vi OS hỗ trợ, lưu checkpoint ra persistent storage và xử lý expiration/relaunch.
- Kiểm soát hai job cùng đụng một tài nguyên, xử lý **account switch**, xóa/từ chối quyền, khóa tệp và tính nhất quán khi offline.
- Kiểm thử deterministic các điểm process death/retry bằng fake gateway, transaction failures và môi trường thiết bị thật; báo cáo đúng mức độ đã kiểm chứng.

## 1. Những sự kiện nào có thể ngắt tác vụ nền?

### 1.1. Process death không giống đóng màn hình

| Sự kiện | Điều gì xảy ra? | Những gì có thể còn | Cần phục hồi thế nào? |
| --- | --- | --- | --- |
| **Activity recreation** trên Android | Activity bị hủy/tạo lại do cấu hình/lifecycle; tiến trình có thể còn. | ViewModel có thể tồn tại qua một số configuration changes; DB luôn độc lập màn hình. | UI quan sát lại job/checkpoint, không phát job mới chỉ vì render. |
| **SwiftUI view/scene recreation** | View hoặc scene thay đổi trong cùng process. | Service/repository có thể còn tùy owner; DB còn. | Không coi View `@State` là checkpoint công việc. |
| **App background / iOS suspension** | UI không foreground; tiến trình có thể tạm dừng. | Dữ liệu lưu, OS-managed tasks tùy hợp đồng. | Không giả `Timer`/`Task` luôn chạy khi bị suspend. |
| **OS process death** | OS kết thúc tiến trình để quản lý bộ nhớ/tài nguyên. | SQLite/Room/Core Data đã commit, OS scheduler metadata trong phạm vi được hỗ trợ, server state. | Worker/task có thể được khởi chạy lại sau; đọc checkpoint từ kho bền. |
| **Worker stop/cancellation** | Framework yêu cầu dừng do constraints, quota, cancel, timeout hoặc shutdown. | Checkpoint đã commit; side effect có thể đã xảy ra. | Dừng hợp tác, ghi trạng thái thích hợp, đảm bảo replay an toàn. |
| **User force-stop / force-quit** | Người dùng chủ động chấm dứt ứng dụng theo OS. | DB đã lưu, nhưng background relaunch có thể bị hạn chế. | Không hứa job tự chạy lại ngay; khi user mở app, phục hồi/reconcile. |
| **Device reboot** | Tiến trình và state RAM mất. | Storage bền, scheduler có cơ chế khác nhau theo platform. | Kiểm tra work đã đăng ký và policy OS sau boot; không dựa biến RAM. |
| **App uninstall / clear data** | App storage/scheduler có thể bị xóa. | Dữ liệu server có thể còn; local data có thể mất. | Không hứa local checkpoint sống qua xóa dữ liệu; thiết kế server recovery nếu cần. |

**Sự kiện process death không có nghĩa chắc chắn framework chạy lại đúng tại dòng code đã dừng.** Phần lớn mô hình an toàn là *re-execute* một đơn vị công việc từ một điểm bền được lưu, không phải hàn lại stack frame hoặc coroutine đang chạy dở.

### 1.2. Hệ điều hành không hứa đồng hồ báo thức chính xác

Android WorkManager thực hiện **deferrable, guaranteed-to-be-executed work** trong điều kiện nền tảng cho phép, nhưng “guaranteed” không có nghĩa ngay lập tức, không áp dụng một cách tuyệt đối sau mọi thao tác người dùng, và không cho phép vượt giới hạn OS. Constraints, Doze, standby, quota, pin và connectivity ảnh hưởng thời điểm chạy. iOS BGTaskScheduler lại **do hệ thống quyết định** dựa trên điều kiện/nguồn lực, không phải dịch vụ cron chắc chắn chạy đúng giờ.

Đặt `initialDelay`, `earliestBeginDate` hay `PeriodicWorkRequest` **không tạo SLA giây/phút cố định**. Đội sản phẩm cần thiết kế UI “đang chờ điều kiện”, “lần cập nhật cuối”, và có lựa chọn **tác vụ foreground do user bắt đầu** khi yêu cầu thời gian thực.

### 1.3. Bốn chỗ lưu state thường bị lẫn

~~~text
1. UI state (in memory)
   - spinner, thông báo hiện tại
   - KHÔNG đủ để resume qua process death

2. Scheduler state
   - Android WorkInfo / iOS task registration, callback
   - biết công việc có được lên lịch/chạy, không mô tả đầy đủ business result

3. Durable application checkpoint
   - Room, SQLite, Core Data, SwiftData hoặc persistent store đã commit
   - index/cursor, item status, ownership, retry metadata, version

4. Remote side-effect state
   - server đã nhận và xác nhận tài liệu/upload/chuyển trạng thái chưa
   - phải đối chiếu qua ack/idempotency/status API nếu nghiệp vụ cần
~~~

**Chỉ tiến độ 70% hiện ở notification không đủ chứng minh đã xử lý 70% dữ liệu.** Ngược lại, tiến độ nghiệp vụ đã đạt 70% có thể vẫn hiển thị “chờ mạng” nếu bước tiếp theo cần Internet.

### 1.4. Ví dụ hậu quả khi process chết

Giả sử một task đọc 3 trang dữ liệu:

~~~text
Page 1: 4 mục -> commit thành công.
Page 2: 3 mục -> commit thành công.
Page 3: 5 mục -> chưa bắt đầu.
Total: 12 mục.
~~~

Nếu app lưu checkpoint đúng, lần chạy tiếp theo biết còn **5 mục chưa xử lý**, không phải làm lại mù quáng. Nếu server có thể đã nhận một request trước khi process chết, app cần biết **idempotency key** hoặc truy vấn trạng thái remote trước khi quyết định gửi lại.

### 1.5. Các nguyên tắc cốt lõi

**P1 — Task có thể bị ngắt bất kỳ lúc nào.** Không lưu sự thật cuối trong biến heap.

**P2 — Checkpoint chỉ tiến sau commit.** Không đánh dấu hoàn thành phần chưa lưu.

**P3 — Chạy lại không tạo side effect ngoài ý muốn.** Khử trùng/idempotency theo identity nghiệp vụ.

**P4 — Dữ liệu và cursor cập nhật nguyên tử khi có thể.** Tránh state nhảy trước dữ liệu.

**P5 — Terminal state phải có nghĩa.** `FAILED` không được dùng thay `CANCELLED`, `WAITING_FOR_AUTH`, `NO_NETWORK` hoặc `NEEDS_RECONCILIATION`.

**P6 — Account scope bất biến trong một công việc.** Token của account B không được dùng để gửi bản ghi của A.

**P7 — Scheduler là bộ kích hoạt, không phải nguồn sự thật duy nhất.**

**P8 — OS có thể không chạy nền khi app bị force-quit.** Đừng hứa hoàn tất đúng hạn nếu không có cơ chế dịch vụ phù hợp.

## 2. Phân biệt tiến độ hiển thị, checkpoint và trạng thái nghiệp vụ

### 2.1. Tiến độ là thông tin suy ra

`progress = 7/12` thường nên tính từ **số record đã commit** hoặc **số bước nghiệp vụ được xác nhận**, không phải số vòng `for` đã đi qua. Ví dụ:

~~~text
Processed in RAM: 8
Committed locally: 7
Confirmed remotely: 4
Total expected: 12
~~~

Ba con số đều có thể đúng trong những ranh giới khác nhau. UI nên chọn nhãn:

- **“Đã lưu trên thiết bị: 7/12”** nếu chứng minh được local commit.
- **“Đã đồng bộ lên máy chủ: 4/12”** nếu có ack remote.
- **“Đang xử lý mục 8”** nếu công việc hiện chạy bước đó, nhưng đây không phải tiến độ durable.

Không gắn nhãn **“Đã hoàn tất 8/12”** chỉ vì đã có tám lần loop iteration, khi item thứ tám chưa commit.

### 2.2. Checkpoint là bằng chứng tiếp tục

Một **checkpoint** gồm tối thiểu:

- **Identity của job:** `jobId`, `ownerScope`, đối tượng nghiệp vụ hoặc dataset.
- **Định danh phiên bản/dữ liệu:** snapshot ID, phiên bản danh sách hoặc checkpoint schema version khi cần.
- **Vị trí tiếp tục:** cursor token, `nextPageIndex`, item ID đã commit cuối, hoặc tập item `PENDING/ACKED`.
- **Durable counters:** số mục đã commit, tổng dự kiến nếu đáng tin.
- **Trạng thái nghiệp vụ:** `PENDING`, `RUNNING`, `WAITING_FOR_NETWORK`, `WAITING_FOR_AUTH`, `FAILED_RETRYABLE`, `DONE`, ...
- **Thời điểm/version:** `updatedAt`, optimistic version/lease generation nếu có xử lý đồng thời.

Không phải tất cả trường đều bắt buộc ở mọi use case. **Chọn checkpoint sao cho nó thật sự cho phép tái dựng công việc tiếp theo**, không phải chỉ giúp hiển thị một thanh phần trăm đẹp.

### 2.3. Cách chọn độ hạt checkpoint

| Granularity | Ví dụ | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- | --- |
| **Sau mỗi record** | 1/12, 2/12... | Ít phần phải replay. | Nhiều transaction/I/O; cần kiểm soát side effect. |
| **Sau mỗi trang/batch** | 4/12, 7/12, 12/12 | Phù hợp pagination; ít transaction hơn. | Nếu chết giữa batch, phải replay cả batch. |
| **Sau mỗi tệp** | Upload xong một ảnh thì ack | Truy vết đơn vị tệp rõ. | Một tệp lớn cần resume/bù trừ riêng. |
| **Sau một giai đoạn workflow** | Scan → compress → upload → publish | Dễ biểu diễn phụ thuộc nghiệp vụ. | Giai đoạn quá lớn thì replay tốn tài nguyên. |

Độ hạt nên chọn theo **thời gian replay chấp nhận được, chi phí transaction, khả năng idempotent và kích thước dữ liệu**. Đừng ghi checkpoint sau từng byte/iteration nếu hệ thống file/network không cho commit ổn định từng đơn vị.

### 2.4. Tiến độ theo phần trăm không luôn có mẫu số cố định

Nếu tổng record chưa biết hoặc server thêm trang mới trong quá trình đồng bộ, `total=12` có thể chỉ là ước lượng từ một snapshot. Khi chưa biết tổng:

~~~text
status = RUNNING
processedCommitted = 7
total = UNKNOWN
UI = "Đã xử lý 7 mục" (indeterminate progress)
~~~

Không ép tính `7/0` hoặc 100% trước khi biết tập dữ liệu đóng. Nếu dùng `total`, ghi rõ nó áp dụng cho **snapshot/version nào**, và khi scope thay đổi cần state `RECONCILING` hoặc cập nhật chỉ tiêu có lý do.

### 2.5. Progress không nhất thiết tăng trong mọi workflow

Với một snapshot **bất biến** và counter “đã commit” đúng, tiến độ nên không giảm trừ khi có **rollback/reconciliation hợp lệ**. Nhưng khi phát hiện item invalid, server xóa dữ liệu, người dùng thay lựa chọn hoặc tổng đầu vào thay đổi, số đếm có thể được tính lại.

Vì vậy invariant tốt hơn là: **checkpoint không được tuyên bố đã commit công việc chưa commit**, và **mọi điều chỉnh phải được ghi nhận nhất quán**. Đừng ép thanh phần trăm chỉ tăng bằng cách cộng sai dữ liệu để che một thay đổi nghiệp vụ.

### 2.6. Trạng thái cuối và trạng thái chờ

| State | Ý nghĩa | Có thể tự chạy lại? |
| --- | --- | --- |
| `PENDING` | Đã tạo job nhưng chưa được thực thi. | Khi OS/network cho phép. |
| `RUNNING` | Một executor đang làm; cần lease/heartbeat nếu state này có thể stale. | Nếu executor chết, recover bằng lease/state. |
| `WAITING_FOR_NETWORK` | Không có điều kiện mạng cần thiết. | Khi mạng có và scheduler cho phép. |
| `WAITING_FOR_AUTH` | Token/permission/account cần người dùng xử lý. | **Không** retry 401 liên tục. |
| `RETRY_PENDING` | Lỗi tạm và còn retry budget. | Sau backoff/deadline. |
| `NEEDS_RECONCILIATION` | Remote/local trạng thái không rõ hoặc conflict. | Sau đối chiếu có căn cứ. |
| `FAILED_PERMANENT` | Đầu vào không hợp lệ hoặc không thể hoàn tất theo contract. | Chỉ sau sửa dữ liệu/chính sách. |
| `CANCEL_REQUESTED` | Người dùng muốn dừng nhưng side effect in-flight còn chưa rõ. | Cần ngừng tạo việc mới/đối chiếu. |
| `CANCELLED` | Đã dừng và xử lý cleanup theo policy. | Chỉ nếu user tạo job mới. |
| `DONE` | Đã đủ bằng chứng hoàn tất theo định nghĩa nghiệp vụ. | Không thực hiện lại side effect. |

`RUNNING` là trạng thái của lần chạy; sau **process death** nó có thể còn trong DB nhưng không có executor. Cần cơ chế **lease timeout/worker claim** hoặc reconciliation để trở lại `PENDING/RETRY_PENDING`, không khóa job vĩnh viễn chỉ vì một dòng `RUNNING` cũ.

## 3. Ranh giới checkpoint và thứ tự commit an toàn

### 3.1. Ví dụ ba trang, tổng 12 mục

Đây là **fixture học tập giả định** để dùng nhất quán trong các ví dụ. Nó không lấy từ hệ thống thật:

| Trang | Record IDs | Số mục | Cursor trước khi đọc | Cursor tiếp theo |
| --- | --- | ---: | --- | --- |
| **P1** | E01, E02, E03, E04 | 4 | `START` | `C1` |
| **P2** | E05, E06, E07 | 3 | `C1` | `C2` |
| **P3** | E08, E09, E10, E11, E12 | 5 | `C2` | `END` |

Giả định: server trả một snapshot ổn định chứa **12 record duy nhất**, cursor chỉ có nghĩa cho snapshot đó, mỗi trang có đầy đủ các record được chỉ định. Công việc là **nhập dữ liệu và ghi local**; nếu có bước upload lên server, nó phải có **ack riêng**, không được tính nhầm local commit thành remote success.

### 3.2. Những giá trị sau mỗi lần commit

~~~text
Initial checkpoint:
  nextCursor = START
  committedCount = 0
  totalCount = 12
  status = PENDING

After committing P1:
  nextCursor = C1
  committedCount = 4
  status = RUNNING or RETRY_PENDING

After committing P2:
  nextCursor = C2
  committedCount = 7

After committing P3:
  nextCursor = END
  committedCount = 12
  status = DONE (chỉ khi các điều kiện hoàn tất thật đã đạt)
~~~

**Nếu process chết sau commit P2**, sau restart phải đọc checkpoint `C2,7/12` và xử lý P3. Nếu chết **trước khi transaction P2 được commit**, checkpoint còn `C1,4/12`, và P2 được đọc/ghi lại **một cách an toàn**.

### 3.3. Quy tắc transaction “data + cursor”

Sai:

~~~text
1. persist(nextCursor=C2)
2. process killed
3. P2 records E05–E07 chưa được lưu
4. restart từ C2 -> bỏ sót ba record
~~~

Đúng:

~~~text
1. Fetch P2 using cursor C1 (outside DB transaction)
2. Validate page, snapshot, IDs
3. BEGIN LOCAL TRANSACTION
4. Upsert E05–E07 with stable unique keys
5. Persist checkpoint nextCursor=C2, committedCount=7
6. COMMIT LOCAL TRANSACTION
7. Emit progress notification derived from committed state
~~~

Ở cùng một database, transaction bảo đảm **hoặc cả data và cursor được commit, hoặc cả hai rollback**. Nếu phần dữ liệu được ghi ở **hai storage khác nhau** (ví dụ file system và database), transaction SQL không tự mở rộng sang file hoặc server; phải có protocol staging/atomic rename/reconciliation ở tầng cao hơn.

### 3.4. Các bất biến phải kiểm tra

**C1 — Không tiến cursor khi data batch chưa commit.**

**C2 — Count được tính từ record duy nhất/đã commit hoặc một delta được chứng minh hợp lệ**, không chỉ `oldCount + page.size` nếu provider có thể trả duplicate.

**C3 — Một `cursor` phải gắn với `snapshotId/queryVersion`** nếu provider có cursor phụ thuộc tập dữ liệu. Không dùng cursor cũ khi bộ lọc/phiên bản đã đổi.

**C4 — `nextCursor=END` không tự đủ để kết luận `DONE`** nếu còn outbox upload, checksum, cleanup hoặc server ack.

**C5 — Mọi callback phải giữ `jobId + ownerScope + attempt/generation`** để kết quả đến muộn không ghi sai công việc.

### 3.5. Checkpoint bằng offset có thể không bền bằng identity

Nếu server trả trang theo `offset=0,20,40...` nhưng dữ liệu thay đổi trong lúc import, insert/delete ở đầu danh sách có thể khiến offset bị **lặp hoặc bỏ record**. Khi có thể, dùng:

- Cursor/token do server hỗ trợ cho snapshot.
- Pagination theo **ID tăng ổn định** và version/ordering được xác định.
- Change token/etag nếu server cung cấp.
- Stable record ID + unique constraint để chống duplicate.

**Không coi mọi opaque cursor có thể lưu vô thời hạn.** Token có thể hết hạn hoặc vô hiệu khi dữ liệu đổi; cần `CURSOR_EXPIRED/NEEDS_RECONCILIATION` và chiến lược restart snapshot có dedup, không dùng cursor lỗi để skip.

### 3.6. Idempotency chỉ tính từ identity bền

Với P2:

~~~text
record key = (ownerScope, recordId)
E05, E06, E07 được nhận lại sau retry
upsert same version/payload -> no duplicate rows
committedCount vẫn đúng số record duy nhất
~~~

Không dùng **thứ tự trang** làm identity cho một record có thể di chuyển. Nếu record có `version` và payload thay đổi, phải có **update conflict policy** (ví dụ optimistic concurrency) thay vì bỏ qua như một bản duplicate bất biến.

### 3.7. Tại sao cập nhật UI phải đứng sau commit?

Nếu app hiển thị “7/12 đã lưu” trước transaction, người dùng có thể rời ứng dụng và tưởng dữ liệu an toàn; process chết giữa transaction rồi dữ liệu chỉ còn 4/12. UI cần quan sát **durable checkpoint** hoặc nhận thông báo sau khi transaction hoàn tất; một thanh progress tức thời có thể ghi **“đang xử lý…”**, nhưng không dùng từ “đã lưu” cho dữ liệu chưa commit.

### 3.8. Một transaction không phải giải pháp cho mọi side effect

Không thể có một transaction SQLite duy nhất đồng thời:

~~~text
COMMIT Room database
COMMIT remote HTTP server
COMMIT iOS/Android file system
COMMIT OS scheduler metadata
~~~

Các hệ thống này có ranh giới độc lập. Với side effect ngoài DB, cần **durable intent/outbox**, **idempotency key**, acknowledgement, reconciler và đôi khi cơ chế **compensation**. Đây là lý do quan trọng nhất khiến chỉ lưu `processedCount` không đủ cho một workflow thực.

## 4. Những cửa sổ lỗi qua process death cần xử lý

### 4.1. Chết trước khi bắt đầu lấy trang

~~~text
DB: nextCursor=C1, committed=4
Process dies before fetch(C1)
Restart -> read checkpoint(C1) -> fetch P2
~~~

Không có thay đổi dữ liệu; công việc có thể thực hiện lại sau khi scheduler chạy. Nếu app hiện “đang chạy” suốt nhiều giờ chỉ vì dòng `RUNNING` được lưu từ lần trước, UX sai. Cần hiển thị **“chờ tiếp tục”** hoặc `STALE_EXECUTOR` khi lease không còn và OS chưa chạy lại, không tự bịa tiến độ.

### 4.2. Chết trong lúc đọc network

~~~text
DB: C1,4/12
Request P2 sent; response may or may not arrive
Process dies before local commit
Restart -> fetch P2 again
~~~

Với **read-only page query**, việc đọc lại thường ít rủi ro side effect hơn ghi; vẫn có thể tốn phí/quota hoặc có server paging window. Cần có **stable query/snapshot** và **network retry budget**, không cho một job bị lỗi mạng dẫn đến vòng lặp vô hạn.

### 4.3. Chết trong transaction local

~~~text
BEGIN
UPSERT E05, E06
process killed before COMMIT
after DB recovery:
  transaction rolled back
  nextCursor remains C1
  committedCount remains 4
~~~

Điều kiện là **database transaction đúng và storage đáng tin**. Không giả rằng ba lệnh SQL gọi riêng lẻ không có transaction cũng được rollback đồng thời. Cần đọc trạng thái commit thực sau restart, không cố đoán từ log “đang ghi E06”.

### 4.4. Chết ngay sau local commit

~~~text
BEGIN -> UPSERT E05–E07 + set cursor=C2,count=7 -> COMMIT
process killed before UI notification / before Worker returns success
after restart:
  DB has E01–E07 and C2,7/12
  scheduler may attempt work again
  worker reads C2 and resumes P3
~~~

**Đây là cửa sổ làm lộ thiết kế sai:** nếu app chỉ lưu tiến độ trong `WorkInfo.progress` hoặc gọi `setProgress` trước DB, sau restart UI/scheduler có thể khác với dữ liệu thực. Hãy cho **checkpoint DB** chi phối trạng thái đã lưu, scheduler chỉ quyết định khi nào xử lý tiếp.

### 4.5. Chết sau gửi HTTP write nhưng trước khi nhận ACK

~~~text
T0: App gửi POST /upload-item E07 với operationKey=K7.
T1: Server có thể đã commit E07.
T2: Process chết trước khi app nhận/lưu ACK.
T3: App restart thấy E07 vẫn PENDING/IN_FLIGHT stale.
~~~

Không thể kết luận server chưa làm gì. **Retry với cùng operationKey K7** khi endpoint hỗ trợ idempotency, hoặc **truy vấn trạng thái từ server** rồi mới xác nhận. Nếu retry với key mới, server có thể tạo hai bản ghi; nếu tự đánh dấu ACKED, app có thể bỏ qua một item chưa thực sự được server nhận.

### 4.6. Chết sau nhận ACK nhưng trước local commit

~~~text
Server returns ACK(E07,K7)
App not yet persisted ACKED into SQLite
Process dies
Restart sees PENDING
~~~

Đây là bài toán **at-least-once delivery**, không thể chữa chỉ bằng `try/catch`. Lặp lại **cùng idempotency key** hoặc đối chiếu remote theo ổn định identity, rồi ghi `ACKED` trong transaction. Không tuyên bố “exactly once network request” vì mạng/OS không đảm bảo điều đó.

### 4.7. Chết sau checkpoint hoàn tất nhưng trước khi hủy job scheduler

~~~text
Business DB: job DONE, nextCursor END, all required ACKs persisted
Process dies before WorkManager/BGTask completion callback
OS launches or retries executor
Executor reads business state DONE -> performs no new side effects
Executor finishes successfully
~~~

Đây là lý do entry point phải **đọc durable state trước khi chạy**, không mặc định “được scheduler gọi = có việc mới”. `DONE` phải được xác định bởi bằng chứng của workflow, không phải tín hiệu UI.

### 4.8. Bảng các cửa sổ lỗi độc lập

| Cửa sổ | Data local | Checkpoint | Remote | Hành vi khi resume |
| --- | --- | --- | --- | --- |
| Trước fetch P2 | Đến E04 | C1/4 | Không liên quan | Đọc lại P2. |
| Trong fetch P2 | Đến E04 | C1/4 | Read có thể đã bị tính quota | Retry read theo budget. |
| Trong transaction P2 | Rollback P2 | C1/4 | Không có write trong fixture nhập local | Đọc/ghi lại P2. |
| Sau commit P2, trước UI | Đến E07 | C2/7 | Không liên quan | Đọc P3; UI tính lại 7/12. |
| Sau remote POST, trước ACK | Local pending | Chưa ACKED | Không rõ đã commit hay chưa | Reconcile/retry same key. |
| Sau remote ACK, trước persist | Local pending | Chưa ACKED | Đã commit | Retry same key/query status; lưu ACK. |
| Sau business DONE, trước scheduler success | Đầy đủ | DONE | Đã xác nhận theo workflow | Worker chạy lại thành no-op. |

**Đừng cộng các ví dụ remote E07 vào fixture local 12 mục như một phép tính mới:** đó là những **cửa sổ lỗi minh họa riêng** cho pipeline outbound. Kết quả của fixture local vẫn là 12 mục duy nhất sau khi tất cả trang được commit.

## 5. Idempotency, outbox và “exactly once” trong công việc nền

### 5.1. Vì sao một callback có thể chạy nhiều lần

Một request/task có thể được thực thi lại vì:

- Scheduler retry sau constraints/lỗi/transient process death.
- Người dùng nhấn “Thử lại”.
- App khởi động lại và tự reconcile.
- Timeout khiến client không biết server đã thực hiện thao tác.
- Hai executor cùng nhận một công việc do race/duplicate scheduling.
- Server gửi notification hoặc update nhiều lần.

**Mặc định phải giả định có thể nhận lại công việc (at-least-once effects at boundary)**. Thiết kế `idempotent` nghĩa là lặp cùng một hành động theo cùng identity **không tạo thêm tác động nghiệp vụ không mong muốn**.

### 5.2. Idempotent local upsert

~~~text
Table inspection_records
  PRIMARY KEY(ownerScope, recordId)
  remoteVersion
  payload
  updatedAt

Upsert:
  same owner + recordId + same version -> không tạo bản ghi thứ hai
  newer version -> update theo policy
  same version + conflicting payload -> CONFLICT, không silently overwrite
~~~

Nếu đếm tiến độ bằng `oldCommittedCount + page.records.size` khi retry một trang có record trùng, counter có thể phồng. **Tính count từ tập ID đã commit**, hoặc sử dụng delta **chỉ gồm những record mới** được chứng minh bởi transaction và quy tắc version. Việc cập nhật một bản ghi đã tồn tại thường **không tăng số record duy nhất**.

### 5.3. Durable outbox cho upload

Một ứng dụng offline có thể dùng **outbox**:

~~~text
outbox
  operationId      // stable, unique
  ownerScope
  recordId
  payloadVersion
  requestBodyRef
  status           // PENDING / IN_FLIGHT / ACKED / CONFLICT
  attemptCount
  retryAfter / nextEligibleAt
  lastErrorClass
~~~

Khi người dùng xác nhận một thay đổi:

1. Trong một **local transaction**, lưu thay đổi nghiệp vụ và **outbox operation**.
2. Worker chọn `PENDING` đủ điều kiện, đánh dấu claim/attempt theo protocol.
3. Gửi request với **operationId/idempotency key ổn định**.
4. Nhận server acknowledgement hoặc query remote trạng thái nếu không chắc.
5. Trong transaction, đánh dấu operation `ACKED`, cập nhật revision/lastSyncedAt.
6. Nếu process chết ở bất kỳ bước nào, trạng thái còn lại vẫn cho phép retry/reconcile.

**`IN_FLIGHT` không thể là trạng thái cuối.** Nếu executor chết, một lease hết hạn cho phép chuyển về retry/reconcile khi an toàn; không để outbox mắc kẹt vĩnh viễn.

### 5.4. Server cũng phải tham gia idempotency

Một **operationKey** có thể scoped theo:

~~~text
(tenantId, accountOrActorId, operationId)
~~~

Server giữ bản ghi dedup/receipt trong thời gian và phạm vi contract phù hợp, cùng **hash/version payload** nếu cần:

~~~text
First POST(K7, payloadHash=H):
  apply business change
  persist receipt(K7,H,response)
  return ACK

Retry POST(K7, same payloadHash H):
  return equivalent ACK; do NOT apply again

Retry POST(K7, different payloadHash):
  reject conflict; do NOT silently reuse key for new operation
~~~

Không mặc định mọi backend REST hỗ trợ header **Idempotency-Key** hoặc lưu key vô hạn. Cần thiết kế và kiểm tra **thời gian sống dedup**, điều kiện request/response, transaction server và cách xử lý lỗi ở hai phía. Nếu server không hỗ trợ, có thể phải dùng **PUT tới resource identity cố định**, version checks và reconciliation, nhưng vẫn phải chứng minh không tạo duplicate effects.

### 5.5. Delivery semantics khác effect semantics

| Khái niệm | Có thể đạt ở đâu? | Không được tuyên bố |
| --- | --- | --- |
| **At-most-once attempt** | Chọn không retry request | Có thể mất tác vụ khi process chết. |
| **At-least-once attempt** | Retry tới khi nhận kết quả/có giới hạn | Có thể gửi nhiều HTTP requests. |
| **Idempotent outcome** | DB unique/upsert, server dedup, version | Không đồng nghĩa mạng chỉ gửi đúng một lần. |
| **Exactly-once business effect** | Chỉ khi protocol end-to-end chứng minh qua ranh giới cụ thể | Không tự có từ WorkManager/BGTaskScheduler. |
| **Exactly-once callback** | Hiếm khi nên giả định với distributed/lifecycle APIs | Callback có thể lặp hoặc không đến đúng đời process. |

**Không dùng cụm “đảm bảo chạy đúng một lần” cho WorkManager/URLSession background** nếu chưa nêu chính xác phạm vi bảo đảm. Bảo đảm đáng tin thường là **có thể thử lại** và **effect không bị nhân đôi** trong protocol.

### 5.6. Outbox và inbox khử trùng

Khi app nhận **changes từ server** hoặc push/update:

- Outbox bảo vệ **local → remote**.
- Inbox/processed-event table có thể bảo vệ **remote → local**.
- Mỗi message/event có **stable event ID** hoặc version.
- Trong cùng transaction, apply changes + mark event consumed.
- Nếu cùng event được replay, unique constraint ngăn apply lặp side effect.

Không đánh đồng **một change notification mới** với một **record snapshot mới**. Các nguồn có update/delete cần versioning/tombstones; nếu chỉ upsert các dòng hiện có, dữ liệu đã xóa từ server có thể còn mãi ở local.

### 5.7. Xử lý xung đột thay vì làm cho progress đẹp hơn

Nếu server trả `409 Conflict` hoặc revision cũ:

~~~text
Local: record R-101 revision 4, pending update op K7
Remote: record R-101 revision 5
Response: VERSION_CONFLICT
~~~

Không coi đó là `TemporaryFailure` retry vô hạn; cần **merge policy, user review, optimistic version compare hoặc re-fetch**. `DONE` không đúng khi có operation chưa được giải quyết.

### 5.8. Một lần nhấn hủy không xóa side effect đã commit

Nếu user hủy sau khi server đã nhận E07, app không thể “hủy quá khứ” bằng việc cancel WorkManager. Cần lựa chọn:

- Dừng những operation chưa bắt đầu.
- Đối chiếu những operation `IN_FLIGHT` chưa rõ.
- Nếu nghiệp vụ muốn hoàn tác remote, phát **compensating operation** có identity/version riêng khi được phép.
- Hiển thị `CANCEL_REQUESTED` hoặc `PARTIALLY_COMPLETED`, không khẳng định “mọi dữ liệu đã bị hủy”.

### 5.9. Checkpoint và outbox là hai trục tiến độ

Trong một ứng dụng có cả **import dữ liệu từ server** và **upload thay đổi offline**, nên tách:

~~~text
Import checkpoint:
  nextRemoteCursor, localCommittedCount, importSnapshot

Outbound outbox:
  operationsPending, operationsAcked, operationsConflicted

UI:
  "Đã tải về 7/12 mục"
  "Có 2 thay đổi đang chờ gửi"
~~~

Không dùng một thanh phần trăm chung **7/12** để khẳng định luôn cả import và upload đã hoàn thành.

## 6. Thiết kế schema trạng thái bền vững

### 6.1. Một bảng checkpoint riêng với khóa ổn định

Ví dụ SQL ở mức khái niệm:

~~~sql
CREATE TABLE job_checkpoints (
  job_id TEXT PRIMARY KEY,
  owner_scope TEXT NOT NULL,
  job_kind TEXT NOT NULL,
  snapshot_id TEXT NOT NULL,
  next_cursor TEXT NOT NULL,
  committed_count INTEGER NOT NULL,
  total_count INTEGER,
  status TEXT NOT NULL,
  checkpoint_version INTEGER NOT NULL DEFAULT 0,
  lease_owner TEXT,
  lease_expires_at INTEGER,
  updated_at INTEGER NOT NULL,
  CHECK (committed_count >= 0),
  CHECK (total_count IS NULL OR total_count >= 0)
);
~~~

**Đây là schema minh họa**, không áp dụng một-một cho mọi SQLite/Core Data/Room version. `committed_count <= total_count` chỉ là invariant khi tổng đã xác nhận bất biến và mỗi record ID được đếm một lần; nếu có `total_count=UNKNOWN` hoặc tập dữ liệu thay đổi, cần chính sách riêng.

### 6.2. Dữ liệu raw và checkpoint cùng ranh giới transaction

~~~sql
CREATE TABLE imported_records (
  owner_scope TEXT NOT NULL,
  record_id TEXT NOT NULL,
  snapshot_id TEXT NOT NULL,
  remote_version TEXT,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (owner_scope, record_id)
);
~~~

Một import job:

~~~text
begin transaction:
  assert checkpoint.jobId matches owner + snapshot + cursor
  insert/update imported_records with stable primary key
  compute distinct committed count for this job/snapshot
  move checkpoint to page.nextCursor
  increment checkpoint_version
commit transaction
~~~

Trong schema thực, có thể phải lưu **membership table per import job** để đếm đúng **12 record thuộc snapshot**, thay vì count toàn bộ `imported_records` của account. Nếu dữ liệu local còn nhiều snapshot/report khác, query `COUNT(*) WHERE owner=...` không chứng minh số record đã commit cho job hiện tại.

### 6.3. Version, lease và compare-and-swap

Nếu app có hai executors đồng thời, chúng có thể cùng đọc `C1`, cùng xử lý P2 rồi ghi hai lần. Unique upsert bảo vệ record, nhưng **hai bên có thể ghi checkpoint sai thứ tự** nếu một executor tiến tới C2 và executor cũ ghi trả về C1.

Một biện pháp là **optimistic compare-and-swap**:

~~~sql
UPDATE job_checkpoints
SET next_cursor = :nextCursor,
    committed_count = :newCount,
    checkpoint_version = checkpoint_version + 1
WHERE job_id = :jobId
  AND owner_scope = :ownerScope
  AND snapshot_id = :snapshotId
  AND next_cursor = :expectedCursor
  AND checkpoint_version = :expectedVersion;
~~~

Chỉ khi **affected rows = 1** mới được coi update checkpoint thành công. Nếu không, **rollback** data changes trong cùng transaction rồi re-read current checkpoint. Lease giúp giảm tranh chấp, còn CAS/fencing token bảo vệ khỏi executor cũ quay lại sau khi lease hết hạn.

### 6.4. Lease khác trạng thái RUNNING

~~~text
job.status = RUNNING
leaseOwner = "executor-1"
leaseExpiresAt = T
checkpointVersion = 9
~~~

Khi executor-1 chết, `status=RUNNING` còn trong DB nhưng lease hết hạn; executor-2 có thể claim lại qua transaction. Tuy nhiên **thời gian máy có thể sai lệch**, nên lease cần server/clock semantics rõ (monotonic trong process vs persistent wall clock), và không dùng lease làm bảo đảm duy nhất chống ghi cũ. Với local DB một process, có thể chỉ cần scheduler unique work và CAS đơn giản; thiết kế lease đa thiết bị phức tạp hơn phải có **fencing token ở nơi nhận side effect**.

### 6.5. Schema migration khi app cập nhật

App version mới có thể đổi:

- Cấu trúc checkpoint/cursor.
- Tên trạng thái và quy tắc `DONE`.
- Quy tắc upsert/identity.
- API remote pagination.
- Chính sách retry.

Lưu `schemaVersion/policyVersion` và viết migration có test. Nếu checkpoint cũ không thể dịch an toàn, đặt `NEEDS_RECONCILIATION`, lấy lại snapshot bằng stable IDs và không tự bỏ dữ liệu. **Không xóa bảng jobs trong migration chỉ để ứng dụng mở nhanh**, vì có thể mất những thay đổi offline chưa gửi.

### 6.6. Khi file system tham gia một workflow

Đối với ảnh/tệp lớn:

~~~text
1. Ghi content vào file tạm trong app-managed storage.
2. Hoàn thành write/flush theo durability requirements.
3. Atomic rename/move trong cùng file system nếu được hỗ trợ.
4. Trong DB transaction:
      ghi file reference + checksum + status=LOCAL_READY
      tạo outbox operation
5. Nếu process chết giữa bước 3/4:
      startup reconciler phát hiện orphan files/temp
      và xử lý an toàn theo retention policy.
~~~

**Rename file không tham gia transaction SQL** và `atomic rename` không tự bảo đảm flush xuống storage trong mọi tình huống. Nếu dữ liệu có rủi ro cao, cần thiết kế **fsync/atomic file protocol/platform data-protection** phù hợp; test điểm ngắt giữa file write/rename/DB commit và cơ chế dọn orphan.

### 6.7. Đừng lưu hàng megabyte trong WorkManager Data hoặc route args

Android WorkManager `Data` dành cho **các tham số nhỏ được serialize**, có giới hạn kích thước; đừng bỏ danh sách 10.000 item, ảnh, token bí mật, blob database hay nội dung nghiệp vụ dài vào input/output/progress `Data`. Lưu **jobId, recordId hoặc file reference** và mở nội dung từ repository có bảo vệ. Tương tự trên iOS, BGTask request identifier không phải kho chứa toàn bộ nội dung công việc.

## 7. Android WorkManager: lên lịch bền, checkpoint vẫn thuộc repository

### 7.1. Chọn WorkManager cho loại việc nào?

**WorkManager** là giải pháp được Android khuyến nghị cho nhiều tác vụ nền cần thực thi **bền vững và có thể trì hoãn**: đồng bộ nháp, tải một nhóm record, upload nội dung đã chuẩn bị, đồng bộ metadata khi mạng sẵn. Với công việc cần thực thi ngay trong foreground khi user đang chờ kết quả tức thời, nên đánh giá coroutine/lifecycle component phù hợp thay vì cứ đưa mọi thao tác vào Worker.

WorkManager lưu **specification/trạng thái công việc** trong cơ sở dữ liệu nội bộ và điều phối công việc qua các cơ chế hệ điều hành phù hợp; sau khi process chết có thể khởi chạy lại các công việc chưa hoàn tất khi đủ điều kiện. Tuy nhiên:

- Công việc có thể bị **stop/cancel/retry** và `doWork()` được gọi lại ở một lần thực thi khác.
- Không có bảo đảm nhiệm vụ **tiếp tục tại dòng code cuối cùng**.
- `setProgress` không thay một **checkpoint nghiệp vụ trong Room**.
- `Constraints` có thể thay đổi giữa lúc worker chạy, dẫn tới stop.
- Quy tắc sau **force-stop, reboot, app standby, Doze và background restrictions** phải được kiểm chứng theo thiết bị/OS/target SDK; không hứa luôn chạy được khi user chủ động chặn app.

### 7.2. Các trạng thái WorkInfo và business job khác nhau

WorkManager có các trạng thái công việc:

| `WorkInfo.State` | Ý nghĩa framework | Điều chưa kết luận được |
| --- | --- | --- |
| `ENQUEUED` | Chờ điều kiện/lịch thực thi hoặc retry. | Không nói job đã gửi hết dữ liệu. |
| `RUNNING` | Lần thực thi đang được scheduler chạy. | Không cho biết đã commit bao nhiêu record. |
| `SUCCEEDED` | Worker kết thúc bằng success theo logic đã viết. | Không tự chứng minh server ack nếu worker không kiểm tra. |
| `FAILED` | Worker báo failure hoặc không thể hoàn tất theo framework. | Không tự xác định user phải làm gì với conflict của dữ liệu. |
| `BLOCKED` | Phụ thuộc công việc trước trong chain chưa đáp ứng. | Không phải lỗi mạng hay thiếu quyền OS. |
| `CANCELLED` | Work bị hủy theo cơ chế framework. | Không rollback HTTP/file side effect đã hoàn tất. |

**Retry** thường khiến một work quay về trạng thái chờ trước khi được chạy lại; không xây UI chỉ bằng một enum `RETRYING` mà tưởng WorkManager luôn công bố trạng thái đó. App-level `RETRY_PENDING` cần được lưu trong repository khi nghiệp vụ cần.

### 7.3. Chọn unique work theo identity nghiệp vụ

Ví dụ enqueue một job nhập dữ liệu:

~~~kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueImport(
    workManager: WorkManager,
    ownerScope: String,
    jobId: String
) {
    val request = OneTimeWorkRequestBuilder<ImportWorker>()
        .setInputData(workDataOf("job_id" to jobId))
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .addTag("import_job")
        .build()

    workManager.enqueueUniqueWork(
        "import:$ownerScope:$jobId",
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

**Giá trị 30 giây chỉ để minh họa chính sách retry, không phải SLA.** Với `ExistingWorkPolicy.KEEP`, một unique work đang tồn tại và chưa hoàn tất có thể được giữ thay vì tạo executor thứ hai; **nó không thay thế transaction/unique constraint** để tránh cạnh tranh khi có các trigger khác. Khi thay logic cần xem `REPLACE/UPDATE/APPEND` theo API/version, hậu quả cancel/chain và dữ liệu nghiệp vụ; không thay `KEEP` bằng `REPLACE` một cách máy móc vì có thể dừng công việc đang xử lý.

Ở code thật, key `ownerScope` nên là định danh nội bộ đã kiểm soát, không chứa email/tên người dùng nhạy cảm để xuất hiện trong logs/debug. Một job chỉ được enqueue sau khi **dòng checkpoint đã được lưu bền**. Cần kế hoạch **repair enqueue** nếu app chết giữa commit checkpoint và enqueue work.

### 7.4. Đọc lại checkpoint mỗi lần chạy

~~~text
WorkManager invokes ImportWorker(jobId)
    |
    v
Repository.loadCheckpoint(jobId)
    |
    +-- Missing/invalid owner -> stop safely / failure classified
    +-- DONE -> no-op success
    +-- WAITING_FOR_AUTH -> avoid unauthorized retry loop
    +-- C1,4/12 -> fetch page P2
    +-- C2,7/12 -> fetch page P3
    |
    v
commit page in one DB transaction
    |
    v
setProgress for live observer (optional)
    |
    v
next page / terminal
~~~

Không tin `inputData` chứa `committedCount=7` của thời điểm enqueue trước đây. **InputData là tham số job**, có thể cũ khi app đã commit thêm dữ liệu. Chỉ dùng `jobId` để đọc checkpoint cập nhật từ repository.

### 7.5. WorkManager Progress là tín hiệu live, không phải ledger

Trong `CoroutineWorker`, có thể dùng:

~~~kotlin
setProgress(
    workDataOf(
        "committed_count" to checkpoint.committedCount,
        "total_count" to checkpoint.totalCount
    )
)
~~~

Progress này được WorkManager lưu để observer có thể thấy trong lúc job đang chạy, nhưng **không nên dùng làm nguồn sự thật bền vững sau terminal state/process death qua nhiều phiên job**. Khi work kết thúc, thông tin progress của WorkManager có vòng đời/định nghĩa riêng; dữ liệu nghiệp vụ 7/12 cần nằm ở Room. **Đừng viết `setProgress(7)` trước khi commit page và nói UI đã lưu 7 mục.**

### 7.6. Constraints và trạng thái chờ mạng

Với `NetworkType.CONNECTED`, scheduler có thể trì hoãn worker đến khi điều kiện mạng được đáp ứng. **Connected không bảo đảm backend reachable**, credential hợp lệ hoặc kết quả HTTP sẽ thành công. Khi mạng bị mất giữa request:

- SDK/network call trả lỗi, timeout hoặc worker được stop.
- Logic phải dừng/retry đúng trạng thái và giữ checkpoint đã commit.
- UI có thể báo “chờ mạng/điều kiện” dựa trên checkpoint và WorkInfo thực.
- Không reset `nextCursor` về `START` chỉ vì kết nối bị ngắt.

### 7.7. Một job có thể có nhiều work attempts

~~~text
jobId = IMPORT-A-01
attempt 1: P1 committed -> process death
attempt 2: P2 committed -> lost network
attempt 3: resume P3 -> DONE
~~~

Đây là **ví dụ trình tự độc lập**, không phải khẳng định WorkManager luôn thực thi đúng ba lần. Cần phân biệt `jobId` bền với `runAttemptCount` của framework. **Không dùng attempt count như record index**; lần retry thứ ba không có nghĩa cần lấy trang thứ ba.

### 7.8. Khi WorkManager stop

`CoroutineWorker` dựa vào coroutine cancellation và trạng thái stop của framework. Trong code:

- Hợp tác với cancellation trong API suspend/loops.
- **Không nuốt `CancellationException`** trong `catch (Exception)` rồi tiếp tục ghi DB/HTTP như không có gì.
- Thêm điểm kiểm tra cancellation giữa các trang/batch.
- Chỉ thực hiện transaction ngắn khi đã chuẩn bị dữ liệu.
- Không mở transaction DB trong lúc đợi network.
- Không cố báo `Result.success` sau khi worker đã bị stop và bỏ qua policy framework.

Nếu process chết đột ngột, `finally` **không được đảm bảo chạy** để lưu checkpoint. Do đó mọi checkpoint quan trọng phải được commit **trong đường xử lý bình thường theo batch**, không đặt duy nhất ở `finally`.

### 7.9. Khác nhau giữa cancel và retry

Khi user nhấn **Hủy đồng bộ**, đó là **ý định nghiệp vụ**:

~~~text
1. Store CANCEL_REQUESTED in repository for correct owner/job.
2. Ask WorkManager to cancel unique work/job as appropriate.
3. Executor stops starting new side effects.
4. In-flight remote operation may need reconciliation.
5. Mark CANCELLED only after cleanup/decision conditions.
~~~

Không gọi `cancelWorkById` rồi đánh dấu mọi file/upload đã rollback. WorkManager cancel không thể hoàn tác một HTTP POST server đã commit.

## 8. Android Room: transaction nhập trang và checkpoint

### 8.1. Hai bảng có identity rõ

Ví dụ Kotlin Room ở mức kiến trúc:

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "import_jobs")
data class ImportJobEntity(
    @PrimaryKey val jobId: String,
    val ownerScope: String,
    val snapshotId: String,
    val nextCursor: String,
    val committedCount: Int,
    val totalCount: Int?,
    val status: String,
    val checkpointVersion: Long
)

@Entity(
    tableName = "import_items",
    primaryKeys = ["jobId", "itemId"]
)
data class ImportItemEntity(
    val jobId: String,
    val itemId: String,
    val remoteVersion: String,
    val payloadJson: String
)
~~~

`jobId` phải được gắn bất biến với owner; **nếu jobId không globally unique thì primary key cần gồm ownerScope** hoặc composite key phù hợp. Ví dụ dùng `jobId` là UUID duy nhất toàn hệ thống, còn `ownerScope` được kiểm tra trước khi ghi để tránh cross-account. Đối với production, có thể thêm `snapshotId` vào bảng membership nếu một job bao nhiều snapshots.

### 8.2. DAO: đọc checkpoint, upsert và CAS

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface ImportDao {
    @Query("SELECT * FROM import_jobs WHERE jobId = :jobId")
    suspend fun findJob(jobId: String): ImportJobEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertItem(item: ImportItemEntity)

    @Query("SELECT COUNT(*) FROM import_items WHERE jobId = :jobId")
    suspend fun countItems(jobId: String): Int

    @Query("""
        UPDATE import_jobs
        SET nextCursor = :nextCursor,
            committedCount = :newCount,
            status = :nextStatus,
            checkpointVersion = checkpointVersion + 1
        WHERE jobId = :jobId
          AND ownerScope = :ownerScope
          AND snapshotId = :snapshotId
          AND nextCursor = :expectedCursor
          AND checkpointVersion = :expectedVersion
    """)
    suspend fun advanceIfCurrent(
        jobId: String,
        ownerScope: String,
        snapshotId: String,
        expectedCursor: String,
        expectedVersion: Long,
        nextCursor: String,
        newCount: Int,
        nextStatus: String
    ): Int
}
~~~

**Lưu ý:** `OnConflictStrategy.REPLACE` là lựa chọn đơn giản cho fixture chỉ có snapshot ổn định và record ID không xung đột. Trong production, `REPLACE` có thể ghi đè nội dung/version không đúng hoặc ảnh hưởng quan hệ khóa ngoại; cần **upsert có điều kiện theo version** và conflict handling rõ thay vì thay mới mọi bản ghi. Schema Room có thể khác theo project, đặc biệt nếu cần multitenant key.

### 8.3. Repository áp transaction

~~~kotlin
import androidx.room.withTransaction

data class RemotePage(
    val snapshotId: String,
    val requestedCursor: String,
    val nextCursor: String,
    val items: List<ImportItemEntity>
)

class ImportRepository(
    private val db: AppDatabase,
    private val dao: ImportDao
) {
    suspend fun commitPage(
        jobId: String,
        ownerScope: String,
        page: RemotePage
    ): ImportJobEntity = db.withTransaction {
        val before = requireNotNull(dao.findJob(jobId))
        require(before.ownerScope == ownerScope)
        require(before.snapshotId == page.snapshotId)
        require(before.nextCursor == page.requestedCursor)
        require(before.status != "DONE")

        // Check item IDs/snapshot and version policy before transaction
        // in production; this loop is deliberately minimal.
        for (item in page.items) {
            require(item.jobId == jobId)
            dao.upsertItem(item)
        }

        val committed = dao.countItems(jobId)
        val status = if (page.nextCursor == "END")
            "DONE" else "RUNNING"

        val affected = dao.advanceIfCurrent(
            jobId = jobId,
            ownerScope = ownerScope,
            snapshotId = before.snapshotId,
            expectedCursor = before.nextCursor,
            expectedVersion = before.checkpointVersion,
            nextCursor = page.nextCursor,
            newCount = committed,
            nextStatus = status
        )
        check(affected == 1) { "STALE_CHECKPOINT" }
        requireNotNull(dao.findJob(jobId))
    }
}
~~~

**`AppDatabase` là RoomDatabase của dự án, chưa được định nghĩa trong snippet**; `RemotePage` là DTO đã được adapter validate. Đoạn code minh họa **transaction dữ liệu + checkpoint**, không chứa fetch HTTP trong transaction. Nếu `check(affected==1)` thất bại, Room rollback cả các upsert trước đó, chống executor cũ ghi cursor sai. Trong production cần:

- Đảm bảo `nextCursor` hợp lệ, không tạo vòng cursor vô hạn.
- Validate mọi item ID, version, payload, owner và snapshot trước commit.
- Chỉ coi `DONE` khi **tất cả điều kiện hoàn tất của nghiệp vụ** đã đạt.
- Tính count đúng các item thuộc **job/snapshot**, không phải mọi record trong database.
- Thêm trạng thái `WAITING_FOR_AUTH/NEEDS_RECONCILIATION` ngoài các chuỗi tối giản.

### 8.4. Điều gì xảy ra khi chết giữa Room transaction?

Nếu process bị kết thúc sau khi `upsertItem(E06)` nhưng trước `advanceIfCurrent`/transaction commit:

~~~text
Before: P1 committed, C1,4/12
Crash: Room transaction rolled back
After restart: C1,4/12
Next: replay P2 using C1, then commit E05–E07 + C2,7/12
~~~

Không được kết luận “E05/E06 chắc đã lưu” từ log DAO trước crash. Chỉ đọc **database đã recovery** mới là bằng chứng durable.

### 8.5. Đếm số mục không được phồng sau replay

Với unique `(jobId,itemId)`:

~~~text
P1 inserts E01–E04 -> count 4
P2 inserts E05–E07 -> count 7
Replay P2 with same item IDs after forced retry:
  upsert existing E05–E07 -> count still 7
P3 inserts E08–E12 -> count 12
~~~

Trong giao dịch bình thường, worker đã ở C2 nên không fetch lại P2; replay được dùng trong **fault-injection test** hoặc sau khi phục hồi từ một trạng thái khác. Không “tăng +3” chỉ vì cùng P2 được xử lý thêm một lần.

### 8.6. Total count có thể thay đổi

Nếu server trả `totalCount=12` ở đầu snapshot, kiểm tra `snapshotId` không đổi. Nếu server trả P3 với một snapshot ID mới hoặc cursor hết hạn, **không làm như thể tiếp tục cùng bộ 12 item**, phải chuyển `NEEDS_RECONCILIATION` và dùng stable identity/versioning để khởi tạo một snapshot mới đúng chính sách.

### 8.7. Test transaction ngay tại ranh giới lỗi

Một test dùng Room in-memory kiểm tra logic rollback khi DAO ném lỗi, nhưng **in-memory Room không chứng minh persistence qua process death**. Muốn test recovery:

1. Dùng database file thật trong instrumentation test/sandbox.
2. Commit P1 rồi mở lại DB qua process/test phase phù hợp, assert C1/4.
3. Inject error giữa thao tác upsert P2 và cập nhật checkpoint trong transaction.
4. Mở DB lại và assert P2 không commit một phần; cursor vẫn C1.
5. Cho worker/repository chạy lại P2, assert C2/7 và chỉ có E01–E07 duy nhất.
6. Replay P2, assert không có duplicate.

**Đừng dùng `kill -9` tùy tiện trong unit test rồi tưởng mọi callback OS/work recovery đã được chứng minh.** Fault injection ở transaction, process restart và device scheduling là **ba tầng test khác nhau**.

## 9. Android CoroutineWorker: resume từ checkpoint đã commit

### 9.1. Giao diện repository và remote API

Để worker không gắn chặt Room/Retrofit:

~~~kotlin
interface ImportCheckpointStore {
    suspend fun get(jobId: String): ImportJobEntity?
    suspend fun commit(
        jobId: String,
        ownerScope: String,
        page: RemotePage
    ): ImportJobEntity
    suspend fun markAuthRequired(jobId: String)
    suspend fun markPermanentFailure(jobId: String, message: String)
}

interface ImportApi {
    suspend fun fetchPage(
        snapshotId: String,
        cursor: String,
        ownerScope: String
    ): RemotePage
}
~~~

**Đây là một phần của ví dụ kiến trúc**, không khẳng định `AppDatabase`/HTTP endpoint có sẵn. Contract remote phải bảo đảm cursor, snapshot và stable item IDs; credential lấy từ session có quyền hợp lệ cho `ownerScope`, không sử dụng bừa token của người dùng vừa đăng nhập.

### 9.2. Worker minh họa

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import java.io.IOException

class ImportWorker(
    context: Context,
    params: WorkerParameters,
    private val store: ImportCheckpointStore,
    private val api: ImportApi
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val jobId = inputData.getString("job_id")
            ?: return Result.failure()
        val initial = store.get(jobId) ?: return Result.failure()

        // Auth/owner validation thuộc gateway thực.
        if (initial.status == "DONE") return Result.success()
        if (initial.status == "WAITING_FOR_AUTH") return Result.success()

        return try {
            while (true) {
                currentCoroutineContext().ensureActive()
                val cp = store.get(jobId) ?: return Result.failure()

                if (cp.status == "DONE") return Result.success()
                if (cp.status == "WAITING_FOR_AUTH") {
                    // Business state đã chờ user; tránh retry-loop.
                    return Result.success()
                }
                if (cp.nextCursor == "END") {
                    // Production: verify completion contract here.
                    return Result.success()
                }

                val page = api.fetchPage(
                    cp.snapshotId, cp.nextCursor, cp.ownerScope
                )
                currentCoroutineContext().ensureActive()
                val committed = store.commit(
                    jobId, cp.ownerScope, page
                )
                setProgress(
                    workDataOf(
                        "committed_count" to committed.committedCount,
                        "total_count" to (committed.totalCount ?: -1)
                    )
                )
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (transient: IOException) {
            Result.retry()
        } catch (permanent: IllegalArgumentException) {
            store.markPermanentFailure(jobId, "INVALID_INPUT")
            Result.failure()
        }
    }
}
~~~

**Quan trọng về injection:** WorkManager default WorkerFactory **không tự biết** cách tạo `ImportWorker` có hai dependency `store`/`api` ngoài `Context, WorkerParameters`. Code phải được kết nối qua **custom WorkerFactory/Hilt assisted injection** và WorkManager configuration phù hợp. Đây là khung giáo dục của `doWork`, chưa là class có thể instantiate độc lập.

**Quan trọng về lỗi:** `IllegalArgumentException` không phải cách phân loại toàn bộ lỗi API/409/401. Trong sản phẩm thật, dùng **typed exceptions/domain results** cho `AuthRequired`, `CursorExpired`, `Conflict`, `Retryable`, `Cancelled`, `Permanent`; `IOException` có thể là mạng tạm nhưng cũng cần retry budget/deadline. **Không bắt mọi `Exception` rồi trả `Result.retry()`**, vì sẽ biến lỗi code hoặc thiếu quyền thành vòng lặp nền.

### 9.3. Công việc phải kiểm tra lease/cancel trong production

Vòng `while` trên giả định checkpoint tiến từ START → C1 → C2 → END. Với nguồn thật:

- Nếu server trả **cùng cursor** lặp vô hạn, phải chặn `NO_PROGRESS`.
- Nếu snapshot thay đổi, trả `NEEDS_RECONCILIATION`.
- Nếu user đã yêu cầu hủy, không fetch trang mới.
- Nếu owner/session không còn hợp lệ, dừng và đánh dấu chờ auth.
- Nếu app có nhiều executors, cần CAS/lease để không ghi lùi state.
- Nếu job rất dài, phải tính **deadline/OS worker lifetime**; scheduler có thể stop.

### 9.4. Đọc checkpoint UI, không chỉ WorkInfo

Một UI có thể kết hợp:

~~~text
Flow<ImportJobEntity> (Room):
  authoritative committedCount, cursor, business status

Flow<WorkInfo> (WorkManager):
  scheduler running/enqueued/blocked/cancelled

ViewModel:
  if business DONE -> "Hoàn tất 12/12"
  else if WAITING_FOR_AUTH -> "Cần đăng nhập lại"
  else if no network -> "Chờ mạng, đã lưu 7/12"
  else if WorkInfo RUNNING -> "Đang tiếp tục từ 7/12"
  else -> "Đang chờ tiếp tục, đã lưu 7/12"
~~~

Nếu WorkManager đã terminal `SUCCEEDED` nhưng business checkpoint chưa `DONE` vì worker cố tình dừng khi thiếu quyền, UI phải hiển thị **“Cần đăng nhập lại”**, không nói “đã hoàn tất”. Sau khi user đăng nhập lại, **tạo lịch thực thi mới có chủ ý** theo state bền.

### 9.5. Repair scheduling sau process death

Có một cửa sổ:

~~~text
T0: User tạo ImportJob PENDING trong Room.
T1: Process chết trước enqueueUniqueWork().
T2: Không có WorkManager request cho job dù checkpoint đã tồn tại.
~~~

Giải pháp: ở startup/resume hoặc trigger sync được phép, chạy một **scheduler reconciliation**:

1. Query các job `PENDING/RETRY_PENDING` đủ điều kiện từ DB.
2. Đối chiếu unique work đang chờ/chạy (không tạo nhiều executor).
3. Enqueue hoặc repair lịch theo identity `ownerScope + jobId`.
4. Không chạy lại `DONE/CANCELLED` hoặc job đang `WAITING_FOR_AUTH`.
5. Bảo đảm `enqueue` lặp an toàn và không upload trùng.

**Đây không phải lịch chạy foreground vô hạn khi app đang đóng.** Nó là bước sửa nhất quán khi ứng dụng được OS hoặc người dùng chạy lại.

### 9.6. Foreground work và giới hạn thời lượng

Một tác vụ dài/quan trọng do user bắt đầu có thể cần **foreground execution/long-running workers** theo hướng dẫn Android phù hợp phiên bản, foreground service type và notification/permission khi áp dụng. Từ các Android OS/target versions mới, hạn chế foreground service/quota có thể thay đổi. Không dùng WorkManager như một cách bỏ qua chính sách background/FGS.

Với đồng bộ hàng nghìn mục, ưu tiên **chia nhỏ công việc có checkpoint** để tận dụng các lượt chạy hợp lệ, thay vì mong một worker dài hàng giờ luôn sống đến hết.

### 9.7. Khi nào dùng PeriodicWorkRequest?

Periodic Work phù hợp **đồng bộ định kỳ best-effort**, không phải một job “có 12 mục và cần tiếp tục tới DONE” chỉ bằng số lần định kỳ. Một periodic trigger có thể:

~~~text
Periodic sync wakes -> inspect durable pending jobs
  -> import a bounded chunk
  -> update checkpoints
  -> stop when scheduler requests
  -> future run resumes
~~~

Nhưng một job cần làm tiếp qua nhiều attempt thường có **unique one-time work/re-enqueue hoặc điều phối rõ**, kèm checkpoint. Periodic scheduling có minimum intervals/flex/OS policies theo thư viện; không hứa gọi mỗi phút.

### 9.8. Không nhầm constraints với quyền truy cập dữ liệu

Một worker có `NetworkType.CONNECTED` vẫn có thể nhận `401`, hết token, user logout, backend 403 hoặc record revision conflict. Hành động đúng:

- `401/auth expired`: `WAITING_FOR_AUTH`, cần refresh được phép hoặc user login; không retry 401 vô tận.
- `403`: không được phép; dừng hoặc `FAILED_PERMANENT` theo contract.
- `409`: `NEEDS_RECONCILIATION`.
- `429/503/timeout`: retry có giới hạn/Retry-After khi contract hỗ trợ.
- `No network`: chờ constraints hoặc retry phù hợp.

Không dùng `Result.retry()` để che mọi exception, vì sẽ khiến UI mãi “đang xử lý” và có thể lộ dữ liệu sai account sau login.

## 10. iOS: BGTaskScheduler là cơ chế kích hoạt, không phải kho checkpoint

### 10.1. iOS không có bản sao một-một của WorkManager

Trên iOS/iPadOS, **BGTaskScheduler** hỗ trợ lên lịch một số công việc nền hệ thống quyết định thực thi. Các loại thường gặp:

| API / cách thực thi | Phù hợp | Không được hứa |
| --- | --- | --- |
| **BGAppRefreshTask** | Công việc cập nhật nhẹ, ngắn, hệ thống có thể chọn thời điểm. | Chạy mỗi N phút chính xác hoặc hoàn tất workflow dài. |
| **BGProcessingTask** | Công việc xử lý có thể cần thời gian dài hơn, theo điều kiện như mạng/nguồn điện và hệ thống. | Không có giới hạn thời gian, chạy ngay, hoặc không bị expiration. |
| **Background URLSession** | Truyền tệp/upload/download do hệ thống quản lý khi app không foreground, trong phạm vi API hỗ trợ. | Bất kỳ HTTP call kiểu data task cũng tiếp tục sau kill; không tự đảm bảo server-side exactly once. |
| **Foreground Task/async workflow** | Khi người dùng đang mở app. | Tiếp tục vô hạn khi app bị suspend/terminated. |
| **UIApplication background task assertion** | Xin khoảng thời gian hữu hạn để hoàn tất công đoạn đang tiến hành khi app chuyển nền. | Thay cho BGTaskScheduler hoặc cơ chế khởi chạy lịch dài hạn. |

Khác biệt quan trọng: **BGTaskScheduler quyết định lúc nào có thể chạy**, còn **Core Data/SQLite/SwiftData** hoặc storage bền do app thiết kế lưu được `nextCursor, committedCount, owner, outbox`. Khi hệ điều hành kết thúc process, những biến chỉ nằm trong `Task`, `ObservableObject` hoặc `@State` không sống sót.

### 10.2. BGProcessingTask cần định danh và cấu hình

Một ví dụ đăng ký trong app lifecycle thích hợp (thường lúc launch, trước khi kết thúc bước khởi tạo):

~~~swift
import BackgroundTasks

let importTaskIdentifier = "com.example.fieldnotes.import"

func registerBackgroundImport(
    handler: @escaping (BGProcessingTask) -> Void
) -> Bool {
    BGTaskScheduler.shared.register(
        forTaskWithIdentifier: importTaskIdentifier,
        using: nil
    ) { task in
        guard let processing = task as? BGProcessingTask else {
            task.setTaskCompleted(success: false)
            return
        }
        handler(processing)
    }
}
~~~

**Đây là đoạn lắp ghép minh họa**, cần cấu hình **`BGTaskSchedulerPermittedIdentifiers`**, capabilities/**`UIBackgroundModes`** phù hợp loại task, lifecycle/scene delegate đúng và deployment target hỗ trợ BGTaskScheduler. Cần kiểm tra kết quả đăng ký, tránh đăng ký trùng và xử lý lỗi submission. Identifier ở trên là ví dụ, không phải ID được hệ thống cấp sẵn.

### 10.3. Đăng ký không đồng nghĩa đã lên lịch

Một `BGProcessingTaskRequest`:

~~~swift
import BackgroundTasks
import Foundation

func scheduleBackgroundImport() throws {
    let request = BGProcessingTaskRequest(
        identifier: importTaskIdentifier
    )
    request.requiresNetworkConnectivity = true
    request.requiresExternalPower = false
    request.earliestBeginDate = Date(
        timeIntervalSinceNow: 30 * 60
    )
    try BGTaskScheduler.shared.submit(request)
}
~~~

`earliestBeginDate` là **mốc sớm nhất có thể được xem xét**, không phải lịch chắc chắn chạy sau 30 phút. `requiresNetworkConnectivity` cũng **không bảo đảm backend sẵn sàng hoặc auth hợp lệ**. Khi app bị user force-quit, background relaunch có thể bị hạn chế; hành vi còn tùy API/OS và trạng thái app. **Không hứa app sẽ tiếp tục công việc trước khi người dùng mở lại.**

### 10.4. Expiration handler phải là đường dừng hợp tác

Khi OS cho BGProcessingTask chạy, ứng dụng phải:

1. Tạo/co-ordinate một **bounded unit of work**.
2. Thiết lập `expirationHandler` để hủy/tín hiệu dừng những thao tác đang diễn ra.
3. Đọc checkpoint từ storage, không dùng bộ đếm từ lần chạy trước.
4. Commit từng batch có thể khôi phục.
5. Gọi `setTaskCompleted(success:)` đúng một lần khi lượt nền kết thúc theo protocol, kể cả khi không thể hoàn tất toàn bộ business job.
6. Lên lịch lượt phù hợp tiếp theo khi còn việc và OS/điều khoản cho phép.

**Không đặt duy nhất việc ghi checkpoint trong expirationHandler**. Hệ điều hành có thể kill process đột ngột mà không cho handler chạy; commit cần diễn ra sau mỗi batch bình thường.

### 10.5. Ví dụ xử lý callback và cancellation

~~~swift
import BackgroundTasks
import Foundation

protocol ImportChunkRunner {
    // Trả true nếu lượt xử lý bounded đã hoàn tất đúng protocol;
    // toàn bộ business job có thể vẫn PENDING sau một chunk.
    func runBoundedChunk() async -> Bool
}

func handleProcessingTask(
    _ bgTask: BGProcessingTask,
    runner: ImportChunkRunner
) {
    let operation = Task {
        let successfulChunk = await runner.runBoundedChunk()
        bgTask.setTaskCompleted(success: successfulChunk)
    }
    bgTask.expirationHandler = {
        operation.cancel()
    }
}
~~~

**Đây là khung điều khiển**, không phải production-ready actor isolation. Trong ứng dụng thật, cần:

- Thiết lập expiration handler theo contract OS trước khi bắt đầu work, tránh race nếu expiration tới rất sớm.
- Đảm bảo task **hợp tác với `Task.isCancelled/Task.checkCancellation()`** giữa các trang.
- Khi cancellation/expiration xảy ra, trả `successfulChunk=false` hoặc state phù hợp, không báo success khi data chưa commit.
- Đảm bảo `setTaskCompleted` **chỉ một lần**, không gọi đồng thời từ cả expirationHandler và coroutine.
- Đưa tương tác với BGTaskScheduler/UIApplication/Swift Concurrency về actor/queue phù hợp với SDK và compiler đang dùng.
- Nếu task bị process kill trước callback, checkpoint đã commit vẫn là nguồn dữ liệu khôi phục.

**`Task.cancel()` chỉ đánh dấu cancellation**; các lời gọi native/HTTP/DB không hợp tác có thể tiếp tục. Bất kỳ callback đến muộn nào vẫn phải qua kiểm tra owner/snapshot/generation trước khi ghi.

### 10.6. Khi task chỉ xử lý được một chunk

~~~text
Background launch #1: checkpoint START -> commit P1, C1,4/12
OS may expire task.
Background launch #2: read C1 -> commit P2, C2,7/12
App is suspended/terminated.
Foreground launch: read C2 -> commit P3, END,12/12
~~~

Đây là **một chuỗi kết quả có thể xảy ra** nếu OS có những lượt gọi thích hợp hoặc người dùng mở app lại, không phải lịch đảm bảo ba lần khởi chạy. Cả khi không có lượt nền thứ hai, ứng dụng vẫn phải **giữ 4/12 bền vững** để tiếp tục khi có cơ hội.

### 10.7. Có cần cập nhật UI progress từ background callback?

BGTask không phải màn hình UI. Khi người dùng mở app, UI có thể:

- Query Core Data/SQLite/SwiftData tìm `ImportJob`.
- Hiển thị **đã lưu 7/12, đang chờ đồng bộ** theo checkpoint.
- Quan sát thay đổi database qua repository nếu app đang foreground.
- Hiển thị **lần đồng bộ cuối** và phần còn thiếu.

Đừng ghi `@State var percent=58` ở một SwiftUI view rồi mong nó tồn tại sau process death. Nếu hiển thị notification cần theo OS permission/policy và trạng thái đã commit; notification cũng **không thay checkpoint**.

### 10.8. BGAppRefreshTask và BGProcessingTask không nên hoán đổi máy móc

Một job refresh nhẹ có thể phù hợp `BGAppRefreshTask` với thời lượng/budget khác; xử lý nặng hoặc cần mạng lâu hơn có thể cần `BGProcessingTask` khi OS cho phép. **Không cố đặt BGProcessing cho mọi thao tác UI**, và không mong hai loại task có cùng thời lượng, điều kiện hay tần suất. Đọc hướng dẫn Apple/Info.plist/capabilities tương ứng trước release.

## 11. iOS: lưu checkpoint trong Core Data/SQLite và tiếp tục từ cursor

### 11.1. Domain model không phụ thuộc UI

Ví dụ Swift:

~~~swift
import Foundation

enum ImportStatus: String, Codable {
    case pending
    case running
    case waitingForNetwork
    case waitingForAuth
    case retryPending
    case needsReconciliation
    case failedPermanent
    case cancelRequested
    case cancelled
    case done
}

struct PersistedImportJob: Codable {
    let jobID: UUID
    let ownerScope: String
    let snapshotID: String
    var nextCursor: String
    var committedCount: Int
    var totalCount: Int?
    var status: ImportStatus
    var checkpointVersion: Int64
    var updatedAt: Date
}
~~~

**`Codable` không tự biến một struct thành dữ liệu bền.** Nó chỉ cung cấp khả năng encode/decode; phải dùng Core Data/SQLite/SwiftData/file protocol để ghi transaction và kiểm tra kết quả. Không lưu JSON vào `UserDefaults` làm transaction store cho các batch phức tạp hoặc secret dữ liệu nhạy cảm.

### 11.2. Giao diện durable store có transaction

~~~swift
protocol ImportCheckpointStore {
    func load(jobID: UUID) async throws -> PersistedImportJob?

    func commitPage(
        jobID: UUID,
        expectedCursor: String,
        expectedVersion: Int64,
        snapshotID: String,
        records: [ImportedRecord],
        nextCursor: String
    ) async throws -> PersistedImportJob
}

struct ImportedRecord {
    let recordID: String
    let remoteVersion: String
    let payload: Data
}
~~~

`commitPage` cần thực hiện **trong cùng database transaction**:

~~~text
1. load job by jobID
2. validate owner, snapshot, expectedCursor, expectedVersion
3. upsert records by stable unique identity
4. recompute committedCount for this job
5. write nextCursor and checkpointVersion+1
6. commit transaction or rollback all
7. return checkpoint just committed
~~~

Nếu dùng Core Data:

- Context riêng đúng queue cho background processing.
- Fetch/upsert với unique constraints/merge policy phù hợp.
- Save/commit theo protocol của persistent store trước khi báo progress.
- Đừng dùng `NSManagedObject` từ background context trực tiếp trong main actor.
- Kiểm tra lỗi `context.save()`; không cập nhật UI “7/12 đã lưu” nếu save thất bại.

Nếu dùng SQLite trực tiếp, dùng transaction SQL và CAS `WHERE checkpointVersion=:expected`. SwiftData có API và cách cấu hình actor/context thay đổi theo deployment target; phải xác minh **khả năng transactional update** cho dữ liệu và checkpoint trước khi coi `ModelContext.save()` ở hai đoạn code riêng là nguyên tử.

### 11.3. Runner xử lý từng trang

~~~swift
protocol ImportPageAPI {
    func fetchPage(
        snapshotID: String,
        cursor: String,
        ownerScope: String
    ) async throws -> (records: [ImportedRecord], nextCursor: String)
}

struct ImportJobRunner {
    let store: ImportCheckpointStore
    let api: ImportPageAPI
    let maxPagesPerRun: Int

    func run(jobID: UUID) async throws -> Bool {
        for _ in 0..<maxPagesPerRun {
            try Task.checkCancellation()
            guard let checkpoint = try await store.load(jobID: jobID)
                else { return false }
            if checkpoint.status == .done { return true }
            if checkpoint.status == .waitingForAuth ||
               checkpoint.status == .cancelRequested {
                return false
            }

            let page = try await api.fetchPage(
                snapshotID: checkpoint.snapshotID,
                cursor: checkpoint.nextCursor,
                ownerScope: checkpoint.ownerScope
            )
            try Task.checkCancellation()
            let updated = try await store.commitPage(
                jobID: checkpoint.jobID,
                expectedCursor: checkpoint.nextCursor,
                expectedVersion: checkpoint.checkpointVersion,
                snapshotID: checkpoint.snapshotID,
                records: page.records,
                nextCursor: page.nextCursor
            )
            if updated.status == .done { return true }
        }
        return false
    }
}
~~~

**Giới hạn của ví dụ:** đây là khung async ở tầng domain, chưa có triển khai `store/api` và không tự biết `END` là done; `commitPage` phải xác minh trang cuối, snapshot và business completion. Return `false` ở đây có nghĩa **toàn job chưa hoàn tất (hoặc không thể chạy tiếp)**, không tự được dùng trực tiếp làm `BGTask.setTaskCompleted(success:false)` trong mọi trường hợp. **Một BGTask có thể hoàn thành lượt xử lý bounded thành công dù business job còn trang sau**; tầng điều phối phải phân biệt `chunkComplete` và `businessDone`.

### 11.4. Không tạo transaction xuyên network

Sai:

~~~text
BEGIN SQLITE TRANSACTION
await network.fetchPage()  // có thể treo nhiều giây/phút
write rows
COMMIT
~~~

Đúng:

~~~text
await network.fetchPage()  // outside DB transaction
validate response
check cancellation/generation
BEGIN TRANSACTION
validate checkpoint still matches expected cursor/version
upsert page + update cursor/count
COMMIT
~~~

Tránh giữ lock database trong lúc đợi mạng, và khi bị kill ngay giữa request thì DB vẫn có checkpoint cũ sạch.

### 11.5. Lỗi network, authentication và cursor expiry

Trong runner thật, lỗi được phân loại:

- `offline/timeout`: giữ checkpoint hiện tại; chuyển chờ mạng/retry theo scheduler budget.
- `401/token expired`: chỉ refresh bằng kênh auth được phép; nếu không, `WAITING_FOR_AUTH`, đừng retry vô tận.
- `403`: không có quyền; dừng/giải thích theo policy.
- `409/version conflict`: `NEEDS_RECONCILIATION`, không lén bỏ qua record.
- `cursor expired`: khởi tạo snapshot mới hoặc rebase theo stable IDs, có transaction.
- `server returned same cursor`: chặn loop nếu không có logic phân trang hợp lệ.
- `cancelled/expiration`: dừng việc mới, giữ checkpoint sau commit cuối.

Không biến mọi exception thành “tiếp tục từ đầu” hoặc `status=done`; làm thế vừa che mất dữ liệu vừa gây request storm.

### 11.6. File protection và dữ liệu khi thiết bị khóa

Trên iOS, **Data Protection/file protection** có thể khiến một số tệp hoặc database không đọc được trong trạng thái thiết bị khóa, tùy cấu hình và thời điểm sau reboot. Nếu job background cần truy cập dữ liệu nhạy cảm:

1. Chọn protection class theo threat model và nhu cầu background thực tế.
2. Không tự hạ bảo vệ dữ liệu để task được chạy lúc khóa máy nếu không có mục đích/cấp phép thích hợp.
3. Xử lý `PROTECTED_DATA_UNAVAILABLE` như một trạng thái điều kiện, không coi dữ liệu bị xóa.
4. Không mở/giải mã secret cho account đã logout.
5. Kiểm thử thực tế khi máy khóa/mới khởi động lại, không chỉ simulator unlocked.

### 11.7. Nhiều scene/actor cùng một job

Hai scene có thể cùng yêu cầu sync khi mở một báo cáo. Trạng thái công việc thuộc **repository**, không thuộc một view riêng; dùng unique job identity, serialization/actor cho logic in-process và **database CAS** làm rào chắn cuối cùng. Swift actor bảo vệ tính đồng thời **trong một process**, nhưng không bảo vệ trước **process death và restart** nếu không có durable checkpoint.

### 11.8. Khôi phục khi user tự mở app

Khi app foreground:

~~~text
Application starts
  -> open persistent storage / migration
  -> read pending jobs for active account
  -> detect stale RUNNING attempts, expired leases
  -> map WAITING_FOR_AUTH / PENDING / DONE into UI
  -> resume foreground work when user requests/OS permits
  -> schedule eligible background requests as policy allows
~~~

Không tự chạy background network cho tất cả accounts đã từng dùng app. **Chọn đúng owner hiện tại, quyền riêng tư và mục đích**. Nếu device có nhiều user accounts, dữ liệu A cần được giữ cách ly khi B đang đăng nhập.

## 12. iOS background URLSession: truyền tệp khác với tiến độ xử lý nghiệp vụ

### 12.1. URLSession background configuration giải quyết loại việc riêng

**Background URLSession** cho phép hệ thống quản lý một số upload/download file khi ứng dụng không còn foreground và có thể chuyển giao các event lại cho app khi điều kiện phù hợp. Một background session thường được tạo với **định danh duy nhất** và delegate:

~~~swift
import Foundation

func makeBackgroundSession(
    identifier: String,
    delegate: URLSessionDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: identifier
    )
    config.sessionSendsLaunchEvents = true
    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

**Đây là cấu hình minh họa**. Trong app thật, `delegate` cần owner sống đủ lâu, mapping session identifier với storage, và implementation các callback file transfer. Đừng dùng session identifier chứa raw email/token/địa chỉ người dùng. OS có thể không relaunch sau **user force-quit** theo điều kiện iOS; không hứa mọi upload tiếp tục bất chấp user chấm dứt app.

### 12.2. File upload phải dùng dạng hỗ trợ background

Đối với background uploads, API thường yêu cầu **tải từ file** để hệ thống có thể thực hiện việc chuyển giao:

~~~swift
var request = URLRequest(url: uploadURL)
request.httpMethod = "POST"
request.setValue(operationID, forHTTPHeaderField: "Idempotency-Key")
let task = backgroundSession.uploadTask(
    with: request,
    fromFile: localStagedFileURL
)
task.taskDescription = operationID
task.resume()
~~~

Đoạn trên minh họa ý tưởng **upload from file** và một header `Idempotency-Key` theo **contract backend tự thiết kế**; không phải mọi API hỗ trợ hoặc diễn giải header này như nhau. Production cần gửi đúng content type/auth/headers của endpoint, đảm bảo file local tồn tại và được bảo vệ, cùng cấu hình session theo tài liệu iOS. **Không giả mọi data task hoặc upload from memory sẽ tiếp tục được trong background giống file upload.**

### 12.3. Mapping OS task ID sang outbox operation

~~~text
outbox_operation:
  operationID = K7
  fileRef = /app-managed/...
  checksum = H
  status = PENDING

background_session:
  sessionIdentifier = "com.example.fieldnotes.upload"
  urlSessionTaskIdentifier = 57
  operationID = K7
  status = IN_FLIGHT
~~~

Khi app bị kill, có thể cần **tái tạo URLSession cùng identifier** rồi lấy các tasks còn thuộc session theo API hỗ trợ, đối chiếu với outbox và xử lý callback. `taskIdentifier` thuộc session/task đời hệ thống, **không nên được dùng làm server idempotency key**. Dùng `operationID` ổn định qua app relaunch và gắn với payload/version.

### 12.4. Hệ thống truyền bytes không đồng nghĩa server đã xác nhận nghiệp vụ

Một task báo truyền tệp hoàn tất ở tầng networking có thể vẫn nhận:

- HTTP 200/201/204 cùng receipt hợp lệ.
- HTTP 401/403 do token/permission.
- HTTP 409 do version conflict.
- HTTP 413 do tệp quá lớn.
- HTTP 5xx/timeout khi server chưa rõ trạng thái.

**Phải kiểm tra HTTP response/body và contract nghiệp vụ**, không chỉ dựa `URLSessionTask.error == nil` hoặc progress bytes=100%. Sau ack, cập nhật outbox `ACKED` bền vững. Nếu app chết giữa remote commit và local ack, retry/reconcile cùng **operation ID**.

### 12.5. Download tệp lớn và resumable transfer

Với download, iOS/URLSession có thể hỗ trợ resume data hoặc hệ thống hỗ trợ tiếp tục theo những điều kiện nhất định. Tuy nhiên **không mặc định mọi URL/server/response đều hỗ trợ resume theo byte offset**. Muốn tự dùng HTTP `Range` và `If-Range`:

- Server phải hỗ trợ range và trả `Content-Range` hợp lệ.
- Dùng ETag/version để không nối nhầm byte của phiên bản khác.
- Ghi phần đã tải tới file staging an toàn.
- Validate length/checksum sau khi tải hoàn tất.
- Checkpoint byte offset phải tương ứng với **bytes thực sự đã persist**, không phải số bytes báo ở callback chưa flush.
- Khi server trả toàn bộ file thay vì 206 Partial Content, xử lý ghi từ đầu theo protocol, không nối vào phần cũ làm hỏng file.

**Do not guess byte progress** từ thanh UI để resume tệp nếu hệ thống/provider không cung cấp protocol tương thích.

### 12.6. Delegate callback và app relaunch

Khi hệ thống có background events, app có thể nhận callback qua **UIApplicationDelegate background URLSession events handoff** theo API và cấu hình phù hợp. Thường cần:

1. Nhận background session identifier hệ thống báo.
2. Recreate URLSession với identifier và delegate tương ứng.
3. Xử lý các callback transfer completed, resume/cancel/errors.
4. Ghi outbox receipt/checkpoint bền vững.
5. Gọi completion handler do OS cung cấp **đúng thời điểm các event đã được xử lý** theo contract.

Không gắn callback event chỉ vào một SwiftUI `View` có thể đã bị destroy, và không giả mọi background event đến trong cùng tiến trình đã tạo upload. **Không báo business DONE nếu callback chỉ nói OS đã chuyển bytes mà chưa xác nhận server response**.

### 12.7. App force-quit, nguồn điện, mạng và lịch chạy

Ngay cả background URLSession cũng phụ thuộc loại transfer, trạng thái OS, connectivity, resource availability, quyền và việc người dùng force-quit. Một số transfers có thể tiếp tục hoặc được hệ thống re-schedule; không có **cam kết bất biến cho mọi tình huống**. Thiết kế để khi user mở app:

- Reconcile OS-managed transfers.
- Kiểm tra server receipts bằng operation IDs.
- Không tạo tệp trùng hoặc tự xóa staged file đang được OS sử dụng.
- Hiển thị **đã lưu local/chờ upload/đã ACK** riêng.
- Cho người dùng hủy hoặc retry có kiểm soát.

### 12.8. Khi nào BGTaskScheduler vẫn cần?

Background URLSession chỉ giải quyết **phần truyền** theo protocol của nó. Trước upload có thể cần resize ảnh/gom dữ liệu, sau upload cần update DB/publish trạng thái. BGTaskScheduler có thể hỗ trợ công đoạn **pre/post processing deferrable**, nhưng không thay file transfer engine, và cả hai cần **cùng outbox/checkpoint business** để recovery không mất tính nhất quán.

## 13. Chống cạnh tranh, checkpoint đi lùi và xử lý nhiều trigger

### 13.1. Hai executor có thể cùng nhìn một checkpoint

Ví dụ:

~~~text
T0: Job J, checkpoint=C1, version=9, committed=4.
T1: Executor A reads C1,v9.
T2: Executor B reads C1,v9.
T3: A fetches P2, commits C2,v10,count=7.
T4: B fetches P2, tries commit C2 using expected v9.
T5: B's CAS affects 0 rows -> rollback/no-op/re-read.
~~~

Không được để B sau cùng ghi một checkpoint cũ `C1,v9` làm lùi tiến độ A. Unique record key ngăn bản ghi trùng nhưng **không tự bảo vệ thứ tự cursor**; cần CAS/lease hoặc một cơ chế serialization thực sự có bảo đảm.

### 13.2. Unique work là một lớp, không phải toàn bộ khóa

Android `enqueueUniqueWork` giúp tránh một số lần enqueue trùng trong cùng namespace, nhưng:

- App có thể có **foreground executor** khác với WorkManager.
- WorkManager có thể **retry** sau process death.
- Nhiều app instance hoặc các công việc thuộc nhiều account có thể dùng chung database/server.
- Server cũng có thể có request trùng từ thiết bị khác.

Vì vậy cần kiểm tra identity/owner ở repository và **server-side idempotency** nơi có remote side effect. Tương tự, một Swift actor giữ một job tuần tự khi process đang sống nhưng **không thay thế checkpoint + version trong storage** sau restart.

### 13.3. Lease giúp nhận biết executor đã chết

Một bảng có thể lưu:

~~~text
lease:
  jobId
  executorId
  fencingToken
  expiresAt
  heartbeatAt
~~~

Lần chạy mới chỉ claim nếu lease chưa có/chết/hết hạn theo protocol. Nhưng **lease expiration không đảm bảo executor cũ đã thật sự dừng** (có thể đang bị pause/GC hoặc network lag). Do đó nơi ghi phải kiểm tra **fencing token hoặc expectedVersion**, tránh executor cũ quay lại commit sau khi executor mới đã nhận quyền.

### 13.4. Fencing token khác requestId UI

`requestId` dùng để bỏ callback UI cũ. **Fencing token** là số phiên claim tăng đơn điệu mà storage/server có thể kiểm tra để từ chối executor đã mất quyền. Ví dụ:

~~~text
executor-1 gets token 41
executor-1 stalls
executor-2 gets token 42 after lease expiry
executor-1 resumes with token 41
storage rejects write because current token is 42
~~~

Nếu remote API không hỗ trợ token/conditional updates, app không thể giả một local lease sẽ chặn remote effect đã gửi; vẫn cần idempotency/version trên server.

### 13.5. Kiểm soát các nguồn kích hoạt trùng

Một job có thể được kích hoạt từ:

- Nút **“Đồng bộ ngay”** khi user foreground.
- WorkManager/BGTaskScheduler khi OS cho chạy.
- Network availability callback.
- Login/auth refresh.
- Nhận push/silent notification khi được OS cho phép.
- App startup/recovery.

Tất cả nên gọi **`resumeJob(jobId)`** hoặc scheduling API có **identity và dedup**, không mỗi trigger tạo một `JobId` mới cho cùng business request. Nếu user thật sự muốn tạo batch mới, phải có **snapshot/operation identity mới**.

### 13.6. Thứ tự công việc và phụ thuộc

Ví dụ workflow:

~~~text
CAPTURE_LOCAL
   -> PREPARE_PHOTO
      -> UPLOAD_PHOTO
         -> PUBLISH_REPORT
~~~

`PUBLISH_REPORT` phải chỉ bắt đầu khi ảnh cần thiết đã `ACKED`, hoặc theo policy cho phép publish thiếu ảnh. Nếu app chết giữa UPLOAD và PUBLISH, checkpoint phải biết **giai đoạn hiện tại và dependencies**; không lấy một con số 75% để suy mọi điều kiện đã đạt.

### 13.7. Tình huống “đồng bộ cả chiều đi và chiều về”

Ứng dụng có thể đồng thời tải record từ server và đẩy outbox lên:

~~~text
Inbound import:
  checkpoint snapshot/nextCursor
  unique local records/version

Outbound:
  operationKey per pending mutation
  server ACK/revision

Conflict resolver:
  compares versions and domain rules
~~~

Nếu hai luồng cùng sửa R-101, cần quy tắc version/merge rõ. **Lưu checkpoint inbound không có nghĩa outbox outbound đã hoàn tất**, và ngược lại.

### 13.8. Reconciliation sau lỗi storage hoặc network mơ hồ

Khi trạng thái không thể xác định:

1. Đặt job `NEEDS_RECONCILIATION` hoặc chặn bước có rủi ro.
2. Đọc **local committed records/checkpoint/outbox** theo owner.
3. Lấy **remote snapshot/status/receipt** qua API xác thực nếu có.
4. So sánh stable record/operation IDs và versions.
5. Chỉ replay phần **chưa được xác nhận** bằng protocol idempotent.
6. Cập nhật state trong transaction, ghi reason/audit tối thiểu.
7. Nếu không giải được tự động, yêu cầu user/operator review thay vì âm thầm bỏ dữ liệu.

Không dùng công thức “nếu server timeout thì chắc chắn chưa lưu” hoặc “nếu file có trên đĩa thì chắc chắn upload đã hoàn tất”.

## 14. Xử lý retry, deadline, lỗi vĩnh viễn và trạng thái chờ

### 14.1. Lỗi tạm và lỗi cần tương tác

| Loại lỗi | Ví dụ | Trạng thái nghiệp vụ | Hành vi |
| --- | --- | --- | --- |
| **OFFLINE / DNS / timeout** | Mạng mất giữa P2 | WAITING_FOR_NETWORK / RETRY_PENDING | Giữ cursor; backoff có giới hạn, chờ constraints. |
| **HTTP 503/502** | Backend tạm không hoạt động | RETRY_PENDING | Exponential backoff/jitter, giới hạn attempts. |
| **HTTP 429** | Provider throttle | RETRY_PENDING với nextEligibleAt | Tôn trọng Retry-After/contract, không retry sớm. |
| **HTTP 401** | Access token hết hạn | WAITING_FOR_AUTH nếu không refresh được phép | Cần auth theo user; không dùng token account khác. |
| **HTTP 403** | Không có quyền thao tác | FAILED_PERMANENT hoặc WAITING_FOR_PERMISSION | Không retry vô hạn. |
| **HTTP 409/412** | Remote revision/ETag conflict | NEEDS_RECONCILIATION | Re-fetch/version merge/user review. |
| **400/422 invalid payload** | Record thiếu trường bắt buộc | FAILED_PERMANENT | Sửa dữ liệu/code, không tự retry. |
| **Cursor expired** | Paging snapshot không còn | NEEDS_RECONCILIATION | Khởi tạo snapshot mới với dedup, không bỏ record. |
| **DB corruption/storage full** | Không commit được checkpoint | STORAGE_FAILURE | Dừng side effect mới; thông báo/dọn theo chính sách, không tự xóa dữ liệu. |
| **OS cancellation/expiration** | WorkManager stop / BGTask expired | PENDING/RETRY_PENDING/CANCEL_REQUESTED tùy nguyên nhân | Commit batch đã làm, dừng hợp tác, chờ lịch hợp lệ. |
| **User cancel** | User bấm dừng import | CANCEL_REQUESTED → CANCELLED | Ngừng tạo việc; reconcile in-flight effects. |

Một bảng trạng thái lỗi giúp UI không biến mọi trường hợp thành “Có lỗi, thử lại” và tránh worker tiếp tục chạy bằng quyền không còn hợp lệ.

### 14.2. Retry-After không phải lời hứa về lịch thực thi

Nếu server báo **Retry-After: 120**:

- Ứng dụng không nên gửi lại operation trước thời hạn tương ứng.
- Android/iOS scheduler vẫn có thể chạy **muộn hơn** thời điểm đó.
- Nếu user đã hủy job/trở thành account khác, **không retry** dù đã qua 120 giây.
- Nếu request key/payload thay đổi, phải tính theo operation tương ứng, không dùng key cũ cho effect mới.

`Retry-After` có thể là số giây hoặc HTTP date; parser cần kiểm tra định dạng, thời gian hệ thống và giới hạn hợp đồng. Trên iOS `earliestBeginDate` không tạo retry đúng thời điểm.

### 14.3. Bounded backoff cho tác vụ dữ liệu

~~~text
retryPolicy:
  maxAttempts: configured by product and API contract
  baseDelay: configured
  maxDelay: configured
  jitter: enabled for burst prevention
  deadline: job-specific
  retryableErrors: TIMEOUT, TRANSIENT_SERVER, THROTTLED
  notRetryableErrors: BAD_REQUEST, AUTH_REQUIRED, CONFLICT
~~~

Những giá trị phải dựa trên **SLA, chi phí, pin và quy định nền tảng**, không có số attempt chuẩn cho mọi app. Nếu WorkManager có backoff riêng và code cũng tự backoff nhiều vòng trong `doWork`, cần **tính retry budget tổng**, tránh một lần worker kéo dài vô lý rồi bị OS stop.

### 14.4. Pin và dữ liệu di động là tài nguyên có giới hạn

Một job import lớn nên dùng **các đơn vị việc hữu hạn**, chọn network constraints, có thể yêu cầu unmetered/charging nếu business chấp nhận chờ, và có policy cho file size. Không mặc định **đồng bộ mọi ảnh full resolution qua cellular** khi user chỉ cần xem một văn bản. Trên iOS, BGProcessingTask có conditions liên quan nguồn điện/mạng; hệ thống có thể trì hoãn nhiều giờ hoặc không gọi nếu không đủ điều kiện.

### 14.5. Không giữ network transaction/DB lock xuyên task expiration

Nếu một task sắp hết thời gian OS cho phép:

- Dừng bắt đầu batch mới.
- Hoàn thành commit transaction đang diễn ra nếu có thể và phù hợp cancellation.
- Để remote operation bất định vào `IN_FLIGHT` và reconcile ở lượt sau.
- Không chạy long-running cleanup/serialization trong expiration handler.
- Không giả `finally` sẽ luôn được gọi trước process death.

### 14.6. Khi error handler làm mất tính đúng

Anti-pattern:

~~~kotlin
try {
    importAllPages()
} catch (error: Exception) {
    saveCheckpoint(cursor = "END")
    Result.success()
}
~~~

Lỗi API/transaction không chứng minh `END`. Cũng không nên **nuốt `CancellationException`** trong catch-all rồi commit vào database khi executor đã hết quyền. Phân loại lỗi, giữ checkpoint cuối đã commit và trả trạng thái phù hợp.

### 14.7. Phân biệt “pause” do user với “waiting” do OS

**User pause** là quyết định nghiệp vụ: lưu `PAUSED_BY_USER` nếu sản phẩm có trạng thái đó; scheduler không được tự resume trái ý định. **OS waiting** là trạng thái bị trì hoãn do điều kiện hệ thống và có thể tự resume khi OS cho phép. Nếu dùng chung `PAUSED` dễ gây:

- Worker tự chạy lại job đã được user dừng.
- UI nói “Bạn đã tạm dừng” khi thực ra thiếu mạng.
- Khó biết khi nào tạo scheduler request mới.

Model rõ các loại `WAITING_FOR_NETWORK`, `WAITING_FOR_AUTH`, `PAUSED_BY_USER` và `RETRY_PENDING`.

### 14.8. Tránh biến lỗi quota thành đồng bộ vô hạn

WorkManager/BGTaskScheduler có thể gọi task lặp lại khi đủ điều kiện, nhưng với API rate limit:

- Đọc budget/nextEligibleAt từ storage.
- Đừng gọi provider trước thời điểm hợp lệ.
- Nếu quota dài hạn hết, yêu cầu vận hành/quản trị thay đổi ngân sách theo quy trình, không tự xoay API key.
- Không giữ một timer in-process cho deadline nhiều giờ vì process có thể chết; lưu thời điểm eligibility bền.
- Nếu job bị hủy trong lúc chờ, remove/disable retry intent đúng owner.

## 15. Khôi phục UI sau restart và định nghĩa “đã hoàn tất”

### 15.1. Một ViewModel không phải bộ nhớ bền

Android `ViewModel` giúp qua một số thay đổi cấu hình, `SavedStateHandle` thích hợp dữ liệu UI nhỏ; SwiftUI `@State`, `@SceneStorage` có vòng đời riêng. **Không nơi nào là ledger chính** cho job kéo dài, outbox, cursor, server receipt hoặc progress của hàng nghìn record.

Khi tạo màn hình đồng bộ:

1. Nhận `jobId` bền từ navigation/định danh nghiệp vụ.
2. Query repository checkpoint theo account được xác thực.
3. Nếu có local state, hiển thị `committedCount/totalCount/status` đúng nhãn.
4. Có thể kết hợp scheduler state chỉ để mô tả đang chạy/chờ điều kiện.
5. Không tự enqueue một job mới chỉ vì composable/view được render lại.
6. Sau Settings, login hoặc network hồi phục, re-evaluate điều kiện bằng hành động phù hợp.

### 15.2. Bảng UI minh họa cho fixture 12 record

| Dữ liệu bền | Scheduler/điều kiện | Nội dung UI đúng |
| --- | --- | --- |
| START, 0/12, PENDING | Chưa chạy | “Chưa đồng bộ — 0/12 mục được lưu.” |
| C1, 4/12 | Đang chạy | “Đã lưu 4/12 mục, tiếp tục tải.” |
| C2, 7/12 | Chờ mạng | “Đã lưu trên thiết bị 7/12 mục; chờ kết nối để tiếp tục.” |
| C2, 7/12 | Không có executor sau process death | “Đã lưu 7/12; công việc sẽ tiếp tục khi đủ điều kiện.” |
| C2, 7/12 | WAITING_FOR_AUTH | “Đã lưu 7/12; cần đăng nhập để tiếp tục.” |
| END, 12/12, DONE | WorkManager còn retry cũ | “Đã hoàn tất 12/12 mục.” Worker retry phải no-op. |
| C2, 7/12, NEEDS_RECONCILIATION | Server cursor hết hạn | “Đang kiểm tra dữ liệu đã lưu; chưa kết luận hoàn tất.” |

Không nên dùng nhãn `“đã đồng bộ lên máy chủ”` cho fixture này nếu nó chỉ **import local** và chưa có xác nhận outbound. Nếu có thêm upload outbox, hiển thị hai bộ đếm khác nhau.

### 15.3. Thanh progress và mẫu số không xác định

Nếu `totalCount=12`, progress có thể tính:

\[
p = \frac{\text{committedCount}}{\text{totalCount}}
\]

Với C2:

\[
p=\frac{7}{12}\approx 58.33\%.
\]

Ghi “**7/12 mục đã lưu**” an toàn hơn chỉ “58%” khi có nhiều giai đoạn. Nếu `totalCount` không biết, dùng **indeterminate progress** và text “Đã xử lý bảy mục”, không chia cho 0. Nếu snapshot đổi hoặc job chuyển giai đoạn, UI phải cập nhật tiêu chí chứ không giữ một phần trăm không còn ý nghĩa.

### 15.4. “100%” và trạng thái DONE

Một job có thể xử lý đủ số mục nhưng còn:

- Cần kiểm tra checksum/toàn vẹn.
- Chờ server receipt cho outbox.
- Chờ conflict resolution.
- Chờ final publish.
- Chưa commit terminal state vì process chết.

Vì vậy **100% bytes uploaded**, **12/12 items visited**, **checkpoint END** và **business DONE** là bốn tuyên bố có thể khác nhau. Định nghĩa DONE trong yêu cầu nghiệp vụ, có assertions trong code và tests. Nếu tất cả import records đã commit và không còn bước khác, transaction cuối có thể ghi DONE.

### 15.5. Khi app không còn quyền chạy nền

Nếu user force-quit app, bật chế độ tiết kiệm pin, chặn background refresh, bị MDM hạn chế hoặc OS trì hoãn BGTask:

- Dữ liệu đã commit vẫn còn (theo storage policy).
- UI có thể hiển thị “đang chờ có cơ hội tiếp tục”, không hứa ETA không có cơ sở.
- App có thể cho nút **“Tiếp tục ngay”** khi user mở foreground và network có.
- Không cố che chính sách OS bằng các vòng giữ CPU/foreground service trái quy định.

### 15.6. Hành động Retry/Cancel không được làm mất bằng chứng

**Retry** nên tiếp tục từ checkpoint và chỉ làm lại tác vụ chưa có ack. **Cancel** nên chặn việc mới, có trạng thái side effect chưa rõ. **Reset** hoặc **Discard local changes** là hành động khác và có thể gây mất dữ liệu; nếu sản phẩm cho phép, cần cảnh báo/confirmation và xác thực đúng tài khoản.

### 15.7. Không gắn tiến độ của A vào màn hình B

Nếu job A chạy khi account A logout:

~~~text
jobId=IMPORT-A-01
ownerScope=A
committed=7
UI active account=B
~~~

Không hiển thị nội dung địa chỉ/biên bản hoặc progress nhạy cảm của A trong trang B chỉ vì một singleton `latestProgress`. Query phải lọc theo **ownerScope + jobId**, và callbacks đều kiểm tra session generation. Một job đã enqueue cho A không được tự gửi dữ liệu A bằng credential B.

## 16. Quyền riêng tư, lưu trữ bền và bảo vệ dữ liệu offline

### 16.1. Checkpoint có thể là dữ liệu nhạy cảm

Ngay cả khi chỉ gồm `jobId,7/12,updatedAt`, metadata có thể tiết lộ người dùng thực hiện tác vụ gì, thời gian làm việc, tài liệu đang xử lý. Nội dung outbox có thể gồm ảnh hiện trường, địa chỉ, bản nháp, token hoặc thông tin tài chính. Không log raw payload để “debug checkpoint” nếu không có cơ sở quyền và retention.

### 16.2. Scope theo user, workspace và tenant

Một checkpoint/outbox record nên mang **định danh account/tenant/workspace** cần thiết để:

- Chỉ cho owner phù hợp đọc/ghi.
- Không tiếp tục upload A sau khi user B login mà chưa có cơ chế auth riêng đúng.
- Không dùng chung cache/result nhạy cảm.
- Hủy/giữ dữ liệu khi user logout theo policy.
- Tách quyền OS background khỏi backend resource authorization.

**Background execution permission không cấp quyền sửa mọi report trên server.** Mỗi outbound operation cần object-level ACL và session/token hợp lệ; nếu backend từ chối 403, worker không nên dùng token của một tài khoản khác để “thử cho qua”.

### 16.3. Encryption và Data Protection

- Dùng storage bảo vệ theo platform/threat model (ví dụ encrypted database/file storage khi phù hợp).
- Lưu token/secret trong **Android Keystore/Apple Keychain** hoặc cơ chế bảo mật được chọn, không đặt plaintext vào WorkManager `Data`, Job ID hoặc notification.
- Xác định OS backup policy cho dữ liệu offline và khóa mã hóa.
- Trên iOS, lưu ý file protection khi máy khóa và background job cần đọc file.
- Trên Android, xem xét device-protected vs credential-protected storage khi job phải chạy trước user unlock; không tự hạ bảo mật cho tiện.
- Không tự copy raw tệp sang nơi công khai/Downloads để job chạy sau process death.

**Một local file tồn tại sau process death không có nghĩa an toàn nếu quyền đọc/khóa/owner không còn hợp lệ.**

### 16.4. Khi user xóa dữ liệu hoặc logout

Các trạng thái có thể khác:

1. **Logout nhưng còn draft chưa sync:** theo policy, giữ bản nháp được bảo vệ cho account cũ hoặc cho user lựa chọn xóa; không tự upload bằng account mới.
2. **Delete một báo cáo:** xóa/cancel outbox và file references đúng owner, xử lý remote delete theo server contract nếu cần.
3. **Revoke OS permission nhạy cảm:** không lấy thêm dữ liệu trái quyền; dữ liệu đã lưu trước đó có retention/consent riêng.
4. **Uninstall/clear app storage:** local checkpoint có thể mất; server receipt/resource vẫn cần quy trình phục hồi khi user cài lại.
5. **User cancel upload:** không khẳng định server đã xóa effect thành công; cần đối chiếu remote.

### 16.5. Logging tối thiểu, nhưng đủ để chẩn đoán

~~~text
event=background_import_checkpoint_committed
jobKind=inspection_import
jobToken=opaque-non-PII
snapshotVersion=v1
committedCount=7
totalCount=12
attemptNumber=2
result=CHECKPOINT_COMMITTED
~~~

Đây là **dòng log giả**. Không đưa raw biên bản, địa chỉ khách hàng, token truy cập, tên tệp nhạy cảm hoặc vị trí vào breadcrumbs công khai. Có thể log **mã lỗi, policy version, số lượng và thời gian** để biết job liên tục bị retry, nhưng tránh linkable identifiers nếu không cần.

### 16.6. Scheduler và analytics phải không tạo lộ dữ liệu

Đừng gắn tên người dùng/email/địa chỉ/tên biên bản vào:

- WorkManager unique work name/tag.
- BGTaskScheduler identifier.
- Background URLSession identifier.
- Notification title trên màn hình khóa.
- Job state telemetry.
- Crash report exception messages.

Dùng opaque IDs và guard owner khi hiển thị. Job ID trong WorkManager database vẫn có thể được quan sát bằng công cụ debug hoặc root/debug builds; không xem nó là storage kín cho secrets.

### 16.7. Quản lý tệp tạm và không xóa sai thời điểm

Upload file có thể đang được iOS background URLSession/Android worker sử dụng khi app foreground bị đóng. Khi dọn rác:

- Kiểm tra **reference counts/outbox operation/transfer status**.
- Chỉ xóa staged file khi đã có ack hoặc đã hủy theo protocol.
- Với upload thất bại/timeout, giữ file đủ để retry theo retention.
- Dọn orphan files được phát hiện sau crash theo rule an toàn.
- Nếu file nhạy cảm cần xóa ngay theo yêu cầu user, đồng bộ việc cancel/cleanup theo giới hạn OS và báo những phần không thể hoàn tác.

### 16.8. Không vượt yêu cầu về tác vụ nền

Nếu app được phát hành trên Play/App Store, background permissions, foreground services, processing modes và việc thu thập dữ liệu nhạy cảm đều có chính sách có thể thay đổi. **Một worker chạy được trên thiết bị QA không chứng minh sẽ được phép phát hành hoặc chạy trong mọi tình huống**. Review quyền, mục đích, retention và mô tả tính năng theo tài liệu chính thức đang áp dụng.

## 17. Ma trận 48 ca kiểm thử checkpoint và khôi phục

Đây là **bộ ca kiểm thử đề xuất**, không phải kết quả đã chạy. Mỗi ca cần **precondition, điểm fault injection, dữ liệu bền trước/sau, scheduler/app version, expected, actual và evidence**. Các ca được thiết kế **độc lập**, không tự cộng side effects từ ca remote upload vào kết quả nhập local 12 mục. Khi test process death/force-quit thật, ghi cụ thể cách tạo sự kiện để phân biệt với Activity recreation, app background thông thường và `Worker.cancel`.

### 17.1. B01–B12: checkpoint, transaction và tính đúng dữ liệu

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **B01** | Tạo job fixture mới với snapshot v1. | START, 0/12, PENDING bền, đúng owner. |
| **B02** | Import P1 E01–E04 và commit transaction. | C1, 4/12; bốn ID duy nhất. |
| **B03** | Process death trước fetch P2. | Sau resume đọc C1, xử lý P2; không reset START. |
| **B04** | Inject crash giữa upsert E05/E06 trong transaction P2. | Transaction rollback, checkpoint C1/4, không có P2 partial commit. |
| **B05** | Process death sau commit P2 nhưng trước UI/setProgress. | DB C2/7; reopen UI hiển thị 7/12, tiếp tục P3. |
| **B06** | Hoàn tất P3 E08–E12, commit. | END, 12/12, DONE chỉ khi completion contract đạt. |
| **B07** | Replay P2 với cùng IDs/versions trong fault test. | Vẫn bảy record duy nhất ở mốc C2; không tăng count sai. |
| **B08** | Trang trả duplicate ID trong cùng snapshot. | Không tăng count theo page.size; reject/conflict hoặc distinct upsert. |
| **B09** | Cursor cũ nhưng snapshot/server version đổi. | NEEDS_RECONCILIATION; không bỏ dữ liệu bằng offset cũ. |
| **B10** | Hai executor cùng đọc C1,v9 rồi commit cạnh tranh. | Chỉ một CAS thành công; bản ghi checkpoint không lùi. |
| **B11** | Process chết sau business DONE trước scheduler success. | Retry worker thấy DONE và no-op. |
| **B12** | App nâng phiên bản, checkpoint schema migration. | Preserve offline state hoặc explicit reconciliation; không tự xóa jobs. |

### 17.2. B13–B24: Android WorkManager/lifecycle/retry

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **B13** | Android Activity rotate khi job đang chạy. | Không enqueue duplicate job, UI quan sát lại Room. |
| **B14** | Process death khi `CoroutineWorker` đang fetch P2. | Framework có thể retry sau; worker đọc checkpoint C1. |
| **B15** | Worker bị stop vì constraints mất mạng. | Không nuốt cancellation; checkpoint cuối commit còn nguyên. |
| **B16** | NetworkType.CONNECTED nhưng backend HTTP 503. | Result.retry/backoff theo policy; không coi CONNECTED là API success. |
| **B17** | WorkInfo.progress=7/12 nhưng worker chưa terminal. | UI có thể hiện live progress, Room là nguồn tiến độ đã commit. |
| **B18** | Worker terminal rồi UI reopen. | Tiến độ nghiệp vụ vẫn đọc từ Room, không phụ thuộc WorkInfo.progress. |
| **B19** | `enqueueUniqueWork` bị gọi lặp cùng job. | Không sinh executor trùng không cần thiết; DB CAS vẫn bảo vệ race. |
| **B20** | DB job PENDING đã commit nhưng process chết trước enqueue. | Startup scheduling reconciliation enqueue job đủ điều kiện. |
| **B21** | User cancel job sau remote POST in-flight. | CANCEL_REQUESTED và reconcile, không tuyên bố rollback server. |
| **B22** | Android reboot với job unfinished. | Sau thiết bị/app lifecycle phù hợp, work resumes theo OS; checkpoint bền còn. |
| **B23** | User force-stop app và chờ job “ngay lập tức”. | Không hứa automatic immediate execution; sau reopen có recovery. |
| **B24** | Token hết hạn/backend 401. | WAITING_FOR_AUTH, không `Result.retry` vô hạn hoặc dùng token user khác. |

### 17.3. B25–B36: iOS BGTaskScheduler/background URLSession

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **B25** | Đăng ký BGProcessingTask và gửi request với identifier hợp lệ. | Cấu hình Info.plist/capability đúng; lỗi submit được xử lý. |
| **B26** | App đặt earliestBeginDate=thời điểm giả. | Không test/khẳng định task chạy chính xác tại mốc đó. |
| **B27** | BGProcessingTask chạy một chunk P1 rồi bị expiration. | C1, 4/12 đã commit; không dựa expirationHandler để lưu duy nhất. |
| **B28** | iOS process terminated khi import P2, trước commit. | DB vẫn C1/4; lượt sau được phép chạy có thể replay P2. |
| **B29** | Task cancellation bị phát khi đang chờ network. | Runner hợp tác; không ghi cursor nếu data chưa commit. |
| **B30** | iOS app force-quit trong lúc chờ BGTask. | Không hứa relaunch như cron; UI/recovery khi user mở lại. |
| **B31** | iPhone lock khiến protected data không mở được. | PROTECTED_DATA_UNAVAILABLE; không coi là database bị xóa. |
| **B32** | iPad hai scene cùng yêu cầu resume job. | Unique identity/CAS, không commit lặp hoặc cập nhật sai scene. |
| **B33** | Background URLSession upload file từ app-managed staging. | Có mapping operationID/session/taskID và file tồn tại đúng thời điểm. |
| **B34** | Background transfer báo bytes hoàn tất nhưng server HTTP 409. | Outbox không được ACKED; conflict/reconciliation. |
| **B35** | OS relaunch app để giao URLSession events khi phù hợp. | Recreate session/delegate, persist receipt, completion handler đúng. |
| **B36** | Download resume, server trả full 200 thay vì 206. | Không nối bừa byte vào phần đã tải; kiểm tra Range/ETag/checksum. |

### 17.4. B37–B48: remote effects, tài khoản và bảo mật

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **B37** | Server đã commit POST K7, app chết trước nhận ACK. | Retry same key hoặc query receipt, không tạo duplicate effect. |
| **B38** | App nhận ACK K7 nhưng chết trước DB mark ACKED. | Replay/reconcile same key, cập nhật outbox một lần. |
| **B39** | Cùng operationKey K7 nhưng payload hash khác. | Server từ chối conflict, không áp operation mới dưới key cũ. |
| **B40** | Outbox IN_FLIGHT có stale lease do process chết. | Reclaim/reconcile khi an toàn, không mắc kẹt vĩnh viễn. |
| **B41** | Server cập nhật record version mới hơn local. | Conflict policy, không silent overwrite. |
| **B42** | Account A logout/B login khi callback/import pending. | Dữ liệu A không ghi vào B; worker dùng credential đúng owner. |
| **B43** | Backend trả 403 cho record R-101. | Không bypass object authorization, không retry 403 vô hạn. |
| **B44** | User hủy sau khi một phần file đã upload/ACKED. | Không tự xóa remote; trạng thái partial/cancel/reconcile trung thực. |
| **B45** | Tệp staging có rồi process chết trước DB reference commit. | Startup cleanup nhận biết orphan file, không gây duplicate upload. |
| **B46** | User xóa report hoặc yêu cầu xóa dữ liệu. | Cancel/cleanup đúng owner/retention, không lộ dữ liệu account khác. |
| **B47** | Crash reports/WorkManager Data/notification được kiểm tra. | Không có raw payload, token, địa chỉ nhạy cảm. |
| **B48** | Mở app sau nhiều ngày offline với job C2/7. | Hiển thị 7/12 bền, không giả DONE; cho resume khi đủ điều kiện. |

### 17.5. Phân biệt mức bằng chứng

| Loại test | Cần chứng minh | Điều chưa thể kết luận |
| --- | --- | --- |
| **Kotlin JUnit/XCTest domain unit** | Checkpoint/counter/state/dedup với fake inputs. | OS thật đã giết process và scheduler relaunch. |
| **Room/SQLite file integration** | Transaction rollback, reopen database, migration, CAS. | WorkManager/BGTaskScheduler scheduling chính xác. |
| **Fake network/HTTP stub** | Ack lost, 409/429/503, retry keys, payload hash conflict. | Server production đã hỗ trợ idempotency đúng hợp đồng. |
| **Android device/instrumentation** | Process stop/Activity recreation/constraints với OS mục tiêu. | Mọi OEM, force-stop và doze behavior. |
| **iOS device/XCTest** | Scene, BGTask expiration khi môi trường kiểm thử hỗ trợ, URLSession delegation. | Hệ điều hành thực luôn gọi task đúng giờ. |
| **End-to-end server contract** | Operation receipt, ACL, conflict, ack state và version. | User đã đọc hiểu disclosure/privacy nếu chưa UX review. |
| **Privacy/security review** | Scope, logs, storage, file protection, retention. | Đã tuân thủ mọi quy định pháp lý nếu chưa có đánh giá riêng. |

**Không đánh dấu B27 PASS bằng cách chỉ đổi một biến `expired=true` trong fake unit test**, rồi tuyên bố iOS sẽ gọi expirationHandler giống hệt trên thiết bị thật. Tách **“core recovery logic PASS”** và **“device scheduling observed”**.

### 17.6. Báo cáo một ca process death sau commit P2

~~~text
Test ID: B05
Environment: Android integration + controlled process restart
Job: IMPORT-A-01, owner A, snapshot v1
Before: nextCursor=C1, committed=4, total=12
Action:
  fetch P2(E05,E06,E07)
  commit data+checkpoint in Room transaction
  inject process death before UI notification / work success
Restart:
  reopen Room from file
  restore job and re-enqueue if needed
Expected:
  nextCursor=C2
  committed=7
  unique items=E01..E07
  next network fetch starts with C2
  UI shows 7/12, not 0/12 or 12/12
Actual: ...
Evidence: DB snapshot, checkpoint version, sanitized logs
Status: PASS / FAIL / NOT RUN
~~~

**Đây là mẫu kế hoạch/biên bản**, chưa phải kết quả chạy thực. Không điền `Actual` từ `Expected` nếu chưa quan sát. Nếu test chỉ reopen DB trong cùng process, không gọi đó là **process death device test**.

### 17.7. Test các cửa sổ lỗi remote phải độc lập

**B37:** Server đã commit nhưng app mất ACK. **B38:** App đã thấy ACK nhưng chưa ghi local. Cả hai cần **operationKey ổn định**, nhưng **vị trí đứt** khác nhau, nên evidence cũng khác:

~~~text
B37 evidence: server receipt exists before app sees ACK.
B38 evidence: server ACK delivered, local outbox still pending.
Expected for both: replay/reconcile same key, one business effect.
~~~

Không kết luận “server chưa nhận” chỉ từ outbox PENDING; cũng không kết luận “đã nhận” chỉ từ HTTP request được client enqueue.

## 18. Bài thực hành tích hợp: tiếp tục 12 mục sau process death

### 18.1. Bối cảnh bài tập và giới hạn

Ứng dụng **FieldNotes** (một ví dụ giả định) cần **nhập 12 mục kiểm tra** từ một server vào local database cho biên bản **R-101** của tài khoản **A**:

~~~text
Job ID: IMPORT-A-01
Owner: A
Business object: R-101
Snapshot ID: v1
Expected unique items: 12

P1: cursor START -> C1, [E01,E02,E03,E04]
P2: cursor C1    -> C2, [E05,E06,E07]
P3: cursor C2    -> END,[E08,E09,E10,E11,E12]
~~~

Đây là **dữ liệu thực hành tự chứa**, không phải hợp đồng API đã chạy, không phải thông tin từ một biên bản thật. Thứ tự trang và tổng 12 **được giả định bất biến trong snapshot v1**. Server có thể có behavior khác trong sản phẩm thật; các trường hợp đổi snapshot/cursor expired được test độc lập.

**Yêu cầu nghiệp vụ:** chỉ khi toàn bộ 12 item đã **commit vào local database** và checkpoint là `END`, đánh dấu `ImportJob.DONE`. Các bước **upload ảnh hoặc đồng bộ thay đổi lên server** là ví dụ độc lập; không dùng chúng để thay đổi phép tính local 12 item của bài này.

### 18.2. Nhiệm vụ A — Vẽ state machine

Hãy mô tả:

~~~text
PENDING
  -> RUNNING
     -> COMMIT_CHECKPOINT
     -> RUNNING next batch
     -> DONE

RUNNING
  -> WAITING_FOR_NETWORK
  -> WAITING_FOR_AUTH
  -> RETRY_PENDING
  -> NEEDS_RECONCILIATION
  -> CANCEL_REQUESTED
  -> FAILED_PERMANENT
~~~

Trả lời:

1. Trạng thái nào thuộc **scheduler** và trạng thái nào thuộc **business repository**?
2. Khi executor chết giữa `RUNNING`, điều gì khiến job không mắc kẹt mãi?
3. Trường hợp nào cho phép auto retry, trường hợp nào cần user/login?
4. Nếu `committedCount=12` nhưng còn file upload chưa ACK, có thể hiển thị **“đã đồng bộ lên server 100%”** không?

**Đầu ra A:** bảng state/transition, loại lỗi và UI message cho từng state.

### 18.3. Nhiệm vụ B — Thiết kế checkpoint và unique identity

Tạo bảng:

~~~text
JobCheckpoint:
  jobId, ownerScope, snapshotId,
  nextCursor, committedCount, totalCount,
  status, checkpointVersion

ImportedItem:
  jobId, itemId, remoteVersion, payload
  unique key = (jobId,itemId)
~~~

Yêu cầu:

- `jobId` ổn định qua mọi lần restart.
- `ownerScope=A`, không dùng session B.
- Cursor và snapshot được kiểm tra trước khi commit.
- Unique key ngăn duplicate nếu cùng một trang bị replay.
- Đếm đúng các item thuộc một job/snapshot, không count mọi record khác trong DB.
- Có `version/CAS` nếu hai executors cạnh tranh.

**Đầu ra B:** schema SQL/Room/Core Data tương đương và lý do mỗi khóa tồn tại.

### 18.4. Nhiệm vụ C — Lập transaction nhập từng trang

Viết pseudocode:

~~~text
run(jobId):
  cp = repository.load(jobId)
  if cp.DONE -> stop
  page = api.fetch(snapshotId=cp.snapshotId,cursor=cp.nextCursor)
  validate(page)

  transaction:
    assert cp still current via CAS/version
    upsert page items by unique ID
    count committed unique items
    persist page.nextCursor and count
    set DONE if END and completion conditions satisfied
  commit

  publish progress from durable checkpoint
~~~

**Không đưa network call vào transaction DB**. Thứ tự upsert/cursor phải được atomically committed; failure rollback cả hai. **Đầu ra C:** implementation hoặc pseudocode + assertions về rollback.

### 18.5. Nhiệm vụ D — Hai điểm process death độc lập

**D1 — Chết trước commit P2:**

~~~text
Start: C1,4/12
Fetched: E05,E06,E07
Process killed after staging/partially upserting but before commit
Expected after reopen: checkpoint still C1,4/12
Resume action: re-fetch/replay P2 safely
~~~

**D2 — Chết sau commit P2 nhưng trước thông báo UI:**

~~~text
Start: C1,4/12
P2 transaction committed E05,E06,E07 + cursor C2,count=7
Process killed before WorkInfo progress or UI update
Expected after reopen: checkpoint C2,7/12
Resume action: fetch P3 from C2
~~~

Đây là **hai fixture test độc lập**. Không cộng D1 và D2 như hai lần nhập dữ liệu trong cùng một job thực. **Đầu ra D:** hai timeline, DB snapshot và cách xác định bước tiếp theo.

### 18.6. Nhiệm vụ E — Android WorkManager

Thiết kế:

1. Lưu dòng `ImportJob` trong Room **trước** enqueue.
2. Enqueue unique work theo account/job identity.
3. Dùng `CoroutineWorker` đọc checkpoint mỗi lượt.
4. Mỗi page commit qua Room `withTransaction`.
5. Sau commit, có thể gọi `setProgress` cho UI đang quan sát.
6. Khi mất mạng, giữ checkpoint và retry có giới hạn/constraints.
7. Khi user logout, không dùng credential mới sai owner.
8. Khi startup phát hiện DB job PENDING nhưng chưa có WorkManager entry, repair scheduling.

**Đầu ra E:** code phác thảo với worker factory/injection đã nêu rõ, loại `Result` và state business, test B13–B24 thích hợp.

### 18.7. Nhiệm vụ F — iOS BGTaskScheduler

Thiết kế:

- `BGProcessingTask` phù hợp một import deferrable nếu OS cho phép, với identifier/Info.plist/capability được khai báo.
- Runner đọc `PersistedImportJob` từ Core Data/SQLite/SwiftData.
- Một lượt BGTask chỉ xử lý **một số trang hữu hạn** theo thời gian/cancel.
- `expirationHandler` yêu cầu dừng, không là nơi duy nhất ghi checkpoint.
- Khi user mở app, đọc checkpoint để render `4/12` hoặc `7/12` từ database.
- Không hứa `earliestBeginDate` là mốc chạy chính xác, cũng không hứa force-quit vẫn relaunch.

**Đầu ra F:** flow đăng ký/submit/handler/expiration/recovery và ít nhất hai unit/device test khác nhau.

### 18.8. Nhiệm vụ G — Remote upload có ACK không chắc chắn

**Đây là một ca riêng, không cộng vào kết quả local 12 item.**

~~~text
Operation K7: upload file F-01 of report R-101
owner A, contentHash H, local outbox PENDING

G1:
  POST(K7,H) reaches server; server commits receipt
  process dies before app receives ACK

G2:
  app receives ACK(K7,H)
  process dies before outbox status ACKED committed
~~~

Với **mỗi ca riêng**, hãy:

1. Nêu app thật sự biết gì sau restart.
2. Đề xuất retry cùng **operation key/payload hash**, hoặc query receipt nếu server hỗ trợ.
3. Nêu trường hợp server không hỗ trợ idempotency và cần protocol khác.
4. Chỉ đánh dấu `ACKED` sau khi bằng chứng remote và local được commit.
5. Xử lý `409` hoặc key trùng payload khác như conflict.

**Đầu ra G:** outbox state machine, server receipt contract và test B37–B39.

### 18.9. Nhiệm vụ H — Thay đổi tài khoản và hủy

**H1 — Account switch:**

~~~text
T0: A đang đồng bộ R-101; cursor C2,7/12.
T1: App bắt đầu fetch P3 cho A.
T2: User A logout, B login.
T3: Response P3 của A trả về.
Expected: B không nhận E08–E12, không dùng token B ghi A.
~~~

**H2 — User cancel:**

~~~text
T0: outbox file F-01 đã bắt đầu upload.
T1: User chọn Hủy.
T2: Server có thể đã commit.
Expected: dừng việc mới, reconcile in-flight;
          không tuyên bố đã hoàn tác server.
~~~

**Đầu ra H:** owner/session checks, cancellation state, no leakage of raw data and test fixtures.

### 18.10. Nhiệm vụ I — Báo cáo bằng chứng

Chọn tối thiểu **12 ca B01–B48**, trong đó bắt buộc có:

- Trước commit P2 và sau commit P2.
- Process death và reopen database thật.
- Replay duplicate/unique key.
- Cursor đổi hoặc snapshot hết hạn.
- Android constraints/network stop và iOS expiration (test môi trường hỗ trợ).
- Remote ack lost và retry same idempotency key.
- Account switch/owner guard.
- UI progress không dùng giá trị RAM cũ.
- Không log token/payload.
- Business DONE khác scheduler status.

Mẫu nộp:

~~~text
Test ID:
Layer: UNIT / DB FILE INTEGRATION / DEVICE / SERVER CONTRACT
OS / device / app build:
Job ID, owner, snapshot:
Input pages / operation key:
Fault injection location:
Checkpoint BEFORE:
Expected durable AFTER:
Actual observed:
Evidence:
PASS / FAIL / NOT RUN:
Remaining risk:
~~~

Không gọi `NOT RUN` thành `PASS` chỉ vì pseudocode có vẻ đúng. Cần tách **unit rollback**, **file DB reopen**, **OS process termination** và **scheduler relaunch** thành các bằng chứng cụ thể.

### 18.11. Worksheet tự điền

~~~text
Practice: IMPORT-A-01 / R-101 / snapshot v1

Initial checkpoint: ...
P1 committed items: ...
Checkpoint after P1: ...
P2 committed items: ...
Checkpoint after P2: ...
P3 committed items: ...
Final local unique items: ...
Final checkpoint: ...

Crash D1 before P2 commit:
  after restart cursor/count: ...
  replay choice: ...

Crash D2 after P2 commit:
  after restart cursor/count: ...
  replay choice: ...

Remote G1/G2:
  Is remote side effect known? ...
  Idempotency key/receipt plan: ...

WorkManager vs Room:
  Scheduler state: ...
  Business checkpoint: ...

BGTaskScheduler vs Core Data/SQLite:
  OS trigger: ...
  Persistent progress: ...

Account switch handling: ...
Privacy/retention: ...
Tests not yet run: ...
~~~

### 18.12. Tiêu chí chấm

| Năng lực | Dấu hiệu đạt |
| --- | --- |
| **Ngữ nghĩa process death** | Biết restart không khôi phục stack/coroutine và không hứa OS chạy ngay. |
| **Durable checkpoint** | Có cursor/version/count/owner đúng; không chỉ progress RAM. |
| **Atomicity** | Upsert record và advance cursor/count cùng transaction. |
| **Replay** | Trùng stable item ID không tạo duplicate/nhảy count sai. |
| **Remote acknowledgement** | Biết cửa sổ mất ACK và server idempotency/reconciliation. |
| **Android** | WorkManager + Room, constraints/retry/cancellation và restore UI. |
| **iOS** | BGTaskScheduler/URLSession đúng phạm vi, persistent DB và expiration. |
| **Concurrency** | CAS/lease/fencing hoặc serialization có kiểm chứng. |
| **Security** | Account/tenant scope, auth, storage, logging/privacy đúng. |
| **Testing** | Unit, file DB, OS device và server contract không bị đánh đồng. |

## 19. Tự đối chiếu kết quả và ví dụ kiểm thử tự động

### 19.1. Đáp án fixture local 12 mục

| Mốc | Record duy nhất đã commit | Cursor | Committed | Trạng thái |
| --- | --- | --- | ---: | --- |
| Ban đầu | Chưa có | START | 0/12 | PENDING |
| Sau P1 | E01–E04 | C1 | 4/12 | RUNNING |
| Sau P2 | E01–E07 | C2 | 7/12 | RUNNING |
| Sau P3 | E01–E12 | END | 12/12 | DONE |

**D1:** Nếu process chết **trước transaction commit P2**, database rollback và checkpoint còn **C1,4/12**; lần chạy tiếp theo đọc lại P2.  
**D2:** Nếu process chết **sau transaction commit P2**, checkpoint là **C2,7/12**; lần chạy tiếp theo đọc P3. Không cần quay về START, không được cộng lại E05–E07 thành mục mới.

### 19.2. Bốn assertions quan trọng

~~~text
assert initialUnique == 0
assert afterP1Unique == 4 && cursor == C1
assert afterP2Unique == 7 && cursor == C2
assert afterP3Unique == 12 && cursor == END && status == DONE

// After simulated crash before P2 commit:
assert dbReopened.cursor == C1
assert dbReopened.committed == 4

// After simulated crash after P2 commit:
assert dbReopened.cursor == C2
assert dbReopened.committed == 7
~~~

**Số record duy nhất = 12**, không phải 15 nếu P2 được replay. Cần đếm đúng identity trong job/snapshot, không đơn thuần cộng số bản ghi nhận được qua các attempt.

### 19.3. Kotlin: kiểm thử bộ quyết định resume thuần

~~~kotlin
data class ResumePoint(
    val nextCursor: String,
    val committed: Int,
    val total: Int,
    val status: String
)

sealed interface ResumeDecision {
    data class Fetch(val cursor: String) : ResumeDecision
    data object NoOpDone : ResumeDecision
    data object NoOpCancelled : ResumeDecision
    data object WaitForAuth : ResumeDecision
    data object WaitForConditions : ResumeDecision
    data object CancelPending : ResumeDecision
    data object PermanentFailure : ResumeDecision
    data object Reconcile : ResumeDecision
}

fun decideResume(point: ResumePoint): ResumeDecision =
    when {
        point.status == "DONE" -> ResumeDecision.NoOpDone
        point.status == "CANCELLED" -> ResumeDecision.NoOpCancelled
        point.status == "CANCEL_REQUESTED" ->
            ResumeDecision.CancelPending
        point.status == "FAILED_PERMANENT" ->
            ResumeDecision.PermanentFailure
        point.status == "WAITING_FOR_AUTH" ->
            ResumeDecision.WaitForAuth
        point.status == "WAITING_FOR_NETWORK" ||
            point.status == "RETRY_PENDING" ->
            ResumeDecision.WaitForConditions
        point.status == "NEEDS_RECONCILIATION" ->
            ResumeDecision.Reconcile
        else -> ResumeDecision.Fetch(point.nextCursor)
    }
~~~

Hàm này **không tự kiểm tra permission/DB transaction/cursor validity, thời điểm retry hoặc network status**, chỉ giúp test quyết định UI/executor sau khi repository đã load một checkpoint hợp lệ. `WaitForConditions` không tự kích hoạt request; scheduler và policy phải xác nhận mạng/`nextEligibleAt` trước khi chạy lại. Với state lạ hoặc lease chưa hợp lệ, production cần kiểm tra thêm thay vì mặc định Fetch.

### 19.4. Kotlin JUnit: các checkpoint cơ bản

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ResumeDecisionTest {
    @Test
    fun afterP1FetchesP2() {
        assertEquals(
            ResumeDecision.Fetch("C1"),
            decideResume(ResumePoint("C1", 4, 12, "RUNNING"))
        )
    }

    @Test
    fun afterP2FetchesP3() {
        assertEquals(
            ResumeDecision.Fetch("C2"),
            decideResume(ResumePoint("C2", 7, 12, "RUNNING"))
        )
    }

    @Test
    fun doneIsNoOp() {
        assertEquals(
            ResumeDecision.NoOpDone,
            decideResume(ResumePoint("END", 12, 12, "DONE"))
        )
    }

    @Test
    fun authFailureDoesNotFetch() {
        assertEquals(
            ResumeDecision.WaitForAuth,
            decideResume(ResumePoint("C2", 7, 12, "WAITING_FOR_AUTH"))
        )
    }
}
~~~

**UNIT PASS không chứng minh process death recovery của WorkManager.** Test state function cần được bổ sung bằng transaction/DB file tests và Android device tests tương ứng. Các trạng thái hủy, lỗi vĩnh viễn và snapshot mismatch không được bỏ qua trong code thật.

### 19.5. Swift XCTest: quyết định tiếp tục sau khi đọc persisted checkpoint

~~~swift
import XCTest

enum ResumeAction: Equatable {
    case fetch(String)
    case noOp
    case waitForAuth
    case waitForConditions
    case reconcile
}

func resumeAction(
    cursor: String,
    status: ImportStatus
) -> ResumeAction {
    switch status {
    case .done, .cancelled, .failedPermanent:
        return .noOp
    case .waitingForAuth:
        return .waitForAuth
    case .waitingForNetwork, .retryPending:
        return .waitForConditions
    case .needsReconciliation:
        return .reconcile
    case .cancelRequested:
        return .noOp
    default:
        return .fetch(cursor)
    }
}

final class CheckpointResumeTests: XCTestCase {
    func testResumeAfterP2() {
        XCTAssertEqual(
            resumeAction(cursor: "C2", status: .running),
            .fetch("C2")
        )
    }

    func testDoneHasNoSideEffect() {
        XCTAssertEqual(
            resumeAction(cursor: "END", status: .done),
            .noOp
        )
    }
}
~~~

Ví dụ giả định enum `ImportStatus` đã được khai báo ở mục 11. `XCTest` xác nhận **logic state**, không xác nhận BGTask được iOS gọi sau app kill. Cần test DB persisted, cancellation và device OS riêng.

### 19.6. Test transaction với fake failure injection

Một test cấp repository có thể đặt **fault injection point**:

~~~text
function commitPage(page, faultAt):
  beginTransaction
  upsert E05
  if faultAt == AFTER_E05 -> throw simulatedFailure
  upsert E06
  upsert E07
  update checkpoint C2,7
  commitTransaction
~~~

Sau `AFTER_E05`, assert:

- `E05` không commit nếu transaction rollback.
- `checkpoint=C1,4/12` còn nguyên.
- Replay P2 thành công và tạo `C2,7/12`.

Không gọi lỗi giả được catch trước commit là “process death thật”; nó là **test transaction rollback**. Thêm một test **reopen file DB** và **process termination device** nếu muốn chứng minh các ranh giới sâu hơn.

### 19.7. Test server ACK lost

Fake server:

~~~text
POST operationKey=K7, payloadHash=H
  server records one effect and receipt
  fake network drops ACK to client

client sees timeout:
  local outbox K7 remains pending

client restarts:
  sends same K7/H or queries status
server:
  returns existing receipt, does not create second effect
client:
  commits ACKED in local DB
~~~

Kiểm tra **server effect count = 1** và **local outbox ACKED**, đồng thời request count có thể là 2. Đây là bằng chứng **idempotent business effect**, không phải “HTTP chỉ gửi đúng một lần”.

### 19.8. Test UI không đánh đồng các nguồn trạng thái

~~~text
Given:
  local checkpoint C2,7/12
  WorkInfo state ENQUEUED
  network unavailable

Expected:
  "Đã lưu 7/12 trên thiết bị; chờ tiếp tục"
NOT:
  "Đang gửi 58% lên server"
NOT:
  "Đồng bộ thành công"
NOT:
  "Chưa có dữ liệu"
~~~

Tương tự với iOS: **BGTask chưa được OS gọi** không làm mất checkpoint 7/12; UI có thể hiển thị trạng thái chờ và cho foreground resume khi user chủ động yêu cầu.

### 19.9. Những điều unit tests chưa đủ sức chứng minh

Unit tests và fake gateway chưa xác nhận:

1. Android WorkManager có thể được OS stop/khởi chạy lại trên từng OEM/target trong điều kiện pin/kết nối thực.
2. iOS BGTaskScheduler thực tế cho running window, expiration và relaunch như thế nào trên thiết bị/OS đang hỗ trợ.
3. Background URLSession upload file thật được server nhận/ACK và restore khi app relaunch.
4. Data Protection/Keystore/Keychain đúng khi thiết bị khóa/logout.
5. Server production idempotency và expiry window của operation IDs.
6. Tất cả log/analytics đã được privacy review.

Báo cáo **NOT RUN** cho những tầng chưa thử; không dùng lời kết luận quá phạm vi bằng chứng.

## 20. Checklist thiết kế và nghiệm thu tính năng tác vụ nền

### 20.1. Mô hình công việc

- [ ] Mỗi công việc có **jobId** ổn định và **ownerScope** xác thực.
- [ ] Phân biệt rõ **scheduler state**, **business state**, **UI progress** và **remote acknowledgement**.
- [ ] Tác vụ có thể bị ngắt ở **bất kỳ await/IO/transaction boundary**.
- [ ] Không giữ checkpoint cuối chỉ trong ViewModel/`@State`/`SavedStateHandle`/`WorkInfo.progress`.
- [ ] Có definition rõ cho `DONE`, `FAILED_PERMANENT`, `WAITING_FOR_AUTH`, `CANCEL_REQUESTED` và `NEEDS_RECONCILIATION`.
- [ ] Khi chưa biết `total`, UI hiển thị indeterminate progress, không chia cho 0 hoặc giả 100%.
- [ ] Khi `total`/snapshot thay đổi, có version/reconciliation policy.
- [ ] Không hứa OS sẽ chạy task đúng giờ hay giữ một coroutine sống qua process death.
- [ ] Force-stop/force-quit/reboot/process death/rotation được **phân biệt** trong tài liệu/test.
- [ ] Nếu job kéo dài, chia thành **bounded chunks** phù hợp scheduler/platform.

### 20.2. Checkpoint và transaction

- [ ] Checkpoint lưu **cursor hoặc stable ID**, số mục commit, trạng thái, version/snapshot khi cần.
- [ ] Dữ liệu page và cursor/count được commit **trong cùng transaction** nếu cùng database.
- [ ] Không cập nhật cursor trước khi dữ liệu được commit.
- [ ] Transaction không giữ lock DB khi đang chờ network.
- [ ] Có unique key/upsert version policy, không cộng duplicate sau replay.
- [ ] Có CAS/lease/fencing hoặc serialization có căn cứ cho executor cạnh tranh.
- [ ] Cursor expired/invalid không bị lặng lẽ bỏ qua; có `NEEDS_RECONCILIATION`.
- [ ] WorkManager input `Data`/BGTask identifiers chỉ mang IDs nhỏ, không phải payload lớn/secrets.
- [ ] Schema migration giữ dữ liệu chưa đồng bộ hoặc có protocol phục hồi.
- [ ] Staged files và DB references có cleanup/orphan reconciliation.
- [ ] Progress “đã lưu” chỉ phát sau transaction commit.
- [ ] Checkpoint sau restart được đọc từ storage thật, không từ biến bộ nhớ.

### 20.3. Remote side effects và outbox

- [ ] Mỗi mutation/upload có **operationId/idempotency key** ổn định đúng business scope.
- [ ] Server hỗ trợ dedup/conditional update/status query theo contract đã kiểm chứng.
- [ ] HTTP timeout/lost ACK không bị giả thành `remoteNotCommitted`.
- [ ] HTTP success/bytes transferred không tự bằng business DONE nếu chưa kiểm tra receipt.
- [ ] Outbox `IN_FLIGHT` có đường phục hồi sau stale lease/death.
- [ ] Không dùng key mới khi retry cùng operation rồi tạo duplicate side effects.
- [ ] Payload/version conflict được từ chối hoặc giải theo policy, không silent overwrite.
- [ ] User cancel không bị mô tả là tự động rollback remote effect đã commit.
- [ ] File upload resume/range download chỉ làm theo protocol server/OS thực sự hỗ trợ.
- [ ] Retry chờ user intent đúng; không tiếp tục dưới tài khoản mới.

### 20.4. Android WorkManager

- [ ] Chọn WorkManager cho **deferrable durable work**, không dùng làm cron realtime.
- [ ] Dùng unique work theo identity nghiệp vụ và xử lý duplicate schedule.
- [ ] `CoroutineWorker` **đọc checkpoint mới từ Room** mỗi lần chạy.
- [ ] Có `WorkerFactory/Hilt` hoặc cơ chế injection phù hợp worker constructor.
- [ ] `Constraints` không bị hiểu thành chứng minh backend/auth sẵn sàng.
- [ ] `setProgress` phục vụ quan sát khi running, **không thay durable DB checkpoint**.
- [ ] `CancellationException` không bị catch-all nuốt.
- [ ] `Result.retry()` chỉ cho lỗi retryable, có budget/deadline.
- [ ] Nếu DB job PENDING nhưng enqueue bị bỏ dở, startup/scheduling reconciliation có thể sửa.
- [ ] Có test activity recreation, process death, constraints stop, force-stop và reboot theo OS target.
- [ ] Foreground/long-running work nếu dùng có notification, FGS type và policy đúng phiên bản.
- [ ] UI kết hợp WorkInfo với DB mà không đánh đồng `SUCCEEDED` với business DONE.

### 20.5. iOS/iPadOS

- [ ] BGTaskScheduler identifiers, permitted identifiers và capabilities được cấu hình theo OS.
- [ ] `BGTaskScheduler.submit` có error handling, không mặc định đã được scheduler nhận.
- [ ] `earliestBeginDate` không được quảng bá là giờ chạy chắc chắn.
- [ ] Handler có expiration cancellation và bounded workload; không chỉ lưu checkpoint ở expiration.
- [ ] `BGTask.setTaskCompleted(success:)` được gọi đúng protocol, không nhầm chunk success với business completion.
- [ ] Checkpoint nằm trong Core Data/SQLite/SwiftData có transaction thực, không chỉ Codable/@State.
- [ ] Main/background contexts/actors không sử dụng đối tượng sai queue.
- [ ] Data Protection/file availability khi máy khóa được kiểm tra theo feature.
- [ ] Background URLSession dùng session identifier, delegate và file-backed upload hợp lệ nếu cần.
- [ ] Có mapping OS transfer task → outbox operationId và kiểm tra server receipt.
- [ ] App relaunch/scene restoration không khiến kết quả từ scene A ghi vào scene B.
- [ ] Hành vi force-quit, thiết bị khóa, Background App Refresh và OS scheduling được báo cáo đúng phạm vi.

### 20.6. Dữ liệu người dùng và bảo mật

- [ ] Jobs, checkpoints, outbox, files được phân vùng theo đúng account/workspace/tenant.
- [ ] Không chuyển payload A sang B khi login mới trong lúc callback cũ còn về.
- [ ] Backend kiểm tra authorization trên từng resource/operation.
- [ ] Token/secret không nằm trong WorkManager Data, BGTask ID, notification hay logs.
- [ ] Outbox/draft có retention và deletion/cancel semantics, không xóa bừa dữ liệu chưa ACK.
- [ ] Dữ liệu tạm/staged file được bảo vệ, dọn orphan theo policy.
- [ ] Không tiếp tục lấy dữ liệu nhạy cảm nếu permission/consent đã bị thu hồi.
- [ ] Không hạ OS file protection chỉ để background task chạy dễ hơn.
- [ ] Logs/telemetry chỉ mang opaque IDs, state/error categories và counts đủ dùng.
- [ ] Có quy trình xử lý khi app clear data/uninstall và local checkpoint mất.

### 20.7. Bằng chứng kiểm thử

- [ ] Đã test P1→P2→P3 với **0→4→7→12** trên fixture.
- [ ] Đã test chết trước P2 commit và sau P2 commit **độc lập**.
- [ ] Đã test unique IDs/replay không tăng `committedCount` sai.
- [ ] Đã test CAS khiến executor cũ không ghi lùi checkpoint.
- [ ] Đã test lost ACK trước/sau app persist và server effect count một lần.
- [ ] Đã test recovery từ **file DB reopened**, không chỉ in-memory store.
- [ ] Đã test scheduler/OS thực trên những thiết bị/version được công bố.
- [ ] Đã test auth 401/403, network 429/503, cursor expired và cancellation.
- [ ] Đã test UI phân biệt local committed và remote ACKED.
- [ ] Đã test account switch, logout, user cancel và privacy logs.
- [ ] Test report ghi **Actual, PASS/FAIL/NOT RUN, environment và known limitations** trung thực.

### 20.8. Mười câu hỏi chặn release

1. Nếu app chết đúng sau **server commit nhưng trước local ack**, làm thế nào không tạo duplicate effect?
2. Nếu app chết đúng sau **local commit nhưng trước UI update**, UI lấy lại 7/12 từ đâu?
3. Nếu một record bị gửi lại ở trang cũ, số đếm có tăng sai không?
4. Nếu hai executor cùng đọc C1,v9, ai bảo đảm cursor không đi lùi?
5. Nếu worker nhận `401`, app có tiếp tục gửi hàng trăm request bằng token cũ không?
6. Nếu user **force-quit**, câu hứa hoàn tất đúng giờ trên UI có cơ sở không?
7. Nếu URLSession báo 100% bytes, đã có bằng chứng server **ACK** chưa?
8. Nếu dữ liệu A còn chờ, B login có thấy hoặc upload dữ liệu A không?
9. Nếu app update schema, outbox chưa gửi có bị xóa không?
10. Báo cáo kiểm thử có tách **unit/checkpoint integration/process death/device/server** hay không?

Nếu chưa có câu trả lời có chứng cứ cho các trường hợp ACK mơ hồ, transaction và cross-account, không đủ cơ sở tuyên bố **“đồng bộ luôn hoàn tất đúng một lần”**.

## 21. Tài liệu tham khảo và tổng kết

### 21.1. Android: tác vụ nền, Room và lifecycle

- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tổng quan điều phối durable work, constraints, unique work, retry và hệ thống lập lịch.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): cấu hình work request, delay, constraints và backoff.
- [Android Developers — WorkManager state](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/states-and-observation): `WorkInfo` và quan sát trạng thái work.
- [Android Developers — WorkManager progress](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe): quan sát tiến độ khi task đang chạy; không thay nghiệp vụ checkpoint trong DB.
- [Android Developers — CoroutineWorker](https://developer.android.com/reference/androidx/work/CoroutineWorker): coroutine work, cancellation, progress.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): local persistence, DAO, transaction và migrations.
- [Android Developers — WorkManager long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running): foreground execution/long-running work và giới hạn nền tảng.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): repository, data/UI layers, nguồn sự thật và lifecycle state.
- [Android Developers — App testing](https://developer.android.com/training/testing): unit, instrumentation và device testing.

### 21.2. Apple: BGTaskScheduler, BackgroundTasks và URLSession

- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): BGTaskScheduler, BGAppRefreshTask, BGProcessingTask và constraints.
- [Apple Developer — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler): đăng ký, submit và xử lý tác vụ được OS cho chạy.
- [Apple Developer — BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask): loại tác vụ xử lý nền được phép.
- [Apple Developer — BGProcessingTaskRequest](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtaskrequest): yêu cầu task với network/power conditions.
- [Apple Developer — URLSession background transfers](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:)): cấu hình background session.
- [Apple Developer — Downloading files in the background](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask): download tasks và resume theo semantics nền tảng.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): persistent contexts, background operations và transactions.
- [Apple Developer — Data Protection](https://developer.apple.com/documentation/security/protecting_the_user_s_privacy): bảo vệ dữ liệu người dùng và file access trong trạng thái thiết bị khác nhau.
- [Apple Developer — Swift Concurrency](https://developer.apple.com/documentation/swift): kiểm soát async tasks, cancellation và actor isolation.

### 21.3. Mạng, durability và bảo mật

- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): tính nguyên tử, commit/rollback và isolation khi ghi dữ liệu.
- [SQLite — UPSERT](https://www.sqlite.org/lang_upsert.html): upsert theo unique key; cần thêm version policy cho conflicts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status, `Retry-After`, conditional requests và caching semantics liên quan.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429, 428 và các status hỗ trợ rate/conditional protocol.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): các rủi ro API, resource/object authorization và kiểm soát usage.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): kiểm tra quyền truy cập resource tại backend.
- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/): bảo vệ local storage, privacy và communication.
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/): kiểm thử Android/iOS và dữ liệu nhạy cảm.

**Lưu ý về phiên bản và tính chính xác:** API, target SDK constraints, OS background execution, URLSession handoff, Room/SwiftData transaction behavior và cửa hàng ứng dụng có thể thay đổi theo phiên bản. Các đoạn Kotlin/Swift trong bài là **ví dụ kiến trúc, chưa build/run trên thiết bị thật**; cần kiểm tra tài liệu phiên bản thư viện/OS đang dùng và chạy test đúng môi trường trước production. Những liên kết cung cấp nguồn tham khảo, **không phải chứng nhận đã chạy toàn bộ ví dụ**.

### 21.4. Mười quy tắc nhớ

1. **Process có thể chết, dữ liệu đã commit phải sống.**
2. **Checkpoint thuộc repository**, không chỉ nằm trong Worker/ViewModel/@State.
3. **Record + cursor + count** cần transaction nhất quán.
4. **Restart đọc checkpoint**, không restart cứng từ trang đầu hoặc dòng code cũ.
5. **Stable identity/upsert** giúp replay không nhân bản dữ liệu.
6. **Server ACK và idempotency key** giải quyết cửa sổ mất phản hồi của remote side effect.
7. **Scheduler state khác business state**, và progress UI chỉ mô tả điều đã có bằng chứng.
8. **Android WorkManager và iOS BGTaskScheduler không phải cron chính xác**; OS quyết định thời gian chạy.
9. **Retry có budget và owner**, không retry 401/409 vô hạn hay chuyển dữ liệu A sang B.
10. **Test điểm chết thực và báo phạm vi bằng chứng**, không gọi fake unit test là OS recovery pass.

### 21.5. Kết luận

**Khả năng phục hồi tác vụ nền không đến từ việc giữ ứng dụng luôn chạy, mà từ việc chia công việc thành những bước có thể thực hiện lại, ghi checkpoint bền đúng lúc và giữ side effects idempotent.** Với fixture nhập ba trang, sau khi đã commit P2, checkpoint là **C2, 7/12**; dù process chết trước khi UI hay scheduler biết, lần chạy tiếp theo phải đọc từ storage và xử lý **P3**, không ghi trùng E01–E07 hoặc bỏ E08–E12. Nếu chết trước transaction P2, checkpoint vẫn **C1, 4/12** và replay P2 là hành vi đúng.

Android WorkManager hỗ trợ xếp lịch công việc bền nhưng **Room/SQLite mới lưu được tiến độ nghiệp vụ có ranh giới transaction**. iOS BGTaskScheduler cho cơ hội xử lý nền khi hệ thống cho phép, còn Core Data/SQLite/SwiftData lưu trạng thái khôi phục; background URLSession hỗ trợ chuyển tệp trong phạm vi riêng nhưng **không tự xác nhận business ACK**. Những cửa sổ mất ACK, thiếu mạng, token hết hạn, process death, task expiration và đổi tài khoản đều đòi idempotency, retry có giới hạn, owner checks và kiểm thử thực tế.

Một thiết kế đáng tin cậy phải có thể trả lời từ storage sau restart: **“Đã commit gì, cái gì còn thiếu, tác vụ nào có thể chạy lại an toàn, và bằng chứng nào xác nhận đã hoàn tất?”** Khi trả lời được bốn câu đó, ứng dụng có thể ngừng/chạy lại mà không đánh mất tiến độ, không tăng side effect ngoài ý muốn và không đưa ra lời hứa sai về thời điểm hệ điều hành sẽ chạy tác vụ nền.
