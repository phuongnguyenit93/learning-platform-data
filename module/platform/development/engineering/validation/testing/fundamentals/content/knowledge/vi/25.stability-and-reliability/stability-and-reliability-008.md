# Chạy lại thành công không tự giải thích được nguyên nhân thất bại trước

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) phân biệt một lần thực thi (attempt), một thao tác nghiệp vụ (logical operation), retry, replay, recovery và retest; (2) giải thích vì sao một attempt sau thành công không xóa hoặc giải thích được failure của attempt trước; (3) nhận diện các nguyên nhân khiến retry pass như lỗi tạm thời, timing, state đã bị thay đổi, request đã commit nhưng response bị mất hoặc điều kiện chạy khác đi; (4) bảo toàn bằng chứng và liên kết tất cả attempt của cùng một thao tác; (5) xác định retry có an toàn không dựa trên idempotency, side effect và loại lỗi; (6) thiết kế retry policy có giới hạn, backoff, jitter, deadline và retry budget; (7) kiểm tra hành vi retry của ứng dụng mà không để retry của test runner che defect; (8) phân tích metric để phân biệt retry recovery với độ tin cậy thực tế; và (9) lập báo cáo nêu rõ điều đã biết, điều chưa biết và phép điều tra tiếp theo.

Bài thuộc chương **Độ ổn định và tin cậy** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào một suy luận rất dễ mắc trong CI và hệ thống phân tán: **một lần chạy lại thành công chỉ cho biết lần chạy sau đã thành công trong điều kiện của nó; nó không tự xác định vì sao lần trước thất bại, cũng không chứng minh failure trước là vô hại**.

## 1. Thành công ở lần chạy sau nói lên điều gì?

Giả sử một test gọi API tạo thanh toán. Attempt đầu tiên nhận timeout. Test runner chạy lại và attempt thứ hai nhận kết quả thành công. Ta biết rằng:
- attempt đầu đã không hoàn tất theo cách test quan sát được;
- attempt sau nhận được kết quả được xem là thành công;
- trạng thái hoặc điều kiện giữa hai attempt có thể đã thay đổi.

Ta chưa biết:
- request đầu có đến server hay không;
- server có xử lý và commit giao dịch trước khi response bị mất hay không;
- attempt sau có gửi cùng logical operation hay tạo giao dịch mới;
- provider có phục hồi sau sự cố tạm thời hay không;
- test data có thay đổi sau attempt đầu hay không;
- lần đầu fail do sản phẩm, test harness, mạng hay môi trường;
- có side effect trùng hoặc dữ liệu không nhất quán hay không.

**Retry pass là một quan sát mới, không phải lời giải thích cho quan sát cũ.**

### 1.1. Phân biệt attempt và logical operation

Một logical operation là một ý định nghiệp vụ duy nhất, ví dụ “thu tiền cho order O-100”. Một attempt là một lần gửi hoặc thực hiện operation đó.

Một logical operation có thể có nhiều attempt:

~~~text
Logical operation: charge order O-100
  Attempt 1: request gửi đi, client timeout
  Attempt 2: request gửi lại, nhận response approved
  Final observation: client thấy thành công
~~~

Nếu không phân biệt hai khái niệm, nhóm có thể đếm hai attempt thành hai giao dịch, hoặc tưởng rằng lần retry là một thao tác nghiệp vụ mới. Trong hệ thống có side effect, phân biệt này ảnh hưởng trực tiếp đến tính đúng đắn và đối soát.

### 1.2. Retry thành công không chứng minh attempt đầu là false alarm

Một attempt đầu có thể thất bại vì:
- lỗi tạm thời thật sự;
- sản phẩm có race condition;
- response bị mất sau khi server đã commit;
- test đọc dữ liệu quá sớm;
- runner bị thiếu tài nguyên;
- dependency chưa sẵn sàng;
- assertion sai;
- dữ liệu đã bị attempt trước thay đổi.

Nếu attempt sau pass, bất kỳ khả năng nào ở trên vẫn có thể đúng. Cần bằng chứng để loại trừ từng giả thuyết.

### 1.3. Một lần thành công không chứng minh hệ thống ổn định

Nếu một thao tác thất bại 1 lần rồi thành công 1 lần, ta chỉ có hai quan sát. Chúng không đủ để kết luận:
- failure hiếm đến mức có thể bỏ qua;
- retry policy phù hợp;
- người dùng không bị ảnh hưởng;
- dữ liệu không bị trùng;
- hệ thống luôn phục hồi đúng;
- test suite không flaky.

Tính ổn định cần được đánh giá qua điều kiện, tần suất, hậu quả, invariant và bằng chứng tích lũy.

## 2. Phân biệt retry, replay, recovery và retest

Các thuật ngữ này có liên quan nhưng không đồng nghĩa.

| Thuật ngữ | Ý nghĩa | Câu hỏi được trả lời |
|---|---|---|
| Attempt | Một lần thực thi | Lần này đã xảy ra điều gì? |
| Retry | Thử lại sau một failure hoặc kết quả chưa xác định | Lần tiếp theo có thành công không? |
| Replay | Tái thực hiện một input/sự kiện đã ghi lại trong điều kiện xác định | Có thể tái hiện hành vi với cùng dữ liệu không? |
| Recovery | Hệ thống trở lại trạng thái phục vụ hoặc trạng thái nhất quán theo contract | Sau sự cố, hệ thống có phục hồi đúng không? |
| Retest | Kiểm tra lại sau khi thay đổi hoặc sửa lỗi | Bản sửa có giải quyết lỗi đã biết không? |
| Regression test | Kiểm tra hành vi cũ sau thay đổi | Thay đổi có làm hỏng hành vi khác không? |

### 2.1. Retry không nhất thiết lặp lại cùng điều kiện

Một retry có thể:
- chạy trên worker khác;
- dùng connection mới;
- đến provider sau khi provider phục hồi;
- dùng state đã bị attempt trước thay đổi;
- được gửi với request ID hoặc idempotency key khác;
- chạy sau khi cache hoặc queue đã cập nhật.

Do đó, retry không tự động là replay. Muốn replay có giá trị chẩn đoán, phải ghi lại và kiểm soát input, state, version, cấu hình và các dependency liên quan.

### 2.2. Retest sau khi sửa lỗi là một bằng chứng khác

Giả sử test fail ở build A, nhóm sửa code và test pass ở build B. Điều này hỗ trợ kết luận bản sửa có thể đã giải quyết tình huống đã kiểm. Nhưng nó không tự chứng minh nguyên nhân của failure ban đầu nếu:
- không có minimal reproducer;
- nhiều thay đổi được triển khai cùng lúc;
- dữ liệu hoặc môi trường cũng thay đổi;
- test expected được sửa cùng implementation;
- failure ban đầu không được bảo toàn.

Báo cáo cần phân biệt “retest sau fix pass” với “đã xác định nguyên nhân gốc”.

## 3. Vì sao retry có thể pass dù nguyên nhân ban đầu còn tồn tại?

### 3.1. Dependency tạm thời phục hồi

Một service, database hoặc network có thể không sẵn sàng trong attempt đầu và phục hồi trước attempt sau.

Ví dụ:
- database failover trong vài giây;
- DNS lookup tạm thời lỗi;
- provider sandbox trả 503;
- queue broker đóng connection;
- runner có network packet loss.

Retry pass cho thấy dependency đã trả lời ở attempt sau. Nó không cho biết sự cố ban đầu do dependency, ứng dụng xử lý dependency sai hay môi trường test.

### 3.2. Timing thay đổi

Attempt đầu có thể chạy khi:
- UI chưa render xong;
- cache chưa cập nhật;
- event chưa được consumer xử lý;
- lock chưa được giải phóng;
- background job chưa hoàn tất.

Attempt sau chạy muộn hơn nên đọc được trạng thái mong đợi. Có hai khả năng khác nhau:
- test quan sát quá sớm trong khi sản phẩm vẫn nằm trong deadline contract;
- sản phẩm cập nhật chậm hơn deadline mà requirement cam kết.

Không được dùng retry để bỏ qua câu hỏi deadline có bị vi phạm hay không.

### 3.3. Attempt đầu đã thay đổi state

Đây là nguyên nhân đặc biệt quan trọng. Attempt đầu có thể tạo dữ liệu hoặc side effect rồi fail ở bước assertion. Attempt sau chạy trên state mới nên có kết quả khác.

Ví dụ:
1. Test tạo booking.
2. Server lưu booking thành công.
3. Response bị timeout.
4. Test runner retry và tạo booking khác.
5. Attempt sau pass vì test chỉ kiểm booking mới vừa nhận ID.

Kết quả retry pass không chứng minh attempt đầu vô hại. Có thể đã tồn tại hai booking.

### 3.4. Request đã commit nhưng response bị mất

Trong mạng phân tán, client timeout không đồng nghĩa server chưa xử lý request.

~~~text
Client                  Server / Provider
  | ---- charge -------> |
  |                      | validate
  |                      | commit payment
  | <--- response lost --X
  | timeout              |
  | ---- retry --------> |
  |                      | process again?
  | <--- approved -------|
~~~

Nếu retry tạo một charge mới, người dùng có thể bị thu tiền hai lần. Nếu cùng idempotency key và provider hỗ trợ contract tương ứng, server có thể trả lại kết quả của operation trước mà không tạo side effect mới.

### 3.5. Retry làm thay đổi điều kiện của test

Test có thể không còn kiểm cùng một tình huống vì:
- dữ liệu fixture đã bị tiêu thụ;
- token đã được refresh;
- cache đã warm;
- queue đã được drain;
- slot đã được đặt;
- sequence number đã tăng;
- random seed khác;
- test runner dùng worker khác.

Muốn so sánh attempt, phải biết những điều kiện nào giữ nguyên và những điều kiện nào đã thay đổi.

### 3.6. Retry che lỗi hiếm hoặc lỗi phụ thuộc tải

Một race condition có thể chỉ xuất hiện khi hai request chồng lấn. Khi retry, tải giảm hoặc request không còn đồng thời nên pass. Nếu test chỉ giữ kết quả cuối, lỗi concurrency có thể biến mất khỏi báo cáo dù vẫn tồn tại.

## 4. Xác định trạng thái của operation trước khi retry

Trước khi retry một thao tác có side effect, cần xác định operation đang ở trạng thái nào. Với timeout, client thường không biết server đã xử lý đến đâu.

Một mô hình đơn giản:

| Trạng thái quan sát | Ý nghĩa có thể có | Hành động điều tra |
|---|---|---|
| Chưa gửi request | Client chưa chuyển request ra network | Có thể thử lại nếu input còn hợp lệ |
| Đã gửi, chưa biết server nhận chưa | Kết quả không xác định | Tra cứu theo operation ID hoặc idempotency key |
| Server đã nhận, chưa commit | Có thể đang xử lý hoặc đã fail | Kiểm tra trạng thái operation |
| Đã commit, response chưa đến client | Side effect có thể đã xảy ra | Không tạo operation mới; truy vấn kết quả |
| Đã hoàn tất, response bị mất | Client thiếu kết quả nhưng server đã xong | Lấy lại kết quả theo key/reference |
| Đã fail có xác nhận | Operation không thành công theo contract | Retry chỉ khi lỗi được phân loại retryable |
| Trạng thái cuối chưa xác định | Không đủ bằng chứng | Giữ unresolved và đối soát |

Không phải hệ thống nào cũng công bố đầy đủ các trạng thái. Nếu operation quan trọng mà không thể truy vấn hoặc đối soát, đó có thể là một thiếu sót về khả năng vận hành và testability.

### 4.1. Dùng operation ID và idempotency key

- **Operation ID** liên kết các attempt với cùng ý định nghiệp vụ.
- **Attempt ID** phân biệt từng lần thử.
- **Idempotency key** giúp server nhận diện các request lặp thuộc cùng operation theo contract.
- **Correlation ID/trace ID** liên kết các thành phần và log.

Không nên dùng một ID cho mọi mục đích nếu semantics khác nhau. Một operation có thể có nhiều attempt ID nhưng giữ cùng idempotency key.

### 4.2. Idempotency không có nghĩa “gửi lại lúc nào cũng an toàn”

Một operation idempotent khi lặp lại theo contract không tạo thêm hiệu ứng ngoài kết quả đã định. Tuy nhiên:
- key có thể hết hạn;
- phạm vi uniqueness có thể theo account hoặc endpoint;
- payload khác với key cũ có thể bị từ chối;
- provider có thể chỉ bảo đảm idempotency cho một số operation;
- downstream side effect có thể không cùng transaction.

Cần đọc contract và kiểm ở ranh giới thực tế. Không tự giả định một HTTP POST có thể retry an toàn.

## 5. Phân loại lỗi trước khi quyết định retry

Không phải mọi failure đều nên retry.

### 5.1. Lỗi thường có thể retry có điều kiện

Ví dụ:
- timeout tạm thời;
- connection reset;
- 429 khi contract có hướng dẫn retry;
- 502/503/504 từ dependency;
- lock contention tạm thời;
- lỗi leader election hoặc failover;
- lỗi tạm thời đã được xác nhận bởi dependency.

Ngay cả các trường hợp này cũng cần kiểm:
- operation có side effect chưa;
- request có idempotency;
- deadline còn đủ;
- retry có làm tăng tải xấu hơn không;
- response có hướng dẫn Retry-After không.

### 5.2. Lỗi thường không nên retry tự động

Ví dụ:
- validation error;
- dữ liệu không hợp lệ;
- quyền truy cập bị từ chối;
- resource không tồn tại do input sai;
- business rule conflict;
- trạng thái không cho phép thao tác;
- schema hoặc contract mismatch;
- lỗi lập trình xác định.

Retry cùng input thường tạo cùng failure, tốn tài nguyên và làm chậm phản hồi. Một số lỗi có thể được retry sau khi điều kiện nghiệp vụ thay đổi, nhưng đó là operation mới hoặc một workflow được thiết kế rõ.

### 5.3. Không phân loại chỉ theo HTTP status

HTTP status là một tín hiệu, không phải toàn bộ semantics. Ví dụ:
- 500 có thể xảy ra sau khi side effect đã commit;
- 409 có thể là conflict cần người dùng giải quyết;
- 429 có thể có Retry-After;
- 202 có thể nghĩa là đã nhận xử lý bất đồng bộ chứ chưa hoàn tất;
- timeout có thể xảy ra trước hoặc sau commit.

Hãy kết hợp status, error code, operation state, provider contract và trace.

## 6. Retry policy có giới hạn và có thể giải thích

Một retry policy cần định nghĩa:
- loại lỗi được retry;
- số attempt tối đa;
- thời gian chờ;
- backoff;
- jitter;
- deadline tổng;
- idempotency;
- retry budget;
- hành vi khi hết retry;
- logging và metric.

### 6.1. Exponential backoff

Một cách thường dùng là tăng thời gian chờ theo số attempt:

\[
delay_n = \min(delay_{max}, delay_{base}\times 2^{n-1})
\]

Ví dụ delay cơ sở 200 ms:
- attempt tiếp theo chờ 200 ms;
- lần sau chờ 400 ms;
- lần sau nữa chờ 800 ms;
- sau đó không vượt delay tối đa đã cấu hình.

Đây là ví dụ minh họa; thông số phải dựa trên contract, latency và deadline.

### 6.2. Jitter

Nếu hàng nghìn client cùng retry theo một lịch giống nhau, chúng có thể tạo tải dồn vào dependency ngay sau khi dependency phục hồi. Jitter thêm biến thiên có kiểm soát vào delay để giảm đồng bộ hóa.

Ví dụ full jitter có thể chọn delay ngẫu nhiên từ 0 đến mức backoff tối đa của attempt. Cần ghi seed hoặc cách cấu hình trong test để tái hiện.

### 6.3. Số lần thử và deadline tổng

Một policy không nên chỉ có số lần retry. Nếu mỗi attempt mất 10 giây và có 5 attempt, operation có thể vượt deadline nghiệp vụ.

Cần xác định:
- timeout cho từng attempt;
- deadline tổng của logical operation;
- thời gian backoff;
- thời gian xử lý còn lại;
- hành vi khi deadline hết.

### 6.4. Retry budget và chống retry storm

Retry budget giới hạn tổng lượng retry trong một khoảng thời gian hoặc tỷ lệ so với request gốc. Khi dependency suy giảm, retry quá nhiều có thể làm tình hình xấu hơn.

Có thể kết hợp:
- concurrency limit;
- circuit breaker;
- rate limit;
- queue;
- backoff và jitter;
- retry budget;
- load shedding;
- dead-letter queue cho công việc cần xử lý sau.

### 6.5. Hết retry phải tạo trạng thái rõ

Khi hết số lần thử:
- trả lỗi có cấu trúc;
- giữ operation ID để đối soát;
- ghi attempt count;
- không báo thành công giả;
- không xóa evidence;
- đưa công việc vào trạng thái pending/manual review nếu contract quy định;
- phát cảnh báo theo mức độ ảnh hưởng.

Không biến “đã thử đủ số lần” thành “operation chắc chắn chưa xảy ra”. Trạng thái có thể vẫn không xác định nếu response bị mất sau commit.

## 7. Phân biệt retry ở test runner và retry trong ứng dụng

Hai cơ chế này có mục đích và hậu quả khác nhau.

| Đặc điểm | Retry của test runner | Retry của ứng dụng |
|---|---|---|
| Đối tượng | Toàn bộ test case hoặc test step | Một request/job/operation |
| Mục tiêu | Thu thêm quan sát hoặc giảm tác động transient trong pipeline | Hoàn thành operation theo contract |
| Phạm vi state | Có thể chạy lại setup và side effect của test | Có thể tiếp tục cùng logical operation |
| Rủi ro | Che flaky test hoặc product defect; tạo dữ liệu trùng | Duplicate charge/event nếu thiếu idempotency |
| Bằng chứng | Mỗi attempt test, seed, worker, fixture | Operation ID, attempt ID, key, response và state |
| Tiêu chí thành công | Kết quả của từng test attempt cần được giữ | Kết quả cuối của operation theo business contract |

### 7.1. Test runner retry không thay thế ứng xử retry của sản phẩm

Nếu API client trong ứng dụng cần retry khi provider tạm thời lỗi, unit test có thể stub sequence:
1. attempt đầu timeout;
2. attempt tiếp theo nhận approved;
3. service trả kết quả thành công;
4. chỉ có một logical payment;
5. cùng idempotency key được sử dụng.

Đó là test behavior retry của sản phẩm.

Ngược lại, nếu test runner chạy lại toàn bộ scenario sau khi assertion fail, nó có thể tạo một order khác. Điều này không kiểm được retry semantics của ứng dụng.

### 7.2. Ghi kết quả từng attempt

Không chỉ lưu trạng thái cuối cùng của test. Báo cáo nên hiển thị:
- attempt 1: failed, loại failure và artifact;
- attempt 2: passed, điều kiện chạy;
- tổng số attempt;
- có thay đổi dữ liệu hoặc worker không;
- kết luận: recovered, unresolved hay confirmed defect.

Một dòng “passed after retry” không đủ cho test quan trọng.

## 8. Thiết kế test để kiểm retry mà không che defect

### 8.1. Kiểm chuỗi phản hồi có kiểm soát

Dùng stub hoặc fault injection để tạo chuỗi:
- timeout rồi success;
- 503 rồi success;
- 429 kèm Retry-After;
- lỗi không retryable;
- timeout sau khi server commit;
- hết số attempt;
- deadline hết trước lần tiếp theo.

Expected cần kiểm cả:
- số attempt;
- delay/backoff theo contract;
- idempotency key;
- trạng thái cuối;
- số side effect;
- lỗi trả về;
- log/metric cần thiết.

### 8.2. Kiểm không retry lỗi xác định

Ví dụ input sai hoặc permission denied:
- client không gửi lại cùng request nhiều lần;
- trả lỗi phù hợp;
- không tạo side effect;
- log không chứa secret;
- số attempt đúng theo policy.

### 8.3. Kiểm timeout ở các điểm khác nhau

Timeout có thể xảy ra:
1. trước khi request đến server;
2. sau khi server nhận nhưng trước khi xử lý;
3. trong lúc xử lý;
4. sau commit nhưng trước response;
5. sau response nhưng trước khi client ghi nhận kết quả.

Mỗi vị trí có semantics khác nhau. Test cần mô phỏng các điểm này nếu rủi ro nghiệp vụ đủ cao.

### 8.4. Kiểm idempotency và duplicate side effect

Ví dụ:
- gửi cùng logical operation hai lần với cùng key;
- gửi cùng key với payload khác;
- gửi hai request đồng thời cùng key;
- retry sau khi response bị mất;
- retry sau khi key hết hạn;
- nhận callback duplicate.

Expected có thể là một payment, một booking hoặc một event logical theo contract. Không chỉ kiểm HTTP response.

## 9. Bảo toàn bằng chứng trước và sau retry

Một quy trình tốt ghi rõ attempt nào tạo ra dữ liệu nào.

### 9.1. Bộ dữ liệu tối thiểu cho mỗi attempt

| Nhóm | Trường nên ghi |
|---|---|
| Định danh | logical operation ID, attempt ID, test ID, run ID |
| Build | commit, artifact, config version |
| Thời gian | start/end, elapsed, deadline, timestamp |
| Môi trường | runner, worker, region, dependency version |
| Input | request hash hoặc dữ liệu đã redaction |
| State | trạng thái trước/sau, resource ID |
| Retry | attempt number, delay, reason, policy version |
| Kết quả | status, error code, response reference |
| Quan sát | log, trace, correlation ID, event ID |
| Side effect | số record, charge, booking, email hoặc event |

### 9.2. Lưu dữ liệu nhạy cảm an toàn

Không đưa vào log:
- access token;
- secret;
- số thẻ hoặc dữ liệu thanh toán nhạy cảm;
- mật khẩu;
- dữ liệu cá nhân không cần thiết.

Dùng hash/reference hoặc masking. Giới hạn quyền xem artifact và thời gian lưu theo chính sách.

### 9.3. Không để cleanup xóa evidence

Nếu test tự động xóa dữ liệu ngay khi fail:
- lưu resource ID và state trước cleanup;
- có chế độ giữ dữ liệu chẩn đoán trong namespace riêng;
- cleanup có thể trì hoãn theo policy;
- không giữ dữ liệu nhạy cảm lâu hơn cần thiết.

Cleanup phải an toàn nhưng không nên xóa dấu vết trước khi có thể điều tra.

## 10. Cách đọc kết quả retry

Một bảng kết quả attempt giúp tránh suy luận quá mức.

| Attempt | Kết quả quan sát | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|---|
| 1 | Timeout | Client không nhận kết quả đúng hạn | Server chưa xử lý |
| 2 | Approved | Attempt sau nhận kết quả thành công | Attempt 1 không tạo charge |
| 1 | Assertion fail | Actual không khớp expected ở lần đó | Expected chắc chắn đúng |
| 2 | Pass sau khi state đã đổi | Test pass trong state mới | Failure đầu chỉ là false alarm |
| 1 | Provider 503 | Provider/edge trả lỗi tạm thời | Ứng dụng đã retry đúng |
| 2 | Provider 200 | Dependency trả thành công ở attempt sau | Không có duplicate hoặc mất event |

### 10.1. Kết quả có thể là “recovered nhưng chưa giải thích”

Đây là một kết luận hợp lệ:
- operation cuối cùng đã hoàn tất;
- người dùng hoặc test nhận được kết quả thành công;
- nguyên nhân failure ban đầu chưa được xác định;
- cần giữ theo dõi hoặc đối soát nếu rủi ro yêu cầu.

Không phải lúc nào cũng có đủ bằng chứng để xác định root cause ngay. Ghi đúng mức độ chắc chắn quan trọng hơn ép một kết luận.

### 10.2. Phân biệt recovered, resolved và explained

- **Recovered:** hệ thống trở lại trạng thái hoạt động hoặc operation hoàn tất.
- **Resolved:** nguyên nhân đã được xử lý bằng thay đổi hoặc hành động có xác nhận.
- **Explained:** có bằng chứng đủ để giải thích vì sao failure xảy ra.

Một incident có thể recovered nhưng chưa resolved và chưa explained. Một test có thể pass sau retry nhưng vẫn cần điều tra.

## 11. Chẩn đoán theo từng loại tình huống

### 11.1. Timeout rồi thành công

Cần kiểm:
- request đầu có đến server;
- server đã commit chưa;
- response có bị mất;
- retry dùng cùng operation ID/key;
- có side effect duplicate;
- thời gian xử lý có vượt deadline;
- dependency có trace cho cả hai attempt.

### 11.2. 503 rồi thành công

Cần kiểm:
- nguồn trả 503 là gateway, service hay provider;
- có Retry-After;
- ứng dụng có backoff và giới hạn;
- tải có tăng do retry đồng loạt;
- provider có phục hồi;
- failure có liên quan deployment hoặc failover.

### 11.3. UI timeout rồi pass

Cần kiểm:
- element có xuất hiện đúng lúc;
- network request hoàn tất;
- UI có chờ state transition;
- backend có trả trong deadline;
- retry test có dùng lại browser/session hoặc dữ liệu;
- có side effect trùng khi click lại.

### 11.4. Job fail rồi lần chạy sau pass

Cần kiểm:
- job có idempotent;
- checkpoint được ghi ở đâu;
- lần đầu đã xử lý một phần chưa;
- retry tiếp tục từ checkpoint hay bắt đầu lại;
- message ack/visibility timeout;
- output có bị ghi đè hoặc nhân đôi.

### 11.5. Test pass sau khi restart service

Restart có thể:
- xóa memory state lỗi;
- reset connection pool;
- làm mất in-memory queue;
- khởi tạo cache mới;
- che memory leak hoặc resource exhaustion.

Pass sau restart cho biết restart thay đổi trạng thái. Nó không chứng minh nguyên nhân gốc đã được sửa. Nếu production cần hoạt động liên tục, việc phải restart thường xuyên có thể là một reliability issue.

## 12. Ví dụ xuyên suốt: thanh toán timeout rồi retry thành công

### 12.1. Bối cảnh

Checkout gửi charge 500.000 VND cho order O-100. Client timeout sau 5 giây. Test runner retry và nhận response approved.

Có hai cách triển khai:

**Cách A – mỗi attempt tạo key mới**
- attempt 1 dùng key K1;
- provider có thể đã commit charge;
- attempt 2 dùng key K2;
- provider coi đây là operation mới;
- có nguy cơ hai charge.

**Cách B – cùng logical operation giữ key**
- cả hai attempt dùng key K1;
- provider hỗ trợ idempotency theo contract;
- attempt 2 có thể trả lại kết quả đã commit;
- chỉ một logical charge được ghi nhận.

### 12.2. Những assertion cần có

- cùng logical operation ID;
- cùng idempotency key;
- attempt ID khác nhau;
- số charge thực tế là một;
- order chỉ chuyển trạng thái theo contract;
- payment record liên kết đúng order;
- event completed không bị phát trùng theo semantics;
- response attempt 2 phù hợp với kết quả operation;
- trace giữ được attempt 1 và attempt 2.

### 12.3. Điều retry pass chưa chứng minh

Ngay cả khi các assertion cuối pass, cần xem trace để biết:
- attempt 1 đã commit hay chưa;
- attempt 2 nhận lại kết quả cũ hay tạo charge mới;
- provider có ghi nhận duplicate request;
- webhook có đến hai lần;
- reconciliation có phát hiện chênh lệch.

Nếu không có khả năng quan sát provider state, báo cáo phải ghi rõ giới hạn bằng chứng.

## 13. Ví dụ: job bất đồng bộ được giao lại sau timeout

Một worker nhận message tạo báo cáo:
1. đọc message;
2. tạo file;
3. lưu metadata;
4. gửi notification;
5. ack message.

Nếu worker chết sau bước 4 nhưng trước ack, broker có thể giao message lại. Lần xử lý sau thành công và ack. Tuy nhiên, file hoặc notification có thể đã được tạo hai lần.

Cần thiết kế:
- job ID ổn định;
- idempotency cho từng side effect;
- checkpoint hoặc state machine;
- output path có quy tắc ghi an toàn;
- notification deduplication;
- ack sau khi state cần thiết được commit;
- metric cho redelivery và duplicate suppression.

Test nên mô phỏng crash ở các điểm giữa bước, không chỉ kiểm một lần xử lý thành công.

## 14. Những sai lầm thường gặp khi diễn giải retry

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| “Retry pass nên failure đầu không quan trọng” | Bỏ qua defect hiếm hoặc side effect đã xảy ra | Giữ attempt đầu và kiểm state |
| Chỉ lưu kết quả cuối | Mất bằng chứng nguyên nhân | Lưu từng attempt |
| Retry mọi lỗi | Tăng tải và lặp failure xác định | Phân loại retryable |
| Mỗi retry tạo operation ID mới | Duplicate side effect | Giữ logical operation ID/key |
| Dùng retry runner để kiểm retry app | Không kiểm đúng logic sản phẩm | Stub chuỗi response và kiểm attempt |
| Timeout đồng nghĩa chưa commit | Có thể tạo charge/booking trùng | Tra cứu operation state |
| Retry không có deadline | Request kéo dài vô hạn | Giới hạn tổng thời gian |
| Backoff không có jitter | Retry đồng bộ tạo tải đỉnh | Dùng jitter và retry budget |
| Cleanup ngay khi fail | Mất dữ liệu điều tra | Giữ evidence trước cleanup |
| Quarantine không thời hạn | Rủi ro không được kiểm | Owner và ngày review |
| Chỉ đếm retry recovery là success | Che first-attempt failure | Báo riêng first-attempt và final outcome |
| Restart rồi pass nghĩa là đã fix | Không biết state nào bị reset | Điều tra nguyên nhân restart che đi |

## 15. Quy trình xử lý một failure được pass sau retry

1. **Giữ attempt đầu:** lưu log, trace, input, state, build và environment.
2. **Gắn cùng logical operation:** liên kết các attempt bằng operation ID; phân biệt attempt ID.
3. **Kiểm side effect:** xác định attempt đầu có thể đã commit hoặc phát event hay chưa.
4. **Xác minh retry semantics:** cùng key, payload, deadline và policy có đúng contract không?
5. **So sánh điều kiện:** worker, seed, dữ liệu, dependency, thời điểm và cấu hình có thay đổi không?
6. **Tái hiện có kiểm soát:** replay hoặc fault injection tại điểm nghi ngờ.
7. **Phân loại:** transient dependency, product defect, test defect, environment, data/setup hay unresolved.
8. **Đối soát trạng thái cuối:** kiểm invariant và duplicate side effect.
9. **Quyết định hành động:** sửa code, sửa test, điều chỉnh retry policy, cải thiện telemetry hoặc theo dõi.
10. **Ghi kết luận có giới hạn:** phân biệt recovered, resolved và explained.

### 15.1. Khi nào có thể đóng điều tra?

Có thể đóng khi:
- nguyên nhân được xác định và đã xử lý;
- bằng chứng xác nhận hành vi sau fix;
- regression test bảo vệ tình huống;
- side effect và dữ liệu đã được đối soát;
- rủi ro còn lại được chấp nhận và có owner.

Nếu operation đã recovered nhưng root cause chưa rõ, có thể đóng phần xử lý khẩn cấp nhưng giữ follow-up reliability issue. Không nên ghi “root cause fixed” khi chỉ có một retry pass.

## 16. Chỉ số đo retry và độ tin cậy

Cần báo cáo riêng các chỉ số thay vì gộp thành một tỷ lệ pass cuối.

### 16.1. First-attempt success rate

\[
FirstAttemptSuccessRate =
\frac{\text{Logical operations thành công ở attempt đầu}}
{\text{Tổng logical operations}}
\times 100\%
\]

Chỉ số này cho biết tỷ lệ hoàn tất không cần retry.

### 16.2. Retry recovery rate

\[
RetryRecoveryRate =
\frac{\text{Operations fail ban đầu nhưng hoàn tất ở retry}}
{\text{Operations có ít nhất một retry}}
\times 100\%
\]

Chỉ số này mô tả khả năng hoàn tất sau retry trong tập operation đã retry. Nó không chứng minh nguyên nhân transient hay không có duplicate side effect.

### 16.3. Retry amplification

\[
RetryAmplification =
\frac{\text{Tổng số attempts}}
{\text{Tổng số logical operations}}
\]

Giá trị càng cao nghĩa là mỗi operation tạo nhiều attempt hơn trung bình. Cần xem theo endpoint, dependency, build, region và loại lỗi.

### 16.4. Exhausted retry rate

Tỷ lệ logical operation hết số attempt hoặc deadline mà chưa đạt trạng thái cuối theo contract. Đây là tín hiệu quan trọng hơn số lần retry đơn thuần.

### 16.5. Duplicate side-effect rate

Theo dõi số logical operation tạo ra side effect trùng:
- charge;
- booking;
- email;
- event;
- file;
- job output.

Đây là chỉ số correctness. Retry recovery cao nhưng duplicate side-effect cũng cao là dấu hiệu nguy hiểm.

### 16.6. Recovery latency

Đo thời gian từ failure đầu tiên đến khi logical operation đạt trạng thái cuối hợp lệ. Phải định nghĩa điểm bắt đầu/kết thúc và phân biệt thời gian chờ backoff với thời gian dependency xử lý.

### 16.7. Không tối ưu final pass rate một cách mù quáng

Một dashboard chỉ hiển thị “99,9% pass sau retry” có thể che:
- first-attempt failure tăng;
- retry amplification cao;
- duplicate charge;
- latency tăng;
- nhiều operation unresolved;
- test runner phải retry nhiều lần.

Hãy xem first-attempt success, retry recovery, exhausted retry, duplicate side effect và recovery latency cùng nhau.

## 17. Bài thực hành: phân tích lần timeout rồi retry pass

### Bối cảnh

Một test kiểm tra gửi email xác nhận đơn:
- attempt 1 gọi API tạo đơn và nhận timeout;
- attempt 2 chạy lại toàn bộ test, nhận HTTP 201;
- test pass khi tìm thấy một order mới;
- email inbox có lúc chứa hai email cùng nội dung;
- dashboard chỉ ghi trạng thái cuối là Passed.

### 17.1. Nhiệm vụ

1. Phân biệt logical operation, attempt 1 và attempt 2.
2. Liệt kê những điều chưa thể kết luận từ kết quả Passed.
3. Xác định evidence cần thu trước khi retry.
4. Đề xuất cách kiểm tra attempt 1 đã tạo order hay chưa.
5. Thiết kế idempotency key cho create-order nếu contract hỗ trợ.
6. Xác định email duplicate có thể xuất hiện ở những điểm nào.
7. Đề xuất test kiểm retry mà không tạo operation mới ngoài ý muốn.
8. Đề xuất dashboard hiển thị cả first-attempt và final outcome.

### 17.2. Gợi ý đáp án

**Logical operation:** ý định tạo một order và gửi thông báo xác nhận cho một yêu cầu mua cụ thể. Attempt 1 và attempt 2 là hai lần thực thi có thể thuộc cùng logical operation nếu test/app giữ đúng operation identity.

**Điều chưa biết:** request đầu có đến server; order đã commit chưa; response bị mất ở đâu; attempt 2 tạo order mới hay lấy lại kết quả; email được gửi một hay hai lần; inbox có duplicate do provider hay do app; state cuối có một hay hai order.

**Evidence:** request ID, operation/idempotency key, attempt ID, order ID, provider response, database state, event ID, email provider reference, trace và timestamp.

**Kiểm attempt đầu:** truy vấn order theo idempotency key hoặc business reference; đối chiếu audit/trace; kiểm số record và event.

**Idempotency:** giữ một key ổn định cho cùng ý định tạo order; attempt ID thay đổi; server trả kết quả nhất quán theo contract. Không tái sử dụng key cho payload khác nếu contract không cho phép.

**Email duplicate:** event được publish hai lần; consumer xử lý lại sau mất ack; notification provider timeout sau khi gửi; app gửi lại với message ID mới; test runner tạo order mới.

**Test retry:** mô phỏng response timeout sau commit; retry cùng key; xác minh một order, một logical notification theo semantics và response phù hợp.

**Dashboard:** hiển thị attempt 1 failed, attempt 2 passed, retry count, logical operation ID, final state, duplicate check và trạng thái root-cause investigation.

### Câu hỏi tự kiểm tra

1. Retry pass chứng minh điều gì và không chứng minh điều gì?
2. Logical operation khác attempt như thế nào?
3. Retry khác replay và retest ra sao?
4. Vì sao timeout không chứng minh server chưa commit?
5. Idempotency key giúp gì khi response bị mất?
6. Khi nào không nên retry một lỗi?
7. Exponential backoff và jitter giải quyết vấn đề gì?
8. Retry budget giúp bảo vệ dependency ra sao?
9. Retry của test runner khác retry của ứng dụng thế nào?
10. Vì sao phải lưu attempt đầu trước cleanup?
11. Một operation recovered nhưng chưa explained có thể được báo cáo ra sao?
12. Retry recovery rate có thể che rủi ro gì?
13. Vì sao cần đo duplicate side-effect rate?
14. Khi nào cần đối soát hoặc manual review?
15. Vì sao restart rồi pass chưa chứng minh root cause đã được sửa?

**Định hướng trả lời:** (1) Chỉ chứng minh attempt sau thành công trong điều kiện của nó; không giải thích failure đầu. (2) Operation là ý định nghiệp vụ; attempt là một lần thực hiện. (3) Retry là thử lại, replay tái thực hiện input đã ghi, retest kiểm tra sau thay đổi/fix. (4) Server có thể commit trước khi response mất. (5) Liên kết request lặp với cùng operation để tránh side effect mới theo contract. (6) Với validation, authorization, business conflict hoặc lỗi xác định không thay đổi khi retry. (7) Giảm tải dồn và đồng bộ retry. (8) Giới hạn tổng retry để không khuếch đại sự cố. (9) Runner lặp test; ứng dụng retry một operation theo business semantics. (10) Cleanup có thể xóa state chứng minh side effect. (11) Ghi recovered, root cause unresolved và next action. (12) Duplicate, latency, first-attempt failure và defect hiếm. (13) Vì operation có thể thành công nhiều lần ngoài ý muốn. (14) Khi trạng thái commit không xác định hoặc side effect có giá trị cao. (15) Restart có thể chỉ xóa state gây lỗi tạm thời.

## 18. Checklist đánh giá kết quả sau retry

**Định danh và bằng chứng**
- [ ] Logical operation ID có được giữ xuyên các attempt?
- [ ] Mỗi attempt có ID riêng?
- [ ] Attempt đầu có log, trace, input và state được lưu?
- [ ] Build, config, worker, dependency và timestamp được ghi?
- [ ] Secret và dữ liệu nhạy cảm đã được redaction?

**An toàn của retry**
- [ ] Loại lỗi có được phép retry?
- [ ] Operation có side effect không?
- [ ] Idempotency/key semantics đã được xác minh?
- [ ] Payload và operation identity có nhất quán?
- [ ] Có max attempts, deadline, backoff, jitter và retry budget?
- [ ] Hành vi khi hết retry được định nghĩa?

**Diễn giải kết quả**
- [ ] First-attempt result và final result được báo riêng?
- [ ] State và side effect được đối soát?
- [ ] Retry có thay đổi dữ liệu, worker hoặc môi trường?
- [ ] Đã phân biệt recovered, resolved và explained?
- [ ] Root cause chưa rõ được ghi unresolved thay vì đoán?
- [ ] Có regression/fault-injection test cho failure mode quan trọng?

**Theo dõi**
- [ ] First-attempt success rate được theo dõi?
- [ ] Retry recovery và amplification được theo dõi?
- [ ] Exhausted retry và recovery latency được theo dõi?
- [ ] Duplicate side-effect rate được kiểm?
- [ ] Retry không che product defect hoặc làm pipeline xanh giả?
- [ ] Có owner và thời hạn cho điều tra còn mở?

---

**Ghi nhớ:** Một lần retry thành công cho biết attempt sau đã hoàn tất trong điều kiện mới; nó không giải thích vì sao attempt trước thất bại và không chứng minh side effect trước đó chưa xảy ra. Hãy phân biệt logical operation với từng attempt, giữ nguyên bằng chứng ban đầu, xác định trạng thái commit và kiểm tra idempotency trước khi lặp thao tác có side effect. Retry policy cần phân loại lỗi, giới hạn attempt/deadline, backoff, jitter và retry budget. Báo cáo riêng first-attempt outcome, final outcome, duplicate side effect và trạng thái điều tra. **Có thể kết luận operation đã recovered trong khi root cause vẫn unresolved; hãy nói đúng điều bằng chứng chứng minh và tiếp tục điều tra phần còn thiếu.**
