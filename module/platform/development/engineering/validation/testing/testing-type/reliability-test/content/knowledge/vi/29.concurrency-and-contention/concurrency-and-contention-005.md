# Lease hoặc distributed lock hết hạn khi tác vụ chưa xong

## Mục tiêu

Một worker có thể lấy distributed lock, bắt đầu xử lý tác vụ dài, rồi bị dừng tạm thời do garbage collection, scheduler pause, network partition hoặc dependency chậm. Trong lúc worker đó chưa biết mình đã mất quyền, lease có thể hết hạn. Một worker khác lấy lease mới và bắt đầu xử lý cùng tài nguyên. Khi worker cũ chạy tiếp, hai worker có thể cùng tạo side effect hoặc ghi dữ liệu theo thứ tự sai.

Lease giúp quyền sở hữu tự hết hạn nếu holder không còn gia hạn được. Distributed lock giúp các tiến trình phối hợp để chỉ một bên được vào vùng xử lý cần bảo vệ. Tuy nhiên, hết hạn lease không tự dừng process cũ và cũng không tự ngăn một request đã gửi tới database hoặc hệ thống ngoài hoàn tất. Vì vậy, hệ thống cần bảo vệ cả quyền sở hữu lẫn tài nguyên được thao tác.

Bài học này thuộc chương **Đồng thời và tranh chấp** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung giải thích sự khác nhau giữa lock và lease, nguyên nhân lease hết hạn khi tác vụ còn chạy, stale holder, lease renewal, fencing token, idempotency và cách bảo vệ thao tác tại resource đích. Người học sẽ biết cách thiết kế state machine cho lease, chọn TTL và renewal policy, kiểm thử race condition, quan sát stale operation và chứng minh một holder đã mất quyền không thể làm hỏng trạng thái mới.

## 1. Distributed lock và lease khác nhau thế nào?

Distributed lock là cơ chế phối hợp nhiều process hoặc host để giới hạn quyền truy cập đồng thời vào một tài nguyên hoặc critical section. Một client lấy lock trước khi thực hiện thao tác và nhả lock sau khi hoàn tất.

Lease là quyền sở hữu có thời hạn. Holder chỉ được coi là còn quyền khi lease vẫn hiệu lực theo cơ chế cấp phát và gia hạn của hệ thống. Nếu holder không gia hạn trước expiry, quyền sở hữu có thể được cấp cho client khác.

| Khái niệm | Ý nghĩa | Vấn đề cần xử lý |
|---|---|---|
| Lock | Quyền vào vùng xử lý được bảo vệ | Deadlock, holder chết, lock không được nhả |
| Lease | Quyền sở hữu có thời hạn | Expiry, renewal failure, stale holder |
| Lease holder | Process đang giữ quyền theo lease | Có thể bị pause nhưng vẫn tiếp tục chạy sau đó |
| Lease expiry | Thời điểm quyền sở hữu hết hiệu lực | Holder cũ có thể chưa nhận ra |
| Fencing token | Token có thứ tự để resource từ chối holder cũ | Resource phải kiểm tra token khi nhận thao tác |
| Idempotency key | Khóa nhận diện một logical operation | Ngăn retry hoặc xử lý lặp tạo effect trùng |

Một lock không có thời hạn có thể bị giữ vô hạn nếu process chết trước khi release. Lease giảm nguy cơ lock bị kẹt vĩnh viễn, nhưng tạo ra một vấn đề mới: holder cũ có thể tiếp tục chạy sau khi lease đã được cấp cho holder mới.

### Lease không phải lệnh dừng process

Khi lease hết hạn:
- Lock service có thể cho client khác lấy quyền.
- Holder cũ có thể vẫn chạy trong CPU.
- Một thread bị pause có thể thức dậy sau vài phút.
- Một request đã gửi tới database có thể vẫn commit.
- Một lời gọi external API có thể hoàn tất dù caller đã timeout.
- Holder cũ có thể không nhận được thông báo lease lost.

Do đó, không được giả định lease expiry tự động chấm dứt critical section ở mọi hệ thống. Resource đích phải có cách nhận diện và từ chối thao tác đến từ holder đã lỗi thời.

## 2. Kịch bản lease hết hạn khi tác vụ chưa xong

Giả sử có hai worker cùng xử lý một báo cáo tổng hợp cho customer A. Worker W1 lấy lease với thời hạn 30 giây và bắt đầu đọc dữ liệu, tính kết quả. Sau đó W1 bị pause 40 giây do process suspension.

Trong lúc đó:
1. Lease của W1 hết hạn.
2. Worker W2 lấy lease mới cho cùng customer A.
3. W2 hoàn tất và ghi kết quả phiên bản mới.
4. W1 tiếp tục chạy với dữ liệu cũ.
5. W1 ghi đè kết quả của W2 nếu storage không kiểm tra quyền sở hữu.

Timeline:

~~~text
Thời gian       W1                         Lease service             W2
---------       --                         -------------             --
t0              Acquire lease ------------- Grant token 41
t1              Bắt đầu xử lý
t2              Process bị pause
t3                                         Lease 41 hết hạn
t4                                         Grant token 42 ----------- Acquire
t5                                                                    Xử lý
t6                                                                    Commit kết quả mới
t7              W1 chạy tiếp
t8              Gửi ghi với token 41
t9                                         Resource từ chối token cũ
~~~

Nếu resource không kiểm tra fencing token hoặc version, W1 có thể ghi sau W2 và làm trạng thái lùi về kết quả cũ. Đây là stale write.

### Điều gì làm lỗi khó phát hiện?

- Cả W1 và W2 đều ghi log rằng đã lấy lock thành công ở thời điểm khác nhau.
- Lock service chỉ cho biết lease hiện tại, không kiểm soát mọi request đã gửi.
- W1 có thể không nhận được event lease expired.
- Dashboard chỉ hiển thị số lock acquisition, không phát hiện hai effect chồng lấn.
- Ghi của W1 có thể hợp lệ về cú pháp và transaction nhưng sai về thứ tự nghiệp vụ.

Kiểm thử phải quan sát cả lease service, holder và resource đích. Một lock acquisition thành công không đủ chứng minh các thao tác sau đó vẫn được quyền thực hiện.

## 3. Nguyên nhân lease hết hạn trước khi công việc hoàn tất

Lease expiry thường là kết quả của một khoảng dừng hoặc chậm trễ lớn hơn TTL hoặc renewal margin.

### Process và runtime pause

- Stop-the-world garbage collection.
- Process bị suspend hoặc container bị freeze.
- CPU starvation hoặc scheduler delay.
- VM pause hoặc host overload.
- Thread giữ lease bị deadlock.
- Event loop bị block bởi tác vụ đồng bộ dài.

### Network và coordination

- Network partition giữa holder và lock service.
- Packet loss hoặc latency tăng.
- Connection pool cạn khiến heartbeat không gửi được.
- Lock service quá tải hoặc failover.
- DNS/service discovery trỏ tới endpoint cũ.
- Authentication token hết hạn khiến renew bị từ chối.

### Workload và dependency

- Tác vụ thực tế lâu hơn estimate.
- Database lock wait hoặc query chậm.
- External API không trả response.
- Queue backlog làm worker giữ quyền lâu.
- Một bước retry kéo dài quá thời hạn lease.
- Cleanup hoặc flush dữ liệu chậm.

### Clock và time measurement

- Các node dùng wall clock lệch nhau.
- Clock bị điều chỉnh đột ngột.
- Lease service và client diễn giải expiry khác nhau.
- Client tính remaining time bằng timestamp không phù hợp.

Không phải mọi hệ thống lease đều dựa vào clock client. Nhiều hệ thống dùng server-side expiry hoặc consensus time semantics. Cần hiểu implementation thực tế trước khi kết luận clock skew có thể làm expiry sớm hoặc muộn.

## 4. Các trạng thái của lease holder

Một holder nên quản lý quyền sở hữu bằng state machine rõ ràng. Không chỉ lưu một boolean như locked=true vì boolean không diễn tả được trạng thái renewal đang chờ, lease đã mất hoặc release chưa xác nhận.

Một state model tham khảo:

~~~text
UNOWNED
   |
   v
ACQUIRING
   |
   v
ACTIVE
   |
   +------> RENEWING ------> ACTIVE
   |             |
   |             +---------> LOST
   |
   +------> RELEASING -----> RELEASED
   |
   +------> EXPIRED
                  |
                  v
                 LOST
~~~

Ý nghĩa:
- **UNOWNED:** chưa có quyền sở hữu.
- **ACQUIRING:** đang xin lease.
- **ACTIVE:** lease được xác nhận còn hiệu lực.
- **RENEWING:** đang gia hạn và chưa có xác nhận mới.
- **RELEASING:** đang nhả lease.
- **RELEASED:** đã nhả thành công.
- **EXPIRED:** lease đã hết hạn theo nguồn có thẩm quyền.
- **LOST:** holder không còn được phép thực hiện protected operation.

### Quy tắc chuyển trạng thái

- Chỉ bắt đầu protected operation sau khi acquisition được xác nhận.
- Renewal đang chờ không đồng nghĩa lease đã được gia hạn.
- Nếu không thể xác nhận renewal trong safe window, chuyển sang LOST hoặc trạng thái không được phép ghi.
- Khi lease lost, không bắt đầu operation mới.
- Operation đang chạy phải được hủy nếu an toàn hoặc bị chặn ở resource đích bằng fencing.
- Release chỉ giải phóng lease hiện tại nếu owner/token khớp; holder cũ không được xóa lease của holder mới.
- Không tự chuyển từ LOST về ACTIVE chỉ vì network hồi phục; cần acquire lease mới với token mới.

State machine cần được kiểm thử ở mọi cạnh chuyển trạng thái, đặc biệt khi timeout và response đến muộn.

## 5. Chọn TTL và renewal interval

TTL là thời hạn lease. Renewal interval là khoảng thời gian holder chờ trước khi yêu cầu gia hạn tiếp theo. TTL quá ngắn làm renewal nhạy với jitter và pause; TTL quá dài làm thời gian chờ trước khi worker mới có thể nhận quyền tăng lên.

### Các yếu tố cần tính

- Thời gian pause runtime có thể gặp.
- Network latency và tail latency tới lock service.
- Lock service failover time.
- Scheduler delay.
- Thời gian xử lý của heartbeat thread.
- Retry policy cho renewal.
- Safety margin trước expiry.
- Thời gian tối đa chấp nhận để phát hiện holder chết.

Không chỉ dùng latency trung bình. Renewal cần chịu được tail latency và một số lần retry theo yêu cầu reliability.

### Renewal trước expiry

Nếu TTL là 30 giây, có thể renew theo chu kỳ ngắn hơn TTL, nhưng phải có margin đủ cho nhiều lần thử và xử lý response. Không nên đặt renewal đúng sát expiry.

Một policy nên xác định:
- Thời điểm bắt đầu renew.
- Số lần retry và backoff.
- Deadline nhận xác nhận.
- Margin tối thiểu trước expiry.
- Hành vi khi renewal timeout.
- Có được phép tiếp tục read-only hay phải dừng toàn bộ.
- Cách hủy hoặc chuyển giao tác vụ đang chạy.

TTL và renewal interval phải được kiểm chứng bằng fault injection. Không chọn TTL dài vô hạn chỉ để che lỗi pause hoặc renewal.

## 6. Dùng monotonic clock và hiểu nguồn thời gian

Đo duration trong một process nên dùng monotonic clock nếu runtime cung cấp. Monotonic clock tăng theo thời gian trôi qua và không bị nhảy lùi khi wall clock được chỉnh. Wall clock hữu ích để ghi timestamp lịch, nhưng không phù hợp để tự tính duration an toàn khi đồng hồ có thể được điều chỉnh.

### Phân biệt các loại thời gian

- **Wall-clock timestamp:** thời điểm lịch như UTC timestamp.
- **Monotonic time:** bộ đếm chỉ tiến để đo duration trong một process/host.
- **Lease service expiry:** thời điểm hoặc deadline có thẩm quyền theo implementation của lock service.
- **Client safety deadline:** deadline nội bộ mà holder dùng để tự ngừng operation trước khi quyền có thể hết.

Không so sánh monotonic timestamp giữa hai host vì mỗi host có origin riêng. Không giả định timestamp wall-clock của hai host hoàn toàn đồng bộ.

### Safety margin phía client

Một client có thể chủ động dừng operation trước thời điểm expiry dự kiến để giảm nguy cơ stale action. Margin cần tính đến:
- Clock uncertainty nếu client có dùng timestamp.
- Network delay.
- Runtime pause.
- Scheduling jitter.
- Thời gian cần để dừng hoặc cancel operation.

Client-side safety margin là lớp phòng vệ bổ sung. Nó không thay thế fencing tại resource đích vì process có thể pause lâu hơn mọi giả định.

## 7. Fencing token ngăn stale holder ghi dữ liệu

Fencing token là token có thứ tự tăng đơn điệu cho mỗi lần cấp quyền sở hữu mới. Mỗi lần lease được cấp, holder nhận token mới. Resource đích lưu token lớn nhất đã chấp nhận và từ chối thao tác mang token cũ hơn.

Ví dụ:
- W1 nhận token 41.
- Lease W1 hết hạn.
- W2 nhận token 42.
- Resource nhận thao tác của W2 và ghi nhận token 42.
- W1 thức dậy và gửi thao tác token 41.
- Resource từ chối vì 41 nhỏ hơn token mới nhất 42.

### Resource phải kiểm tra fencing

Chỉ cấp token từ lock service là chưa đủ. Database, storage hoặc service đích phải kiểm tra token trong cùng ranh giới nguyên tử với thao tác được bảo vệ.

Pseudo flow:

~~~text
BEGIN TRANSACTION

current_token = read_fence(resource_id)

IF request.token < current_token:
    REJECT stale holder

IF request.token > current_token:
    persist new fence token

apply protected update

COMMIT
~~~

Trong triển khai thực tế, đọc token, cập nhật token và business update cần được bảo vệ bằng transaction, compare-and-swap hoặc cơ chế tương đương. Nếu token được cập nhật riêng rồi business write ở transaction khác, vẫn có race condition.

### Token phải có thứ tự toàn cục trong phạm vi tài nguyên

Token cần được tạo bởi một authority có thể cấp giá trị đơn điệu theo resource hoặc lock scope. Không dùng random UUID nếu resource cần so sánh token cũ/mới. Không dùng timestamp client làm fencing token nếu đồng hồ có thể lệch hoặc quay lùi.

Nếu token 42 được cấp nhưng holder chưa gửi thao tác nào, resource có thể chưa biết token 42 tồn tại. Khi W1 gửi token 41 trước thao tác đầu tiên của W2, resource có thể chưa có bằng chứng token 42 đã được cấp. Vì vậy, thiết kế fencing phải bảo đảm token mới được công bố hoặc resource có thể xác thực token hiện hành. Một cách phổ biến là token được gắn với một epoch/sequence do coordinator cấp và resource kiểm tra theo cơ chế đồng bộ phù hợp; semantics cụ thể phải được xác minh với lock service và storage đang dùng.

### Fencing không thay thế idempotency

Fencing chặn holder cũ sau khi resource đã biết token mới. Nó không tự loại bỏ duplicate request từ cùng holder hợp lệ hoặc retry của cùng logical task. Dùng idempotency key/operation ID để bảo vệ effect lặp.

## 8. Kiểm tra token và business update một cách nguyên tử

Một lỗi phổ biến là kiểm tra fencing token ở application rồi gửi một lệnh ghi riêng tới database. Giữa hai bước, lease có thể hết hạn và holder mới có thể được cấp quyền.

Không nên làm theo mô hình:

~~~text
if lock_service.says_owner(token):
    database.write(data)
~~~

Đây là check-then-act race. Quyền có thể thay đổi sau lần kiểm tra nhưng trước khi write.

### Các cách triển khai

- Database lưu fencing token theo resource và kiểm tra trong transaction ghi.
- Conditional update yêu cầu token không nhỏ hơn token đã lưu.
- Stored procedure thực hiện token validation và business update trong cùng transaction.
- Resource service làm cổng ghi duy nhất và kiểm tra token ở mọi request.
- Dùng transaction/consensus boundary nếu lock và dữ liệu nằm trong cùng hệ thống hỗ trợ.

Nếu resource đích không thể kiểm tra fencing token, cần một cơ chế khác như version/CAS, idempotency, single-writer queue hoặc transaction coordinator. Chỉ có distributed lock bên ngoài không bảo đảm an toàn cho resource không tham gia kiểm tra.

## 9. Lease renewal và xử lý renewal failure

Renewal cần được xem là một giao dịch có kết quả rõ ràng. Gửi yêu cầu gia hạn không đồng nghĩa gia hạn thành công.

### Các kết quả có thể gặp

- **Renew confirmed:** server xác nhận lease được kéo dài.
- **Renew rejected:** lease đã hết hạn, owner/token không khớp hoặc quyền đã bị thu hồi.
- **Renew timeout:** client không biết server đã xử lý yêu cầu hay chưa.
- **Renew response delayed:** phản hồi tới sau khi client đã chuyển trạng thái LOST.
- **Lock service unavailable:** không thể xác nhận quyền sở hữu.

### Quy tắc an toàn

- Chỉ coi renewal thành công khi có xác nhận theo contract.
- Không tiếp tục protected write khi renewal timeout vượt safe deadline.
- Không để response cũ làm sống lại lease đã mất.
- Kiểm tra owner ID và fencing token khi release/renew.
- Nếu lease lost, hủy công việc có thể hủy; resource vẫn phải từ chối stale write.
- Khi acquire lại, lấy token mới và xác định lại trạng thái task trước khi tiếp tục.
- Không retry một side effect chưa rõ kết quả nếu chưa có idempotency/reconciliation.

### Late renewal response

Một response renew có thể tới muộn sau khi holder đã chuyển sang LOST. State machine phải bỏ qua response không còn hợp lệ theo generation/request ID. Nếu không, một callback trễ có thể chuyển state về ACTIVE dù lease đã được cấp cho holder khác.

## 10. Lease expiry và cancellation của tác vụ dài

Khi lease mất, hệ thống cần quyết định tác vụ đang chạy sẽ dừng, hoàn tất phần không gây side effect hay chuyển giao.

### Cancellation không phải lúc nào cũng tức thời

- Thread có thể không kiểm tra cancellation signal.
- Native call hoặc database query có thể không hủy ngay.
- External API có thể đã nhận request.
- Một batch có thể đã commit một phần.
- Process có thể bị pause và chưa đọc được signal.

Do đó, cancellation là best-effort. Fencing và idempotency vẫn cần thiết ở boundary tạo side effect.

### Chia tác vụ thành checkpoint

Với tác vụ dài, chia thành các đơn vị nhỏ:
1. Đọc checkpoint/version hiện tại.
2. Xác nhận lease/token còn hợp lệ.
3. Xử lý một batch có giới hạn.
4. Commit kết quả cùng fencing token và idempotency key.
5. Ghi checkpoint.
6. Kiểm tra quyền trước batch tiếp theo.

Nếu lease mất giữa hai batch, holder mới có thể tiếp tục từ checkpoint bền vững. Không checkpoint trước khi effect đã commit nếu điều đó có thể làm mất công việc.

### Tác vụ không thể chia nhỏ

Với một operation dài không thể checkpoint:
- Dùng resource-side fencing.
- Đặt timeout ở dependency.
- Gắn idempotency key cho operation.
- Ghi trạng thái in-progress và kết quả cuối.
- Có cơ chế tra cứu trạng thái sau timeout.
- Có compensation nếu operation nhiều bước.
- Xác định điều gì xảy ra khi lease lost giữa operation.

Không tuyên bố task đã bị dừng chỉ vì worker ghi log cancellation requested.

## 11. Lock scope, resource identity và quyền sở hữu

Một lock phải bảo vệ đúng resource. Nếu key quá rộng, các tác vụ không liên quan bị tuần tự hóa; nếu key quá hẹp, hai tác vụ có thể cùng sửa một invariant chung.

Ví dụ:
- Lock theo customer ID nếu mọi thay đổi của một customer cần tuần tự.
- Lock theo account ID cho thao tác số dư.
- Lock theo job ID nếu chỉ một worker được xử lý cùng job.
- Lock theo partition nếu dữ liệu được phân chia theo partition.

### Những câu hỏi cần xác định

- Resource ID là gì và có canonical form không?
- Lock scope có bao gồm tenant/region không?
- Có nhiều resource cần lock cùng lúc không?
- Nếu cần nhiều lock, thứ tự acquire có tránh deadlock không?
- Lease owner được nhận diện bằng process ID, instance ID hay attempt ID?
- Một deployment restart có giữ identity cũ không?
- Release có yêu cầu token/owner match không?
- Resource đích có lưu token theo cùng scope không?

Owner identity không nên chỉ là hostname nếu nhiều process trên cùng host hoặc hostname được tái sử dụng. Mỗi acquisition attempt cần identity đủ duy nhất để log và kiểm tra.

## 12. Lease expiry, fencing và distributed lock service

Lock service có thể dùng database transaction, coordination service hoặc consensus system. Semantics khác nhau:
- Lease có thể được quản lý bằng server-side TTL.
- Lock có thể gắn với session và tự giải phóng khi session đóng.
- Một coordination service có thể cấp sequential node hoặc revision.
- Database advisory lock có thể tồn tại theo connection/session.
- Một thư viện lock có thể dùng key-value store và TTL.

Không giả định mọi lock implementation cung cấp fencing token. Nếu không có token, cần đánh giá cơ chế tương đương và rủi ro stale holder.

### Các điểm cần xác minh

- Acquisition có nguyên tử không?
- Hai client có thể cùng nhận success không?
- Lease expiry được quyết định ở đâu?
- Renew và release có kiểm tra owner/token không?
- Coordinator failover có giữ tính đơn điệu của token không?
- Restore từ backup có thể làm token lùi không?
- Lock key có bị tái sử dụng sau cleanup không?
- Network partition được xử lý theo consistency policy nào?
- Có metric cho lease age, renewal và lost event không?

Nếu lock service được khôi phục từ snapshot cũ và sequence token quay lùi, fencing có thể không còn bảo vệ đúng. Cần kiểm tra durability của generation/epoch và hành vi restore.

## 13. Thiết kế test case cho lease expiry khi task chưa xong

Mỗi test cần xác định:
- Resource và lock key.
- Holder hiện tại.
- TTL và renewal interval.
- Tác vụ có side effect gì.
- Fencing token mong đợi.
- Fault point.
- Expected result.
- Bằng chứng ở lock service và resource đích.

### Test case mẫu: holder cũ thức dậy sau expiry

**ID:** LEASE-STALE-HOLDER-01

**Mục tiêu:** chứng minh worker cũ không thể ghi sau khi lease hết hạn và worker mới đã nhận quyền.

**Tiền điều kiện:**
- Có hai worker độc lập.
- Có lock/lease service và resource đích.
- Mỗi acquisition nhận fencing token tăng đơn điệu.
- Resource kiểm tra token trong transaction.
- Có operation ID để phát hiện duplicate.
- Dữ liệu thử có version và expected state.

**Thực hiện:**
1. W1 acquire lease cho resource R và nhận token 41.
2. W1 bắt đầu tác vụ nhưng chưa commit.
3. Pause W1 lâu hơn TTL hoặc chặn renewal.
4. Chờ lease hết hạn theo lock service.
5. W2 acquire lease cho R và nhận token 42.
6. W2 ghi kết quả với token 42.
7. Resume W1.
8. W1 thử ghi kết quả với token 41.
9. Resource phải từ chối stale token.
10. Đọc lại dữ liệu và xác minh kết quả W2 vẫn còn.
11. Kiểm tra log, audit và metric thể hiện W1 đã mất quyền.

**Tiêu chí đạt:**
- W1 không thể tạo protected write sau khi token 42 được resource công nhận.
- W2 tạo đúng một business effect.
- Không có stale overwrite.
- Token và owner được ghi trong evidence.
- Trạng thái lease và operation có thể truy nguyên.
- Tác vụ W1 được hủy hoặc đánh dấu lost theo state machine.

### Test case bổ sung

| Kịch bản | Cách tạo điều kiện | Kết quả mong đợi |
|---|---|---|
| Renewal timeout | Chặn response renew | Holder ngừng protected write khi hết safe window |
| Late renew response | Trì hoãn response cũ | State LOST không quay lại ACTIVE |
| GC/runtime pause | Pause process quá TTL | Stale operation bị fencing |
| Network partition | Cô lập holder khỏi lock service | Không tạo ghi trái quyền |
| Coordinator failover | Restart/failover lock service | Token không quay lùi |
| Concurrent acquisition | Hai client acquire cùng key | Chỉ một acquisition hợp lệ |
| Release từ holder cũ | Holder cũ release sau khi token mới cấp | Không xóa lease mới |
| Long task | Task vượt TTL nhưng renew bình thường | Gia hạn đúng hoặc checkpoint an toàn |
| External side effect | Timeout sau khi provider đã thực hiện | Idempotency/reconciliation ngăn effect kép |
| Token rollback | Restore coordinator state thử nghiệm | Phát hiện hoặc ngăn token reuse/lùi |
| Resource không hỗ trợ fence | Gửi stale request qua đường ghi khác | Test phát hiện đường bypass |
| Client restart | Restart khi task đang in-progress | Acquire mới và resume từ checkpoint |

## 14. Đo và quan sát lease lifecycle

Không chỉ ghi log “lock acquired” và “lock released”. Cần theo dõi toàn bộ vòng đời và các thao tác bị từ chối.

### Metrics gợi ý

- Lock acquisition success/failure.
- Acquisition wait duration.
- Active lease count.
- Lease age và remaining time nếu có thể đo đáng tin cậy.
- Renewal attempt/success/failure/timeout.
- Lease lost/expired count.
- Fencing rejection count.
- Stale operation attempt count.
- Protected operation duration.
- Task cancellation requested/completed.
- In-progress task age.
- Duplicate/idempotency hit.
- Resource version và last accepted fencing generation.

Không đưa raw resource ID, owner ID hoặc operation ID có cardinality cao vào metric label. Dùng log/trace để điều tra một resource cụ thể.

### Log cần có

- Experiment ID và Run ID.
- Resource/lock key đã được redact hoặc chuẩn hóa.
- Owner ID và acquisition attempt ID.
- Fencing token/epoch.
- Acquire, renew, expiry, lost và release timestamps.
- Request/operation ID.
- Protected resource và result.
- Error/timeout class.
- Task checkpoint.
- Cancellation state.
- Resource-side accepted token.

### Timeline và clock

Ghi event time và ingestion time. Dùng monotonic duration trong process khi đo tác vụ và renewal; ghi UTC timestamp để liên kết giữa hệ thống. Nếu các host có clock offset, lưu offset ước lượng. Thứ tự token/generation là bằng chứng tốt hơn timestamp wall-clock cho thứ tự quyền sở hữu.

## 15. Tiêu chí đạt/rớt

Tiêu chí phải được định nghĩa trước run và gắn với invariant được bảo vệ.

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Exclusive acquisition | Chỉ một lease hợp lệ cho cùng scope theo contract | Hai client cùng được xác nhận owner |
| Expiry | Lease hết hạn theo semantics đã định | Holder cũ được coi là owner vô hạn |
| Renewal | Gia hạn được xác nhận trước safe deadline | Client tiếp tục ghi sau renewal timeout |
| Fencing | Resource từ chối token cũ | Stale holder ghi đè dữ liệu mới |
| Atomicity | Token check và protected update cùng ranh giới nguyên tử | Check-then-act race cho phép stale write |
| Idempotency | Retry cùng operation không tạo effect kép | Duplicate side effect |
| Cancellation | Lease lost được phản ánh trong task state | Task tiếp tục khởi tạo effect không được phép |
| Recovery | Holder mới resume từ checkpoint hợp lệ | Mất hoặc xử lý lại batch không an toàn |
| Observability | Acquire/renew/lost/token/reject truy nguyên được | Không xác định được ai ghi và với token nào |
| Fairness/availability | Waiter có tiến triển theo policy | Starvation hoặc lock contention không giới hạn |

Một lease expiry trong lúc task còn chạy không tự động là lỗi nếu holder cũ bị ngăn tạo effect sau khi mất quyền và task được resume/compensate đúng. Lỗi là khi hệ thống cho phép hai holder tạo các cập nhật xung đột hoặc không thể xác định trạng thái cuối.

## 16. Những sai lầm thường gặp

**Cho rằng lease expiry dừng process cũ.** Process có thể resume sau khi pause. Bảo vệ resource bằng fencing.

**Chỉ kiểm tra lock service.** Lock service cấp quyền nhưng không chặn request đã gửi. Kiểm tra token tại resource đích.

**Dùng check-then-act.** Lease có thể hết giữa lúc kiểm tra và lúc ghi. Token validation và update phải nguyên tử.

**Dựa vào boolean locked.** Không phân biệt renewal pending, lost, expired và late response. Dùng state machine.

**Renew quá sát expiry.** Một đợt latency hoặc scheduler delay có thể làm mất lease. Đặt margin dựa trên tail latency và kiểm thử.

**Dùng wall clock để đo duration.** Clock có thể nhảy hoặc lệch. Dùng monotonic clock trong process và authority time theo semantics của lease service.

**Dùng UUID làm fencing token.** UUID không có thứ tự cũ/mới. Dùng generation đơn điệu được cấp bởi authority phù hợp.

**Cho rằng fencing tự ngăn duplicate.** Holder hợp lệ vẫn có thể retry cùng operation. Dùng idempotency key.

**Release không kiểm tra owner/token.** Holder cũ có thể xóa lease mới. Release phải conditional theo acquisition identity.

**Chỉ test task ngắn.** Lỗi thường xảy ra khi pause hoặc dependency delay dài hơn TTL. Test task vượt lease và renewal failure.

**Không kiểm tra đường ghi bypass.** Một API khác có thể ghi storage mà không kiểm tra token. Mọi protected write path phải được bảo vệ.

**Coi cancellation là tức thời.** Request hoặc external side effect có thể vẫn hoàn tất. Cần fencing, idempotency và reconciliation.

**Không giữ token qua failover/restore.** Token có thể lùi sau restore và stale holder được chấp nhận. Kiểm thử monotonicity qua recovery.

## 17. Checklist triển khai và kiểm thử lease

### Thiết kế

- [ ] Resource và lock scope được định nghĩa chính xác.
- [ ] Semantics lock/lease và authority expiry được ghi rõ.
- [ ] TTL, renewal interval và safety margin dựa trên tail latency.
- [ ] State machine có ACTIVE, RENEWING, LOST, EXPIRED và RELEASED.
- [ ] Late response không thể hồi sinh lease đã mất.
- [ ] Fencing token có thứ tự đơn điệu và scope rõ.
- [ ] Resource đích kiểm tra token trong cùng transaction với business update.
- [ ] Idempotency key bảo vệ retry và duplicate effect.
- [ ] Release/renew kiểm tra owner và acquisition identity.
- [ ] Long-running task có checkpoint hoặc recovery policy.
- [ ] Mọi protected write path đều được bảo vệ.
- [ ] Token/epoch vẫn an toàn qua coordinator failover và restore.

### Kiểm thử

- [ ] Pause holder lâu hơn TTL rồi resume.
- [ ] Chặn hoặc làm chậm renewal.
- [ ] Trì hoãn renewal response để kiểm tra state race.
- [ ] Tạo network partition giữa holder và lock service.
- [ ] Tạo concurrent acquisition cho cùng resource.
- [ ] Kiểm tra holder cũ release sau khi holder mới acquire.
- [ ] Thử stale write qua mọi API/resource path.
- [ ] Kiểm tra fencing token không lùi sau failover/restore.
- [ ] Thử duplicate/retry và external side effect timeout.
- [ ] Thử task dài có checkpoint và resume.
- [ ] Kiểm tra cancellation và reconciliation.

### Bằng chứng

- [ ] Experiment ID, Run ID, resource, owner và operation ID truy nguyên được.
- [ ] Acquire/renew/expiry/lost/release timeline được lưu.
- [ ] Fencing token của từng acquisition được ghi.
- [ ] Resource-side accepted/rejected token được xác minh.
- [ ] Không có stale overwrite hoặc duplicate business effect.
- [ ] Task checkpoint và trạng thái cuối được đối soát.
- [ ] Renewal, lease lost và fencing rejection có metric.
- [ ] Clock quality và nguồn thời gian được ghi.
- [ ] Acceptance criteria và giới hạn thử nghiệm được báo cáo.

Lease hoặc distributed lock hết hạn khi tác vụ chưa xong là tình huống bình thường có thể xảy ra trong hệ thống phân tán; điều quyết định độ tin cậy là cách hệ thống xử lý holder cũ sau expiry. Khi lease lifecycle có state machine rõ, renewal có safety margin, fencing token được resource kiểm tra nguyên tử, và task có idempotency hoặc checkpoint phù hợp, worker mới có thể tiếp quản mà không bị stale write hay side effect trùng từ worker cũ.
