# Giới hạn tài nguyên như một lớp kiểm soát ảnh hưởng của mã

Mã chương trình có thể tiêu thụ CPU, bộ nhớ, process, thread, file descriptor, dung lượng lưu trữ, I/O và kết nối mạng. Một lỗi hoặc một đầu vào bất thường có thể khiến mức tiêu thụ tăng rất nhanh. Nếu không có giới hạn, một request có thể giữ worker quá lâu, một tenant có thể chiếm hết connection pool, hoặc một process lỗi có thể làm cạn tài nguyên của cả máy chủ.

**Giới hạn tài nguyên (resource limits)** là một lớp kiểm soát giúp giới hạn mức ảnh hưởng mà một operation, process, tenant hoặc workload có thể tạo ra. Chúng làm giảm nguy cơ cạn tài nguyên có chủ đích hoặc vô ý, thu hẹp phạm vi sự cố và giúp hệ thống duy trì phần dịch vụ còn lại. Giới hạn không thay thế xác thực, phân quyền hay sandbox; chúng bổ sung một hàng rào khác để bảo vệ tính sẵn sàng và giảm blast radius.

Bài học thuộc chương **Bảo mật và cô lập** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho server, worker, plugin, job nền, process, container, VM và dịch vụ nhiều tenant; cơ chế cưỡng chế cụ thể phụ thuộc hệ điều hành và nền tảng triển khai.

## 1. Vì sao giới hạn tài nguyên là một kiểm soát bảo mật?

Một chương trình chỉ có thể tiếp tục phục vụ khi còn đủ tài nguyên để xử lý công việc. Nếu một tác nhân có thể làm hệ thống tiêu thụ hết CPU, RAM, file descriptor hoặc connection, những người dùng khác cũng có thể mất khả năng sử dụng dịch vụ.

Các tình huống thường gặp:

- Request chứa dữ liệu lớn khiến parser giữ nhiều bộ nhớ.
- Một thuật toán có độ phức tạp cao bị kích hoạt bởi đầu vào được chọn có chủ ý.
- Một client mở nhiều kết nối nhưng gửi dữ liệu rất chậm.
- Một job tạo quá nhiều process hoặc thread.
- Một tác vụ sinh file tạm hoặc log không giới hạn.
- Một tenant gửi burst request làm cạn worker và pool dùng chung.
- Một plugin hoặc đoạn mã không đáng tin cậy chạy vòng lặp vô hạn.
- Một dependency phản hồi chậm khiến queue và connection bị giữ lâu.

Các tình huống này có thể là lỗi vận hành, bug hoặc hành vi tấn công. Trong cả ba trường hợp, giới hạn tài nguyên giúp hệ thống kiểm soát mức tiêu thụ thay vì để một workload ảnh hưởng không giới hạn tới phần còn lại.

### 1.1. Tính sẵn sàng là một phần của bảo mật

Kiểm soát truy cập bảo vệ tính bí mật và toàn vẹn bằng cách quyết định ai được đọc hoặc thay đổi dữ liệu. Resource limits hỗ trợ tính sẵn sàng bằng cách giới hạn mức tài nguyên một workload có thể giữ hoặc tiêu thụ.

Ví dụ, một user đã được xác thực vẫn có thể gửi hàng nghìn request hợp lệ về mặt cú pháp. Xác thực trả lời “ai đang gọi”; quota và rate limit giúp trả lời “caller đó được phép tiêu thụ bao nhiêu tài nguyên”.

### 1.2. Giới hạn giảm blast radius

Nếu một worker bị kẹt và chỉ được phép dùng một phần CPU, memory và số connection nhất định, sự cố của worker đó ít có khả năng làm cạn toàn bộ tài nguyên của service. Một container có memory limit có thể bị dừng mà không nhất thiết làm host mất toàn bộ RAM.

Mục tiêu là giới hạn phạm vi ảnh hưởng, không phải chứng minh rằng lỗi không thể xảy ra.

## 2. Threat model: ai hoặc điều gì có thể tiêu thụ quá mức?

Trước khi đặt limit, cần xác định tài nguyên nào cần bảo vệ và workload nào có thể gây áp lực.

Nguồn gây tiêu thụ quá mức có thể gồm:

- Người dùng bên ngoài gửi request hoặc payload bất thường.
- Tenant hợp lệ nhưng có burst traffic lớn.
- Client lỗi retry liên tục hoặc không đóng kết nối.
- Plugin, extension hoặc script do bên thứ ba cung cấp.
- Job nội bộ có bug, vòng lặp vô hạn hoặc memory leak.
- Dependency phản hồi chậm khiến queue và connection bị giữ lâu.
- Một thành phần bị cấu hình sai.
- Nhiều workload hợp lệ cùng đạt peak trong một khoảng thời gian.

### 2.1. Đầu vào không tin cậy

Đầu vào không tin cậy không chỉ là nội dung độc hại. Kích thước, cấu trúc và số lượng phần tử cũng có thể làm tăng chi phí:

- File có số lượng entry rất lớn.
- Dữ liệu nén có thể bung ra lớn hơn nhiều so với kích thước truyền vào.
- Cấu trúc lồng nhau quá sâu.
- Một request yêu cầu xử lý quá nhiều bản ghi.
- Một biểu thức hoặc truy vấn có chi phí tăng nhanh theo kích thước input.
- Một stream không kết thúc hoặc gửi dữ liệu rất chậm.

Validation về định dạng chưa đủ. Hệ thống cần giới hạn kích thước, độ sâu, số phần tử, thời gian xử lý và lượng output.

### 2.2. Workload nội bộ cũng cần được giới hạn

Không nên chỉ áp dụng quota cho người dùng bên ngoài. Một job nội bộ lỗi có thể gây hậu quả tương tự. Worker, cron job, plugin, migration và background task cũng cần budget và timeout.

## 3. Resource limit không thay thế authorization và sandbox

Các kiểm soát giải quyết những câu hỏi khác nhau:

| Kiểm soát | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Authentication | Ai đang thực hiện thao tác? | Xác minh user hoặc service identity |
| Authorization | Identity đó được phép làm gì? | Chỉ được đọc một thư mục |
| Isolation | Workload bị ngăn truy cập vùng nào? | Process/container address space và filesystem boundary |
| Resource limit | Workload được tiêu thụ tối đa bao nhiêu? | CPU quota, memory limit, connection cap |
| Rate limit | Tốc độ tạo request được phép là bao nhiêu? | 100 request mỗi phút |
| Concurrency limit | Có bao nhiêu operation được chạy cùng lúc? | Tối đa 20 request đang xử lý |

Một sandbox có thể ngăn mã đọc file ngoài vùng được cấp nhưng không tự ngăn mã tiêu thụ hết CPU trong sandbox. CPU quota có thể giới hạn mức CPU nhưng không ngăn mã đọc dữ liệu mà identity của nó được phép đọc.

Thiết kế an toàn thường kết hợp các kiểm soát theo threat model.

## 4. Giới hạn ở nhiều phạm vi

Resource limits có thể áp dụng ở nhiều tầng. Mỗi tầng bảo vệ một phạm vi khác nhau:

| Phạm vi | Đối tượng | Ví dụ kiểm soát |
| --- | --- | --- |
| Operation/request | Một lần xử lý | Deadline, payload size, maximum result |
| User/tenant | Một identity hoặc khách hàng | Request quota, storage quota, concurrent jobs |
| Worker/pool | Nhóm công việc | Worker count, queue capacity, connection pool |
| Process | Một tiến trình | CPU/memory limit, file descriptor, process count |
| Container/job | Một workload được gom nhóm | CPU, RAM, PID và I/O quota |
| VM | Một môi trường máy ảo | vCPU, RAM, disk và network policy |
| Host | Toàn máy | Capacity reserve, kernel limits và admission policy |
| Cluster | Nhiều host | Tenant quota và capacity pool |

Giới hạn ở tầng thấp bảo vệ nền tảng; giới hạn ở tầng ứng dụng giúp từ chối công việc sớm và có thông điệp rõ ràng. Không nên chỉ dựa vào một tầng.

### 4.1. Giới hạn hiệu lực là tổ hợp

Một request có thể chịu đồng thời:

- Payload limit của API.
- Quota request của tenant.
- Concurrency limit của service.
- Worker pool capacity.
- Process memory limit.
- Container CPU quota.
- Host capacity.

Nếu một tầng cha đã hết quota, tầng con không thể tự tăng mức sử dụng chỉ bằng cách nâng limit cục bộ.

## 5. Thiết kế budget cho một operation

Mỗi operation nên có ngân sách rõ ràng cho các tài nguyên quan trọng:

- Thời gian thực thi.
- CPU hoặc mức công việc tối đa.
- Bộ nhớ tạm và kích thước output.
- Số phần tử hoặc số bước xử lý.
- Số kết nối hoặc handle được giữ.
- Dung lượng dữ liệu đọc/ghi.
- Số lần retry.

Budget cần được xác định theo mục tiêu sản phẩm, workload hợp lệ và capacity của hệ thống. Một giá trị quá thấp có thể từ chối người dùng hợp lệ; một giá trị quá cao có thể không còn tác dụng bảo vệ.

### 5.1. Giới hạn nhiều chiều

Chỉ giới hạn thời gian là chưa đủ. Một request có thể cấp phát rất nhiều RAM trong thời gian ngắn; một request khác có thể dùng ít RAM nhưng giữ connection hàng giờ.

Tương tự, chỉ giới hạn số request đồng thời không bảo đảm mỗi request có chi phí tương đương nhau.

Nên kết hợp các giới hạn phù hợp:

| Chiều | Ví dụ |
| --- | --- |
| Rate | Request mỗi giây/phút |
| Concurrency | Request đang chạy đồng thời |
| Duration | Deadline hoặc execution timeout |
| Size | Payload, file, message hoặc response bytes |
| Work | Số record, iteration, query cost hoặc độ sâu |
| Memory | Buffer, heap hoặc working set |
| Handles | Socket, file descriptor hoặc process |
| Storage | Dung lượng và số file |

## 6. CPU limit và kiểm soát chi phí tính toán

CPU là tài nguyên dễ bị tiêu thụ quá mức bởi vòng lặp không kết thúc, thuật toán có chi phí cao hoặc số lượng worker quá lớn.

Các biện pháp:

- CPU quota hoặc throttling ở container/VM/process theo nền tảng.
- Giới hạn thời gian cho operation.
- Giới hạn số bước, số record hoặc độ sâu xử lý.
- Giới hạn concurrency và số worker.
- Cooperative cancellation cho công việc dài.
- Admission control trước khi nhận thêm job.
- Tách workload không tin cậy sang process/container riêng.

### 6.1. Timeout không phải CPU budget

Timeout giới hạn thời gian quan sát của operation. Nhưng một operation có thể chờ I/O trong phần lớn thời gian và dùng rất ít CPU; operation khác có thể tiêu thụ một core liên tục.

CPU quota giới hạn mức CPU được cấp theo policy. Execution deadline giới hạn thời điểm operation phải kết thúc. Hai cơ chế bổ sung cho nhau.

### 6.2. Giới hạn độ phức tạp

Với thao tác phụ thuộc kích thước input, nên đặt giới hạn:

- Maximum item count.
- Maximum nesting depth.
- Maximum query complexity hoặc page count.
- Maximum decompressed size.
- Maximum regex/input processing length.
- Maximum iterations hoặc recursion depth.

Các giới hạn này ngăn input nhỏ nhưng gây lượng công việc hoặc output quá lớn.

## 7. Memory limit và kiểm soát allocation

Memory exhaustion có thể làm process crash, bị OOM-kill hoặc khiến toàn host chịu áp lực.

Các biện pháp:

- Giới hạn request body và file size.
- Giới hạn số object, record và phần tử được parse.
- Giới hạn buffer, cache và queue.
- Đặt memory limit cho process/container/VM.
- Dùng streaming thay vì nạp toàn bộ payload vào RAM khi phù hợp.
- Giới hạn decompressed size và expansion ratio.
- Giải phóng buffer và tài nguyên sau khi operation kết thúc.
- Dành headroom cho runtime, kernel và recovery.

### 7.1. Memory limit ở OS là tuyến phòng thủ cuối

Nếu ứng dụng chỉ chờ container OOM-kill, process có thể mất toàn bộ request đang xử lý. Application-level budget giúp phát hiện và từ chối payload trước khi memory pressure lan rộng.

### 7.2. Giới hạn cache và queue

Cache và queue thường giữ dữ liệu lâu hơn một operation. Nếu không có capacity hoặc eviction policy, chúng có thể tăng liên tục dù mỗi request riêng lẻ đều nhỏ.

Queue cần giới hạn cả số item lẫn tổng byte nếu kích thước item thay đổi đáng kể. Cache cần giới hạn dung lượng và thời gian giữ theo mục tiêu.

## 8. Process, thread, PID và file descriptor

Tạo quá nhiều process hoặc thread tiêu thụ kernel metadata, stack, scheduler capacity và memory. Mở quá nhiều file/socket có thể làm process không còn khả năng nhận connection hoặc ghi log.

Các kiểm soát có thể gồm:

- PID/task limit ở container hoặc user.
- Thread pool có kích thước tối đa.
- Giới hạn process con cho job.
- File descriptor limit.
- Connection pool cap.
- Giới hạn số socket và session theo tenant.
- Theo dõi và đóng handle khi operation hoàn tất.

### 8.1. Không tạo một thread cho mọi request

Nếu mỗi request tạo một thread mới, một burst có thể làm cạn stack memory và kernel task limit. Worker pool có giới hạn giúp giữ số thread trong capacity đã dự tính.

### 8.2. File descriptor leak cũng là vấn đề availability

Một process có thể không mở được socket mới nếu descriptor bị giữ lại sau khi request kết thúc. Cần cleanup ở mọi đường đi, kể cả timeout, exception, cancellation và lỗi parse.

## 9. Storage, file tạm và output limit

Một operation có thể tiêu thụ storage bằng cách tạo file, ghi log, xuất báo cáo hoặc lưu dữ liệu tạm.

Các kiểm soát:

- Maximum upload size.
- Per-user/tenant storage quota.
- Giới hạn số file và inode.
- Giới hạn kích thước output.
- Giới hạn dung lượng file tạm.
- Log rotation và retention.
- Dọn dẹp file tạm theo lifecycle.
- Giới hạn tổng dung lượng archive sau giải nén.

### 9.1. Giới hạn output cũng quan trọng như input

Input nhỏ có thể tạo output lớn. Ví dụ một truy vấn có thể trả về quá nhiều bản ghi, một archive có thể bung ra nhiều dữ liệu hoặc một báo cáo có thể tạo file vượt capacity.

Cần kiểm soát output size, số record và thời gian tạo output. Nếu vượt limit, dừng theo cách có thể cleanup và thông báo rõ.

### 9.2. Không dựa vào dọn dẹp định kỳ làm kiểm soát duy nhất

Job dọn file tạm chạy định kỳ có thể bị trễ hoặc lỗi. Quota phải ngăn tài nguyên tăng vô hạn trước khi cleanup chạy; cleanup chỉ là lớp bổ sung.

## 10. Network, connection và request rate

Network resource có thể bị cạn bởi số kết nối lớn, tốc độ request cao hoặc client giữ socket mà không tiến triển.

Các biện pháp:

- Rate limit theo identity, tenant, IP hoặc route.
- Concurrent connection limit.
- Request concurrency limit.
- Read/write timeout và idle timeout.
- Maximum header/body size.
- Giới hạn số stream hoặc multiplexed request.
- Egress bandwidth hoặc destination policy.
- Giới hạn retry và fan-out tới downstream.

### 10.1. Rate limit và concurrency limit

Rate limit giới hạn số request bắt đầu trong một khoảng thời gian. Concurrency limit giới hạn số request đang được xử lý cùng lúc.

Ví dụ, API có thể cho phép 60 request mỗi giây nhưng chỉ xử lý tối đa 20 request đồng thời. Khi operation chậm, concurrency limit ngăn số request đang giữ worker và memory tăng không giới hạn.

### 10.2. Slow client

Client có thể mở kết nối rồi gửi header/body rất chậm. Nếu server giữ connection, buffer và worker vô thời hạn, một số lượng nhỏ client cũng có thể chiếm nhiều tài nguyên.

Read deadline, idle timeout, giới hạn header/body và giới hạn connection giúp kiểm soát tình huống này.

### 10.3. Giới hạn outbound

Một workload không tin cậy có thể cố tạo nhiều kết nối outbound hoặc gửi lượng dữ liệu lớn. Egress policy, destination allowlist, connection cap và bandwidth quota có thể hạn chế khả năng gây ảnh hưởng tới mạng nội bộ hoặc dịch vụ bên ngoài.

## 11. Admission control và backpressure

**Admission control** quyết định có nhận thêm công việc hay không dựa trên capacity và policy hiện tại. **Backpressure** làm chậm hoặc từ chối producer khi consumer không xử lý kịp.

Nếu hệ thống luôn nhận mọi request rồi mới tìm cách xử lý, queue có thể tăng vô hạn và giữ nhiều bộ nhớ.

Một quy trình:

1. Xác định identity và quota của caller.
2. Kiểm tra payload/work budget.
3. Kiểm tra concurrency và capacity còn lại.
4. Chỉ nhận việc nếu có chỗ hoặc có deadline phù hợp.
5. Nếu không nhận, trả lỗi có thể retry hoặc yêu cầu giảm tốc.
6. Không giữ tài nguyên lớn trước khi admission được chấp nhận.

### 11.1. Queue phải có giới hạn

Queue cần giới hạn:

- Số item.
- Tổng byte.
- Thời gian chờ tối đa.
- Số item mỗi tenant.
- Mức ưu tiên và chính sách eviction nếu có.

Một queue chỉ giới hạn số item có thể vẫn chiếm quá nhiều RAM nếu một item rất lớn.

### 11.2. Reject sớm có thể an toàn hơn chờ vô hạn

Khi không còn capacity, trả lỗi như 429, 503, RESOURCE_EXHAUSTED hoặc lỗi tương đương theo protocol giúp caller biết cần giảm tải hoặc thử lại sau. Không nên nhận request rồi giữ nó trong queue không giới hạn.

Mã lỗi cụ thể phụ thuộc giao thức và semantics của API.

## 12. Quota theo user và tenant

Trong hệ thống nhiều tenant, một tenant có thể tiêu thụ phần lớn tài nguyên dùng chung. Quota giúp bảo vệ fairness và giảm noisy-neighbor effect.

Quota có thể áp dụng cho:

- Request rate.
- Concurrent request/job.
- Storage bytes và số object.
- API call hoặc compute unit.
- Connection và subscription.
- Queue bytes và pending jobs.
- Tổng thời gian CPU hoặc thời gian xử lý theo kỳ.

### 12.1. Quota riêng và quota tổng

Nếu mỗi tenant có quota riêng 100 worker nhưng service chỉ có 500 worker, 10 tenant cùng đạt quota sẽ yêu cầu 1.000 worker. Vì vậy cần cả:

- Per-tenant quota.
- Global service capacity.
- Admission control khi tổng capacity không đủ.

Quota riêng không tạo thêm tài nguyên vật lý.

### 12.2. Hierarchical quota

Quota có thể phân cấp: tổ chức → project → tenant → user → operation. Giới hạn ở tầng con không thể vượt quota cha. Khi tính capacity, cần tính cả usage của các sibling trong cùng parent.

### 12.3. Fairness không chỉ là chia đều

Một tenant có thể được cấp weight hoặc quota khác dựa trên gói dịch vụ, ưu tiên hoặc hợp đồng. Điều quan trọng là policy minh bạch, có giới hạn tổng và không để một tenant vượt quyền tiêu thụ đã được cấp.

## 13. Atomic accounting và tránh vượt quota do race

Nếu nhiều thread cùng kiểm tra quota rồi cùng cấp phát, một giới hạn tưởng như chặt có thể bị vượt:

~~~
if used_bytes + requested_bytes <= quota:
    allocate(requested_bytes)
    used_bytes += requested_bytes
~~~

Hai thread có thể cùng đọc used_bytes cũ, cùng thấy còn chỗ rồi cùng cấp phát. Tổng thực tế vượt quota.

### 13.1. Reserve trước, commit sau

Một cách thiết kế là reserve ngân sách một cách nguyên tử trước khi thực hiện:

~~~
reservation = try_reserve(tenant, requested_bytes)
if reservation failed:
    reject_request()

try:
    result = perform_work()
    commit_or_adjust(reservation, actual_bytes)
finally:
    release_unused_reservation(reservation)
~~~

Đây là pseudocode khái niệm. Cơ chế thực tế có thể dùng atomic counter, lock, database transaction hoặc quota service. Cần bảo đảm reservation được release đúng một lần trên success, failure, timeout và cancellation.

### 13.2. Distributed quota

Nếu nhiều instance cùng phục vụ một tenant, mỗi instance có local counter riêng có thể khiến tổng usage vượt quota toàn hệ thống. Cần một cơ chế phối hợp:

- Central quota service.
- Atomic counter hoặc transaction trong storage dùng chung.
- Lease/reservation theo instance với tổng reservation bị giới hạn.
- Partition quota có kiểm soát và reconciliation.

Chọn cách triển khai theo yêu cầu độ chính xác, availability và độ trễ. Cache quota cục bộ cần có giới hạn và thời hạn rõ ràng.

### 13.3. Kiểm tra và sử dụng phải gắn với cùng tài nguyên

Không nên kiểm tra quota trên một object rồi thực hiện allocation trên object khác sau khi state thay đổi. Đây là một dạng time-of-check/time-of-use (TOCTOU). Reservation hoặc lock cần bao phủ ranh giới từ kiểm tra tới cấp quyền sử dụng.

## 14. Enforcement: điều gì xảy ra khi chạm giới hạn?

Hệ thống cần có hành vi xác định khi limit bị chạm:

| Hành vi | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| Reject | Không thể nhận thêm công việc | Từ chối request vượt quota |
| Throttle | Có thể tiếp tục với tốc độ thấp hơn | Giảm tốc độ CPU hoặc network |
| Queue có giới hạn | Có capacity trong thời gian ngắn | Chờ một worker rảnh |
| Cancel | Operation đã vượt budget | Hủy job hết deadline |
| Reclaim/evict | Có tài nguyên có thể thu hồi | Loại cache entry |
| Degrade | Có thể bỏ chức năng phụ | Tắt preview hoặc analytics |
| Terminate | Workload vượt giới hạn an toàn hoặc bị treo | Dừng process/job cô lập |
| Alert/escalate | Cần người vận hành xem xét | Cảnh báo quota gần cạn |

Không phải tài nguyên nào cũng có cùng kiểu enforcement. CPU có thể throttling; memory có thể allocation failure hoặc OOM; FD limit có thể làm thao tác mở thất bại; queue có thể reject.

### 14.1. Không để enforcement tạo lỗi dây chuyền

Nếu tất cả worker cùng bị terminate khi chạm limit, service có thể mất capacity hoàn toàn. Nếu mọi request đều retry ngay sau RESOURCE_EXHAUSTED, tải có thể tăng thêm.

Thông báo lỗi nên có retry guidance hoặc Retry-After khi phù hợp. Retry phải có backoff, jitter và deadline.

## 15. Fail-safe behavior và cleanup

Khi operation bị từ chối hoặc bị hủy do resource limit, hệ thống cần giữ trạng thái nhất quán:

- Không để reservation hoặc quota counter bị rò rỉ.
- Đóng file/socket và release buffer đúng lifecycle.
- Dọn file tạm hoặc đánh dấu cleanup pending.
- Không commit dữ liệu dở dang.
- Xử lý transaction hoặc compensation theo hợp đồng.
- Không retry side effect một cách mù quáng.
- Ghi nhận nguyên nhân kết thúc và resource limit đã chạm.

### 15.1. Timeout không chứng minh operation đã dừng

Caller có thể nhận timeout trong khi worker hoặc native operation vẫn chạy. Nếu release quota ngay khi caller timeout nhưng operation còn dùng tài nguyên, hệ thống sẽ đánh giá thấp usage thực tế và cho phép nhận thêm công việc.

Quota cần được giữ tới khi operation đạt trạng thái terminal hoặc khi nền tảng xác nhận tài nguyên đã được thu hồi.

### 15.2. Giới hạn cleanup

Cleanup cũng có thể tiêu thụ CPU, I/O và thời gian. Cần tránh để hàng nghìn operation cùng cleanup nặng sau một sự kiện. Có thể chia batch, dùng worker riêng và giữ budget dành cho recovery.

## 16. Cô lập workload và resource limits

Resource limits hiệu quả hơn khi workload có ranh giới tài nguyên rõ:

- Process riêng cho plugin hoặc job không tin cậy.
- Container có CPU, memory, PID và I/O limits.
- VM riêng khi cần isolation mạnh hơn ở cấp hệ thống.
- Worker pool riêng cho tác vụ CPU-heavy hoặc blocking.
- Filesystem quota và thư mục tạm riêng.
- Network namespace hoặc egress policy.

### 16.1. Process boundary

Process có address space riêng và có thể được áp dụng giới hạn process-level. Tuy nhiên, process vẫn chia sẻ kernel, host CPU, RAM và nhiều tài nguyên hệ thống với process khác.

### 16.2. Container boundary

Container thường dùng cơ chế kernel để cô lập và giới hạn nhóm process. Nó giúp accounting và enforcement theo workload, nhưng container không nhất thiết có kernel riêng. Cấu hình quyền, namespace, cgroup và host vẫn quyết định mức bảo vệ thực tế.

### 16.3. VM boundary

VM có thể tạo ranh giới mạnh hơn ở cấp hệ điều hành khách và thiết bị ảo, nhưng vẫn chia sẻ phần cứng và hypervisor. CPU/RAM quota, device policy và hypervisor security vẫn quan trọng.

### 16.4. Resource limit không phải security boundary duy nhất

CPU quota hoặc memory limit chỉ giới hạn mức tiêu thụ được đo theo policy. Chúng không tự ngăn truy cập trái phép, khai thác lỗ hổng kernel/hypervisor hoặc rò rỉ dữ liệu qua kênh khác.

## 17. Giới hạn cho mã/plugin không tin cậy

Nếu hệ thống cho chạy plugin, script hoặc user-supplied job, cần kết hợp:

- Identity riêng và quyền tối thiểu.
- Process/container/VM isolation phù hợp threat model.
- CPU, memory, PID, FD và storage limits.
- Network egress policy.
- Deadline và cancellation.
- Giới hạn input, output, recursion và số bước.
- Không chia sẻ secret hoặc host path không cần thiết.
- Giám sát usage và terminate khi vượt policy.

Không nên chạy mã không tin cậy trong cùng process với thành phần nhạy cảm chỉ dựa vào timeout hoặc một biến quota trong ứng dụng. Một đoạn mã chạy trong cùng address space có thể truy cập nhiều trạng thái hơn dự kiến nếu không có sandbox thực sự.

### 17.1. Giới hạn output và khả năng thoát dữ liệu

Một plugin có thể tạo output quá lớn hoặc gửi dữ liệu ra ngoài. Output size limit bảo vệ memory/storage; egress policy và authorization bảo vệ đường truyền dữ liệu. Hai kiểm soát cần phối hợp.

## 18. Fairness và noisy-neighbor control

Trong hệ thống nhiều tenant, một tenant có thể không vượt quota tuyệt đối nhưng vẫn gây ảnh hưởng bằng cách giữ connection hoặc worker lâu hơn các tenant khác.

Các biện pháp:

- Per-tenant concurrency limit.
- Queue riêng hoặc partition theo tenant.
- Weighted fair scheduling.
- Giới hạn số connection và pending jobs.
- Giới hạn tổng bytes trong queue.
- Rate limit và burst budget.
- Ưu tiên cho control plane và health/recovery tasks.

### 18.1. Fairness theo chi phí thực

Đếm request có thể không phản ánh chi phí. Một request tìm một record và một request quét hàng triệu record đều tính là một request nhưng tiêu thụ tài nguyên khác nhau.

Có thể tính quota theo byte, record, compute unit, thời gian CPU hoặc một cost estimate phù hợp với workload.

### 18.2. Giữ capacity cho hoạt động quản trị

Nếu workload chiếm hết worker, hệ thống có thể không còn worker để xử lý health check, shutdown, cleanup hoặc recovery. Nên giữ capacity hoặc executor riêng cho control-plane và nhiệm vụ thiết yếu.

## 19. Ví dụ: xử lý archive do người dùng tải lên

Một service nhận archive, kiểm tra nội dung và giải nén vào vùng lưu trữ riêng. Archive có thể lớn, có nhiều entry hoặc bung ra nhiều dữ liệu.

Các kiểm soát nên có:

1. Giới hạn kích thước upload.
2. Giới hạn số entry và độ sâu đường dẫn.
3. Giới hạn tổng kích thước sau giải nén.
4. Giới hạn số file được tạo.
5. Giới hạn CPU time và deadline.
6. Giới hạn memory/buffer.
7. Giới hạn storage quota theo tenant.
8. Chạy worker trong process/container riêng.
9. Chỉ ghi trong thư mục đích được cấp.
10. Cleanup file tạm khi lỗi hoặc vượt limit.

Luồng xử lý:

```mermaid
flowchart TD
    A["Nhận archive"] --> B["Kiểm tra identity và tenant quota"]
    B --> C["Validate upload size và format"]
    C --> D["Admission control / reserve budget"]
    D --> E["Worker cô lập với CPU, RAM, PID và storage limits"]
    E --> F["Giải nén có giới hạn entry, depth và expanded bytes"]
    F --> G{"Còn trong budget?"}
    G -->|Có| H["Validate nội dung và publish kết quả"]
    G -->|Không| I["Cancel/terminate operation"]
    I --> J["Cleanup và release reservation"]
    H --> K["Commit usage và trả kết quả"]
    J --> L["Ghi nhận limit event"]
    K --> M["Hoàn tất"]
    L --> M
```

Nếu worker vượt memory limit, process/container có thể bị hệ thống kết thúc. Service cha cần nhận diện lỗi, dọn trạng thái tạm và không tự động retry vô hạn cùng một archive.

## 20. Đo lường và chẩn đoán

Resource limits chỉ hữu ích khi có thể quan sát usage, ngưỡng và enforcement event.

| Nhóm | Chỉ số nên theo dõi |
| --- | --- |
| CPU | CPU time, throttled time, operation duration, compute budget exhausted |
| Memory | Heap/RSS/container charge, peak bytes, allocation failures, OOM events |
| Process/task | Process/thread count, PID usage, task creation failures |
| Handles | Open FD/handle count, connection count, limit errors |
| Storage | Bytes, inode, temp files, output bytes, I/O latency |
| Network | Request rate, active connections, bytes in/out, egress denials |
| Application | Queue depth/bytes, concurrency, rejected requests, per-tenant usage |
| Enforcement | Reject, throttle, cancel, evict, terminate và retry counts |
| Recovery | Cleanup duration, leaked reservation, worker restart, backlog |

### 20.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Service chậm khi burst traffic | Queue/concurrency không giới hạn hoặc CPU quota bị chạm | Queue bytes, active work và throttled time |
| Process bị OOM | Input/output lớn, cache vô hạn hoặc memory budget thiếu | Peak memory theo request và container events |
| Không tạo được worker mới | PID/task limit hoặc thread stack pressure | Task count và process/container limit |
| Không accept được connection | FD limit hoặc connection quota | FD usage theo process/user/container |
| Một tenant làm tenant khác chậm | Shared pool không có per-tenant quota/fairness | Usage, queue và concurrency theo tenant |
| Timeout nhưng CPU vẫn cao | Operation không dừng sau timeout | Cancellation propagation và active task count |
| Quota bị vượt khi nhiều request đồng thời | Accounting/check-and-increment không atomic | Reservation race và distributed counter |
| Retry làm sự cố nặng hơn | Không có backoff/jitter hoặc retry budget | Retry rate, downstream load và deadline |
| Disk đầy sau lỗi | File tạm/output không được cleanup | Temp usage, cleanup failures và retention |
| Chỉ host bị chậm dù container còn quota | Host contention hoặc ancestor limit | Host capacity và parent cgroup/VM policy |

### 20.2. Quy trình điều tra

1. Xác định tài nguyên nào đang cạn hoặc bị throttling.
2. Xác định workload/identity gây usage và phạm vi limit áp dụng.
3. Đối chiếu usage thực tế với limit ở process, tenant, container và host.
4. Kiểm tra input size, work count, queue và thời gian giữ tài nguyên.
5. Xác minh accounting và reservation có atomic, nhất quán không.
6. Kiểm tra enforcement action và mã lỗi trả cho caller.
7. Xem operation đã dừng thật chưa sau timeout/cancellation.
8. Kiểm tra cleanup, quota release và retry behavior.
9. Thử tải hợp lệ và tải biên trong môi trường kiểm soát.
10. Điều chỉnh limit dựa trên capacity, fairness và mục tiêu availability.

## 21. Kiểm thử resource limits

Không nên chỉ kiểm tra đường chạy bình thường. Cần xác minh hệ thống hoạt động đúng khi chạm từng loại giới hạn.

Các bài kiểm thử:

- Request đúng giới hạn và vượt giới hạn một đơn vị.
- Nhiều request đồng thời cùng reserve quota.
- Burst traffic và client gửi chậm.
- Queue đầy theo số item và theo tổng byte.
- Worker bị treo hoặc không phản hồi cancellation.
- Allocation thất bại hoặc container chạm memory limit.
- Process chạm PID/FD limit.
- Disk hết byte hoặc inode.
- Output vượt maximum size.
- Tenant đạt quota trong khi tenant khác vẫn cần phục vụ.
- Restart/cleanup sau khi operation bị terminate.

### 21.1. Kiểm tra biên và tính nguyên tử

Với quota Q:

- Usage Q-1, request 1 đơn vị.
- Usage Q, request 1 đơn vị.
- Usage Q+1 do trạng thái cũ hoặc import.
- Hai request đồng thời cùng xin phần còn lại.

Hệ thống cần có kết quả xác định, không vượt quota do race và không giữ reservation sau lỗi.

### 21.2. Kiểm tra phục hồi

Sau khi vượt limit, cần xác minh:

- Tài nguyên được release.
- Worker/pool vẫn có thể nhận việc mới.
- Quota counter trở về đúng.
- File tạm và handle được cleanup.
- Caller nhận lỗi phù hợp.
- Một tenant không làm các tenant khác bị khóa lâu hơn cần thiết.

## 22. Các nguyên tắc thiết kế an toàn

- **Đặt giới hạn theo threat model:** xác định ai có thể tạo tải và tài nguyên nào cần bảo vệ.
- **Dùng nhiều chiều budget:** rate, concurrency, duration, size, work, memory và handles.
- **Giới hạn từ sớm:** validate payload và admission trước khi cấp phát lớn hoặc giữ worker.
- **Đặt giới hạn ở nhiều tầng:** request, tenant, pool, process, container và host.
- **Dùng accounting nguyên tử:** reserve trước khi sử dụng và release đúng một lần.
- **Giữ queue hữu hạn:** giới hạn cả số item, tổng byte và thời gian chờ.
- **Kết hợp isolation:** dùng process/container/VM phù hợp cho workload không tin cậy.
- **Chọn enforcement rõ ràng:** reject, throttle, cancel, degrade hoặc terminate theo policy.
- **Cleanup sau mọi đường lỗi:** timeout, cancellation, crash và limit exceeded.
- **Không retry vô hạn:** dùng deadline, retry budget, backoff và jitter.
- **Giữ capacity cho recovery:** dành tài nguyên cho health check, cleanup và control plane.
- **Theo dõi theo tenant/workload:** phát hiện noisy neighbor và bất thường.
- **Kiểm thử lúc chạm ngưỡng:** xác minh cả enforcement lẫn khả năng phục hồi.

## 23. Những nhầm lẫn thường gặp

**“Resource limit là đủ để sandbox mã không tin cậy.”** Không đúng. Limit chỉ giới hạn mức tiêu thụ; cần isolation và authorization để kiểm soát truy cập.

**“Chỉ cần CPU timeout.”** Không đủ. Workload có thể cạn memory, FD, PID, storage, network hoặc giữ connection quá lâu.

**“Rate limit và concurrency limit là một.”** Không đúng. Rate giới hạn tốc độ bắt đầu; concurrency giới hạn số operation đang chạy.

**“Giới hạn ở container là đủ.”** Không hẳn. Ứng dụng vẫn cần payload, queue, tenant và operation budget để từ chối sớm.

**“Queue càng lớn càng hấp thụ burst tốt.”** Không đúng. Queue vô hạn biến burst thành memory exhaustion và latency kéo dài.

**“Kiểm tra quota rồi tăng counter là đủ.”** Không nếu thao tác không atomic; nhiều request đồng thời có thể cùng vượt quota.

**“Caller timeout thì quota có thể release ngay.”** Không nếu worker hoặc operation nền vẫn đang dùng tài nguyên.

**“Mỗi tenant có quota riêng nên tổng hệ thống luôn an toàn.”** Không. Tổng quota của các tenant có thể vượt capacity toàn service.

**“Limit bị chạm thì luôn nên terminate.”** Không. Có trường hợp reject, throttle, queue hoặc degrade ít gây gián đoạn hơn.

**“Average usage thấp nghĩa là không cần limit.”** Không đúng. Burst, input bất thường và workload đồng thời có thể tạo peak rất lớn.

## 24. Tự kiểm tra

**Câu 1.** Vì sao resource limits là một lớp kiểm soát bảo mật?

**Trả lời:** Chúng giới hạn mức CPU, memory, I/O hoặc handle mà một workload có thể tiêu thụ, giảm nguy cơ resource exhaustion và bảo vệ tính sẵn sàng cho workload khác.

**Câu 2.** Resource limit khác authorization thế nào?

**Trả lời:** Authorization quyết định caller được phép truy cập/thực hiện gì; resource limit quyết định caller được tiêu thụ bao nhiêu tài nguyên.

**Câu 3.** Vì sao cần cả rate limit và concurrency limit?

**Trả lời:** Rate limit kiểm soát tốc độ request mới; concurrency limit kiểm soát số operation đang giữ worker, connection và memory cùng lúc.

**Câu 4.** Vì sao giới hạn queue theo số item có thể chưa đủ?

**Trả lời:** Kích thước item có thể khác nhau rất lớn. Cần giới hạn thêm tổng byte và thời gian chờ.

**Câu 5.** Vì sao quota check cần atomic reservation?

**Trả lời:** Nhiều request có thể cùng đọc usage cũ và cùng nghĩ còn capacity. Reservation nguyên tử ngăn tổng allocation vượt quota do race.

**Câu 6.** Vì sao timeout không cho phép release resource ngay?

**Trả lời:** Operation có thể vẫn chạy sau khi caller timeout. Chỉ release khi operation đã dừng hoặc nền tảng xác nhận không còn sử dụng tài nguyên.

**Câu 7.** Vì sao per-tenant quota cần đi cùng global quota?

**Trả lời:** Tổng quota riêng của mọi tenant có thể vượt capacity service. Global admission control vẫn cần bảo vệ tổng tài nguyên.

**Câu 8.** Resource limits có thay thế process/container isolation không?

**Trả lời:** Không. Limit kiểm soát mức tiêu thụ; isolation kiểm soát ranh giới truy cập và phạm vi ảnh hưởng.

**Câu 9.** Khi một operation vượt limit, cần kiểm tra điều gì sau khi trả lỗi?

**Trả lời:** Xác minh operation đã dừng, reservation được release, buffer/handle/file tạm được cleanup và retry không tạo side effect trùng.

**Ghi nhớ:** Resource limits là một lớp kiểm soát ảnh hưởng của mã: chúng hạn chế mức CPU, memory, process, handle, storage, network và công việc mà một operation hoặc workload có thể tiêu thụ. Kết hợp limit theo request, tenant, process, container và host với admission control, queue hữu hạn, backpressure và isolation phù hợp. Accounting phải nhất quán khi nhiều request cạnh tranh quota; timeout không có nghĩa operation đã dừng nên tài nguyên chỉ được release sau trạng thái terminal. Chọn hành vi enforcement rõ ràng, giữ capacity cho recovery và kiểm thử cả lúc chạm ngưỡng. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
