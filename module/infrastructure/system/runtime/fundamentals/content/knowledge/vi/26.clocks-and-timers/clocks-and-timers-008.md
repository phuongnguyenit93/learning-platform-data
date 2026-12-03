# Truyền ngân sách thời gian qua nhiều thao tác liên tiếp

Một request thường không chỉ thực hiện một thao tác. Nó có thể chờ trong queue, phân giải DNS, thiết lập kết nối, thực hiện TLS handshake, gọi một dịch vụ khác, đọc/ghi dữ liệu, retry khi lỗi tạm thời rồi tổng hợp kết quả. Nếu mỗi bước tự đặt một timeout đầy đủ mà không quan tâm thời gian đã tiêu tốn, tổng thời gian có thể vượt xa thời hạn mà caller hoặc người dùng mong đợi.

**Ngân sách thời gian (time budget)** là lượng thời gian còn được phép dùng cho một công việc. **Deadline** là mốc cuối mà công việc cần hoàn tất; **timeout** là giới hạn chờ của một thao tác hoặc một giai đoạn. Khi một request đi qua nhiều bước, runtime nên truyền deadline hoặc ngân sách còn lại xuống từng bước và tính lại trước khi bắt đầu/chờ tiếp. Mỗi bước chỉ được sử dụng phần ngân sách còn lại, sau khi dành chỗ cho các bước tiếp theo và cleanup cần thiết.

Bài học thuộc chương **Thời gian và bộ định thời** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho request, task, worker, I/O, RPC, pipeline và job nền; cách biểu diễn deadline và cancellation phụ thuộc nền tảng.

## 1. Vì sao phải truyền ngân sách thời gian?

Giả sử một API có thời hạn phản hồi 1 giây. Để tạo response, nó thực hiện:

1. Chờ queue: tối đa 200 ms.
2. Phân giải DNS và kết nối: tối đa 300 ms.
3. Gọi dịch vụ inventory: tối đa 500 ms.
4. Gọi dịch vụ pricing: tối đa 500 ms.
5. Tổng hợp và serialize response: 100 ms.

Nếu mỗi bước dùng timeout riêng tối đa như trên, tổng thời gian có thể lên tới 2,1 giây, chưa kể scheduling delay và retry. API có thể trả lời sau khi caller đã hết thời gian chờ.

Thay vào đó, request cần một deadline chung. Khi queue đã tiêu tốn 150 ms, các bước còn lại chỉ có khoảng 850 ms. Sau khi connect tiêu tốn thêm 250 ms, các thao tác tiếp theo chỉ còn khoảng 600 ms. Mọi tầng phải tôn trọng cùng mốc cuối.

### 1.1. Timeout riêng lẻ có thể cộng dồn

Giả sử ba thao tác tuần tự đều đặt timeout 2 giây:

```text
Operation A: tối đa 2 giây
Operation B: tối đa 2 giây
Operation C: tối đa 2 giây

Thời gian tổng có thể gần 6 giây
```

Nếu yêu cầu nghiệp vụ chỉ cho phép 2 giây cho cả chuỗi, đặt timeout 2 giây cho từng bước là sai. Cần một deadline tổng và giới hạn cục bộ không được vượt phần ngân sách còn lại.

## 2. Phân biệt timeout, deadline và time budget

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Timeout | Khoảng chờ tối đa cho một thao tác/giai đoạn | Connect timeout 300 ms |
| Deadline | Mốc thời gian cuối mà công việc phải hoàn tất | Request phải xong trước mốc D |
| Time budget | Lượng thời gian còn lại trước deadline | Còn 450 ms để xử lý |
| Duration/elapsed time | Thời gian đã trôi qua | Request đã chạy 550 ms |
| Idle timeout | Giới hạn khoảng thời gian không có tiến triển | Socket không nhận byte mới trong 10 giây |

Timeout thường được dùng để cấu hình một thao tác. Deadline phù hợp để phối hợp nhiều thao tác nối tiếp hoặc lồng nhau. Budget là cách biểu diễn phần thời gian còn được phép dùng tại một thời điểm.

### 2.1. Deadline không phải thời lượng cố định của từng bước

Deadline là mốc chung. Khi một bước hoàn tất sớm, bước sau có thể sử dụng phần ngân sách còn lại; khi một bước chậm, ngân sách cho các bước sau tự giảm.

Nếu một bước có giới hạn nội bộ, timeout thực tế nên là giá trị nhỏ hơn giữa giới hạn cục bộ và ngân sách còn lại:

```text
remaining = deadline - monotonic_now()
effective_timeout = min(local_timeout, remaining)
```

Nếu remaining đã bằng hoặc nhỏ hơn 0, không nên bắt đầu một thao tác mới mà chắc chắn không thể hoàn tất trong deadline.

## 3. Dùng đồng hồ monotonic để đo ngân sách

Để tính thời gian đã trôi qua và thời gian còn lại, nên dùng **monotonic clock** nếu nền tảng cung cấp.

Monotonic clock được thiết kế để đo khoảng thời gian tăng tiến, không bị nhảy lùi/tiến do người dùng chỉnh đồng hồ hoặc đồng bộ giờ hệ thống. Wall clock/calendar clock biểu diễn thời gian lịch và có thể được điều chỉnh.

### 3.1. Vì sao wall clock nguy hiểm cho timeout?

Nếu deadline được tính bằng wall clock:

- Đồng hồ bị chỉnh lùi có thể làm timeout kéo dài bất thường.
- Đồng hồ bị chỉnh tiến có thể làm request hết hạn sớm.
- Đồng bộ thời gian có thể làm timestamp thay đổi trong lúc request đang chạy.

Với timeout nội bộ của một process, tính deadline bằng monotonic time giúp phép trừ ổn định hơn:

```text
start = monotonic_now()
deadline = start + allowed_duration

before_each_step:
    remaining = deadline - monotonic_now()
```

### 3.2. Monotonic timestamp chỉ có ý nghĩa trong clock domain phù hợp

Không được gửi trực tiếp một giá trị monotonic timestamp từ máy A sang máy B rồi so sánh với monotonic clock của máy B. Hai clock domain không có chung epoch hoặc tốc độ/độ lệch được bảo đảm.

Khi truyền deadline qua mạng, cần dùng một giao thức biểu diễn thời hạn có quy tắc rõ ràng, chẳng hạn deadline theo wall-clock với giả định và giới hạn clock skew, hoặc remaining duration được truyền và điều chỉnh để tính cả thời gian truyền. Phần tiếp theo sẽ làm rõ.

## 4. Tạo deadline ở biên request

Ngân sách thường được tạo ở nơi nhận request đầu tiên:

```text
function handle_request(request):
    budget = request_policy.allowed_duration
    deadline = monotonic_now() + budget
    return process_request(request, deadline)
```

Deadline nên được tạo một lần cho vòng đời request và được truyền qua các tầng. Không nên mỗi tầng lại cộng thêm toàn bộ timeout ban đầu vì điều đó làm deadline trôi xa dần.

### 4.1. Request có deadline từ caller

Nếu caller đã gửi deadline hoặc timeout, service nhận cần:

1. Xác thực định dạng và giới hạn giá trị.
2. Áp dụng giới hạn tối đa nội bộ để caller không ép service giữ tài nguyên vô hạn.
3. Chuyển deadline/budget sang clock domain nội bộ theo giao thức.
4. Dùng mốc nội bộ nhất quán trong suốt request.

Service có thể chọn deadline hiệu lực là mốc sớm hơn giữa deadline caller và giới hạn service:

```text
effective_deadline = min(caller_deadline, local_policy_deadline)
```

Phép so sánh chỉ hợp lệ sau khi các mốc đã được chuyển về cùng clock domain hoặc cùng dạng thời gian có semantics so sánh được.

## 5. Truyền ngân sách qua các thao tác tuần tự

Giả sử request thực hiện A rồi B rồi C. Mỗi thao tác nhận cùng deadline hoặc remaining budget được tính lại ngay trước khi bắt đầu:

```text
function process_request(deadline):
    result_a = run_step(A, timeout_for(A, deadline))
    if failed_or_expired(result_a):
        return result_a

    result_b = run_step(B, timeout_for(B, deadline))
    if failed_or_expired(result_b):
        return result_b

    result_c = run_step(C, timeout_for(C, deadline))
    if failed_or_expired(result_c):
        return result_c

    return build_response()
```

Điểm quan trọng là B không nhận lại ngân sách ban đầu của A. Nó nhận phần còn lại tại thời điểm B bắt đầu.

### 5.1. Ví dụ ngân sách giảm dần

Request có tổng budget 900 ms:

| Mốc | Thời gian đã dùng | Budget còn lại |
| --- | ---: | ---: |
| Nhận request | 0 ms | 900 ms |
| Sau queue wait | 120 ms | 780 ms |
| Sau DNS/connect | 310 ms | 590 ms |
| Sau TLS handshake | 430 ms | 470 ms |
| Sau inventory RPC | 690 ms | 210 ms |
| Sau serialize response | 760 ms | 140 ms |

Các con số là ví dụ minh họa. Runtime cần đo thời gian thực tế thay vì giả định từng bước luôn dùng đúng thời lượng dự kiến.

### 5.2. Dành ngân sách cho phần cuối

Không nên để một downstream operation tiêu thụ toàn bộ budget nếu request còn cần:

- Tổng hợp kết quả.
- Ghi trạng thái hoặc audit record.
- Serialize response.
- Gửi response về caller.
- Cleanup tài nguyên.

Có thể dành một phần reserve cho bước cuối. Khi tính timeout cho một dependency, dùng:

```text
usable_budget = remaining_budget - response_reserve - cleanup_reserve
effective_timeout = min(dependency_cap, usable_budget)
```

Reserve cần dựa trên đo lường và yêu cầu thực tế. Nếu reserve quá lớn, hệ thống bỏ phí thời gian; nếu quá nhỏ, request có thể hoàn tất dependency nhưng không kịp trả kết quả.

## 6. Truyền deadline qua các lời gọi lồng nhau

Một request có thể gọi service A; A lại gọi B và C. Nếu mỗi tầng tạo timeout mới độc lập, tổng latency có thể vượt deadline của request gốc.

Quy tắc hữu ích:

- Tầng con nhận deadline của tầng cha hoặc budget còn lại.
- Tầng con có thể đặt giới hạn cục bộ nhỏ hơn.
- Tầng con không được tự gia hạn deadline tổng nếu caller không cho phép.
- Mỗi tầng tính lại remaining trước khi xếp hàng, submit hoặc chờ.

Ví dụ:

```text
API deadline: D
  -> Service A deadline: min(D, A_local_cap)
       -> Service B deadline: min(D, B_local_cap)
       -> Service C deadline: min(D, C_local_cap)
```

Nếu A còn 300 ms nhưng B có local cap 1 giây, B vẫn chỉ có tối đa phần ngân sách của A/request còn lại, không phải 1 giây đầy đủ.

### 6.1. Fan-out song song

Nếu A gọi B và C song song, cả hai có thể dùng cùng deadline D vì chúng chạy chồng lấn. Tổng thời gian không nhất thiết bằng thời gian B cộng thời gian C, nhưng request vẫn chỉ hoàn tất khi điều kiện tổng hợp được đáp ứng.

Nếu request cần cả B và C, bước chậm hơn quyết định thời gian hoàn tất. Nếu chỉ cần một kết quả hợp lệ đầu tiên, có thể kết thúc sớm và yêu cầu hủy phần còn lại; operation bị hủy vẫn cần cleanup theo hợp đồng.

## 7. Deadline qua queue và worker pool

Thời gian chờ trong queue cũng tiêu thụ ngân sách. Không nên bắt đầu một job đã hết hạn chỉ vì worker vừa rảnh.

Khi enqueue:

- Lưu deadline hoặc expiry theo giao thức queue.
- Có thể ưu tiên job có deadline gần hơn nếu scheduler hỗ trợ.
- Loại bỏ hoặc đánh dấu job hết hạn trước khi dispatch.

Khi worker nhận job:

1. Đọc deadline.
2. Tính remaining bằng clock phù hợp.
3. Nếu hết hạn, kết thúc job theo policy và không gọi downstream.
4. Nếu còn thời gian, đặt timeout cho thao tác theo phần ngân sách còn lại.

### 7.1. Queue TTL và request deadline khác nhau

Queue TTL thường giới hạn thời gian message được giữ trong queue. Request deadline giới hạn toàn bộ vòng đời nghiệp vụ, bao gồm queue wait và xử lý sau khi dequeue.

Nếu queue TTL bắt đầu khi message được enqueue còn deadline request bắt đầu từ lúc caller gửi, hai mốc có thể khác nhau. Hệ thống cần định nghĩa rõ thời điểm bắt đầu của từng giới hạn.

### 7.2. Tránh xử lý job hết hạn

Một job có thể đã hết deadline nhưng vẫn nằm trong queue vì queue không tự xóa đúng thời điểm hoặc worker không đọc expiry. Worker cần kiểm tra lại trước khi thực thi side effect.

Nếu job hết hạn sau khi đã bắt đầu, cần cancellation hoặc compensation theo semantics công việc; chỉ đánh dấu expired không tự dừng thao tác nền.

## 8. Deadline qua DNS, connect, TLS và I/O

Thiết lập kết nối mạng thường gồm nhiều bước:

1. DNS resolution.
2. TCP connect.
3. TLS handshake.
4. Gửi request.
5. Chờ response.
6. Đọc body hoặc stream.

Nếu mỗi bước có timeout độc lập bằng tổng budget, tổng thời gian có thể nhân lên nhiều lần.

Nên dùng một deadline tổng và timeout từng bước không vượt remaining budget:

```text
deadline = request_deadline

dns_timeout = min(dns_cap, remaining(deadline))
resolve_name(dns_timeout)

connect_timeout = min(connect_cap, remaining(deadline))
connect(connect_timeout)

tls_timeout = min(tls_cap, remaining(deadline))
tls_handshake(tls_timeout)

read_timeout = min(read_cap, remaining(deadline))
read_response(read_timeout)
```

Nếu DNS đã dùng hết budget, không nên tiếp tục connect rồi TLS như thể vẫn còn thời gian.

### 8.1. Connect timeout và request deadline

Connect timeout chỉ giới hạn thời gian thiết lập kết nối. Request deadline bao gồm cả connect, gửi request, chờ response và xử lý kết quả.

Một kết nối đã được tái sử dụng có thể bỏ qua DNS/connect/TLS, nhưng vẫn phải tuân theo deadline request cho phần còn lại.

### 8.2. Read idle timeout và overall deadline

Read idle timeout giới hạn khoảng thời gian không nhận được tiến triển. Overall deadline giới hạn tổng thời gian của request.

Một stream có thể gửi mỗi chunk ngay trước khi idle timeout hết hạn, khiến idle timeout được reset liên tục. Nếu không có overall deadline, stream có thể kéo dài vô hạn dù request cần có thời hạn tổng.

## 9. Retry và backoff phải dùng chung ngân sách

Retry cũng tiêu thụ thời gian. Một request có deadline 1 giây không thể thực hiện ba lần thử, mỗi lần chờ 1 giây, rồi vẫn mong hoàn tất trong 1 giây.

Trước mỗi lần retry:

1. Kiểm tra operation có retryable không.
2. Xác định side effect lần trước có thể đã xảy ra không.
3. Tính remaining budget.
4. Tính backoff và jitter.
5. Chỉ chờ nếu backoff cộng thời gian tối thiểu cho lần thử tiếp theo còn nằm trong budget.
6. Dừng retry nếu deadline hết hoặc cancellation được yêu cầu.

Pseudocode:

```text
attempt = 0
while true:
    remaining = deadline - monotonic_now()
    if remaining <= minimum_attempt_budget:
        return DEADLINE_EXCEEDED

    result = call_dependency(timeout = min(local_cap, remaining))
    if result.success:
        return result

    if not retryable(result) or attempt == max_attempts:
        return result

    delay = backoff_with_jitter(attempt)
    remaining = deadline - monotonic_now()
    if delay + minimum_attempt_budget >= remaining:
        return DEADLINE_EXCEEDED

    wait(delay)  // phải có thể bị cancellation
    attempt += 1
```

### 9.1. Retry budget không chỉ là số lần

Giới hạn 3 lần thử vẫn có thể quá dài nếu mỗi lần chờ gần deadline. Ngược lại, chỉ có deadline nhưng không giới hạn số lần có thể tạo retry dày đặc với thao tác rất nhanh.

Thường cần cả:

- Tổng deadline.
- Số lần thử tối đa.
- Backoff/jitter.
- Giới hạn concurrency hoặc retry budget theo service.
- Phân loại lỗi và idempotency.

## 10. Deadline và cancellation

Khi deadline hết, runtime thường đánh dấu request hết hạn và yêu cầu các operation con dừng nếu có thể.

Tuy nhiên:

- Cancellation là yêu cầu, không phải bằng chứng operation đã dừng.
- Một thao tác hệ điều hành có thể hoàn tất trong lúc cancellation đang được xử lý.
- Completion có thể đến sau khi caller đã nhận timeout.
- Buffer/handle vẫn phải sống tới khi operation không còn sử dụng.
- Cleanup có thể cần thời gian riêng hoặc một đoạn được bảo vệ khỏi cancellation tức thì.

### 10.1. Propagate cancellation xuống task con

Khi task cha hết deadline hoặc bị hủy:

1. Ngừng submit operation mới.
2. Phát cancellation tới task con.
3. Không nhận thêm công việc không còn hữu ích.
4. Thu nhận completion cuối hoặc xác nhận hủy.
5. Cleanup tài nguyên đúng một lần.
6. Ghi nhận task nào không dừng trong grace period.

Task con không nên tiếp tục retry sau khi deadline cha đã hết.

### 10.2. Deadline response và cleanup

Có thể request đã hết deadline đối với caller nhưng hệ thống vẫn cần cleanup sau đó. Cần phân biệt:

- **Response deadline:** thời điểm caller không còn chờ kết quả.
- **Execution cancellation deadline:** thời điểm operation nền cần dừng.
- **Cleanup grace period:** khoảng thời gian dành cho việc giải phóng tài nguyên/ghi trạng thái cuối.

Cleanup grace period không nên làm request bị báo thành công muộn; nó chỉ bảo đảm tài nguyên và trạng thái được xử lý an toàn.

## 11. Deadline qua ranh giới tiến trình và mạng

Trong một process, các thành phần có thể dùng chung monotonic clock domain. Qua nhiều máy, monotonic timestamp không thể so sánh trực tiếp.

Có hai hướng truyền thông tin thời hạn:

### 11.1. Truyền absolute wall-clock deadline

Caller gửi một mốc thời gian lịch, ví dụ thời điểm UTC mà request phải hoàn tất. Service nhận chuyển mốc này thành budget nội bộ.

Ưu điểm:

- Các service có thể hiểu cùng một mốc cuối.
- Thời gian truyền mạng tự làm remaining giảm khi service tính lại.

Rủi ro:

- Clock skew giữa các máy.
- Đồng hồ bị điều chỉnh.
- Sai số đồng bộ giờ.
- Deadline có thể bị hiểu khác nếu timezone/format không chuẩn.

Giao thức cần quy định timezone/epoch, độ chính xác, giới hạn clock skew và cách xử lý deadline đã ở quá khứ. Không dùng timestamp địa phương không có múi giờ.

### 11.2. Truyền remaining duration

Caller gửi số thời gian còn lại thay vì timestamp tuyệt đối.

Ưu điểm:

- Không cần so sánh trực tiếp monotonic clock giữa hai máy.
- Dễ diễn giải như một budget cục bộ.

Rủi ro:

- Thời gian truyền message có thể không được trừ nếu giao thức chỉ gửi duration tại lúc gửi.
- Proxy/retry trung gian có thể vô tình cấp lại toàn bộ duration.
- Cần quy định rõ duration bắt đầu tính ở đâu và có bị giảm qua mỗi hop không.

Nếu dùng remaining duration, cần tính hoặc ước lượng thời gian transit theo giao thức để không gia hạn deadline ngoài ý muốn. Có thể kết hợp absolute deadline đã chuẩn hóa và local monotonic deadline sau khi nhận.

### 11.3. Không gửi monotonic timestamp giữa máy

Monotonic timestamp của máy A không có ý nghĩa so sánh với monotonic timestamp của máy B. Mỗi máy cần chuyển thông tin thời hạn nhận được sang clock domain cục bộ của mình.

## 12. Deadline và clock skew trong hệ thống phân tán

Clock skew là độ lệch giữa đồng hồ của các máy. Nếu caller và service lệch nhau, absolute deadline có thể được diễn giải sớm hoặc muộn.

Biện pháp:

- Đồng bộ wall clock bằng cơ chế hạ tầng phù hợp.
- Đặt giới hạn sai lệch chấp nhận được.
- Giới hạn tối đa deadline caller có thể yêu cầu.
- Chuyển deadline nhận được sang monotonic clock nội bộ một lần.
- Theo dõi request duration thực tế tại từng hop.
- Không dùng wall clock cho phép đo elapsed time trong một process.

Nếu hệ thống yêu cầu deadline rất chặt, cần thiết kế protocol có accounting cho transit time và skew, thay vì chỉ gửi một số duration rồi reset ở mỗi service.

## 13. Ngân sách thời gian cho các bước song song

Khi một request gọi nhiều dependency song song, không nên cộng timeout của các nhánh như thể chúng chạy tuần tự. Tất cả nhánh cùng bị ràng buộc bởi deadline tổng.

Ví dụ:

```text
deadline = now + 800 ms

start inventory call with deadline
start pricing call with deadline
start profile call with deadline

wait for required results until deadline
cancel or ignore remaining work according to policy
```

Nếu cần tất cả kết quả, request chờ tới khi nhánh cuối hoàn tất hoặc deadline hết. Nếu chỉ cần quorum hoặc kết quả đầu tiên, có thể kết thúc sớm nhưng cần xử lý cancellation/completion muộn của các nhánh còn lại.

### 13.1. Fan-out có thể làm tăng tải

Một request fan-out tới 20 dependency tạo 20 operation đang chạy. Dù cùng deadline, chúng vẫn tiêu thụ connection, buffer và worker. Cần concurrency limit và backpressure để fan-out không gây quá tải.

### 13.2. Deadline của nhánh và deadline tổng

Một nhánh có thể có local cap ngắn hơn deadline tổng. Ví dụ pricing chỉ được dùng 150 ms để phần còn lại đủ thời gian tổng hợp. Nhưng local cap không được dài hơn remaining budget của request.

## 14. Timer và độ trễ scheduler

Timer không bảo đảm callback được chạy chính xác tại thời điểm deadline. Nó thường chỉ làm công việc đủ điều kiện runnable khi timer hết hạn; scheduler còn phải dispatch công việc.

Độ trễ thực tế có thể gồm:

- Độ phân giải timer.
- Timer coalescing hoặc tick granularity.
- Độ trễ event loop.
- Run queue dài.
- Worker pool bận.
- CPU contention hoặc hệ thống bị suspend.

Vì vậy, khi timer callback chạy, hãy tính lại remaining bằng monotonic clock. Không nên chỉ tin rằng callback chạy nghĩa là deadline vừa đúng bằng thời điểm hiện tại.

### 14.1. Deadline không phải bảo đảm thời gian thực

Deadline là giới hạn mà ứng dụng yêu cầu. Nó không bảo đảm scheduler có thể chạy mọi task đúng hạn trong hệ thống general-purpose. Nếu cần hard real-time guarantee, cần runtime, scheduler, OS và phần cứng có đặc tính thời gian thực được kiểm chứng.

## 15. Phân bổ budget cho queue, xử lý và response

Một request có thể phân bổ budget theo các giai đoạn:

| Giai đoạn | Ví dụ ngân sách | Mục đích |
| --- | ---: | --- |
| Queue wait | 100 ms | Không để request nằm hàng đợi quá lâu |
| Dependency calls | 550 ms | Dành thời gian cho downstream |
| Retry/backoff | 100 ms | Chỉ thử lại khi còn cơ hội |
| Aggregate/serialize | 100 ms | Tổng hợp và tạo response |
| Cleanup reserve | 50 ms | Thu hồi tài nguyên và ghi trạng thái cuối |

Đây chỉ là ví dụ. Có thể dùng deadline chung thay vì hard-code từng phần, nhưng reserve giúp tránh một dependency chiếm toàn bộ thời gian.

### 15.1. Không phân bổ cứng gây lãng phí

Nếu queue wait chỉ dùng 10 ms thay vì 100 ms, phần ngân sách dư nên được phép chuyển sang bước sau nếu deadline chung còn đủ. Hard cap cục bộ vẫn hữu ích để giới hạn dependency, nhưng không nên làm lãng phí budget khi không cần.

### 15.2. Budget của request và budget của operation

Một request có thể tạo operation con với local timeout ngắn hơn. Operation con không sở hữu thêm thời gian ngoài request; nó chỉ sử dụng một phần của budget cha.

## 16. Ví dụ xuyên suốt: API tổng hợp dữ liệu

Một API cần lấy hồ sơ, giá và tồn kho rồi trả kết quả trong tối đa 700 ms.

### 16.1. Khởi tạo

Khi nhận request, API tạo deadline nội bộ bằng monotonic clock. Nó dành 80 ms cho queue/dispatch và 70 ms cho tổng hợp response/cleanup. Phần còn lại được dùng cho các dependency.

### 16.2. Gọi dependency song song

API gửi ba lời gọi với deadline hiệu lực không vượt deadline request. Mỗi service nhận deadline theo protocol, chuyển sang clock domain nội bộ và giới hạn theo policy riêng.

### 16.3. Một dependency chậm

Sau 500 ms, hồ sơ và giá đã có nhưng inventory chưa hoàn tất. API tính remaining; nếu còn 130 ms, nó có thể chờ thêm trong khoảng đó hoặc dùng fallback đã được cho phép. Nó không cấp lại 700 ms cho inventory.

### 16.4. Deadline hết

API đánh dấu request timeout, phát cancellation cho operation còn chạy, không gửi response muộn và vẫn giữ operation context/buffer tới khi completion cuối được xử lý. Nếu inventory có side effect, cần đối soát theo operation ID.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Profile
    participant R as Pricing
    participant I as Inventory
    C->>A: Request + deadline/budget
    A->>A: Tạo monotonic deadline nội bộ
    par Fan-out với cùng deadline
        A->>P: Call với remaining budget
        A->>R: Call với remaining budget
        A->>I: Call với remaining budget
    end
    P-->>A: Result
    R-->>A: Result
    Note over A,I: Inventory chậm; budget tiếp tục giảm
    A->>I: Cancel nếu deadline hết
    I-->>A: Completion/cancel result có thể đến muộn
    A->>A: Cleanup và kết thúc request
    A-->>C: Response trước deadline hoặc timeout
```

## 17. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Request deadline | Mốc cuối của request |
| Remaining budget at each hop | Ngân sách còn lại khi vào từng service |
| Queue wait duration | Thời gian request chờ worker/queue |
| Per-stage duration | Thời gian DNS, connect, TLS, RPC, read/write và aggregate |
| Deadline exceeded count | Số request hết hạn |
| Timeout by stage | Số timeout theo từng bước |
| Retry/backoff duration | Thời gian và số lần retry |
| Cancellation propagation latency | Thời gian từ cancel request tới lúc operation dừng |
| Late completion count | Completion đến sau deadline/cancellation |
| Scheduler/event-loop lag | Độ trễ dispatch công việc đã runnable |
| Budget at downstream entry | Budget thực tế truyền tới dependency |
| Response/cleanup reserve usage | Thời gian dành cho response và cleanup |
| Clock skew estimate | Sai lệch đồng hồ giữa các máy nếu có đo |

### 17.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Request vượt SLA dù từng RPC không timeout | Timeout từng bước cộng dồn | Kiểm tra deadline chung và remaining ở mỗi hop |
| Downstream chạy sau khi caller timeout | Deadline/cancellation không được truyền xuống | Kiểm tra propagation và late completion |
| Retry làm request kéo dài | Backoff không tính vào budget | Đo retry duration và remaining trước mỗi attempt |
| Queue chứa nhiều job đã hết hạn | Worker không kiểm tra deadline trước dispatch | Kiểm tra expiry/deadline lúc dequeue |
| Service con nhận budget lớn hơn cha | Tầng trung gian reset timeout ban đầu | Trace deadline/budget qua từng hop |
| Timeout xảy ra quá sớm hoặc quá muộn | Dùng wall clock nội bộ hoặc clock skew | Kiểm tra monotonic clock và chuyển đổi clock domain |
| Timer callback chạy muộn | Event loop/worker queue bị nghẽn | Đo timer lag, run queue và handler duration |
| Request không có thời gian serialize response | Dependency chiếm hết budget | Dùng response/cleanup reserve |
| Operation bị cancel nhưng vẫn giữ buffer | Chưa đợi completion/cancel cuối | Kiểm tra operation lifecycle và resource ownership |

### 17.2. Quy trình điều tra

1. Xác định deadline gốc và thời điểm bắt đầu tính.
2. Ghi remaining budget tại mỗi queue, worker và service hop.
3. Đo duration từng giai đoạn bằng monotonic clock cục bộ.
4. Kiểm tra timeout cục bộ có bị reset về giá trị ban đầu không.
5. Tách queue wait, execution time, scheduler delay và network transit.
6. Kiểm tra retry/backoff có nằm trong cùng deadline không.
7. Kiểm tra cancellation có tới operation con và completion muộn có được cleanup không.
8. Xác minh protocol truyền deadline qua máy khác và giả định clock skew.
9. Kiểm tra response/cleanup reserve có đủ theo latency thực tế không.

## 18. Các nguyên tắc thiết kế an toàn

- **Một deadline cho toàn request:** tạo ở biên nhận request và truyền qua các tầng.
- **Tính remaining liên tục:** trước khi enqueue, dispatch, gọi dependency, retry và chờ completion.
- **Dùng monotonic clock nội bộ:** đo elapsed/remaining, không dùng wall clock cho timeout tương đối.
- **Không truyền monotonic timestamp giữa máy:** chuyển qua protocol deadline/budget có semantics rõ.
- **Timeout cục bộ không vượt budget cha:** dùng min(local cap, remaining).
- **Tính cả queue wait và backoff:** thời gian chờ cũng tiêu thụ budget.
- **Dành reserve:** giữ chỗ cho tổng hợp, response và cleanup.
- **Kiểm tra trước khi bắt đầu:** không khởi tạo operation mới khi budget không còn đủ.
- **Propagate cancellation:** deadline cha hết thì ngừng công việc con khi có thể.
- **Giữ lifetime tới completion:** cancellation request không cho phép giải phóng buffer ngay.
- **Giới hạn retry và fan-out:** tránh khuếch đại tải trong thời gian còn lại.
- **Quan sát từng hop:** log/trace remaining budget để phát hiện tầng làm mất deadline.

## 19. Những nhầm lẫn thường gặp

**“Mỗi bước có timeout 1 giây thì request tổng cũng tối đa 1 giây.”** Không đúng. Các timeout tuần tự có thể cộng dồn.

**“Chỉ cần truyền timeout ban đầu cho mọi service.”** Không đúng. Mỗi hop phải nhận phần ngân sách còn lại, không phải reset lại toàn bộ.

**“Wall clock luôn phù hợp để đo timeout.”** Không đúng. Đồng hồ lịch có thể bị điều chỉnh; monotonic clock phù hợp hơn cho elapsed time nội bộ.

**“Có thể gửi monotonic timestamp từ máy này sang máy khác.”** Không đúng. Monotonic clocks có clock domain riêng.

**“Queue wait không tính vào request time.”** Nếu deadline bao trùm toàn request, queue wait cũng tiêu thụ ngân sách.

**“Retry không ảnh hưởng deadline vì chỉ là thử lại.”** Không đúng. Backoff và mỗi attempt đều dùng thời gian của request.

**“Timeout đồng nghĩa operation đã dừng.”** Không đúng. Cancellation có thể chưa hoàn tất và completion có thể đến muộn.

**“Timer callback chạy đúng deadline.”** Không bảo đảm. Timer chỉ làm công việc đủ điều kiện runnable; scheduler/event loop có thể dispatch trễ.

**“Fan-out song song có thể dùng timeout độc lập.”** Các nhánh vẫn phải chia sẻ deadline tổng và giới hạn concurrency.

**“Dành reserve là lãng phí.”** Reserve giúp response và cleanup có thời gian hoàn tất; giá trị cần được điều chỉnh theo số liệu thực tế.

## 20. Tự kiểm tra

**Câu 1.** Một request có deadline 1 giây và thực hiện ba RPC tuần tự. Có nên đặt timeout 1 giây cho từng RPC không?

**Trả lời:** Không. Mỗi RPC cần dùng phần ngân sách còn lại của cùng deadline; nếu reset 1 giây ở từng bước, tổng thời gian có thể vượt 1 giây.

**Câu 2.** Vì sao nên dùng monotonic clock để tính remaining budget trong một process?

**Trả lời:** Vì nó được thiết kế để đo thời gian trôi qua ổn định và không bị nhảy do chỉnh wall clock.

**Câu 3.** Có thể so sánh monotonic timestamp của hai máy không?

**Trả lời:** Không. Mỗi máy có clock domain/epoch riêng; cần giao thức truyền deadline hoặc duration có quy tắc chuyển đổi.

**Câu 4.** Queue wait có tiêu thụ ngân sách request không?

**Trả lời:** Có nếu deadline bao trùm toàn bộ request. Worker cần kiểm tra deadline khi dequeue để không chạy job đã hết hạn.

**Câu 5.** Retry có ba lần thử nhưng mỗi lần dùng gần hết remaining budget. Có hợp lý không?

**Trả lời:** Không. Cần xét cả số lần thử, backoff, thời gian tối thiểu cho attempt tiếp theo và deadline tổng.

**Câu 6.** Khi deadline cha hết, task con bị cancel ngay lập tức không?

**Trả lời:** Không nhất thiết. Cancellation là yêu cầu; task con có thể cần thời gian dừng và completion cuối vẫn có thể đến. Tài nguyên phải được giữ tới khi operation không còn sử dụng.

**Câu 7.** Vì sao phải dành response reserve?

**Trả lời:** Để dependency không tiêu thụ toàn bộ budget, khiến hệ thống không còn thời gian tổng hợp, serialize, gửi response và cleanup.

**Câu 8.** Timer callback chạy trễ hơn deadline có nghĩa deadline đã được gia hạn không?

**Trả lời:** Không. Khi callback chạy, cần tính lại remaining bằng monotonic clock; scheduler delay không tự gia hạn deadline.

**Ghi nhớ:** Một chuỗi thao tác phải chia sẻ cùng deadline của request. Mỗi tầng tính lại remaining bằng monotonic clock và giới hạn timeout cục bộ theo phần ngân sách còn lại; queue wait, retry, backoff và các lần gọi downstream đều tiêu thụ thời gian. Qua mạng, không gửi monotonic timestamp giữa các máy mà dùng giao thức deadline/budget có semantics rõ và xét clock skew. Khi deadline hết, propagate cancellation nhưng vẫn chờ operation đạt trạng thái cuối trước khi cleanup. Dành reserve cho response và cleanup, đồng thời đo remaining budget tại từng hop để runtime giữ được giới hạn thời gian end-to-end.
