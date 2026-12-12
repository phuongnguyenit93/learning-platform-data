# Giới hạn kích thước, số file và quota

## Mục tiêu và phạm vi

Upload file là một luồng nhận dữ liệu không tin cậy, có thể tiêu thụ nhiều loại tài nguyên cùng lúc: băng thông, bộ nhớ, CPU, dung lượng tạm, object storage, database metadata, hàng đợi quét và năng lực xử lý file. Chỉ giới hạn kích thước từng file là chưa đủ. Một request có thể chứa hàng nghìn file nhỏ; một người dùng có thể gửi nhiều request đồng thời; một archive nhỏ có thể giải nén thành dữ liệu rất lớn; hoặc một file hợp lệ về kích thước có thể khiến image/PDF parser dùng quá nhiều CPU và RAM.

Giới hạn cần được thiết kế theo nhiều chiều: tổng kích thước request, kích thước mỗi file, số file mỗi request, tổng số file và dung lượng theo người dùng/tenant, số upload đang chạy, tốc độ tiếp nhận, kích thước sau giải nén và ngân sách xử lý nội dung. Các giới hạn phải được áp dụng nhất quán ở gateway, ứng dụng, storage và worker xử lý.

Bài học thuộc chương **File và path input** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Với file input, mục tiêu là ngăn upload làm cạn tài nguyên, vượt quota, tạo nhiều bản sao ngoài kiểm soát hoặc chiếm dụng worker/storage, đồng thời duy trì tính toàn vẹn của quota khi có upload đồng thời và retry.

Nguyên tắc cốt lõi:

- Đặt giới hạn ở nhiều lớp và đo trên byte thực tế, không tin kích thước client khai báo.
- Phân biệt giới hạn của một request, một file, một user/tenant và toàn hệ thống.
- Tính cả file đang upload, file tạm, bản dẫn xuất và dữ liệu sau giải nén vào ngân sách thích hợp.
- Dùng reservation/quota accounting nguyên tử để nhiều upload đồng thời không vượt hạn mức.
- Giải phóng reservation và file tạm khi upload thất bại, bị hủy hoặc hết hạn.
- Từ chối sớm khi vượt giới hạn; không đợi ghi hết file hoặc giải nén xong mới kiểm tra.

## 1. Các lớp giới hạn cần có

Một hệ thống upload thường cần nhiều giới hạn độc lập. Không nên gom tất cả thành một `maxUploadSize` duy nhất.

| Giới hạn | Phạm vi đo | Rủi ro được kiểm soát |
| --- | --- | --- |
| Request body limit | Tổng byte của toàn HTTP request, gồm multipart boundary/header và mọi part | Request quá lớn làm cạn network buffer, memory hoặc parser. |
| Per-file size | Byte thực tế của từng file | Một file đơn lẻ quá lớn. |
| Files per request | Số file part trong một request | Nhiều file nhỏ tạo áp lực parser, metadata và scanning. |
| Aggregate upload size | Tổng byte file trong một request hoặc một batch | Nhiều file vừa phải cộng lại thành payload lớn. |
| User/tenant storage quota | Tổng byte đã dùng cộng byte đang được reserve | Một principal chiếm hết storage. |
| File-count quota | Số object đang lưu hoặc đang xử lý theo user/tenant | Hàng triệu file nhỏ gây áp lực metadata, listing và backup. |
| In-flight upload limit | Số upload/session đang hoạt động | Nhiều upload đồng thời chiếm connection, file descriptor và temp storage. |
| Rate limit | Byte/file/request trong khoảng thời gian | Upload liên tục gây quá tải hoặc lạm dụng. |
| Expanded-size limit | Byte sau giải nén hoặc sau chuyển đổi | Archive bomb, decompression bomb và file có kích thước logic lớn. |
| Processing budget | CPU, RAM, wall-clock, pixel/page/record count | Parser hoặc converter tiêu thụ tài nguyên quá mức. |

Giới hạn cần có đơn vị rõ ràng. Dùng byte (không phải ký tự) cho kích thước; quy định MB theo decimal hay MiB theo binary; tránh tên cấu hình mơ hồ như `maxSize=10`. Ví dụ `maxFileBytes`, `maxRequestBytes`, `maxFilesPerRequest` và `tenantStorageQuotaBytes` dễ review hơn.

### 1.1. Request limit khác file limit

Multipart request có overhead: boundary, part headers, field text và nhiều file. Nếu giới hạn mỗi file là 10 MiB nhưng cho phép 100 file, request body có thể lớn hơn rất nhiều. Ngược lại, request limit quá thấp có thể từ chối một batch hợp lệ dù từng file đều nằm trong giới hạn.

Thiết lập phải nhất quán theo quan hệ:

- `maxRequestBytes` phải đủ cho số file tối đa và overhead hợp lý.
- `maxAggregateFileBytes` không vượt quá request budget sau khi trừ phần overhead.
- `maxFileBytes` không vượt quá aggregate limit.
- Gateway/proxy limit không được thấp hơn một cách bất ngờ so với hợp đồng API, nếu không client sẽ nhận lỗi khác nhau tùy đường đi.

Ví dụ một endpoint có thể cho tối đa 5 file, mỗi file 8 MiB, tổng file 20 MiB và request body 21 MiB để dành chỗ cho multipart overhead. Các con số chỉ là ví dụ; sản phẩm phải chọn theo loại file, năng lực hạ tầng và nhu cầu nghiệp vụ.

### 1.2. File count quan trọng ngang byte count

Nhiều file rất nhỏ vẫn có thể tạo ra:

- Nhiều row metadata, object key và permission record.
- Nhiều lần gọi antivirus/content scanner.
- Nhiều file descriptor và thao tác filesystem.
- Nhiều thumbnail/preview/conversion job.
- Tốn chi phí listing, backup, replication và retention.

Do đó cần giới hạn số file trong một request, tổng file theo user/tenant, số file pending scan và số job xử lý đồng thời. Không chỉ giới hạn tổng byte.

## 2. Đo kích thước đúng cách

### 2.1. Không tin Content-Length hoặc metadata client

Client có thể khai báo `Content-Length`, multipart part header hoặc metadata file không đúng. Với transfer coding hoặc streaming request, tổng body cũng có thể chưa biết trước. Server phải đếm byte thực tế khi đọc stream.

Quy tắc:

- Dùng HTTP server/proxy giới hạn tổng request body ở tầng framing.
- Multipart parser cần giới hạn riêng tổng request, số part, header bytes và từng file part.
- Đếm byte thực tế trong stream khi ghi file; dừng ngay khi vượt `maxFileBytes` hoặc `maxAggregateFileBytes`.
- Không dùng `File.size` do client gửi trong JSON làm số liệu quota có thẩm quyền.
- Kiểm tra kích thước sau khi server nhận đủ byte và trước khi chuyển file sang trạng thái sẵn sàng.
- Nếu có nén hoặc archive, tính thêm kích thước sau giải nén/chuyển đổi.

`Content-Length` hữu ích để từ chối sớm khi giá trị hợp lệ đã vượt request limit, nhưng vẫn phải đếm byte thực tế. Nếu header thiếu, sai hoặc body streaming, giới hạn phải hoạt động như nhau.

### 2.2. Multipart parser cũng cần giới hạn

Không chỉ file payload mới tốn tài nguyên. Multipart có thể chứa nhiều field text, part header rất dài hoặc số lượng part lớn. Cấu hình parser cần giới hạn:

- Tổng request bytes.
- Số part tổng cộng và số file part.
- Số field text và kích thước mỗi field.
- Độ dài part header và filename parameter.
- Kích thước từng file và tổng byte file.
- Thời gian nhận request và thời gian idle giữa các chunk.

Không parse toàn bộ multipart vào RAM rồi mới kiểm tra. Ưu tiên streaming parser ghi vào vùng tạm có quota, áp dụng backpressure và hủy parse ngay khi vượt giới hạn.

### 2.3. Đếm byte sau khi serialize/chuyển đổi

Với dữ liệu được server tạo ra như thumbnail, PDF preview, transcoded video hoặc normalized image, kích thước đầu ra có thể khác file gốc. Quota storage nên tính theo byte thực tế của object được lưu; quota processing nên tính theo cả input và output tạm trong thời gian xử lý.

Không giả định ảnh đầu ra luôn nhỏ hơn ảnh đầu vào hoặc PDF tối ưu luôn nhỏ hơn file gốc. Đặt output limit riêng cho mỗi bước chuyển đổi và dừng nếu vượt ngân sách.

## 3. Thiết kế quota theo user, tenant và toàn hệ thống

Quota trả lời câu hỏi ai được phép chiếm bao nhiêu tài nguyên trong một khoảng thời gian hoặc trong toàn bộ vòng đời dữ liệu. Một hệ thống nhiều tenant thường cần quota ở nhiều tầng:

| Scope | Ví dụ quota | Mục đích |
| --- | --- | --- |
| Request | 20 MiB và tối đa 5 file | Giới hạn một thao tác upload. |
| User | 500 MiB và 2.000 file đang lưu | Tránh một user chiếm toàn bộ phần tenant. |
| Tenant/workspace | 50 GiB và 100.000 file | Giới hạn tổng tài nguyên khách hàng. |
| Organization/account | Tổng dung lượng các workspace | Kiểm soát hợp đồng hoặc billing. |
| System | Storage budget, ingest rate, queue depth | Bảo vệ năng lực toàn nền tảng. |

Quota có thể dựa trên tổng dung lượng, số object, dung lượng đang chờ xử lý, số upload đồng thời, tốc độ upload theo giờ/ngày hoặc tổng dung lượng lưu giữ. Phải định nghĩa rõ cái gì được tính: file active, quarantine, soft-deleted, version cũ, thumbnail, preview, archive expansion và bản backup.

### 3.1. Dung lượng đã dùng và dung lượng đang reserve

Nếu chỉ kiểm tra `used_bytes < quota_bytes` trước khi upload, nhiều request đồng thời có thể cùng thấy còn dung lượng rồi tất cả cùng ghi. Kết quả vượt quota dù mỗi request riêng lẻ đã qua kiểm tra.

Ví dụ: tenant còn 10 MiB; hai request đồng thời mỗi request muốn ghi 8 MiB. Nếu cả hai cùng đọc `used=90 MiB` trên quota 100 MiB trước khi cập nhật, cả hai có thể được chấp nhận và tổng cuối thành 106 MiB.

Giải pháp là quota reservation nguyên tử:

- `used_bytes`: byte của object đã commit và đang được tính quota.
- `reserved_bytes`: byte đã dành cho upload/processing chưa commit.
- Chỉ nhận reservation nếu `used_bytes + reserved_bytes + requested_bytes` không vượt quota.
- Khi upload hoàn tất, chuyển phần reservation tương ứng sang used trong transaction.
- Khi upload thất bại/hủy/hết hạn, giải phóng reservation.

Ví dụ SQL khái niệm:

```sql
UPDATE tenant_quota
SET reserved_bytes = reserved_bytes + :reservation_bytes
WHERE tenant_id = :tenant_id
  AND used_bytes + reserved_bytes + :reservation_bytes <= quota_bytes;
```

Ứng dụng phải kiểm tra số row được cập nhật. Một row nghĩa là reservation thành công; zero row nghĩa là quota không còn đủ hoặc tenant không tồn tại. Thao tác cần chạy trong transaction/locking phù hợp với database. Không thực hiện `SELECT` rồi `UPDATE` tách rời mà không có concurrency control.

### 3.2. Reservation khi kích thước chưa biết

Với streaming upload không có độ dài đáng tin cậy, có hai cách thường dùng:

- Reserve trước mức tối đa được phép cho request/file, sau đó giảm reservation về byte thực tế khi hoàn tất.
- Reserve theo từng chunk/segment bằng thao tác atomic, dừng stream ngay khi tổng reserved vượt quota hoặc per-file limit.

Cách đầu đơn giản nhưng có thể giữ chỗ nhiều hơn cần thiết; cần TTL và giải phóng nhanh khi client ngắt kết nối. Cách thứ hai sử dụng tài nguyên sát hơn nhưng đòi hỏi accounting nhất quán ở mỗi chunk và xử lý retry/idempotency cẩn thận.

Không reserve bằng con số client khai báo rồi bỏ qua việc đếm thực tế. Reservation là ngân sách tối đa cho phép ghi, không phải bằng chứng file thực sự có kích thước đó.

### 3.3. Atomic finalize và release

Khi upload thành công, trạng thái quota và metadata object phải được chuyển nhất quán:

1. Xác minh upload session còn hợp lệ và thuộc đúng tenant/user.
2. Xác minh tổng byte thực tế không vượt reservation và mọi limit khác.
3. Commit object/metadata vào trạng thái pending scan hoặc active theo quy trình.
4. Chuyển reservation sang used bằng transaction hoặc state machine có thể retry an toàn.
5. Đánh dấu upload session hoàn tất và ghi audit event.

Nếu object storage và database không hỗ trợ transaction chung, dùng state machine/idempotent operation và reconciliation job. Không để retry finalize cộng quota hai lần. Cần có operation ID duy nhất, trạng thái rõ và cơ chế đối soát object thực tế với quota ledger.

## 4. Quota cho upload đồng thời và resumable upload

Upload đồng thời có thể đến từ nhiều tab, thiết bị hoặc retry của client. Chỉ giới hạn số request trên một connection không đủ.

Cần cân nhắc:

- Số upload session active trên user/tenant.
- Số byte đang in-flight/reserved.
- Số chunk đồng thời cho mỗi session.
- Tổng chunk đã nhận và tổng chunk được chấp nhận.
- Thời hạn session và thời gian giữ chunk tạm.
- Số retry và idempotency key.
- Số job scan/convert pending.

### 4.1. Resumable/chunked upload

Với upload chia chunk, server nên tạo session ID ngẫu nhiên/khó đoán gắn với owner và tenant đã xác thực. Mỗi chunk phải được kiểm tra:

- Session còn tồn tại, chưa hết hạn và chưa hoàn tất.
- Actor hiện tại có quyền ghi vào session.
- Chunk index/offset đúng hợp đồng; không ghi đè chunk khác tenant.
- Chunk bytes không vượt per-chunk limit.
- Tổng byte cộng dồn không vượt per-file limit và quota reservation.
- Retry cùng chunk được xử lý idempotent, không cộng quota lần hai.

Khi finalize, server xác minh số chunk, offset, tổng byte và checksum nếu có. Không tin tổng kích thước client gửi ở bước finalize; tính lại từ các chunk thực tế.

### 4.2. Giải phóng session bỏ dở

Session upload có thể bị bỏ quên khi browser đóng, mạng mất hoặc client không gửi finalize. Đặt TTL cho session và chunk tạm; background cleanup phải:

- Chỉ xóa dữ liệu thuộc session đã hết hạn và không còn được lease/worker sử dụng.
- Giải phóng reservation đúng một lần.
- Xử lý idempotent để cleanup retry không trừ quota nhiều lần.
- Không xóa object đã commit hoặc session đang hoạt động.
- Ghi metric số session stale, byte tạm và lỗi cleanup.

Không dựa vào client gọi endpoint cancel; server phải tự thu hồi tài nguyên sau TTL.

## 5. Archive, decompression và kích thước sau giải nén

File nén có thể nhỏ khi upload nhưng mở rộng thành hàng GB hoặc chứa hàng trăm nghìn entry. Nếu ứng dụng tự giải nén ZIP/TAR hoặc xử lý định dạng có compression, cần quota cho cả dữ liệu nén và dữ liệu sau giải nén.

Đặt giới hạn riêng:

- Kích thước archive gốc.
- Số entry/file bên trong archive.
- Tổng byte sau giải nén.
- Kích thước tối đa của từng entry.
- Độ sâu archive lồng nhau nếu cho phép.
- Tỷ lệ nén tối đa hoặc chỉ số expansion ratio như một tín hiệu bổ sung.
- CPU, memory và wall-clock time của quá trình giải nén.

Không chỉ dựa vào expansion ratio: một archive lớn có ratio bình thường vẫn có thể vượt quota tuyệt đối. Giới hạn tổng expanded bytes là bắt buộc nếu giải nén vào storage hoặc memory.

### 5.1. Giải nén an toàn

- Giải nén vào vùng tạm riêng, quota riêng, không vào web root hoặc thư mục ứng dụng.
- Đếm byte thực tế khi ghi từng entry; dừng ngay khi vượt limit.
- Giới hạn entry count và kích thước mỗi entry trước khi tạo file.
- Không giữ toàn bộ archive hoặc toàn bộ expanded content trong RAM.
- Kiểm tra path entry sau canonicalization; từ chối absolute path, traversal và entry thoát khỏi root đích.
- Không theo symlink hoặc hardlink từ archive nếu policy không cho phép.
- Đặt timeout, CPU/memory limit và giới hạn concurrency cho extraction worker.
- Chỉ publish file sau khi toàn bộ archive đã qua validation, scanning và policy.

Archive entry có thể chứa tên path độc hại hoặc nhiều file cùng tên. Tạo destination path bằng API filesystem, canonicalize và xác minh vẫn nằm dưới extraction root. Không nối tên entry vào path rồi ghi trực tiếp.

### 5.2. Định dạng ảnh, PDF và media

Không chỉ archive mới có expansion. Một file ảnh có thể khai báo dimensions rất lớn; PDF có thể có nhiều page/object; video có thể có duration hoặc track count bất thường. Giới hạn cần dựa trên workload của parser:

- Image: chiều rộng, chiều cao, tổng pixel, frame count, decoded memory và output dimensions.
- PDF: page count, object count, embedded file count, render time và output size.
- Audio/video: duration, resolution, frame rate, track count, decoded bytes và transcode time.
- Document/office: số sheet/page/embedded object, archive expansion và macro policy.

Đừng chỉ kiểm tra file bytes. Parser có thể giải mã một file nhỏ thành cấu trúc lớn trong memory.

## 6. Quota storage phải tính đúng vòng đời file

Định nghĩa rõ quota tính trên những trạng thái nào. Ví dụ:

| Trạng thái/object | Có tính quota? | Ghi chú thiết kế |
| --- | --- | --- |
| Upload đang nhận | Có, qua reserved/in-flight bytes | Tránh nhiều upload đồng thời vượt quota. |
| File quarantine/chờ scan | Thường có | Dữ liệu đã chiếm storage dù chưa public. |
| File active | Có | Dung lượng lưu chính. |
| Thumbnail/preview/conversion output | Có nếu chiếm storage tính phí hoặc giới hạn | Có thể dùng quota derivative riêng hoặc tính vào tenant total. |
| Version cũ | Theo retention/version policy | Không được quên bản versioned object. |
| Soft-deleted/trash | Theo thời hạn khôi phục | Vẫn chiếm dung lượng cho tới khi xóa vật lý. |
| Backup/replica | Có thể thuộc system quota riêng | Phân biệt quota người dùng với hạ tầng backup. |
| Temporary chunk/failed upload | Có qua temporary quota và TTL | Phải được cleanup tự động. |

Thông báo quota cho người dùng nên phân biệt dung lượng đã dùng, đang reserve, có thể giải phóng và giới hạn tối đa. Không hiển thị dữ liệu của tenant khác hoặc chi tiết storage nội bộ.

### 6.1. File delete và quota release

Khi xóa file, không nhất thiết object biến mất ngay. Object storage có thể soft-delete, versioning, replication hoặc lifecycle delay. Chỉ giảm `used_bytes` khi trạng thái quota theo policy thực sự được giải phóng.

Thiết kế nên:

- Dùng trạng thái `deleting`/`deleted`/`purged` hoặc ledger event để theo dõi.
- Giảm quota đúng một lần khi object được tính là đã giải phóng theo contract.
- Xử lý retry delete idempotent.
- Nếu trash có retention, tiếp tục tính dung lượng hoặc hiển thị phần đang giữ.
- Reconcile quota ledger với object inventory định kỳ.

Không giảm quota ngay khi API trả 202 nếu object vẫn tồn tại và chính sách tính quota chưa cho phép giải phóng. Ngược lại, không giữ quota vô thời hạn sau khi object đã được purge thành công.

## 7. Tổ chức storage và file tạm

Upload cần vùng tạm để nhận, scan và xử lý trước khi publish. Vùng này cũng phải có quota và cleanup:

- Dùng storage riêng cho quarantine/temp, không ghi file chưa kiểm tra vào web root.
- Đặt filesystem/container volume quota, inode quota và giới hạn file descriptor.
- Dùng tên object do server sinh; filename client chỉ là metadata hiển thị đã validate.
- Tạo file với quyền tối thiểu, không cho thực thi và không cho user khác đọc.
- Tránh ghi đè file hiện có; dùng create-new semantics hoặc object key duy nhất.
- Hạn chế quyền service account tới đúng bucket/prefix cần dùng.
- Dùng lifecycle policy cho abandoned multipart upload và temporary object.
- Giới hạn số file tạm và dung lượng tạm theo tenant/system.

Không dùng tên file client làm storage path. Tên file có thể trùng, chứa separator, Unicode confusable hoặc path traversal. Quota phải gắn với object ID/server key ổn định, không phụ thuộc filename.

### 7.1. Tách quota người dùng và quota hạ tầng

Tenant quota không thay system storage limit. Nhiều tenant cùng upload có thể làm đầy bucket hoặc filesystem trước khi tenant nào vượt quota. Cần:

- System-wide storage budget và cảnh báo dung lượng.
- Reserved capacity cho metadata, logs, quarantine và recovery.
- Per-tenant quota để phân bổ công bằng.
- Global ingest rate/concurrency limit để bảo vệ storage backend.
- Backpressure hoặc từ chối sớm khi storage service gần hết năng lực.

Không cho quota từng tenant cộng lại vượt quá capacity thực tế cộng phần headroom an toàn.

## 8. Kiểm tra quota và giới hạn theo từng tầng

Mỗi tầng nên áp dụng giới hạn phù hợp với vị trí và khả năng quan sát:

| Tầng | Kiểm soát chính |
| --- | --- |
| CDN/WAF/API gateway | Request body bytes, upload rate, connection/time limits, header limits |
| HTTP server/multipart parser | Multipart parts, file count, field size, per-file bytes, aggregate bytes |
| Application/domain service | User/tenant quota, file-count quota, authorization, upload session limits |
| Temporary/quarantine storage | Temp bytes, inode/file count, TTL, storage permissions |
| Archive/media worker | Expanded bytes, entry/page/pixel/duration limits, CPU/RAM/time |
| Object storage | Bucket/prefix capacity, lifecycle, versioning, object count, access policy |
| Background queue | Queue depth, per-tenant concurrency, retry limit, dead-letter policy |

Giới hạn giữa các tầng cần có contract và test. Nếu gateway cho 100 MiB nhưng app chỉ cho 20 MiB, client có thể truyền 100 MiB qua network trước khi bị từ chối ở app. Nếu gateway quá thấp, ứng dụng không thể cung cấp mức upload đã công bố.

Không chỉ dựa vào WAF signature hoặc Content-Length header. Gateway phải đếm request bytes; app phải đếm file part bytes; worker phải đếm expanded/decoded workload.

## 9. Trạng thái upload và xử lý lỗi

Một upload an toàn nên có state machine rõ, ví dụ:

```text
created
  │ reserve quota
  ▼
receiving
  │ body complete + size checks
  ▼
quarantined
  │ scan / inspect / transform
  ▼
ready
  │ publish
  ▼
active

Any failure/cancel/expiry
  └──> rejected or expired -> cleanup -> release reservation
```

Không để file ở trạng thái active ngay khi bytes vừa được ghi. Tùy hệ thống, cần scan malware, kiểm tra file signature, parse an toàn và tạo derivative trước khi publish.

### 9.1. Fail closed khi vượt limit

Khi vượt request/file/count/quota/expanded-size limit:

- Dừng đọc/ghi thêm dữ liệu ngay khi phát hiện.
- Hủy multipart parsing hoặc extraction job.
- Đóng hoặc drain request theo cách HTTP server hỗ trợ; không để body chưa đọc làm lệch connection state.
- Xóa hoặc cách ly temporary object theo quy trình.
- Giải phóng quota reservation một lần.
- Trả lỗi theo hợp đồng API và không tiết lộ quota/usage của tenant khác.
- Ghi event/metric với reason code hữu hạn, không log toàn bộ file.

Không cắt file âm thầm rồi coi upload thành công. File bị truncate có thể hỏng hoặc bị xử lý sai ở bước sau. Nếu sản phẩm hỗ trợ partial upload, phải dùng giao thức resumable có trạng thái và checksum rõ.

### 9.2. Status code và thông báo

Status code phụ thuộc tầng và hợp đồng API:

| Tình huống | Status có thể dùng | Thông báo công khai |
| --- | --- | --- |
| Request body vượt giới hạn HTTP | `413 Content Too Large` | `request_too_large`. |
| File hoặc tổng batch vượt giới hạn upload | `413` theo contract endpoint | Nêu limit công khai có ích, không nêu thông tin nội bộ. |
| Tenant hết storage quota | `413`, `409` hoặc lỗi domain đã chuẩn hóa theo API contract | `storage_quota_exceeded`, có thể kèm phần còn lại nếu user được phép biết. |
| Quá nhiều request/upload trong thời gian ngắn | `429 Too Many Requests` | `upload_rate_limited`; `Retry-After` nếu phù hợp. |
| Media type/file format không hỗ trợ | `415 Unsupported Media Type` hoặc mã validation theo contract | `unsupported_file_type`. |
| Storage backend tạm thời không sẵn sàng | `503 Service Unavailable` | `storage_temporarily_unavailable`; retry chỉ khi an toàn. |

Không có một status HTTP riêng bắt buộc cho mọi loại quota nghiệp vụ. Chọn status theo semantics và giữ nhất quán. Tránh trả `500` cho quota exceeded vì đây là điều kiện dự kiến, không phải lỗi server bất ngờ.

### 9.3. Retry và idempotency

Client có thể retry do timeout dù server đã nhận đủ file. Nếu mỗi retry tạo object và cộng quota mới, quota sẽ bị tính trùng.

- Dùng upload session ID/idempotency key gắn với actor và tenant.
- Retry cùng operation phải trả trạng thái hiện tại hoặc tiếp tục cùng session, không tạo reservation mới ngoài ý muốn.
- Finalize, cancel và cleanup phải idempotent.
- Xác minh checksum/offset để tránh nhận chunk lặp hoặc khác nội dung.
- Đặt TTL cho idempotency record và upload session theo nhu cầu nghiệp vụ.

## 10. Ví dụ kiểm soát quota

### 10.1. Kiểm tra nhiều giới hạn trong một request

```ts
const limits = {
  maxRequestBytes: 21 * 1024 * 1024,
  maxFileBytes: 8 * 1024 * 1024,
  maxAggregateFileBytes: 20 * 1024 * 1024,
  maxFilesPerRequest: 5
};

async function receiveFiles(parts, actor) {
  let fileCount = 0;
  let aggregateBytes = 0;

  for await (const part of parts) {
    if (!part.isFile) {
      validateSmallTextField(part);
      continue;
    }

    fileCount += 1;
    if (fileCount > limits.maxFilesPerRequest) {
      throw uploadLimitError("too_many_files");
    }

    const stored = await streamToQuarantine(part.stream, {
      maxBytes: limits.maxFileBytes,
      onBytes: async (delta) => {
        aggregateBytes += delta;
        if (aggregateBytes > limits.maxAggregateFileBytes) {
          throw uploadLimitError("aggregate_size_exceeded");
        }
        await quota.consumeReservation(actor.tenantId, delta);
      }
    });

    await registerQuarantineObject(actor, stored);
  }
}
```

Đây là pseudo-code để minh họa các lớp kiểm tra; implementation thực tế cần bảo đảm reservation được tạo trước, `consumeReservation` là atomic, và exception ở giữa stream sẽ hủy phần ghi, giải phóng reservation đúng một lần. Parser cũng phải giới hạn request bytes và field/part count trước khi gọi vòng lặp.

### 10.2. Quota reservation với transaction

Luồng domain có thể dùng thao tác atomic:

```ts
async function reserveUpload(tenantId, reservationBytes, uploadId) {
  return database.transaction(async (tx) => {
    const changed = await tx.execute(
      `UPDATE tenant_quota
       SET reserved_bytes = reserved_bytes + ?
       WHERE tenant_id = ?
         AND used_bytes + reserved_bytes + ? <= quota_bytes`,
      [reservationBytes, tenantId, reservationBytes]
    );

    if (changed.rowCount !== 1) {
      throw quotaExceeded();
    }

    await tx.insert("upload_reservation", {
      upload_id: uploadId,
      tenant_id: tenantId,
      reserved_bytes: reservationBytes,
      state: "reserved"
    });
  });
}
```

Pseudo-code cần unique constraint trên `upload_id` và transaction isolation/locking phù hợp. Trong thực tế, cần xử lý trường hợp insert reservation thất bại sau update, retry cùng upload ID, và finalize/release cạnh tranh nhau. Có thể dùng một transaction cập nhật quota và tạo reservation row cùng lúc; không để một bước commit riêng.

### 10.3. Reconciliation

Chạy job đối soát định kỳ giữa:

- Quota ledger (`used_bytes`, `reserved_bytes`, object count).
- Upload session và reservation chưa hết hạn.
- Object inventory thực tế của bucket/prefix.
- Quarantine/temp objects và lifecycle status.
- Derivative, version và soft-deleted object theo quota policy.

Job phải phát hiện reservation mồ côi, object không có metadata, metadata trỏ tới object thiếu và sai lệch byte count. Không tự xóa hoặc sửa dữ liệu chỉ dựa trên một lần đối soát; dùng trạng thái, audit và quy trình repair có thể retry.

## 11. Giám sát và vận hành quota

Metric hữu ích:

- Upload request/file count và byte count theo route/tenant tier.
- Số reservation active, reserved bytes và thời gian giữ reservation.
- Số tenant/user gần hoặc vượt quota.
- Số file pending scan, queue depth và tuổi job lâu nhất.
- Temp/quarantine storage bytes, object count và inode usage.
- Archive expanded bytes, expansion ratio, parser duration và failure reason.
- Tỷ lệ từ chối 413/429/quota exceeded.
- Cleanup success/failure và số session hết hạn chưa giải phóng.
- Storage capacity, error rate và latency của object store.

Metric label nên dùng tenant tier hoặc ID đã kiểm soát theo policy, không dùng filename, raw path hoặc user input tùy ý. Dashboard hỗ trợ vận hành không được hiển thị thông tin quota của tenant khác cho người không có quyền.

Đặt cảnh báo trước khi hệ thống đầy, ví dụ theo ngưỡng storage/quarantine/queue và xu hướng tăng. Global capacity có thể cạn trước quota tenant; cần circuit breaker/backpressure và kế hoạch xử lý khi storage backend không nhận thêm object.

## 12. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Chỉ giới hạn kích thước từng file | Nhiều file nhỏ hoặc nhiều request có thể vượt tổng ngân sách. | Thêm request, aggregate, count và tenant quota. |
| Tin Content-Length hoặc file size do client gửi | Client có thể khai báo sai hoặc bỏ header. | Đếm byte thực tế khi stream. |
| Chỉ kiểm tra quota trước upload bằng SELECT | Request đồng thời cùng chiếm phần quota còn lại. | Atomic reservation/transaction. |
| Không tính file đang upload | Nhiều upload in-flight có thể cùng vượt quota. | Tính reserved bytes và in-flight session. |
| Không giới hạn số file | Metadata, inode, scanner và queue bị quá tải. | Per-request và per-tenant file-count limit. |
| Chỉ giới hạn archive bytes nén | Archive nhỏ có thể giải nén thành dữ liệu rất lớn. | Expanded-byte, entry-count, depth và processing limits. |
| Giải nén vào web root | Path traversal hoặc file chưa kiểm tra có thể bị phục vụ trực tiếp. | Quarantine/temp root riêng và validate path. |
| Ghi toàn bộ upload vào RAM | Memory exhaustion khi nhiều request đồng thời. | Streaming, backpressure và disk/object temp quota. |
| Không cleanup upload bỏ dở | Temp storage và reservation tích tụ. | TTL, cleanup job idempotent và reconciliation. |
| Retry tạo reservation/object mới | Quota bị tính hai lần hoặc file trùng. | Idempotency key và upload state machine. |
| Giảm quota ngay khi soft-delete | Storage vẫn bị chiếm trong retention/trash. | Chỉ release theo trạng thái giải phóng thực tế. |
| Không tính thumbnail/version/preview | Dung lượng thực vượt con số quota hiển thị. | Quy định rõ derivative và version accounting. |
| Dùng filename làm object key | Collision, traversal và quota accounting không ổn định. | Server-generated object ID/key. |
| Dùng 500 cho quota exceeded | Client hiểu nhầm lỗi dự kiến là sự cố server. | Status/domain error ổn định theo API contract. |

## 13. Checklist review

- [ ] Có request body limit ở gateway và server; multipart parser có giới hạn part/header/field.
- [ ] Có max file bytes, aggregate file bytes và files per request.
- [ ] Byte được đếm từ stream thực tế; Content-Length chỉ dùng để từ chối sớm, không phải nguồn quota cuối cùng.
- [ ] Có per-user/per-tenant storage quota, file-count quota và global capacity budget.
- [ ] Quota tính rõ used, reserved, pending/quarantine, version, derivative, trash và temporary objects.
- [ ] Upload đồng thời dùng atomic reservation; không chỉ SELECT rồi UPDATE.
- [ ] Reservation có ID duy nhất, TTL và thao tác finalize/release idempotent.
- [ ] Resumable upload kiểm tra session owner, chunk index/offset, actual bytes, checksum và retry.
- [ ] Archive extraction giới hạn expanded bytes, entry count, per-entry size, depth, CPU/RAM/time và path.
- [ ] Image/PDF/media processing có giới hạn pixel/page/duration/object count và output size.
- [ ] File tạm nằm trong quarantine/temp storage có byte/inode quota, permission và cleanup.
- [ ] Filename client không được dùng trực tiếp làm storage path/object key.
- [ ] File chỉ được publish sau khi scan/validation/processing hoàn tất theo policy.
- [ ] Vượt limit sẽ dừng stream/job, cleanup và release reservation; không fallback hoặc truncate âm thầm.
- [ ] Status code và error code phân biệt size, quota, rate limit, format và storage outage.
- [ ] Retry dùng idempotency; delete/cleanup/finalize không cộng/trừ quota nhiều lần.
- [ ] Có reconciliation giữa quota ledger và object inventory.
- [ ] Có metrics/cảnh báo cho reserved bytes, temp storage, queue, expanded size, quota và cleanup failure.

## Kết luận

Giới hạn upload hiệu quả phải kết hợp request bytes, per-file size, aggregate size, file count, user/tenant quota, in-flight concurrency và chi phí xử lý sau upload. Hãy đếm byte thực tế, giới hạn multipart và archive ngay trong lúc stream, đồng thời dùng quota reservation nguyên tử để tránh race khi nhiều upload chạy cùng lúc. Tính cả quarantine, chunk tạm, thumbnail, version và dữ liệu sau giải nén theo một policy rõ ràng; session bỏ dở phải có TTL và cleanup idempotent. Khi vượt giới hạn, dừng xử lý, thu hồi tài nguyên và trả lỗi theo hợp đồng API. Quota ledger, object inventory, queue và storage capacity cần được đối soát/giám sát để giới hạn công bố luôn phản ánh tài nguyên thực tế.
