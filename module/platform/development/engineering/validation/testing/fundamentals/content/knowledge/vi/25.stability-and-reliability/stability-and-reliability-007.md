# Mạng, tài nguyên ngoài và giới hạn của chờ cố định

> **Độ ổn định và tin cậy** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Test hiện đại thường phụ thuộc vào mạng, database, message broker, dịch vụ bên thứ ba, worker nền và tài nguyên được cấp phát động. Những thành phần này có độ trễ, thời điểm sẵn sàng và trạng thái thay đổi; vì vậy một test dùng lệnh chờ cố định rồi giả định mọi thứ đã hoàn tất có thể trở nên chậm, flaky hoặc đưa ra kết luận sai. Bài học trình bày cách kiểm thử các phụ thuộc bên ngoài, quan sát điều kiện thực tế, thiết kế timeout và retry có giới hạn, xử lý tính nhất quán cuối cùng, đồng thời phân biệt lỗi sản phẩm với sự cố môi trường.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao mạng và tài nguyên ngoài làm kết quả test biến động theo thời gian.
2. Phân biệt chờ cố định (fixed wait) với chờ theo điều kiện (condition-based wait/polling).
3. Nhận diện các nguyên nhân gây flaky test liên quan đến network, service, queue và tài nguyên dùng chung.
4. Thiết kế readiness check và điều kiện hoàn tất dựa trên trạng thái có thể quan sát.
5. Chọn timeout cho kết nối, thao tác và toàn bộ test theo ngân sách thời gian hợp lý.
6. Thiết kế polling có deadline, khoảng chờ và điều kiện dừng rõ ràng.
7. Áp dụng retry, exponential backoff và jitter khi hợp đồng cho phép.
8. Phân biệt retry an toàn với retry có nguy cơ tạo side effect trùng.
9. Kiểm thử hệ thống bất đồng bộ và eventual consistency mà không phụ thuộc sleep tùy tiện.
10. Quản lý sandbox, mock, fake và tài nguyên bên ngoài theo mức kiểm thử.
11. Thu thập log, metric, trace và bằng chứng để phân loại lỗi sản phẩm, lỗi dependency hoặc lỗi test infrastructure.
12. Thiết kế phép thử chịu lỗi mạng và phục hồi mà vẫn có thể tái lập, kiểm soát và báo cáo chính xác.

## 1. Tình huống mở đầu: chờ năm giây nhưng kết quả vẫn không ổn định

Một test end-to-end tạo đơn hàng rồi kiểm tra email xác nhận. Sau khi nhấn nút Đặt hàng, test gọi lệnh chờ năm giây và mở hộp thư sandbox.

Ở máy phát triển, email thường xuất hiện sau khoảng hai giây nên test Pass. Trong CI, worker bận và queue xử lý chậm hơn; email chưa xuất hiện sau năm giây nên test Fail. Nhóm tăng thời gian chờ lên 20 giây. Test bớt Fail giả nhưng suite chậm hơn đáng kể. Đôi khi email đến sau 20 giây, test vẫn Fail dù sản phẩm cuối cùng đã xử lý đúng.

Một test khác kiểm tra dịch vụ thanh toán. Sau khi gọi API, test chờ ba giây rồi truy vấn giao dịch. Nếu callback đến sớm, test lãng phí thời gian. Nếu callback đến muộn hơn, test thất bại. Nếu response đầu tiên bị timeout nhưng gateway đã xử lý giao dịch, việc chạy lại ngay có thể tạo thêm side effect nếu không dùng idempotency đúng cách.

Các tình huống này không được giải quyết tốt chỉ bằng cách tăng số giây chờ. Cần đặt câu hỏi:

- Điều kiện nào chứng minh thao tác đã hoàn tất?
- Hệ thống có cung cấp trạng thái hoặc tín hiệu để quan sát không?
- Mốc thời gian nào là giới hạn chờ hợp lý?
- Khi hết thời gian, test phải kết luận gì?
- Có thể retry hành động mà không tạo tác động trùng không?
- Lỗi nằm ở ứng dụng, mạng, dịch vụ phụ thuộc hay test harness?

**Một test ổn định chờ điều kiện cần thiết xuất hiện trong giới hạn được xác định; nó không đoán rằng điều kiện đó đã xuất hiện sau một khoảng thời gian tùy ý.**

## 2. Vì sao mạng và tài nguyên ngoài làm test biến động?

### 2.1. Độ trễ không cố định

Thời gian hoàn thành một request có thể thay đổi do:

- Tải CPU và bộ nhớ.
- Số request đồng thời.
- Độ trễ mạng và mất gói.
- DNS lookup.
- Thiết lập kết nối TCP/TLS.
- Queue backlog.
- Cold start của container hoặc function.
- Thời gian xử lý của nhà cung cấp.
- Tái kết nối hoặc failover.
- Thời gian chờ lock hoặc connection pool.

Một thao tác mất 100 ms ở môi trường cục bộ có thể mất vài giây trong CI hoặc staging. Một giá trị thời gian quan sát được trong một lần chạy không phải cam kết cho mọi lần chạy.

### 2.2. Tài nguyên ngoài có vòng đời riêng

Tài nguyên test sử dụng có thể được tạo hoặc quản lý bởi hệ thống khác:

- Database instance.
- Container hoặc pod.
- Queue, topic và consumer.
- Email/SMS sandbox.
- Object storage bucket.
- Payment sandbox transaction.
- Test account hoặc quota.
- Browser session.
- DNS record hoặc chứng chỉ.
- API bên thứ ba.

Lệnh tạo tài nguyên trả về thành công không nhất thiết có nghĩa tài nguyên đã sẵn sàng nhận traffic. Ví dụ, container có thể đã được tạo nhưng ứng dụng bên trong chưa mở cổng; queue có thể tồn tại nhưng consumer chưa kết nối.

### 2.3. Bất đồng bộ và tính nhất quán cuối cùng

Một request có thể chỉ ghi nhận công việc để xử lý sau:

1. API nhận request.
2. API lưu trạng thái PENDING.
3. Message được đưa vào queue.
4. Worker nhận message.
5. Worker gọi dịch vụ ngoài.
6. Kết quả được lưu.
7. Trạng thái chuyển thành COMPLETED.

Giữa bước 2 và bước 7, một truy vấn có thể vẫn thấy PENDING. Đây có thể là hành vi bình thường nếu hợp đồng quy định xử lý bất đồng bộ.

**Eventual consistency (tính nhất quán cuối cùng)** có nghĩa các bản sao hoặc thành phần liên quan có thể chưa thấy cùng một trạng thái ngay lập tức, nhưng hệ thống được kỳ vọng hội tụ trong điều kiện và thời hạn đã xác định. Test cần biết trạng thái trung gian nào được phép và điều kiện nào chứng minh kết quả cuối.

### 2.4. Shared resource gây nhiễu

Nhiều test dùng chung một tài khoản, mailbox, queue hoặc mã dùng một lần có thể tác động lẫn nhau:

- Test A xóa email mà test B đang chờ.
- Test A tiêu thụ mã khuyến mãi mà test B cần.
- Worker cũ xử lý message của test run trước.
- Cleanup của một test xóa dữ liệu test khác.
- Hai test cùng cập nhật một bản ghi.

Đây là vấn đề cô lập và quyền sở hữu tài nguyên. Chỉ tăng timeout không khắc phục được.

## 3. Fixed wait và giới hạn của nó

### 3.1. Fixed wait là gì?

**Fixed wait (chờ cố định)** là cách tạm dừng test trong một khoảng thời gian được định trước, sau đó tiếp tục bất kể điều kiện mong muốn đã xảy ra hay chưa.

Ví dụ:

~~~text
submit_order()
sleep(5000 milliseconds)
assert order_status() == "CONFIRMED"
~~~

Cách này dễ viết và đôi khi hữu ích cho một khoảng ổn định rất cụ thể, nhưng không chứng minh thao tác đã hoàn tất.

### 3.2. Chờ quá ngắn

Nếu thời gian chờ ngắn hơn thời gian hoàn thành thực tế:
- Test có thể Fail dù sản phẩm xử lý đúng nhưng chậm.
- Kết quả phụ thuộc tải và môi trường.
- Test flaky giữa local và CI.
- Nhóm có thể điều tra nhầm defect.

### 3.3. Chờ quá dài

Nếu thời gian chờ luôn dài hơn mức cần thiết:
- Test mất thời gian dù điều kiện đã đạt sớm.
- Suite chậm và tốn tài nguyên.
- Feedback cho developer bị trì hoãn.
- Việc chạy lại nhiều lần trở nên tốn kém.

### 3.4. Chờ cố định không kiểm tra được điều kiện

Sau khi chờ năm giây, test không biết:
- Worker đã chạy hay chưa.
- Request có được tiếp nhận không.
- Queue có message không.
- Dịch vụ ngoài đã phản hồi không.
- Trạng thái có đúng không.
- Hệ thống có đang treo hay đã hoàn tất với lỗi.

Nó chỉ biết năm giây đã trôi qua.

### 3.5. Khi nào fixed wait có thể chấp nhận?

Một khoảng chờ cố định có thể phù hợp khi:
- Đang mô phỏng thời gian trong test clock/scheduler.
- Cần chờ một khoảng tối thiểu do yêu cầu vật lý hoặc giao thức đã xác định.
- Test có chủ đích xác minh debounce, rate limit hoặc delay cụ thể.
- Không có tín hiệu trạng thái tốt hơn và khoảng chờ là một phần rõ ràng của yêu cầu.

Ngay cả khi dùng, cần giới hạn phạm vi, nêu lý do và không coi việc hết thời gian chờ là bằng chứng hoàn tất. Với phần lớn thao tác bất đồng bộ, chờ theo điều kiện thường phù hợp hơn.

## 4. Chờ theo điều kiện và polling

### 4.1. Condition-based wait là gì?

**Chờ theo điều kiện** là cách kiểm tra lặp lại một điều kiện có thể quan sát và chỉ tiếp tục khi:
- Điều kiện mong đợi đã đạt; hoặc
- Deadline đã hết; hoặc
- Một điều kiện dừng không thể phục hồi đã xuất hiện.

Ví dụ:

~~~text
submit_order()

wait_until(
    condition = order_status(order_id) == "CONFIRMED",
    timeout = 20 seconds
)

assert order_status(order_id) == "CONFIRMED"
~~~

Ví dụ là pseudocode; API thực tế phụ thuộc test framework.

### 4.2. Polling hoạt động thế nào?

Polling là việc truy vấn điều kiện theo chu kỳ:

1. Kiểm tra trạng thái hiện tại.
2. Nếu đạt, kết thúc thành công.
3. Nếu chưa đạt nhưng còn thời gian, chờ một khoảng ngắn.
4. Kiểm tra lại.
5. Nếu hết deadline, trả về timeout với bằng chứng cuối.

~~~mermaid
flowchart TD
    A["Bắt đầu chờ"] --> B["Đọc trạng thái / điều kiện"]
    B --> C{"Điều kiện đã đạt?"}
    C -- "Có" --> D["Trả về thành công"]
    C -- "Không" --> E{"Đã hết deadline?"}
    E -- "Chưa" --> F["Chờ theo polling interval"]
    F --> B
    E -- "Rồi" --> G["Timeout, lưu trạng thái cuối"]
~~~

### 4.3. Điều kiện phải có ý nghĩa

Không nên poll một tín hiệu không liên quan chỉ để test tiếp tục. Ví dụ:
- Kiểm tra health của web server không chứng minh email đã được gửi.
- Queue tồn tại không chứng minh consumer đã xử lý message.
- API trả 202 không chứng minh công việc đã hoàn tất.
- File xuất hiện không chứng minh nội dung file đã được ghi đầy đủ.

Hãy chọn điều kiện quan sát gần với expected result:
- Trạng thái giao dịch là PAID.
- Email sandbox ghi nhận message có correlation ID.
- Job có trạng thái COMPLETED.
- Số lượng reservation đã được giải phóng.
- Callback reference đã được ghi nhận.

### 4.4. Điều kiện ổn định và điều kiện thoáng qua

Một số tín hiệu có thể đạt trong thời gian rất ngắn rồi mất:
- Pod vừa Ready rồi restart.
- Queue depth tạm thời bằng 0 rồi có message mới.
- API trả trạng thái cũ do replica chưa đồng bộ.
- File tạm xuất hiện trước khi ghi hoàn tất.

Nếu yêu cầu là trạng thái phải duy trì, có thể cần xác minh điều kiện ổn định trong một khoảng ngắn hoặc kiểm tra thêm version/timestamp. Không nên yêu cầu mọi tín hiệu duy trì lâu nếu hợp đồng chỉ cần một lần chuyển trạng thái.

### 4.5. Polling interval

Khoảng giữa các lần kiểm tra ảnh hưởng đến:
- Tải lên dependency.
- Độ trễ phát hiện trạng thái.
- Thời gian chạy test.
- Số request phát sinh.

Interval quá ngắn có thể tạo tải không cần thiết; interval quá dài làm chậm phát hiện. Chọn theo độ nhạy của tín hiệu, giới hạn API và thời gian hoàn thành dự kiến. Không có một con số phù hợp cho mọi hệ thống.

## 5. Deadline và timeout

### 5.1. Timeout là giới hạn, không phải mục tiêu thời gian

Timeout xác định thời gian tối đa mà test hoặc thao tác sẽ chờ trước khi dừng. Nếu thao tác hoàn thành sớm, test nên tiếp tục ngay.

Cần phân biệt:
- **Connect timeout:** giới hạn thời gian thiết lập kết nối.
- **Read/response timeout:** giới hạn chờ dữ liệu hoặc phản hồi.
- **Operation timeout:** giới hạn cho một thao tác nghiệp vụ.
- **Test timeout:** giới hạn cho toàn bộ test case.
- **Suite/job timeout:** giới hạn cho suite hoặc pipeline.

Timeout ở tầng trong không nên dài hơn deadline của tầng ngoài theo cách khiến test runner hết thời gian trước khi nhận được thông tin lỗi hữu ích.

### 5.2. Dùng deadline thay vì cộng dồn thời gian chờ

Nếu mỗi lần poll được phép chờ timeout đầy đủ, tổng thời gian có thể vượt giới hạn dự kiến. Một deadline chung giúp giới hạn toàn bộ vòng chờ.

Pseudocode:

~~~text
deadline = monotonic_now() + 20 seconds

while monotonic_now() < deadline:
    state = query_status()

    if state == "COMPLETED":
        return success

    if state in terminal_failure_states:
        return failure_with_state(state)

    remaining = deadline - monotonic_now()
    sleep(min(poll_interval, remaining))

return timeout_with_last_observation()
~~~

Đây là pseudocode. Cần dùng đồng hồ monotonic cho đo khoảng thời gian vì đồng hồ hệ thống có thể được điều chỉnh; timestamp nghiệp vụ vẫn có thể dùng wall clock/UTC theo hợp đồng.

### 5.3. Timeout tổng và ngân sách con

Một test có thể có nhiều bước:
- Tạo tài nguyên.
- Chờ service readiness.
- Gửi request.
- Chờ worker.
- Truy vấn kết quả.
- Cleanup.

Nếu mỗi bước có timeout độc lập quá lớn, tổng test có thể vượt test timeout. Nên có ngân sách tổng và phân bổ cho từng bước, giữ đủ thời gian cho cleanup và ghi bằng chứng.

### 5.4. Chọn timeout theo bằng chứng

Căn cứ có thể gồm:
- SLA hoặc SLO của dependency.
- Hợp đồng API.
- Phân bố độ trễ quan sát được.
- Thời gian cold start.
- Thời gian xử lý queue.
- Mức tải của môi trường test.
- Yêu cầu feedback của CI.

Không nên lấy một lần chạy chậm nhất làm timeout vô hạn. Hãy xem phân bố và mức độ rủi ro, đồng thời giữ timeout hữu hạn để test có thể dừng.

### 5.5. Timeout phải tạo lỗi chẩn đoán được

Khi timeout, lưu:
- Điều kiện đã chờ.
- Deadline và thời gian đã trôi qua.
- Số lần poll.
- Trạng thái cuối cùng quan sát được.
- Request/correlation ID.
- Build và môi trường.
- Lỗi mạng hoặc response gần nhất.
- Tài nguyên liên quan.

Thông báo “timeout” đơn lẻ không đủ giúp phân biệt worker chậm, dependency mất kết nối hay test query sai đối tượng.

## 6. Retry có kiểm soát

### 6.1. Retry là gì?

Retry là thực hiện lại một thao tác sau khi lần trước thất bại hoặc chưa có kết quả xác định. Retry có thể giúp vượt qua lỗi tạm thời, nhưng nếu dùng sai sẽ:
- Tạo side effect trùng.
- Tăng tải khi dịch vụ đang quá tải.
- Che giấu lỗi ổn định.
- Kéo dài thời gian test.
- Làm kết quả khó tái hiện.

### 6.2. Phân biệt lỗi có thể retry và lỗi không nên retry

Có thể cân nhắc retry với:
- Connection reset tạm thời.
- Một số lỗi 429 theo hướng dẫn retry.
- Một số lỗi 5xx tạm thời.
- Lock contention có giới hạn.
- Dependency tạm thời chưa sẵn sàng.

Thường không retry mù quáng với:
- Validation error.
- Authorization failure.
- Resource not found do ID sai.
- Request sai schema.
- Business rule rejection.
- Lỗi cấu hình cố định.
- Request có side effect nhưng kết quả chưa được đối soát.

Chính sách thực tế cần theo hợp đồng dịch vụ, mã lỗi và loại thao tác.

### 6.3. Exponential backoff

Exponential backoff tăng khoảng chờ sau mỗi lần retry:

~~~text
delay_1 = base_delay
delay_2 = base_delay * 2
delay_3 = base_delay * 4
delay_4 = base_delay * 8
~~~

Thường có giới hạn tối đa để không chờ vô hạn. Đây là mô hình khái quát; tham số cần theo dependency và ngân sách tổng.

### 6.4. Jitter

Nếu nhiều client retry cùng nhịp, chúng có thể tạo một đợt tải đồng thời mới. **Jitter** thêm biến thiên vào thời gian chờ để phân tán retry.

Ví dụ ý tưởng:
- Tính delay theo backoff.
- Chọn một độ lệch ngẫu nhiên trong phạm vi cho phép.
- Không vượt deadline hoặc giới hạn retry.

Trong test cần kiểm soát random source hoặc kiểm tra khoảng hợp lệ thay vì mong đợi một delay ngẫu nhiên chính xác.

### 6.5. Giới hạn retry và tổng deadline

Retry cần có:
- Số lần tối đa.
- Deadline tổng.
- Danh sách lỗi được phép retry.
- Khoảng chờ có giới hạn.
- Điều kiện dừng khi lỗi không thể phục hồi.
- Ghi log từng lần thử.

Không nên viết vòng lặp retry vô hạn hoặc retry cho đến khi test Pass. Nếu dependency liên tục lỗi, test phải kết thúc với trạng thái có thể chẩn đoán.

### 6.6. Retry trong test và retry trong sản phẩm

Phân biệt:
- **Retry của ứng dụng:** hành vi sản phẩm cần được kiểm thử.
- **Retry của test harness:** cách test runner thử lại request hoặc test case.

Nếu cả hai cùng retry, số lần thực tế có thể nhân lên. Test harness retry toàn bộ test có thể che giấu flaky behavior và tạo dữ liệu trùng. Khi test tính đúng của retry trong sản phẩm, cần kiểm soát retry ở tầng harness để không làm sai phép đo.

## 7. Idempotency và side effect khi retry

### 7.1. Vì sao timeout tạo ra sự không chắc chắn?

Client gửi request tạo thanh toán. Gateway xử lý thành công nhưng response bị mất. Client thấy timeout và không biết:
- Request chưa tới gateway.
- Gateway đã nhận nhưng chưa xử lý.
- Gateway đã xử lý nhưng response bị mất.
- Gateway đang xử lý.

Gửi lại request không có bảo vệ có thể tạo giao dịch thứ hai.

### 7.2. Idempotency key

Một idempotency key nhận diện một thao tác logic. Nếu cùng một yêu cầu được gửi lại theo hợp đồng, hệ thống có thể trả lại kết quả đã ghi nhận thay vì tạo side effect mới.

Test cần xác minh:
- Cùng key và cùng payload không tạo giao dịch logic trùng.
- Cùng key nhưng payload khác được xử lý theo hợp đồng.
- Key có phạm vi và thời hạn xác định.
- Kết quả có thể truy vấn sau timeout.
- Retry không làm sai trạng thái nghiệp vụ.

### 7.3. Không tự sinh key mới khi retry

Nếu mỗi lần retry tạo key mới, hệ thống có thể coi đó là thao tác mới. Test cần lưu key và reference qua toàn bộ chuỗi.

### 7.4. Đối soát trước khi retry thao tác không an toàn

Với thao tác có side effect không idempotent:
1. Dừng retry mù quáng.
2. Tra cứu trạng thái bằng reference hoặc correlation ID.
3. Xác định thao tác đã được thực hiện chưa.
4. Chỉ retry theo hợp đồng hoặc quy trình đối soát.
5. Ghi lại bằng chứng và trạng thái cuối.

## 8. Tài nguyên mạng và dịch vụ bên ngoài

### 8.1. DNS và phân giải tên

DNS có thể lỗi do:
- Tên host sai.
- Record chưa được cập nhật.
- Cache cũ.
- Resolver không sẵn sàng.
- Network policy chặn truy cập.

Test cần phân biệt lỗi DNS với lỗi ứng dụng. Ghi host logic, resolver result và thời điểm; không ghi secret hoặc thông tin hạ tầng nhạy cảm vào report công khai.

### 8.2. TCP, TLS và chứng chỉ

Kết nối có thể thất bại ở nhiều giai đoạn:
- Không thiết lập được TCP.
- Connection refused.
- TLS handshake thất bại.
- Certificate hết hạn hoặc không được tin cậy.
- Hostname không khớp.
- Client certificate thiếu hoặc không hợp lệ.

Connect timeout, TLS error và response timeout là các nguyên nhân khác nhau. Test report nên giữ loại lỗi và bước xảy ra.

### 8.3. Connection pool và giới hạn tài nguyên

Test song song có thể làm cạn:
- Database connection pool.
- HTTP connection pool.
- Worker thread.
- File descriptor.
- Browser session.
- Quota API.
- Container hoặc CPU/memory.

Nếu test suite tạo quá nhiều request đồng thời, chính test có thể gây ra lỗi tài nguyên. Cần kiểm soát concurrency và thu thập metric phù hợp.

### 8.4. Rate limit và quota

Dịch vụ ngoài có thể trả 429 hoặc từ chối khi vượt quota. Cần:
- Biết quota của sandbox.
- Dùng dữ liệu và account riêng khi cần.
- Tuân thủ Retry-After nếu hợp đồng yêu cầu.
- Không tăng concurrency vô hạn.
- Ghi rõ test bị chặn do quota hay sản phẩm xử lý sai.
- Có kế hoạch reset hoặc chờ quota theo chính sách.

### 8.5. Sandbox và test environment

Ưu tiên sandbox/mock/fake cho side effect:
- Payment.
- Email/SMS.
- Shipping.
- Identity verification.
- Webhook.
- Storage.

Xác minh endpoint và account mode trước khi chạy. Sandbox có thể khác production về độ trễ, giới hạn và hành vi; cần bổ sung contract/integration test phù hợp để đánh giá khác biệt.

## 9. Kiểm thử hệ thống bất đồng bộ

### 9.1. Phân biệt tiếp nhận và hoàn tất

API trả 202 Accepted có thể chỉ xác nhận đã nhận request. Test không nên coi đó là kết quả cuối nếu nghiệp vụ còn xử lý.

Cần xác định:
- Reference ID.
- Trạng thái ban đầu.
- Cách truy vấn trạng thái.
- Trạng thái terminal.
- SLA hoặc timeout.
- Cách xử lý lỗi.

### 9.2. Poll trạng thái theo reference

Ví dụ:

~~~text
response = submit_report(report)
job_id = response.job_id

final = wait_until(
    timeout = report_processing_budget,
    poll = query_job(job_id),
    condition = state in ["COMPLETED", "FAILED"]
)

assert final.state == "COMPLETED"
assert final.output_reference is not empty
~~~

Test chờ điều kiện terminal, không chỉ chờ một khoảng cố định. Nếu trạng thái FAILED xuất hiện sớm, test có thể dừng và báo lỗi với thông tin cụ thể thay vì tiếp tục poll đến hết timeout.

### 9.3. Eventual consistency

Khi đọc từ replica hoặc search index, cập nhật có thể xuất hiện trễ. Test cần xác định:
- Nguồn dữ liệu nào là authoritative.
- Trạng thái nào có thể trễ.
- Mức trễ được chấp nhận.
- Có version hoặc updated_at để nhận biết dữ liệu mới không.
- Cách phân biệt stale read với dữ liệu không bao giờ được cập nhật.

Không poll vô hạn để đợi một replica. Nếu vượt giới hạn theo hợp đồng, test cần Fail hoặc Inconclusive tùy bằng chứng và mục tiêu.

### 9.4. Message queue

Với queue:
- Xác nhận message được publish.
- Gắn correlation ID.
- Chờ consumer xử lý hoặc xác minh side effect.
- Xử lý duplicate delivery theo hợp đồng.
- Theo dõi dead-letter queue.
- Dọn message thuộc test run.
- Không purge queue dùng chung.

Queue depth bằng 0 không phải lúc nào cũng chứng minh message cụ thể đã xử lý thành công; message có thể đang in-flight hoặc đã chuyển sang dead-letter queue.

### 9.5. Callback và webhook

Webhook có thể đến trễ, lặp hoặc sai thứ tự. Test cần:
- Endpoint sandbox có thể nhận callback.
- Chữ ký được kiểm tra.
- Callback gắn với giao dịch đúng.
- Retry của provider có giới hạn và chính sách.
- Duplicate không tạo side effect trùng.
- Test harness chờ đúng callback theo reference.

Không chỉ chờ “có một request đến”; cần xác minh callback đúng giao dịch và payload thuộc hợp đồng.

## 10. Chọn chiến lược theo loại test

| Loại kiểm thử | Cách quản lý dependency thường phù hợp | Mục tiêu |
| --- | --- | --- |
| Unit test | Fake, stub, mock; clock kiểm soát | Logic xác định, không phụ thuộc mạng thật |
| Component test | Dependency local/container hoặc sandbox | Kiểm tra thành phần với ranh giới tích hợp |
| Contract test | Provider sandbox hoặc contract verification | Xác minh cấu trúc và ngữ nghĩa giao tiếp |
| Integration test | Dịch vụ thật trong môi trường cô lập | Xác minh tích hợp và cấu hình |
| End-to-end test | Môi trường đại diện, sandbox, condition wait | Xác minh hành trình xuyên hệ thống |
| Resilience test | Fault injection có kiểm soát | Xác minh timeout, retry, recovery và degraded mode |
| Performance test | Môi trường và tải được kiểm soát | Đo latency, throughput và saturation |

Không phải test nào cũng cần gọi dịch vụ ngoài thật. Unit test nên tập trung logic; integration test kiểm tra tương thích; end-to-end kiểm tra hành trình; resilience test kiểm tra hành vi khi dependency gặp lỗi.

## 11. Kiểm thử lỗi mạng có kiểm soát

### 11.1. Các tình huống có thể mô phỏng

- DNS lookup thất bại.
- Connection refused.
- Connect timeout.
- Response chậm.
- Connection reset.
- Packet loss hoặc latency tăng.
- HTTP 429.
- HTTP 5xx.
- TLS handshake failure.
- Response bị cắt hoặc sai schema.
- Dependency phục hồi sau gián đoạn.

Chỉ mô phỏng trong môi trường được phép và có giới hạn. Không gây fault trên hệ thống production hoặc mạng dùng chung ngoài kế hoạch được phê duyệt.

### 11.2. Expected behavior cần rõ

Với mỗi fault, xác định:
- Hệ thống trả response gì?
- Có retry không?
- Retry bao nhiêu lần?
- Có circuit breaker hoặc degraded mode không?
- Trạng thái dữ liệu có nhất quán không?
- Có thông báo hoặc event không?
- Khi dependency phục hồi, hệ thống có tiếp tục được không?
- Người dùng có thể retry an toàn không?

### 11.3. Circuit breaker

Circuit breaker có thể ngăn gọi liên tục một dependency đang lỗi:
- Closed: request được phép đi qua.
- Open: tạm chặn request sau khi ngưỡng lỗi đạt.
- Half-open: cho phép một số request thử để đánh giá phục hồi.

Test có thể xác minh chuyển trạng thái, response khi open và khả năng phục hồi. Các ngưỡng cần lấy từ cấu hình hoặc hợp đồng của hệ thống; không mặc định một con số chung.

### 11.4. Fault injection và giới hạn

Fault injection giúp kiểm tra resilience nhưng cần:
- Chọn dependency và phạm vi rõ.
- Có thời gian bắt đầu/kết thúc.
- Có cách dừng fault.
- Theo dõi ảnh hưởng.
- Có baseline và recovery check.
- Lưu cấu hình mô phỏng để tái lập.

Một lỗi do fault injection có chủ đích không nên bị báo cáo như outage bất ngờ của môi trường.

## 12. Flaky test và cách phân tích

### 12.1. Flaky test là gì?

Flaky test là test có thể cho kết quả khác nhau giữa các lần chạy trong điều kiện code và mục tiêu không thay đổi, thường do phụ thuộc thời gian, môi trường, thứ tự hoặc trạng thái không được kiểm soát.

Nguyên nhân thường gặp:
- Fixed sleep không phù hợp.
- Chạy song song với resource chung.
- Network không ổn định.
- Race condition.
- Dữ liệu tồn dư.
- Clock/timezone.
- Random không kiểm soát.
- Retry của test harness che lỗi.
- Chờ selector hoặc trạng thái UI sai.
- Dependency có quota hoặc rate limit.

### 12.2. Phân tích theo bằng chứng

Khi test flaky:
1. Lưu từng lần chạy và test run ID.
2. So sánh build, config và environment.
3. So sánh thời gian, số lần poll và trạng thái cuối.
4. Kiểm tra log/trace/correlation.
5. Kiểm tra dữ liệu và resource có bị chia sẻ.
6. Phân biệt lỗi test harness, dependency và sản phẩm.
7. Tạo phép tái hiện có kiểm soát.
8. Sửa nguyên nhân rồi chạy lại theo phạm vi cần thiết.

Không chỉ tăng timeout hoặc thêm retry mà không xác định nguyên nhân.

### 12.3. Không dùng retry test để che flaky

Một số pipeline tự chạy lại test Fail. Điều này có thể giúp giảm tác động của lỗi hạ tầng tạm thời, nhưng nếu chỉ báo Pass sau lần retry, nhóm có thể bỏ qua defect không ổn định.

Cần lưu:
- Kết quả lần đầu.
- Số lần retry.
- Kết quả từng lần.
- Lý do retry.
- Kết quả cuối.
- Quy tắc phân loại flaky.

Một test Pass ở lần thứ hai vẫn có lịch sử Fail ở lần đầu cần được điều tra.

## 13. Quan sát và chẩn đoán dependency

### 13.1. Correlation ID

Gắn ID cho luồng test để liên kết:
- Request.
- Response.
- Event.
- Worker job.
- Callback.
- Log và trace.
- Tài nguyên test.

Không dùng correlation ID thay cho xác thực hoặc phân quyền.

### 13.2. Timestamp và đồng hồ

Ghi timestamp theo định dạng nhất quán, thường dùng UTC cho log phân tán. Đo elapsed time bằng monotonic clock. Phân biệt:
- Thời điểm client gửi.
- Thời điểm server nhận.
- Thời điểm worker xử lý.
- Thời điểm dependency phản hồi.
- Thời điểm trạng thái được lưu.
- Thời điểm test quan sát.

Sai lệch đồng hồ giữa máy có thể làm thứ tự log khó hiểu. Correlation ID và trace span giúp bổ sung ngữ cảnh.

### 13.3. Log, metric và trace

Thông tin hữu ích:
- Connect/read timeout.
- Retry attempt.
- Retry reason.
- Backoff duration.
- Dependency endpoint đã được làm sạch.
- Response class/status.
- Queue wait time.
- Processing duration.
- Circuit breaker state.
- Correlation ID.
- Resource reference.

Không ghi token, password, secret hoặc payload nhạy cảm. Cần masking và quyền truy cập phù hợp.

### 13.4. Trạng thái cuối khi timeout

Khi timeout, hãy cố gắng lưu trạng thái quan sát cuối nếu việc truy vấn an toàn:
- Job vẫn PENDING.
- Job đang PROCESSING.
- Job FAILED.
- Không tìm thấy reference.
- Dependency không truy cập được.
- Kết quả không xác định.

Không tự suy luận rằng timeout đồng nghĩa thao tác thất bại. Với side effect ngoài, cần đối soát trước khi retry hoặc cleanup.

## 14. Quy trình thiết kế test không phụ thuộc fixed wait tùy tiện

~~~mermaid
flowchart TD
    A["Xác định hành vi và dependency"] --> B["Chọn tín hiệu hoàn tất có ý nghĩa"]
    B --> C["Xác định timeout/deadline và ngân sách"]
    C --> D["Thiết kế poll hoặc event wait"]
    D --> E["Phân loại lỗi có thể retry"]
    E --> F["Kiểm soát idempotency và side effect"]
    F --> G["Thực thi, quan sát và lưu bằng chứng"]
    G --> H{"Điều kiện đạt trong deadline?"}
    H -- "Có" --> I["Assert kết quả nghiệp vụ"]
    H -- "Không" --> J["Ghi timeout, trạng thái cuối và phân loại"]
    I --> K["Cleanup và xác minh restore"]
    J --> K
~~~

### Bước 1. Xác định dependency

Liệt kê mạng, service, queue, worker, database, sandbox và tài nguyên động mà test cần.

### Bước 2. Chọn điều kiện hoàn tất

Chọn trạng thái, event, reference hoặc kết quả có ý nghĩa. Tránh dùng tín hiệu gián tiếp không chứng minh hành vi.

### Bước 3. Xác định timeout

Dùng contract, SLA, dữ liệu độ trễ và ngân sách tổng. Giữ deadline hữu hạn và đủ thời gian cleanup.

### Bước 4. Chọn cách chờ

Ưu tiên condition wait, polling hoặc event-driven synchronization. Fixed wait chỉ dùng khi có lý do cụ thể.

### Bước 5. Thiết kế retry

Xác định lỗi được retry, giới hạn, backoff, jitter, idempotency và cách đối soát.

### Bước 6. Thực thi và quan sát

Ghi số lần poll/retry, timestamp, correlation ID, response và trạng thái cuối.

### Bước 7. Kết luận

Pass/Fail chỉ khi đủ bằng chứng; Blocked hoặc Inconclusive khi dependency hoặc quan sát không cho phép kết luận đúng.

### Bước 8. Cleanup

Dọn đúng tài nguyên thuộc test run, kiểm tra side effect và xác nhận môi trường không bị nhiễm.

## 15. Ví dụ xuyên suốt: chờ email xác nhận đơn hàng

### 15.1. Mục tiêu

Xác minh rằng sau khi đơn được tạo thành công, email xác nhận được ghi nhận trong email sandbox cho đúng người nhận và đúng order reference.

### 15.2. Cách làm không ổn định

~~~text
place_order()
sleep(10000)
assert mailbox.has_email()
~~~

Vấn đề:
- Có thể đọc email cũ.
- Không biết email thuộc đơn nào.
- Chờ đủ 10 giây vẫn không chứng minh đúng email.
- Nếu email đến sớm, test lãng phí thời gian.
- Nếu worker lỗi, report không cho biết nguyên nhân.

### 15.3. Thiết kế tốt hơn

Setup:
- Dùng customer test và recipient riêng.
- Tạo correlation ID và order ID.
- Xác minh email sandbox endpoint.
- Xác định timeout theo hợp đồng test.
- Làm sạch hoặc lọc thư theo test run.

Execute:
1. Gửi yêu cầu đặt hàng.
2. Xác nhận API trả order reference.
3. Poll mailbox sandbox theo recipient và correlation/order reference.
4. Khi email xuất hiện, kiểm tra subject, template version và dữ liệu quan trọng.
5. Nếu worker hoặc provider trả lỗi terminal, dừng và ghi trạng thái.

Pseudocode:

~~~text
order = place_order(request)
deadline = monotonic_now() + email_delivery_budget

while monotonic_now() < deadline:
    message = mailbox.find(
        recipient = test_recipient,
        correlation_id = order.correlation_id
    )

    if message exists:
        assert message.order_id == order.id
        assert message.template == "ORDER_CONFIRMATION"
        return pass

    sleep(min(poll_interval, remaining(deadline)))

fail_with_diagnostics(
    order_id = order.id,
    correlation_id = order.correlation_id,
    mailbox_observation = last_observation
)
~~~

### 15.4. Những điều vẫn cần xác minh

- Email được gửi một lần theo hợp đồng hay có thể giao lặp?
- Provider sandbox có độ trễ và quota nào?
- Worker có retry không?
- Email có thể bị đưa vào dead-letter queue không?
- Test có cleanup mailbox riêng không?
- Khi timeout, email có thể đến muộn sau khi test kết thúc không?

Nếu email đến muộn, test run cũ có thể để lại dữ liệu. Cần namespace và cleanup theo correlation ID để test tiếp theo không đọc nhầm.

## 16. Ví dụ: kiểm tra timeout và retry khi gọi dịch vụ ngoài

### 16.1. Hợp đồng giả định

Một ứng dụng gọi inventory service để giữ hàng:
- Lỗi kết nối tạm thời có thể được retry tối đa theo cấu hình.
- Validation error không được retry.
- Mỗi reservation có một request ID duy nhất.
- Retry cùng request ID không tạo reservation trùng.
- Nếu không xác định kết quả sau timeout, hệ thống có trạng thái cần đối soát.

### 16.2. Các trường hợp cần kiểm tra

| Case | Tình huống | Kỳ vọng |
| --- | --- | --- |
| INV-01 | Phản hồi thành công ngay | Một reservation được tạo |
| INV-02 | Lần đầu connection reset, lần sau thành công | Retry theo chính sách; một reservation logic |
| INV-03 | Validation error | Không retry |
| INV-04 | Dependency liên tục timeout | Dừng theo giới hạn; trạng thái rõ |
| INV-05 | Request đã xử lý nhưng response bị mất | Retry cùng key không tạo reservation trùng |
| INV-06 | Dependency phục hồi sau circuit open | Probe theo chính sách và phục hồi |

### 16.3. Bằng chứng cần thu

- Request ID/idempotency key.
- Retry attempt và reason.
- Thời gian mỗi attempt.
- Response/error class.
- Reservation reference.
- Trạng thái cuối.
- Số side effect nghiệp vụ.
- Circuit breaker state nếu có.

Không chỉ kiểm tra số lần gọi HTTP. Cần kiểm tra kết quả nghiệp vụ để phát hiện duplicate hoặc reservation bị bỏ quên.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng sleep cố định cho mọi thao tác | Chậm hoặc flaky | Chờ theo điều kiện và deadline |
| Tăng timeout mỗi khi test Fail | Che nguyên nhân và kéo dài suite | Thu thập latency và chẩn đoán |
| Poll một tín hiệu không liên quan | Test tiếp tục dù hành vi chưa hoàn tất | Chọn trạng thái/event thuộc contract |
| Poll không có deadline | Test treo vô hạn | Dùng timeout tổng hữu hạn |
| Mỗi poll có timeout đầy đủ | Tổng thời gian vượt ngân sách | Dùng deadline chung và remaining time |
| Retry mọi lỗi | Tăng tải, che lỗi cố định | Allowlist lỗi retryable |
| Retry side effect với key mới | Tạo giao dịch hoặc tài nguyên trùng | Dùng idempotency và đối soát |
| Retry test harness tự động | Che flaky hoặc tạo dữ liệu trùng | Lưu từng lần chạy và giới hạn retry |
| Dùng chung mailbox/queue | Đọc nhầm dữ liệu test khác | Namespace và correlation ID |
| Không phân biệt 202 với hoàn tất | Kết luận sớm | Chờ trạng thái terminal |
| Không xử lý eventual consistency | Báo Fail quá sớm | Xác định cửa sổ hội tụ theo contract |
| Sleep cố định cho async worker | Phụ thuộc tải và môi trường | Await, poll hoặc synchronization point |
| Không lưu trạng thái cuối khi timeout | Khó phân loại nguyên nhân | Ghi last observation và trace |
| Cleanup trước khi đối soát side effect | Mất dấu giao dịch hoặc job | Đối soát trước, cleanup theo quy trình |
| Gây fault trên môi trường dùng chung | Ảnh hưởng ngoài phạm vi | Fault injection có kiểm soát và phê duyệt |

## 18. Bài thực hành: thiết kế test cho báo cáo chạy nền

### Bối cảnh

Một ứng dụng cho phép người dùng yêu cầu xuất báo cáo lớn. API trả về job ID ngay sau khi tiếp nhận. Worker đọc dữ liệu, tạo file CSV trong object storage và cập nhật job status. Người dùng có thể tải file khi trạng thái COMPLETED.

Trong môi trường CI:
- Worker có thể khởi động chậm.
- Storage sandbox đôi khi trả lỗi 503 tạm thời.
- Job có thể mất vài giây đến vài chục giây.
- API truy vấn job đọc từ replica có độ trễ.
- Test suite chạy nhiều job song song.

### Nhiệm vụ

1. Xác định tín hiệu nào chứng minh job đã hoàn tất.
2. Thiết kế polling có deadline cho trạng thái job.
3. Phân biệt trạng thái PROCESSING, COMPLETED và FAILED.
4. Xác định timeout tổng và ngân sách cho từng bước.
5. Nêu lỗi storage nào có thể retry và điều kiện dừng.
6. Xác định cách bảo đảm retry không tạo file hoặc job trùng.
7. Thiết kế namespace cho job, file và correlation ID.
8. Nêu bằng chứng cần lưu nếu hết deadline.
9. Xác định cleanup cho file và job sau test.
10. Giải thích vì sao chờ cố định 15 giây không đủ để chứng minh báo cáo đã sẵn sàng.

### Gợi ý phân tích

**1. Tín hiệu hoàn tất**

Job status là COMPLETED và output reference tồn tại; có thể kiểm tra file metadata/size hoặc tải file và xác minh schema nếu đó là phạm vi test.

**2. Polling**

- Gửi request, nhận job ID.
- Poll status theo job ID.
- Dừng khi COMPLETED hoặc FAILED.
- Nếu hết deadline, ghi last status, poll count, timestamp và correlation ID.
- Không poll vô hạn.

**3. Timeout**

Dùng deadline tổng; dành ngân sách cho setup, worker processing, storage verification và cleanup. Các giá trị cụ thể cần dựa trên contract và CI environment.

**4. Retry storage**

Retry lỗi tạm thời theo contract, giới hạn số lần và backoff. Không retry validation/auth errors. Tôn trọng Retry-After nếu provider yêu cầu.

**5. Chống trùng**

Dùng job request ID/idempotency key; output path có namespace theo test run; kiểm tra một job logic và một output reference theo contract.

**6. Cô lập song song**

Dùng test run ID, job ID và prefix storage riêng; không đọc file theo tên chung; cleanup chỉ prefix do test sở hữu.

**7. Bằng chứng timeout**

Build ID, job ID, correlation ID, trạng thái cuối, số lần poll, thời gian mỗi lần, storage response, worker log/trace và dependency status đã làm sạch.

**8. Cleanup**

Đối soát job trước khi xóa; dừng hoặc chờ worker; xóa output test; dọn job/metadata và xác minh không còn tài nguyên thuộc run.

**9. Vì sao fixed wait không đủ?**

Sau 15 giây job có thể đã xong từ giây thứ hai, vẫn chạy ở giây thứ mười lăm hoặc đã FAILED ở giây thứ ba. Sleep không phân biệt ba trạng thái và không cung cấp bằng chứng hoàn tất.

## 19. Tự kiểm tra kiến thức

**Câu 1.** Vì sao fixed wait dễ tạo flaky test?

**Đáp án:** Vì thời gian hoàn thành thay đổi theo tải, mạng và dependency; một khoảng chờ cố định có thể quá ngắn hoặc lãng phí khi thao tác đã xong sớm.

**Câu 2.** Condition-based wait khác fixed wait thế nào?

**Đáp án:** Condition-based wait kiểm tra một tín hiệu có ý nghĩa và kết thúc khi điều kiện đạt hoặc deadline hết; fixed wait chỉ dừng một khoảng thời gian rồi tiếp tục.

**Câu 3.** Vì sao polling cần deadline?

**Đáp án:** Để test không treo vô hạn, giới hạn ngân sách thời gian và tạo kết quả timeout có thể chẩn đoán.

**Câu 4.** Timeout có chứng minh thao tác thất bại không?

**Đáp án:** Không. Request có thể đã được xử lý nhưng response bị mất hoặc kết quả chưa đồng bộ. Cần truy vấn/đối soát trạng thái trước khi retry thao tác có side effect.

**Câu 5.** Exponential backoff và jitter có mục đích gì?

**Đáp án:** Backoff tăng khoảng chờ giữa các lần retry; jitter phân tán thời điểm retry để tránh nhiều client tạo tải đồng thời.

**Câu 6.** Khi nào không nên retry?

**Đáp án:** Với lỗi cố định như validation/authorization, hoặc thao tác có side effect chưa rõ trạng thái mà không có idempotency hay quy trình đối soát.

**Câu 7.** API trả 202 có nghĩa job đã hoàn tất không?

**Đáp án:** Không nhất thiết. 202 thường biểu thị đã tiếp nhận; cần truy vấn trạng thái hoặc chờ completion signal theo hợp đồng.

**Câu 8.** Vì sao correlation ID hữu ích?

**Đáp án:** Nó liên kết request, event, worker, callback, log và trace của cùng một luồng, giúp điều tra timeout và retry.

**Câu 9.** Retry test harness có thể gây rủi ro gì?

**Đáp án:** Có thể che flaky behavior, nhân đôi side effect hoặc làm mất lịch sử Fail ban đầu nếu chỉ giữ kết quả cuối.

**Câu 10.** Khi nào fixed wait có thể chấp nhận?

**Đáp án:** Khi khoảng chờ là một phần rõ ràng của yêu cầu hoặc phép thử thời gian, không có tín hiệu tốt hơn và phạm vi được kiểm soát. Nó không nên thay thế việc xác minh điều kiện hoàn tất khi có thể quan sát.

## 20. Tổng kết

Mạng và tài nguyên ngoài làm test chịu ảnh hưởng của độ trễ, trạng thái, tải, quota, vòng đời và tính bất đồng bộ. Để test ổn định:

- Fixed wait chỉ chờ thời gian; nó không chứng minh điều kiện đã xảy ra. Chờ quá ngắn gây flaky, chờ quá dài làm suite chậm.
- Condition-based wait/polling kiểm tra tín hiệu có ý nghĩa và kết thúc khi điều kiện đạt hoặc deadline hết.
- Timeout cần được phân biệt theo connect, response, operation và toàn test; dùng deadline tổng để tránh cộng dồn thời gian chờ.
- Polling cần interval hợp lý, điều kiện terminal và last observation để chẩn đoán.
- Retry chỉ áp dụng cho lỗi được xác định là tạm thời, có giới hạn, backoff và jitter khi phù hợp.
- Thao tác có side effect cần idempotency key hoặc đối soát trước khi retry; timeout không đồng nghĩa thao tác chưa xảy ra.
- Với queue, worker, callback và eventual consistency, hãy chờ trạng thái hoặc sự kiện theo hợp đồng thay vì sleep tùy tiện.
- Sandbox, mock, fake và integration environment cần được chọn theo cấp độ kiểm thử và rủi ro.
- Fault injection phải có phạm vi, thời gian và phương án phục hồi rõ.
- Correlation ID, timestamp, log, metric và trace giúp phân biệt lỗi sản phẩm, dependency, mạng và test harness.
- Khi test flaky, điều tra nguyên nhân và giữ lịch sử từng lần chạy; không dùng retry để che vấn đề.
- Cleanup cần xử lý tài nguyên theo owner/test run và xác minh trạng thái sau cùng.

**Nguyên tắc thực hành:** hãy chờ một điều kiện có thể quan sát, giới hạn thời gian bằng deadline, retry chỉ khi an toàn và lưu trạng thái cuối khi không đạt. Test đáng tin cậy phải biết nó đang chờ điều gì, vì sao dừng và bằng chứng nào hỗ trợ kết luận.
