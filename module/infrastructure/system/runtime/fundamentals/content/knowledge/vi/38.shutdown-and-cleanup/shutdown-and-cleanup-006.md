# Flush dữ liệu, hoàn tất ghi và giới hạn bảo đảm khi kết thúc

Khi một chương trình dừng, việc gọi hàm ghi hoặc nhận kết quả thành công từ một API chưa chắc có nghĩa dữ liệu đã được lưu bền vững. Dữ liệu có thể vẫn nằm trong buffer của ứng dụng, buffer của thư viện, page cache của hệ điều hành, queue của thiết bị hoặc bộ nhớ đệm của dịch vụ từ xa. Nếu process bị kết thúc đột ngột, máy mất điện hoặc dependency gặp lỗi trước khi các tầng này hoàn tất, một phần dữ liệu có thể mất hoặc chỉ được ghi một phần.

Vì vậy, shutdown cần một quy trình rõ ràng để ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy, flush các buffer, commit transaction, đóng resource và xác nhận những bảo đảm thực sự đã đạt được. Các thao tác này có ý nghĩa khác nhau: **flush** thường đẩy dữ liệu khỏi một buffer; **close** kết thúc việc sử dụng một resource; **commit** hoàn tất một transaction theo hợp đồng của hệ thống; **sync** yêu cầu tầng lưu trữ đồng bộ dữ liệu theo semantics nền tảng; còn **acknowledgement** xác nhận một thành phần khác đã nhận hoặc xử lý dữ liệu ở một mức xác định.

Không có một lời gọi flush chung nào bảo đảm mọi dữ liệu của chương trình đã nằm an toàn trên thiết bị lưu trữ hoặc đã được hệ thống từ xa xử lý. Mức bảo đảm phụ thuộc vào API, filesystem, thiết bị, database, message broker, network protocol, cấu hình replication và failure model. Một thiết kế tốt cần nói rõ dữ liệu nào phải được giữ, dữ liệu nào có thể mất, điểm nào đánh dấu hoàn tất và cách phục hồi khi shutdown không hoàn thành.

Bài học thuộc chương **Dừng và dọn dẹp** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là flush dữ liệu, hoàn tất ghi và hiểu giới hạn của những bảo đảm khi chương trình kết thúc.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao dữ liệu đã ghi qua API vẫn có thể chưa bền vững.
2. Phân biệt application buffer, library buffer, kernel page cache và device cache.
3. Phân biệt write, flush, close, sync, commit và acknowledgement.
4. Giải thích các thuộc tính durability, atomicity, ordering và consistency.
5. Thiết kế shutdown theo các giai đoạn quiesce, drain, flush, close và release.
6. Xử lý partial write, delayed error, timeout và cancellation.
7. Mô tả cách hoàn tất file update, database transaction, log và message queue.
8. Hiểu khác biệt giữa graceful shutdown, forced termination và crash.
9. Đặt deadline và thứ tự đóng resource theo dependency.
10. Thiết kế retry, checkpoint và idempotent cleanup để phục hồi an toàn.
11. Nêu rõ giới hạn của flush và sync khi mất điện hoặc lỗi thiết bị.
12. Kiểm thử khả năng bảo toàn dữ liệu qua shutdown, crash và restart.

## 1. Vì sao ghi thành công chưa có nghĩa dữ liệu đã an toàn?

Một chương trình thường không ghi trực tiếp từng byte xuống thiết bị lưu trữ ngay tại thời điểm gọi API. Dữ liệu có thể đi qua nhiều tầng trung gian nhằm giảm số lần I/O và tăng hiệu năng.

### 1.1. Các tầng buffer thường gặp

Một đường ghi khái quát có thể gồm:

```mermaid
flowchart TD
    A["Application data"] --> B["Application / object buffer"]
    B --> C["Library / runtime buffer"]
    C --> D["Kernel page cache / socket buffer"]
    D --> E["Filesystem / network stack"]
    E --> F["Device controller / remote service"]
    F --> G["Persistent media or committed remote state"]
```

Các tầng này có thể được gộp, bỏ qua hoặc sắp xếp khác nhau tùy API và nền tảng. Ví dụ, một API buffered writer có buffer riêng; một API khác ghi thẳng vào kernel nhưng vẫn đi qua page cache; một database có write-ahead log riêng.

### 1.2. Application buffer

Ứng dụng có thể gom dữ liệu trong bộ nhớ trước khi gọi API bên dưới:
- Gom nhiều record thành một batch.
- Buffer log để giảm syscall.
- Gom output trước khi serialize.
- Giữ dữ liệu trong queue của worker.
- Buffer một phần file đang tạo.

Nếu process crash trước khi buffer được đẩy đi, dữ liệu chỉ tồn tại trong RAM của process có thể mất hoàn toàn.

### 1.3. Library hoặc runtime buffer

Thư viện I/O có thể giữ dữ liệu riêng để tối ưu:
- Buffered file writer.
- Text encoder.
- Compression stream.
- Archive writer.
- Logging framework.
- Database client batch.
- Network client write queue.

Gọi write trên wrapper có thể chỉ sao chép dữ liệu vào buffer của wrapper. Cần biết API nào flush buffer này và lỗi flush được trả về ở đâu.

### 1.4. Kernel buffer và page cache

Sau khi thư viện chuyển dữ liệu cho kernel, kernel có thể giữ dữ liệu trong page cache hoặc socket buffer. Một thao tác ghi thành công thường cho biết kernel đã chấp nhận dữ liệu theo hợp đồng API; nó không tự động chứng minh thiết bị lưu trữ đã ghi xong.

Với file, kernel có thể ghi dirty page xuống filesystem/device sau đó. Với network, kernel có thể xếp dữ liệu vào send buffer để truyền đi sau.

### 1.5. Device cache và remote buffer

Thiết bị lưu trữ có thể có cache riêng. Một số thiết bị có thể báo hoàn tất trước khi dữ liệu được ghi vào media không mất điện, tùy cache policy và khả năng bảo vệ nguồn.

Dịch vụ từ xa cũng có thể nhận dữ liệu vào memory queue trước khi commit hoặc replicate. Một response thành công cần được hiểu theo hợp đồng của dịch vụ đó.

### 1.6. Bản đồ câu hỏi cần đặt ra

Ở mỗi tầng, hãy hỏi:
- Dữ liệu đang được giữ ở đâu?
- API đã xác nhận điều gì?
- Buffer nào còn cần flush?
- Lỗi có thể xuất hiện trễ ở bước nào?
- Điều gì xảy ra nếu process crash?
- Điều gì xảy ra nếu kernel, máy hoặc thiết bị mất điện?
- Thành phần nào có thể xác nhận dữ liệu đã đạt mức bền vững cần thiết?

## 2. Phân biệt write, flush, close, sync, commit và acknowledgement

Các thuật ngữ này thường bị dùng thay thế cho nhau trong giao tiếp hằng ngày, nhưng semantics có thể rất khác.

### 2.1. Write

Write yêu cầu một tầng nhận dữ liệu. Tùy API, kết quả thành công có thể nghĩa là:
- Dữ liệu được sao chép vào buffer của ứng dụng/thư viện.
- Dữ liệu được kernel chấp nhận.
- Một phần dữ liệu đã được ghi.
- Toàn bộ payload được chấp nhận theo hợp đồng API.

Không được giả định mọi write đều ghi toàn bộ buffer. Một số API có thể trả số byte đã xử lý nhỏ hơn yêu cầu; caller cần tiếp tục ghi phần còn lại hoặc xử lý lỗi.

### 2.2. Flush

Flush thường yêu cầu một buffer cụ thể đẩy dữ liệu xuống tầng tiếp theo. Nó không có một semantics thống nhất trên mọi API.

Ví dụ:
- Flush text writer có thể đẩy bytes từ buffer thư viện sang kernel.
- Flush compression stream có thể hoàn tất một block nhưng chưa kết thúc archive.
- Flush logging framework có thể đẩy event tới exporter hoặc file writer.
- Flush network client có thể chuyển bytes sang socket send buffer.

Flush một tầng không nhất thiết flush các tầng bên dưới. Một library flush thành công có thể vẫn để dữ liệu trong kernel page cache hoặc queue của thiết bị.

### 2.3. Close

Close kết thúc việc sử dụng một resource hoặc handle. Close có thể:
- Flush buffer cuối cùng.
- Ghi footer/index của file format.
- Hoàn tất protocol handshake.
- Giải phóng descriptor/handle.
- Báo lỗi ghi trễ.

Nhưng close không mặc định tương đương durable sync. Cần đọc hợp đồng API và kiểm tra lỗi close vì một số lỗi chỉ xuất hiện khi dữ liệu cuối được đẩy xuống.

### 2.4. Sync hoặc durable sync

Sync yêu cầu hệ thống đồng bộ dữ liệu hoặc metadata tới một mức lưu trữ được nền tảng định nghĩa. Các API có thể khác nhau về:
- Nội dung file.
- Metadata như kích thước, quyền hoặc timestamp.
- Directory entry.
- Device cache flush.
- Ordering giữa các thao tác.
- Phạm vi một file hay toàn bộ filesystem.

Không nên giả định tên hàm có chữ sync đồng nghĩa với mọi tầng đã được bảo vệ khỏi mọi dạng mất điện. Semantics phụ thuộc OS, filesystem, mount option, device và hardware contract.

### 2.5. Commit

Commit hoàn tất một transaction theo hợp đồng của transaction manager hoặc dịch vụ:
- Database transaction commit.
- Message broker transaction commit.
- Configuration generation activation.
- Batch import commit.

Commit có thể bảo đảm atomicity và durability trong phạm vi được cấu hình. Ví dụ database có thể xác nhận commit sau khi WAL được ghi theo durability policy, nhưng cấu hình asynchronous commit hoặc replication mode có thể thay đổi mức bảo đảm.

### 2.6. Acknowledgement

Acknowledgement (ack) là xác nhận từ một thành phần khác:
- Server đã nhận request.
- Broker đã nhận message.
- Consumer đã xử lý message.
- Replica đã nhận log entry.
- Client đã nhận response.

Ack chỉ có ý nghĩa theo protocol. Ack “đã nhận vào memory” khác ack “đã commit xuống durable storage”, và khác ack “đã được replica xác nhận”.

### 2.7. Bảng phân biệt

| Thao tác | Ý nghĩa thường gặp | Không tự động bảo đảm |
| --- | --- | --- |
| Write | Gửi dữ liệu tới tầng nhận kế tiếp. | Toàn bộ bytes đã được ghi bền vững. |
| Flush | Đẩy buffer của một tầng xuống tầng dưới. | Các tầng dưới đã sync xuống media. |
| Close | Kết thúc resource, có thể flush và báo lỗi trễ. | Durable storage hoặc remote processing. |
| Sync | Yêu cầu đồng bộ theo semantics của OS/storage API. | Không mất dữ liệu trước mọi lỗi phần cứng hoặc firmware. |
| Commit | Hoàn tất transaction theo contract của hệ thống. | Replication hoặc backup nếu không nằm trong contract. |
| Ack | Thành phần khác xác nhận một trạng thái cụ thể. | Trạng thái mạnh hơn mức ack được định nghĩa. |

## 3. Durability, atomicity, ordering và consistency

Để mô tả kết quả ghi, cần tách các thuộc tính thường được nhắc cùng nhau.

### 3.1. Durability

**Durability** là khả năng giữ lại một thay đổi đã được xác nhận qua một loại failure được nêu rõ. Failure model có thể gồm process crash, OS crash, mất điện, hỏng thiết bị hoặc mất node.

Một hệ thống có thể bảo đảm dữ liệu qua process crash nhưng không bảo đảm qua mất điện. Một database có thể bảo đảm commit trên node hiện tại nhưng chưa bảo đảm replica ở region khác đã nhận.

Vì vậy, câu “đã durable” cần đi kèm câu hỏi: durable trước loại failure nào và ở phạm vi nào?

### 3.2. Atomicity

**Atomicity** nghĩa một thao tác/transaction được quan sát như hoàn tất toàn bộ hoặc không hoàn tất theo contract. Nó không đồng nghĩa dữ liệu đã bền vững.

Ví dụ atomic rename có thể giúp người đọc thấy file cũ hoặc file mới thay vì file đang ghi dở, nhưng nếu chưa sync file và directory metadata, kết quả sau mất điện vẫn phụ thuộc filesystem semantics.

### 3.3. Ordering

**Ordering** là thứ tự mà các thay đổi được ghi nhận hoặc nhìn thấy. Một chương trình có thể cần đảm bảo:
1. Ghi nội dung file.
2. Đồng bộ file.
3. Đổi tên file.
4. Đồng bộ directory.
5. Công bố pointer tới generation mới.

Nếu chỉ thực hiện các bước mà không có ordering guarantee, một crash có thể để lại metadata trỏ tới nội dung chưa được bảo đảm.

### 3.4. Consistency

**Consistency** là việc dữ liệu thỏa invariant hoặc quy tắc của ứng dụng trước và sau transaction. Một write có thể durable nhưng vẫn ghi một trạng thái logic sai. Ngược lại, dữ liệu có thể hợp lệ trong RAM nhưng chưa durable.

Validation, transaction boundary, schema và recovery logic giúp bảo vệ consistency.

### 3.5. Những thuộc tính không thay thế nhau

| Thuộc tính | Câu hỏi |
| --- | --- |
| Atomicity | Có thể thấy một phần thao tác hay không? |
| Durability | Sau failure được xét, thay đổi đã xác nhận còn tồn tại không? |
| Ordering | Các thay đổi có được quan sát theo thứ tự cần thiết không? |
| Consistency | Invariant dữ liệu có còn đúng không? |
| Acknowledgement | Ai đã xác nhận và xác nhận tới mức nào? |

Một thiết kế có thể đạt atomicity nhưng thiếu durability; có durability nhưng thiếu consistency; hoặc nhận ack ở một tầng chưa phải tầng cuối.

## 4. Graceful shutdown và forced termination

Shutdown là một quá trình chuyển trạng thái có kiểm soát, không chỉ là kết thúc main function.

### 4.1. Graceful shutdown

Graceful shutdown cho runtime cơ hội:
- Ngừng nhận request/job mới.
- Báo readiness false hoặc rút khỏi load balancer.
- Đợi operation đang chạy hoàn tất trong giới hạn.
- Drain queue hoặc xử lý message đang nhận.
- Flush log và output.
- Commit transaction hoặc checkpoint.
- Đóng network/file/database handle.
- Giải phóng resource và kết thúc process.

Quá trình này cần một deadline vì dependency có thể treo hoặc công việc không bao giờ hoàn tất.

### 4.2. Forced termination

Forced termination xảy ra khi process bị kết thúc mà không được chạy cleanup handler, ví dụ kill cưỡng bức, crash, runtime fatal error hoặc host shutdown hết deadline.

Trong trường hợp này:
- Buffer trong process memory có thể mất.
- Shutdown hook có thể không chạy.
- Transaction chưa commit có thể rollback hoặc ở trạng thái không xác định theo client.
- File có thể ở trạng thái ghi dở.
- Message có thể được giao lại.
- Temporary resource có thể còn sót.

Thiết kế cần dựa vào recovery sau restart, không phụ thuộc duy nhất vào cleanup handler.

### 4.3. Shutdown hook là best effort

Signal handler, finalizer, destructor hoặc shutdown hook có thể hữu ích để bắt đầu cleanup. Tuy nhiên:
- Không phải mọi failure đều chạy hook.
- Hook có thể bị deadline cắt.
- Một số thao tác không an toàn trong signal handler.
- Hook có thể bị deadlock nếu gọi lock đang bị giữ.
- Một hook lỗi có thể ngăn các bước sau nếu không cô lập lỗi.

Hãy dùng hook để kích hoạt quy trình shutdown có kiểm soát, không xem hook là bảo đảm dữ liệu sẽ được lưu.

### 4.4. Failure model

| Failure | Cleanup có cơ hội chạy? | Rủi ro chính |
| --- | --- | --- |
| Request shutdown có kiểm soát | Thường có | Deadline hoặc dependency treo. |
| Process bị kill cưỡng bức | Có thể không | Buffer và state trong RAM mất. |
| Process crash | Không đáng tin cậy | Ghi dở, transaction chưa commit. |
| OS crash | Không | Kernel cache có thể chưa được sync. |
| Mất điện | Không | Device/controller cache có thể mất. |
| Storage/network failure | Có thể phát hiện trễ | Partial completion hoặc kết quả không xác định. |

## 5. Các giai đoạn của một quy trình shutdown

Một quy trình shutdown rõ ràng nên có các giai đoạn và điều kiện chuyển trạng thái.

### 5.1. Giai đoạn 1: Quiesce

Quiesce ngăn công việc mới bắt đầu:
- Tắt listener hoặc ngừng accept connection mới.
- Đánh dấu instance không còn ready.
- Rút traffic khỏi load balancer.
- Ngừng nhận message/job mới.
- Từ chối hoặc chuyển hướng request mới.
- Ngừng scheduler tạo task định kỳ.

Quiesce cần được công bố trước khi drain để không có producer mới tiếp tục làm queue tăng.

### 5.2. Giai đoạn 2: Drain

Drain hoàn tất hoặc xử lý các operation đã nhận:
- Đợi in-flight request.
- Đợi worker hoàn tất task.
- Xử lý hoặc requeue message.
- Chờ transaction kết thúc.
- Đợi callback hoặc async operation.
- Đóng admission vào queue nội bộ.

Drain cần giới hạn thời gian và có policy cho công việc chưa xong: finish, cancel, persist checkpoint hoặc trả lại queue.

### 5.3. Giai đoạn 3: Flush và commit

Sau khi producer đã dừng và dữ liệu cuối cùng được tạo:
- Flush application/library buffer.
- Commit transaction còn hợp lệ.
- Ghi checkpoint hoặc state marker.
- Flush logging pipeline.
- Hoàn tất protocol message.
- Sync file hoặc metadata nếu yêu cầu durability.

Flush quá sớm khi producer vẫn ghi có thể bỏ sót dữ liệu đến sau lần flush.

### 5.4. Giai đoạn 4: Close

Đóng resource theo thứ tự dependency:
- Đóng consumer trước producer hoặc ngược lại theo kiến trúc.
- Flush rồi close writer.
- Đóng cursor/transaction rồi connection.
- Dừng worker rồi giải phóng queue.
- Đóng socket sau khi protocol shutdown hoàn tất.
- Giải phóng module sau khi callback/frame không còn hoạt động.

Close có thể phát hiện lỗi ghi trễ; phải kiểm tra kết quả.

### 5.5. Giai đoạn 5: Release và exit

Cuối cùng:
- Giải phóng handle và mapping.
- Dọn temporary file an toàn.
- Ghi trạng thái shutdown cuối.
- Báo supervisor rằng process đã kết thúc.
- Đảm bảo exit code phản ánh lỗi quan trọng theo policy.

Không nên xóa recovery marker hoặc checkpoint cũ trước khi state mới được commit.

### 5.6. Sơ đồ shutdown

```mermaid
flowchart TD
    A["Shutdown requested"] --> B["Quiesce: stop new work"]
    B --> C["Drain in-flight work"]
    C --> D{"Deadline còn đủ?"}
    D -->|Có| E["Flush buffers / commit / checkpoint"]
    D -->|Không| F["Cancel or persist unfinished work"]
    F --> E
    E --> G["Close resources and check errors"]
    G --> H["Release state and exit"]
    H --> I["Supervisor observes exit"]
```

## 6. Deadline, timeout và cancellation khi shutdown

Shutdown không thể đợi vô hạn. Cần một deadline tổng và ngân sách thời gian cho từng giai đoạn.

### 6.1. Deadline tổng

Ví dụ supervisor cho process 30 giây để shutdown. Runtime có thể phân bổ:
- 5 giây để quiesce và rút traffic.
- 15 giây để drain operation.
- 7 giây để flush/commit/close.
- 3 giây dự phòng cho exit/reporting.

Đây chỉ là ví dụ. Ngân sách cần dựa trên latency thực tế, loại công việc và deadline của nền tảng triển khai.

### 6.2. Deadline lồng nhau

Mỗi thao tác shutdown cần nhận deadline còn lại, không tự tạo timeout dài hơn deadline tổng. Nếu flush một log sink có thể chờ 60 giây trong khi process chỉ còn 5 giây, runtime cần policy timeout hoặc bỏ qua sink theo mức ưu tiên.

### 6.3. Cancellation

Khi hết thời gian drain:
- Hủy operation có thể hủy an toàn.
- Persist checkpoint nếu có.
- Requeue công việc chưa hoàn thành.
- Đánh dấu trạng thái chưa hoàn tất.
- Trả lỗi hoặc để caller retry theo contract.

Không nên hủy giữa critical section hoặc transaction mà không biết recovery semantics.

### 6.4. Ưu tiên dữ liệu

Có thể phân loại:
- Critical: phải commit hoặc ghi checkpoint trước exit.
- Important: flush nếu còn ngân sách.
- Best effort: có thể mất khi deadline hết.
- Reconstructible: có thể bỏ và tạo lại.

Ưu tiên cần được xác định trước incident. Không để cleanup tùy tiện chọn buffer nào được giữ.

### 6.5. Khi deadline hết

Nếu không thể hoàn tất, runtime cần kết thúc theo policy rõ ràng:
- Báo shutdown incomplete.
- Ghi metrics/log cuối nếu còn khả năng.
- Không tuyên bố durable nếu chưa sync/commit.
- Để recovery process xử lý state dở dang.
- Tránh cleanup phá hủy dữ liệu có thể khôi phục.

## 7. Ghi file an toàn và hoàn tất metadata

File update là ví dụ dễ thấy về khác biệt giữa write, flush, sync, rename và durability.

### 7.1. Ghi file tạm

Thay vì ghi đè trực tiếp file quan trọng:
1. Tạo file tạm với tên duy nhất trong cùng filesystem hoặc directory phù hợp.
2. Ghi toàn bộ nội dung.
3. Kiểm tra partial write và lỗi.
4. Flush buffer của library.
5. Sync file nếu yêu cầu durability.
6. Đóng file và kiểm tra lỗi.
7. Validate nội dung nếu có thể.

File tạm tránh để reader nhìn thấy nội dung mới chỉ được ghi một phần.

### 7.2. Atomic rename

Sau khi file tạm hoàn chỉnh, rename/replace có thể làm cho reader thấy file cũ hoặc file mới thay vì trạng thái ghi dở, nếu filesystem/API cung cấp atomic rename trong điều kiện đó.

Atomic visibility không tự bảo đảm persistence sau mất điện. Cần hiểu semantics của filesystem và metadata directory.

### 7.3. Sync directory metadata

Khi rename tạo hoặc thay directory entry, một số nền tảng/filesystem cần sync directory để bảo đảm thay đổi tên file được lưu bền vững theo contract. Chỉ sync nội dung file có thể chưa đủ để bảo đảm tên mới tồn tại sau crash/power loss.

### 7.4. Ordering khái quát

Một chuỗi thường dùng cho file quan trọng:

```text
create temporary file
write all bytes, handling partial writes
flush application/library buffers
sync temporary file when required
close and check delayed errors
rename temporary file to final name
sync parent directory when required
publish the new generation
```

Thứ tự chính xác và API cần dùng phụ thuộc hệ điều hành/filesystem. Một số hệ thống có API transaction hoặc replace riêng với semantics khác.

### 7.5. Atomicity và durability của rename

Rename có thể atomic đối với observer nhưng không chắc durable sau mất điện nếu directory metadata chưa được sync. Ngược lại, sync file trước rename không tự bảo đảm tên cuối đã được lưu. Cần xét cả file contents lẫn directory entry.

### 7.6. Temp file cleanup

Nếu process crash trước rename, file tạm có thể còn lại. Recovery có thể:
- Nhận diện tên/prefix staging.
- Kiểm tra generation và checksum.
- Giữ file có thể phục hồi.
- Xóa file không hoàn chỉnh theo policy.
- Không xóa file tạm của process khác đang hoạt động.

Dùng unique name, lock/lease hoặc ownership metadata để tránh dọn nhầm.

## 8. Database transaction và durability

Database thường cung cấp transaction API, nhưng mức durability phụ thuộc cấu hình và kiến trúc lưu trữ.

### 8.1. Commit và client buffer

Một database client có thể buffer statement hoặc batch trước khi gửi. Gọi flush ở client có thể chỉ gửi request tới server. Server có thể tiếp tục buffer transaction log hoặc data page.

Cần phân biệt:
- Client đã gửi request.
- Server đã nhận request.
- Transaction đã commit.
- Commit log đã được sync theo policy.
- Replica đã xác nhận.
- Backup/checkpoint đã hoàn tất.

### 8.2. Write-ahead log

Nhiều database dùng write-ahead log (WAL): ghi log mô tả thay đổi trước khi page dữ liệu chính được ghi. Khi commit, database có thể cần sync WAL theo durability policy. Sau crash, database dùng WAL để redo/undo và phục hồi trạng thái nhất quán.

Chi tiết phụ thuộc database engine và cấu hình. Không nên suy ra durability chỉ từ việc API commit trả thành công mà không hiểu chế độ commit.

### 8.3. Synchronous và asynchronous commit

Synchronous commit thường chờ một điều kiện durability cụ thể trước khi xác nhận. Asynchronous commit có thể trả thành công trước khi log được sync, giúp giảm latency nhưng có thể mất các transaction gần nhất khi crash.

Tên và semantics khác nhau theo hệ thống. Cần kiểm tra tài liệu database, setting và failure model thực tế.

### 8.4. Replication acknowledgement

Replication ack có thể xác nhận replica đã nhận, ghi log, flush log hoặc apply transaction. Các mức này khác nhau.

Nếu yêu cầu sống sót khi mất một node, cần xác định quorum, replica count, consistency level và ack policy. Ack từ một node không nhất thiết bảo đảm dữ liệu còn tồn tại khi mất cả vùng.

### 8.5. Transaction đang mở khi shutdown

Shutdown nên:
- Ngừng bắt đầu transaction mới.
- Đợi transaction hiện tại commit/rollback trong deadline.
- Hủy transaction chưa an toàn theo policy.
- Đóng cursor/session.
- Đóng connection và kiểm tra lỗi.

Không nên cố commit mọi transaction đang mở một cách mù quáng. Một transaction có thể đang ở trạng thái lỗi hoặc chứa một phần công việc không nên xác nhận.

## 9. Logging, telemetry và output stream

Log thường được ghi bất đồng bộ để giảm overhead. Điều đó tạo một khoảng cách giữa lúc ứng dụng phát event và lúc event được lưu ở nơi cuối.

### 9.1. Logging pipeline

Một pipeline có thể gồm:

```mermaid
flowchart LR
    A["Application event"] --> B["Logger queue"]
    B --> C["Formatter / batcher"]
    C --> D["Local file or exporter"]
    D --> E["OS / network buffer"]
    E --> F["Log storage / collector"]
```

Flush logger có thể chỉ đẩy queue tới file writer hoặc exporter. Exporter có thể tiếp tục buffer. Cần biết API shutdown của logging framework có đợi queue drain và ack từ sink không.

### 9.2. Log loss và duplicate

Nếu process crash:
- Event còn trong logger queue có thể mất.
- Event đã gửi nhưng chưa ack có thể được gửi lại.
- Retry có thể tạo duplicate.
- Collector có thể nhận event nhưng storage chưa commit.

Nếu log là audit-critical, cần delivery semantics và storage durability phù hợp. Nếu log chỉ phục vụ debug, có thể chấp nhận best-effort loss nhưng phải ghi rõ.

### 9.3. Flush và close logger

Trình tự thường là:
1. Ngừng producer tạo log mới.
2. Đợi worker/request hoàn tất hoặc giới hạn log cuối.
3. Drain logger queue.
4. Flush từng sink.
5. Đợi ack theo policy.
6. Close sink và kiểm tra lỗi.

Nếu đóng sink trước khi producer dừng, event mới có thể bị mất hoặc gây lỗi ghi.

### 9.4. stdout và stderr

Trong container, stdout/stderr thường được thu bởi runtime hoặc logging agent. Ghi thành công có thể chỉ có nghĩa bytes vào pipe buffer. Nếu collector dừng hoặc pipe đầy, process có thể block hoặc gặp lỗi tùy cấu hình.

Shutdown nên để logger flush theo contract, nhưng cũng cần deadline để không bị treo vô hạn khi downstream không đọc.

### 9.5. Crash dump và final diagnostics

Crash dump hoặc final report có thể cần ghi file lớn. Không nên giả định luôn đủ thời gian hoặc dung lượng. Ưu tiên thông tin tối thiểu, giới hạn kích thước và bảo vệ dữ liệu nhạy cảm.

## 10. Network write và acknowledgement

Network write có nhiều tầng xác nhận. Một lần send thành công không chứng minh remote application đã xử lý payload.

### 10.1. Các mức hoàn tất

Một request/message có thể đi qua:
1. Ứng dụng ghi vào client buffer.
2. Client flush xuống socket.
3. Kernel chấp nhận bytes vào send buffer.
4. Network stack truyền packet.
5. Remote kernel nhận bytes.
6. Remote process đọc bytes.
7. Remote application validate và xử lý.
8. Remote storage commit.
9. Remote application gửi ack.

Mỗi mức có failure mode riêng. Connection có thể đứt sau khi server commit nhưng trước khi client nhận ack, khiến client không biết operation đã hoàn tất hay chưa.

### 10.2. Kết quả không xác định

Nếu client gửi request rồi timeout trước ack, không thể luôn kết luận server chưa xử lý. Retry mù quáng có thể tạo duplicate side effect.

Dùng idempotency key, request ID, deduplication hoặc query trạng thái operation để giải quyết kết quả không xác định.

### 10.3. Half-close và protocol shutdown

Một số protocol cho phép client báo không gửi thêm dữ liệu nhưng vẫn tiếp tục đọc response. Đóng socket ngay có thể làm mất response cuối hoặc protocol trailer.

Cần tuân theo shutdown sequence của protocol: ngừng gửi, flush output, half-close nếu phù hợp, đọc response/ack cần thiết, rồi close.

### 10.4. Message broker và consumer ack

Với message broker, cần phân biệt:
- Producer publish được broker nhận.
- Broker persist message theo durability setting.
- Broker replicate message.
- Consumer nhận message.
- Consumer xử lý xong và ack.
- Offset/position được commit.

Ack quá sớm có thể mất message khi consumer crash trước xử lý. Ack quá muộn có thể khiến message được giao lại. Consumer cần idempotent processing hoặc transaction boundary phù hợp.

## 11. Queue, worker và công việc đang chờ

Shutdown cần kiểm soát cả công việc đang chạy và công việc còn nằm trong queue.

### 11.1. Stop producer trước khi drain

Nếu worker đang drain queue nhưng producer vẫn enqueue, queue có thể không bao giờ rỗng. Thứ tự thường là:
1. Ngừng nhận input mới.
2. Ngừng producer nội bộ tạo task mới.
3. Đánh dấu queue closing.
4. Drain hoặc persist queued work.
5. Đợi worker hoàn tất.
6. Đóng resource mà worker phụ thuộc.

### 11.2. Queue in-memory

Task chỉ nằm trong memory queue có thể mất khi process crash. Nếu task quan trọng, cần:
- Durable queue.
- Persist checkpoint.
- Requeue khi shutdown.
- Lease/visibility timeout.
- Recovery scan sau restart.

Queue rỗng không nhất thiết nghĩa mọi task đã hoàn tất; task có thể đang nằm trong worker hoặc đang chờ ack.

### 11.3. Backpressure trong shutdown

Khi shutdown, hệ thống có thể cần từ chối input mới hoặc giảm tốc độ producer. Backpressure tránh queue tiếp tục tăng và giúp drain trong deadline.

### 11.4. Worker đang thực thi

Worker có thể:
- Hoàn tất nếu còn đủ thời gian.
- Hủy tại cancellation point an toàn.
- Lưu checkpoint.
- Requeue task với idempotency key.
- Đánh dấu task uncertain nếu không biết side effect đã xảy ra.

Không nên coi việc thread/process kết thúc là bằng chứng task đã hoàn tất.

## 12. Ordering và dependency giữa resource

Thứ tự flush/close rất quan trọng khi resource phụ thuộc nhau.

### 12.1. Close theo đồ thị dependency

Ví dụ:
- Request handler phụ thuộc worker pool.
- Worker phụ thuộc database connection và logger.
- Logger exporter phụ thuộc network client.
- Database client phụ thuộc event loop.

Cần dừng producer ở phía trên trước, drain công việc, rồi mới đóng dependency ở phía dưới. Đóng network client trước logger có thể khiến log cuối không gửi được.

### 12.2. Flush trước close

Nếu writer có buffer, flush thường phải diễn ra trước close hoặc close phải có semantics flush rõ. Dù close tự flush, vẫn cần kiểm tra close error vì delayed write failure có thể chỉ xuất hiện ở đó.

### 12.3. Ordering giữa dữ liệu và marker

Nếu ghi data rồi ghi marker “complete”, marker chỉ nên được công bố sau khi data đạt durability level cần thiết. Nếu marker durable trước data, recovery có thể tin nhầm một operation đã hoàn tất.

### 12.4. Checkpoint và watermark

Checkpoint/watermark thường biểu thị vị trí xử lý đã hoàn tất. Cần bảo đảm:
- Work trước checkpoint đã commit hoặc có thể replay an toàn.
- Checkpoint không vượt quá dữ liệu durable.
- Update checkpoint có ordering phù hợp.
- Recovery biết cách xử lý checkpoint cũ/mới sau crash.

### 12.5. Cleanup cuối cùng

Chỉ xóa temporary file, WAL segment, recovery marker hoặc old generation sau khi state mới đã được commit và không còn reader/worker cần dữ liệu cũ.

## 13. Lỗi flush, partial write và delayed error

Một quy trình shutdown cần xử lý lỗi ghi như lỗi vận hành thực sự, không chỉ ghi warning rồi coi thành công.

### 13.1. Partial write

Một write có thể chỉ xử lý một phần buffer. Caller cần:
- Theo dõi offset/remaining bytes.
- Tiếp tục ghi phần còn lại khi API cho phép.
- Xử lý interrupted operation.
- Dừng khi lỗi không thể retry.
- Không lặp bytes đã ghi thành công.

### 13.2. Delayed error

Lỗi có thể xuất hiện sau write:
- Buffer flush thất bại.
- Close báo lỗi.
- Sync báo I/O error.
- Device báo writeback failure.
- Network exporter timeout.
- Remote commit response không tới.

Nếu chỉ kiểm tra write đầu tiên, chương trình có thể báo shutdown thành công dù dữ liệu cuối chưa được ghi.

### 13.3. Retry

Retry cần biết thao tác có idempotent không:
- Ghi cùng byte vào cùng offset có thể an toàn trong một số điều kiện.
- Append có thể tạo duplicate.
- Gửi message có thể tạo duplicate delivery.
- Commit có thể đã thành công dù client mất response.
- Rename có thể đã xảy ra trước khi lỗi được quan sát.

Dùng operation ID, generation, checksum hoặc trạng thái truy vấn được để phân biệt retry với thực hiện lần đầu.

### 13.4. Error aggregation

Một shutdown có thể có nhiều lỗi: flush log thất bại, một worker timeout và một resource close lỗi. Không nên để lỗi cuối cùng che lỗi quan trọng trước đó.

Có thể thu thập danh sách lỗi theo resource/phase, phân loại critical/best-effort và trả exit status theo policy. Dù một bước thất bại, vẫn nên tiếp tục cleanup những resource độc lập có thể đóng an toàn.

### 13.5. Không che lỗi bằng fallback im lặng

Nếu sync file quan trọng thất bại, không nên ghi “shutdown complete” như thể dữ liệu đã an toàn. Có thể chuyển sang trạng thái degraded/incomplete, giữ recovery artifact và yêu cầu operator xử lý.

## 14. Idempotence và phục hồi sau crash

Shutdown không phải lúc nào cũng chạy trọn vẹn. Recovery logic cần xử lý trạng thái dở dang và có thể chạy nhiều lần.

### 14.1. Idempotent cleanup

Một thao tác cleanup idempotent có thể được gọi nhiều lần mà không gây hỏng thêm:
- Xóa file tạm nếu tồn tại.
- Đóng handle nếu còn mở.
- Unregister resource nếu đã đăng ký.
- Mark generation retired một cách có điều kiện.
- Release lease theo owner/token.

Cần tránh xóa resource chỉ dựa trên tên nếu process khác có thể sở hữu nó.

### 14.2. Checkpoint và journal

Journal hoặc checkpoint giúp biết công việc nào đã hoàn tất:
- Operation ID.
- Input offset/sequence.
- Transaction ID.
- Data generation.
- Commit marker.
- Last acknowledged position.
- Recovery state.

Journal cũng cần ordering và durability. Một journal không durable hơn dữ liệu mà nó mô tả có thể khiến recovery đưa ra quyết định sai.

### 14.3. Recovery sau restart

Khi khởi động lại:
1. Phát hiện staging/temp state còn sót.
2. Đọc journal/checkpoint.
3. Xác minh checksum/version.
4. Xác định operation committed, pending hay uncertain.
5. Replay hoặc rollback theo policy.
6. Chỉ công bố service ready sau khi state đạt invariant.

### 14.4. Exactly-once và thực tế vận hành

Trong hệ thống phân tán, exactly-once end-to-end thường cần transaction, deduplication và protocol support xuyên suốt. Nhiều hệ thống thực tế cung cấp at-least-once hoặc at-most-once ở một boundary.

Ứng dụng nên thiết kế idempotency và deduplication thay vì giả định shutdown/ack sẽ loại bỏ mọi duplicate hoặc loss.

## 15. Giới hạn bảo đảm của flush và sync

Flush và sync có giá trị, nhưng chỉ trong phạm vi contract mà từng tầng thực hiện.

### 15.1. Process crash

Flush buffer của ứng dụng trước khi process crash có thể bảo vệ dữ liệu đã đẩy xuống kernel, nhưng dữ liệu chưa được flush vẫn mất. Nếu process crash đột ngột, shutdown hook không có cơ hội chạy.

### 15.2. OS crash

Dữ liệu trong kernel page cache có thể chưa được ghi xuống thiết bị. Sync thành công trước đó có thể tăng mức bảo đảm theo contract, nhưng vẫn phụ thuộc filesystem, driver và storage hardware.

### 15.3. Power loss

Thiết bị có thể có volatile write cache. Nếu thiết bị hoặc controller báo hoàn tất không đúng durability contract, dữ liệu vẫn có thể mất khi mất điện. Power-loss protection, flush command và hardware guarantees ảnh hưởng kết quả.

### 15.4. Filesystem và mount option

Filesystem có thể có journaling, copy-on-write, ordering và mount policy khác nhau. Journal bảo vệ metadata hoặc consistency theo thiết kế, nhưng không đồng nghĩa mọi application data đã được sync.

### 15.5. Remote storage

Remote service có thể ack trước khi replicate hoặc persist. Cần hiểu consistency/durability level, quorum và failure domain. Network timeout có thể tạo trạng thái uncertain.

### 15.6. Backup và replication không giống sync

- Sync thường đồng bộ dữ liệu trong một storage path hoặc file.
- Replication sao chép dữ liệu tới node/failure domain khác.
- Backup tạo bản sao phục vụ khôi phục tại thời điểm khác.

Một dữ liệu durable trên một disk vẫn có thể mất khi disk hỏng. Replication có thể sao chép cả thao tác xóa hoặc corruption. Backup cần retention và kiểm thử restore.

### 15.7. Failure model cần được công bố

Một cam kết nên nói rõ:
- Dữ liệu nào được bảo vệ.
- Sau thao tác nào được coi là committed.
- Có chịu process crash không?
- Có chịu OS crash/mất điện không?
- Có replication/quorum không?
- Recovery point objective và recovery time objective là gì?
- Những failure nào nằm ngoài bảo đảm?

## 16. Kiểm thử shutdown và durability

Kiểm thử bình thường chỉ chứng minh đường đi thành công trong điều kiện đã thử. Cần kiểm thử cả failure giữa các bước.

### 16.1. Kiểm thử flush và close

- Buffer có dữ liệu được flush trước exit.
- Flush error được phát hiện.
- Close error được kiểm tra.
- Partial write được xử lý.
- Writer không bị close trước producer.
- Shutdown không báo thành công khi critical sink chưa hoàn tất.

### 16.2. Kiểm thử file durability

- Ghi file tạm rồi rename.
- Inject crash trước/sau sync file.
- Inject crash trước/sau rename.
- Kiểm tra directory metadata theo nền tảng.
- Kiểm tra checksum và generation sau restart.
- Xác minh file cũ hoặc file mới theo recovery contract, không chấp nhận trạng thái giả complete.

### 16.3. Kiểm thử database

- Transaction commit trước shutdown.
- Transaction rollback khi cancel.
- Connection loss trong lúc commit.
- Client timeout sau server commit.
- Crash/restart và recovery WAL.
- Replication lag hoặc replica unavailable.
- Xác minh dữ liệu theo durability mode đang triển khai.

### 16.4. Kiểm thử queue và message

- Shutdown khi queue còn task.
- Shutdown khi worker đang xử lý.
- Ack trước/sau commit.
- Broker disconnect trước response.
- Redelivery và duplicate processing.
- Checkpoint không vượt quá completed work.

### 16.5. Kiểm thử deadline

- Dependency không phản hồi.
- Logger sink bị treo.
- Worker không dừng đúng hạn.
- Shutdown bị gọi lặp.
- Supervisor cưỡng bức kill sau deadline.
- Critical flush không đủ thời gian.
- Runtime báo shutdown incomplete và recovery hoạt động.

### 16.6. Kiểm thử power-loss semantics

Power-loss behavior khó kiểm thử chỉ bằng process kill. Cần môi trường có khả năng mô phỏng reset/mất nguồn hoặc kiểm tra theo tài liệu filesystem/device và fault-injection tooling phù hợp. Phải phân biệt test process crash với test OS/power failure.

## 17. Ví dụ tổng hợp: service ghi dữ liệu và log trước khi dừng

Một service nhận message, cập nhật database, ghi audit log và gửi acknowledgement cho broker.

### 17.1. Luồng xử lý bình thường

1. Nhận message có message ID.
2. Validate payload.
3. Bắt đầu database transaction.
4. Ghi dữ liệu nghiệp vụ và audit record.
5. Commit transaction theo durability policy.
6. Ack message theo delivery contract.
7. Flush log theo policy nếu audit pipeline cần xác nhận riêng.

### 17.2. Luồng shutdown

1. Đánh dấu service not-ready.
2. Ngừng nhận message mới.
3. Đợi worker hoàn tất trong deadline.
4. Với message chưa hoàn tất, rollback/requeue hoặc persist checkpoint.
5. Drain audit logger và flush sink.
6. Đóng database connection.
7. Đóng broker consumer/connection.
8. Ghi shutdown result và exit.

### 17.3. Trường hợp timeout không rõ kết quả

Nếu database commit thành công nhưng process mất kết nối trước khi nhận response, worker không biết transaction đã commit chưa. Khi restart, cần truy vấn theo message ID hoặc operation ID trước khi xử lý lại. Nếu message được giao lại, idempotency/deduplication ngăn ghi trùng.

### 17.4. Điều gì được bảo đảm?

Cam kết cần phân biệt:
- Database commit durable theo cấu hình database.
- Broker ack chỉ sau commit.
- Audit log có thể có delivery guarantee riêng.
- Message chưa commit có thể được redeliver.
- Duplicate delivery được xử lý idempotently.
- Process shutdown không tự tạo exactly-once nếu protocol và storage không hỗ trợ.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Write trả thành công nghĩa dữ liệu đã xuống disk." | API có thể chỉ xác nhận dữ liệu đã được nhận vào buffer hoặc kernel. |
| "Flush đồng nghĩa durable." | Flush thường chỉ đẩy buffer của một tầng; tầng dưới có thể còn cache. |
| "Close luôn sync file." | Close có thể flush nhưng không mặc định bảo đảm durable storage. |
| "Sync bảo vệ khỏi mọi loại mất dữ liệu." | Mức bảo đảm phụ thuộc OS, filesystem, device và failure model. |
| "Commit và ack là một." | Commit hoàn tất transaction; ack xác nhận một trạng thái theo protocol. |
| "Atomic rename nghĩa dữ liệu chắc chắn còn sau mất điện." | Atomic visibility khác durability của file contents và directory metadata. |
| "Shutdown hook luôn chạy." | Crash hoặc forced termination có thể bỏ qua cleanup hook. |
| "Queue rỗng nghĩa mọi công việc đã hoàn tất." | Task có thể đang chạy hoặc đã gửi nhưng chưa được ack/commit. |
| "Network send thành công nghĩa server đã xử lý." | Bytes có thể mới được kernel chấp nhận; cần application-level acknowledgement. |
| "Retry sau timeout luôn an toàn." | Operation có thể đã thành công nhưng response bị mất; cần idempotency/deduplication. |
| "Flush logger là log đã nằm trong storage cuối." | Logger có thể còn exporter, socket hoặc collector buffer. |
| "Mọi transaction mở đều nên commit khi shutdown." | Transaction lỗi hoặc chưa hoàn tất cần rollback/cancel theo semantics. |
| "Process kill test chứng minh power-loss durability." | Process crash không mô phỏng OS crash, mất điện hoặc volatile device cache. |
| "Replication thay thế backup." | Replication có thể sao chép corruption/xóa nhầm; backup phục vụ khôi phục lịch sử. |
| "Shutdown thành công chỉ cần exit code 0." | Cần định nghĩa rõ các critical flush/commit đã đạt hay chưa và báo trạng thái trung thực. |

## 19. Bài tập tự kiểm tra

### Bài 1. Phân biệt các tầng buffer

Một ứng dụng ghi dữ liệu vào buffered writer. Hàm write trả thành công nhưng process crash trước khi gọi flush.

- Dữ liệu có thể đang nằm ở đâu?
- Vì sao write thành công chưa đủ?
- Recovery có thể khôi phục phần dữ liệu nào?

**Gợi ý:** Dữ liệu có thể còn trong application/library buffer và mất khi process crash. Chỉ dữ liệu đã tới tầng bền vững theo contract mới có thể được khôi phục.

### Bài 2. Flush hay sync?

Một ứng dụng cần ghi file checkpoint quan trọng trước khi báo shutdown hoàn tất.

- Flush library buffer làm gì?
- Khi nào cần sync file?
- Có thể cần sync directory trong tình huống nào?

**Gợi ý:** Flush đẩy buffer xuống tầng dưới; sync yêu cầu đồng bộ file theo semantics OS. Nếu tạo/rename file mới, directory entry có thể cần được sync.

### Bài 3. Atomic rename

Ứng dụng ghi file tạm, sync file rồi rename thành tên chính.

- Atomic rename bảo vệ điều gì?
- Vì sao vẫn cần xét directory metadata?
- Recovery nên kiểm tra gì sau restart?

**Gợi ý:** Reader có thể thấy file cũ hoặc mới thay vì file ghi dở. Tính bền vững của tên mới phụ thuộc directory sync semantics; kiểm tra generation, checksum và staging file.

### Bài 4. Commit response bị mất

Database commit có thể thành công nhưng client timeout trước khi nhận response.

- Client có thể biết chắc transaction chưa commit không?
- Retry có rủi ro gì?
- Dùng cơ chế nào để xác định kết quả?

**Gợi ý:** Không. Retry có thể duplicate side effect; dùng transaction/operation ID, idempotency key hoặc query trạng thái đã commit.

### Bài 5. Shutdown với queue còn task

Một service có 100 task trong queue và 5 worker đang chạy. Supervisor chỉ cho 10 giây shutdown.

- Nên quiesce ở đâu?
- Task chưa hoàn tất được xử lý thế nào?
- Vì sao chỉ đợi queue rỗng chưa đủ?

**Gợi ý:** Ngừng nhận và tạo task mới trước, drain worker trong deadline; persist/requeue/cancel phần còn lại. Queue rỗng không có nghĩa worker đã hoàn tất hoặc side effect đã commit.

### Bài 6. Logging pipeline

Logger ghi bất đồng bộ. Shutdown gọi flush nhưng exporter vẫn đang chờ network.

- Flush có thể đã đạt tới tầng nào?
- Cần deadline và ack policy ra sao?
- Nếu audit log quan trọng thì cần thêm gì?

**Gợi ý:** Flush có thể chỉ drain application queue hoặc gửi tới socket. Cần deadline, kiểm tra ack theo contract; audit cần durable sink và delivery guarantee rõ.

### Bài 7. Process crash và mất điện

Test kill process cho thấy file vẫn còn. Có thể kết luận file chống mất điện không?

- Vì sao không?
- Những tầng nào còn có thể giữ dữ liệu?
- Cần loại kiểm thử hoặc bằng chứng nào?

**Gợi ý:** Kernel page cache và device volatile cache có thể còn. Cần test OS/power failure trong môi trường phù hợp hoặc dựa vào contract filesystem/device và sync API.

### Bài 8. Viết shutdown contract

Một service cập nhật database, publish message và ghi audit log. Hãy viết contract shutdown gồm:
- Điều kiện nhận việc mới.
- Cách xử lý in-flight transaction.
- Thứ tự commit và ack.
- Log nào bắt buộc durable?
- Deadline và hành vi khi hết hạn.
- Recovery khi kết quả commit không xác định.

**Gợi ý:** Nêu rõ durability level cho database, message broker và audit riêng; ack sau commit theo yêu cầu; dùng idempotency ID; báo shutdown incomplete khi critical guarantee chưa đạt.

## Ghi nhớ

- Write thành công không nhất thiết nghĩa dữ liệu đã được lưu bền vững; dữ liệu có thể còn trong nhiều tầng buffer.
- Flush thường đẩy buffer của một tầng xuống tầng dưới; close kết thúc resource; sync yêu cầu đồng bộ theo semantics nền tảng.
- Commit và acknowledgement có contract riêng; cần biết ai xác nhận điều gì.
- Atomicity, durability, ordering và consistency là các thuộc tính khác nhau.
- Graceful shutdown nên quiesce, drain, flush/commit, close và release theo thứ tự dependency.
- Shutdown hook là best effort; recovery sau crash phải hoạt động ngay cả khi cleanup không chạy.
- File quan trọng có thể cần temp file, flush, sync file, rename và sync directory theo semantics filesystem.
- Database, logger, network và message queue có nhiều mức buffer/ack khác nhau.
- Partial write, delayed error, timeout và kết quả commit không xác định phải được xử lý rõ.
- Retry cần idempotency hoặc deduplication để tránh duplicate side effect.
- Deadline shutdown phải ưu tiên dữ liệu quan trọng và báo trung thực phần chưa hoàn tất.
- Flush/sync không bảo đảm chống mọi failure; cần xác định rõ process crash, OS crash, mất điện, device failure và remote failure.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
