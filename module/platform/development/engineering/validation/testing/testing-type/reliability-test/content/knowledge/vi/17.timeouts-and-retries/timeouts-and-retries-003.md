# Deadline propagation và ngân sách thời gian còn lại

Trong hệ thống phân tán, một request thường đi qua gateway, nhiều dịch vụ, database, cache hoặc message broker trước khi trả kết quả cho caller. Mỗi bước đều tiêu tốn thời gian. Nếu từng dịch vụ tự đặt timeout độc lập mà không biết thời gian còn lại của request tổng thể, chuỗi xử lý có thể tiếp tục chạy sau khi caller đã hết kiên nhẫn, hoặc một dependency có thể được cấp nhiều thời gian hơn phần ngân sách còn lại. Worker, connection và queue tiếp tục bị chiếm dụng dù kết quả không còn hữu ích.

Deadline propagation giải quyết vấn đề này bằng cách truyền giới hạn thời gian hoàn tất từ caller xuống các bước phụ thuộc. Mỗi thành phần tính ngân sách còn lại, áp dụng giới hạn riêng và dừng công việc khi không còn đủ thời gian. Mục tiêu là làm cho timeout nhất quán xuyên suốt call chain, giảm công việc vô ích, ngăn retry khuếch đại tải và bảo vệ SLI/SLO khi một dependency chậm hoặc không phản hồi.

Bài học này trình bày deadline, timeout và remaining budget; cách truyền deadline qua HTTP/RPC và các tầng xử lý; cách phân bổ thời gian cho queue, dependency, retry và cleanup; cùng các kịch bản fault injection để xác minh hành vi. Nội dung thuộc module kiểm thử độ tin cậy, tập trung vào lỗi phụ thuộc, quá tải, khả năng phục hồi và bằng chứng theo RTO/RPO.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt deadline tuyệt đối, timeout tương đối và thời gian xử lý thực tế.
- Tính ngân sách thời gian còn lại và giới hạn timeout của từng dependency.
- Truyền deadline qua gateway, service-to-service, database, queue và worker.
- Xử lý clock skew, monotonic clock, cancellation và request đã hết hạn.
- Phân bổ thời gian cho nhiều lời gọi tuần tự hoặc song song.
- Kết hợp deadline với retry budget, backoff, circuit breaker và graceful degradation.
- Thiết kế fault injection để chứng minh request kết thúc đúng hạn và không tạo tác động dữ liệu trùng.
- Đo SLI/SLO, timeout propagation và bằng chứng phục hồi khi dependency chậm hoặc mất kết nối.

## 1. Deadline, timeout và ngân sách thời gian

Ba khái niệm liên quan nhưng không giống nhau.

**Deadline** là thời điểm muộn nhất mà một thao tác còn có giá trị hoàn tất. Ví dụ, caller gửi request lúc 10:00:00 và yêu cầu kết quả trước 10:00:02; deadline của request là 10:00:02.

**Timeout** là khoảng thời gian tối đa một thao tác được phép chờ. Một lời gọi HTTP có thể có connect timeout 200 ms và response timeout 700 ms. Timeout của một thao tác con thường phải nhỏ hơn hoặc bằng thời gian còn lại của request cha.

**Remaining budget** là thời gian còn lại trước deadline tại thời điểm hiện tại. Nếu request có deadline 10:00:02 và service nhận request lúc 10:00:00.8, ngân sách còn lại xấp xỉ 1.2 giây, sau khi tính đến sai số đồng hồ và overhead.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Deadline | Phải hoàn tất muộn nhất khi nào? | Trước thời điểm T |
| Timeout | Một thao tác được chờ tối đa bao lâu? | Chờ connect tối đa 200 ms |
| Remaining budget | Hiện còn bao nhiêu thời gian? | Còn 1.2 giây trước deadline |
| Processing time | Thực tế đã tiêu tốn bao lâu? | Service xử lý 80 ms |

Không nên nhầm deadline với một timeout cố định được đặt lại ở mỗi tầng. Nếu gateway cho request 2 giây, service A lại bắt đầu một timeout 2 giây mới và service B tiếp tục làm như vậy, tổng thời gian có thể vượt xa 2 giây. Deadline propagation giữ một giới hạn chung xuyên suốt call chain.

### 1.1. Ví dụ ngân sách qua nhiều tầng

Giả sử client cho phép request hoàn tất trong 1.5 giây. Request đi qua gateway, Order Service và Inventory Service:

```text
Client deadline: 1500 ms
       |
       v
Gateway:       80 ms
       |
       v
Order Service: 170 ms
       |
       v
Inventory:     tối đa theo budget còn lại
```

Sau gateway và phần xử lý của Order Service, Inventory không còn 1.5 giây. Nó chỉ được dùng phần ngân sách còn lại sau khi trừ thời gian đã tiêu tốn, overhead mạng và thời gian cần để Order Service hoàn tất response. Nếu Inventory không thể trả kết quả trong khoảng đó, lời gọi cần kết thúc sớm để Order Service xử lý timeout hoặc fallback.

### 1.2. Deadline của request và deadline nghiệp vụ

Không phải mọi công việc đều có cùng thời hạn. Một request tìm kiếm có thể cần trả kết quả trong vài trăm mili giây; một workflow tạo báo cáo có thể chạy vài phút; một quy trình xử lý đơn hàng bất đồng bộ có thể có hạn hoàn tất nghiệp vụ dài hơn nhiều.

Phân biệt:

- **Request deadline:** thời điểm caller ngừng chờ response đồng bộ.
- **Operation deadline:** giới hạn thời gian của một thao tác nghiệp vụ lớn hơn, có thể gồm nhiều request hoặc job.
- **Queue/message expiry:** thời điểm một message không còn nên được xử lý vì đã quá hạn.
- **Business due time:** thời điểm nghiệp vụ phải hoàn thành theo cam kết với người dùng hoặc hệ thống khác.

Khi request đồng bộ chỉ có nhiệm vụ ghi nhận công việc vào queue, request deadline có thể ngắn nhưng operation deadline dài hơn. Khi đó cần lưu deadline nghiệp vụ trong metadata của job; không được giữ worker hoặc HTTP connection mở suốt thời gian xử lý bất đồng bộ.

## 2. Tính ngân sách thời gian còn lại

Tại mỗi tầng, tính thời gian còn lại từ deadline đã truyền và thời điểm hiện tại. Timeout của lời gọi con nên là giá trị nhỏ hơn giữa remaining budget và giới hạn cục bộ đã cấu hình, sau khi trừ phần dự phòng cho xử lý sau lời gọi.

Một công thức khái niệm:

\[
R = D - N - M
\]

Trong đó:

- \(D\) là deadline được biểu diễn trong cùng miền thời gian với phép tính hiện tại.
- \(N\) là thời điểm hiện tại.
- \(M\) là margin dành cho sai số đồng hồ, network và cleanup nếu các yếu tố đó chưa được tính ở nơi khác.
- \(R\) là remaining budget có thể sử dụng.

Timeout cho dependency có thể được tính:

\[
T_{dep} = \min(T_{local\_max}, R - T_{post})
\]

Trong đó \(T_{local\_max}\) là giới hạn riêng của dependency và \(T_{post}\) là thời gian dự phòng để service cha xử lý kết quả, ghi log cần thiết và trả response. Nếu \(R - T_{post} \leq 0\), không nên bắt đầu lời gọi mới.

Các công thức là mô hình tư duy; triển khai cần tuân theo semantics của framework và giao thức đang dùng. Đặc biệt, cần tránh trừ cùng một khoản margin nhiều lần ở các tầng khiến ngân sách bị hao hụt không cần thiết.

### 2.1. Dùng monotonic clock trong một tiến trình

Khi đo thời gian đã trôi qua trong cùng tiến trình, nên dùng monotonic clock. Wall clock có thể nhảy do đồng bộ NTP, thay đổi thời gian hệ thống hoặc điều chỉnh thủ công. Nếu dùng wall clock để đo duration, phép tính có thể âm hoặc tăng đột ngột khi đồng hồ thay đổi.

Một cách triển khai thường gặp là:

1. Khi nhận request, đọc deadline từ metadata giao thức.
2. Chuyển thời điểm còn lại thành một duration.
3. Tạo local monotonic deadline bằng `monotonic_now + remaining_duration`.
4. Trước mỗi lời gọi con, tính lại `local_deadline - monotonic_now`.
5. Không cộng lại thời gian đã mất hoặc khởi tạo một timeout đầy đủ mới.

Ví dụ giả mã:

```text
on_request(incoming_deadline):
    remaining = incoming_deadline - wall_clock_now()
    if remaining <= safety_margin:
        reject_as_expired()

    local_deadline = monotonic_now() + remaining

call_dependency(local_deadline):
    remaining = local_deadline - monotonic_now()
    usable = min(dependency_timeout_cap, remaining - response_margin)
    if usable <= 0:
        return deadline_exceeded

    return dependency.call(timeout=usable)
```

Nếu giao thức truyền deadline tuyệt đối qua nhiều máy, các máy cần đồng bộ đồng hồ trong giới hạn được chấp nhận. Một số giao thức hoặc thư viện chuyển deadline thành timeout tương đối để giảm phụ thuộc vào đồng hồ giữa các máy. Dù dùng cách nào, cần hiểu rõ framework có tính thời gian truyền mạng hay không và có tự điều chỉnh deadline khi request đi qua proxy hay không.

### 2.2. Clock skew và sai số đồng hồ

Nếu service A và B có đồng hồ lệch nhau, B có thể tính remaining budget quá lớn hoặc âm. Với deadline tuyệt đối, sai số đồng hồ cần được tính vào margin hoặc được giảm bằng cơ chế truyền timeout tương đối có semantics rõ ràng.

Kiểm thử cần tạo hoặc mô phỏng clock skew trong môi trường an toàn, đồng thời xác minh:

- Request không được xử lý vượt thời hạn chỉ vì đồng hồ một node chậm.
- Deadline đã hết không bị biến thành ngân sách dương khi qua proxy.
- Log timestamp vẫn có thể dùng để điều tra dù wall clock có sai số.
- Phép đo duration dùng monotonic clock.

Không nên cộng thêm một khoảng thời gian tùy ý lớn để “bù” clock skew. Margin cần dựa trên giới hạn đồng bộ đồng hồ, đặc tính mạng và yêu cầu nghiệp vụ.

## 3. Truyền deadline qua các tầng

Deadline chỉ có tác dụng nếu được truyền xuyên suốt những thành phần tham gia xử lý. Mỗi tầng cần đọc, xác thực, giảm ngân sách và chuyển tiếp deadline cho tầng tiếp theo.

### 3.1. Client và API gateway

Client nên đặt deadline dựa trên trải nghiệm và hợp đồng API. Gateway cần:

- Áp dụng giới hạn tối đa do dịch vụ quy định, tránh client gửi deadline quá dài để giữ tài nguyên.
- Giữ lại deadline gốc hoặc duration tương đương trong context của request.
- Tính thời gian đã tiêu tốn tại gateway trước khi gọi upstream.
- Kết thúc request khi deadline hết và hủy công việc phía sau nếu có thể.
- Trả mã lỗi nhất quán, ví dụ deadline exceeded hoặc gateway timeout theo hợp đồng.

Không tin trực tiếp giá trị deadline do client cung cấp nếu client có thể tùy ý đặt thời hạn quá dài. Gateway có thể áp dụng `effective_deadline = min(client_deadline, gateway_max_deadline)`.

### 3.2. Service-to-service qua RPC

Với gRPC, deadline có thể được gắn vào call context và được framework truyền tiếp nếu ứng dụng sử dụng context đó. Với HTTP, có thể dùng timeout header hoặc metadata nội bộ theo quy ước của hệ thống. Không có một header phổ quát được mọi proxy và framework hiểu giống nhau; cần định nghĩa hợp đồng rõ và kiểm thử qua toàn bộ gateway/service mesh.

Quy tắc quan trọng:

- Chuyển tiếp context/deadline gốc thay vì tạo context mới không giới hạn.
- Không ghi đè deadline ngắn hơn bằng timeout cục bộ dài hơn.
- Mỗi lời gọi con dùng phần remaining budget hiện tại.
- Khi request cha bị hủy hoặc hết hạn, hủy lời gọi con và giải phóng tài nguyên.
- Không chuyển metadata deadline không đáng tin từ một nguồn ngoài ranh giới bảo mật.

### 3.3. Database và cache

Driver database thường có timeout riêng cho connect, query, lock wait và transaction. Những timeout này phải nằm trong ngân sách request. Nếu deadline còn 300 ms, không nên để query tiếp tục chạy 5 giây chỉ vì query timeout mặc định là 5 giây.

Kiểm tra riêng:

- Thời gian lấy connection từ pool.
- Thời gian thiết lập kết nối mới.
- Lock wait và thời gian thực thi query.
- Thời gian commit/rollback.
- Hủy query khi caller hết hạn và khả năng giải phóng connection.

Cache cũng có thể chậm do network, queue nội bộ hoặc failover. Không coi cache là luôn nhanh và không giới hạn timeout chỉ vì thao tác thường có latency thấp.

### 3.4. Queue và worker bất đồng bộ

Deadline của request HTTP không nên biến mất khi công việc được đưa vào queue. Nếu công việc có hạn nghiệp vụ, lưu deadline hoặc `expires_at` trong message envelope. Worker kiểm tra thời gian còn lại trước khi bắt đầu và trước các bước tốn kém.

Một message đã quá hạn có thể:

- Bị loại bỏ nếu kết quả không còn giá trị và chính sách cho phép.
- Chuyển sang dead-letter hoặc hàng đợi xử lý thủ công để điều tra.
- Được xử lý ở chế độ rút gọn nếu nghiệp vụ có fallback an toàn.

Không dùng deadline của request tạo message làm hạn xử lý nếu operation có SLA riêng dài hơn. Hãy tách request acceptance deadline khỏi business operation deadline và ghi rõ semantics trong schema message.

### 3.5. Tác vụ nền và workflow nhiều bước

Workflow dài có thể gồm nhiều bước chạy qua nhiều phút hoặc giờ. Một deadline đơn lẻ không nhất thiết phù hợp cho toàn bộ workflow. Dùng deadline nghiệp vụ cấp workflow và ngân sách riêng cho từng step, có checkpoint và chính sách retry. Mỗi step cần kiểm tra workflow còn hợp lệ trước khi thực hiện side effect.

Nếu workflow đã quá hạn, hệ thống cần xác định có dừng, bù, hoàn tác hay tiếp tục ở chế độ ngoại lệ. Không tự động bỏ qua bước chỉ vì hết thời gian nếu việc bỏ qua làm vi phạm bất biến dữ liệu.

## 4. Phân bổ ngân sách cho lời gọi tuần tự và song song

### 4.1. Lời gọi tuần tự

Với các lời gọi tuần tự, thời gian từng bước cộng dồn. Nếu request có ngân sách 1.2 giây, bước A dùng 300 ms, bước B dùng 400 ms và cần 100 ms để hoàn tất response, bước C chỉ còn tối đa 400 ms.

```text
Tổng budget: 1200 ms
|--- A: 300 ms ---|--- B: 400 ms ---|--- C: <= 400 ms ---|-- response: 100 ms --|
```

Không cấp trước cho mọi bước một timeout bằng tổng deadline. Hãy tính lại sau mỗi bước. Nếu bước trước tiêu tốn nhiều hơn dự kiến, bước sau tự động nhận ngân sách nhỏ hơn.

### 4.2. Lời gọi song song

Với các lời gọi song song, request thường phải chờ kết quả của nhánh chậm nhất hoặc một điều kiện quorum. Mỗi nhánh có thể dùng cùng deadline tổng, nhưng cần tránh để một nhánh chậm giữ tài nguyên sau khi kết quả tổng thể đã được quyết định.

Ví dụ, một API gọi ba replica đọc dữ liệu và chỉ cần hai kết quả hợp lệ. Khi đủ quorum, hủy các lời gọi còn lại nếu không còn cần thiết. Nếu tất cả nhánh đều bắt buộc, deadline tổng phải tính theo nhánh có thể chậm nhất và thời gian tổng hợp kết quả.

### 4.3. Fan-out và ngân sách tải

Fan-out làm tăng số lời gọi con. Một request có thể tạo 20 lời gọi song song; nếu retry mỗi nhánh hai lần, tải lên dependency có thể tăng nhiều lần. Deadline ngắn không tự động ngăn fan-out quá lớn.

Kết hợp deadline với:

- Giới hạn concurrency và số nhánh.
- Bulkhead để một dependency không chiếm hết thread/connection.
- Retry budget tổng cho request hoặc service.
- Quorum hoặc partial result nếu nghiệp vụ cho phép.
- Cancellation cho nhánh không còn cần thiết.

## 5. Kết hợp deadline với timeout, retry và backoff

### 5.1. Timeout theo từng pha

Một lời gọi mạng có thể có connect timeout, TLS handshake timeout, write timeout, read/response timeout và tổng call deadline. Tổng thời gian phải nằm trong ngân sách còn lại. Không chỉ cấu hình read timeout rồi bỏ qua thời gian chờ connection pool hoặc handshake.

Ví dụ, nếu còn 500 ms:

- Dành tối đa 100 ms cho lấy connection/kết nối.
- Dành tối đa 300 ms cho request/response.
- Giữ 100 ms cho xử lý kết quả và trả response.

Các con số chỉ minh họa cách phân bổ; hệ thống thực tế phải dựa trên baseline, latency distribution và SLO. Nếu connect phase dùng hết 100 ms, response phase chỉ dùng phần còn lại chứ không được tự khởi động lại toàn bộ ngân sách 300 ms cộng thêm.

### 5.2. Retry phải nằm trong deadline tổng

Retry chỉ có ích nếu còn đủ thời gian để một lần thử mới có cơ hội hoàn tất. Trước khi retry, kiểm tra:

1. Lỗi có khả năng tạm thời và được phép retry không?
2. Thao tác có idempotent hoặc có idempotency key không?
3. Remaining budget có đủ cho backoff, một lần thử và thời gian hoàn tất không?
4. Retry budget của request/service còn không?
5. Dependency có đang quá tải hoặc breaker đang mở không?

Nếu không đủ thời gian, trả kết quả timeout hoặc chuyển công việc sang quy trình bất đồng bộ có hạn nghiệp vụ riêng. Không retry chỉ vì số lần thử tối đa chưa đạt.

### 5.3. Backoff và jitter

Backoff tăng dần giảm tốc độ retry khi dependency lỗi kéo dài. Jitter phân tán thời điểm retry để tránh nhiều client cùng thử lại ở một thời điểm. Tuy nhiên, thời gian chờ backoff cũng tiêu thụ deadline.

Trước khi lên lịch retry, kiểm tra:

\[
R_{now} > T_{backoff} + T_{attempt} + T_{response\_margin}
\]

Nếu điều kiện không thỏa, không nên bắt đầu retry. `T_attempt` nên là timeout bị giới hạn bởi remaining budget và local cap.

### 5.4. Retry ở nhiều tầng

Nếu client, gateway, service và SDK đều tự retry, số lần gọi có thể nhân lên. Ví dụ, ba tầng mỗi tầng thử tối đa ba lần có thể tạo ra nhiều hơn ba request tới provider cho một thao tác ban đầu.

Chọn một tầng sở hữu chính sách retry cho từng loại lỗi, hoặc định nghĩa retry budget tổng được truyền qua context. Các tầng khác nên tôn trọng deadline và không tự khởi động retry ngoài ngân sách. Đo số lần gọi thực tế tại provider, không chỉ đếm số lần retry được ghi ở caller.

### 5.5. Circuit breaker và load shedding

Deadline giúp request không chờ vô hạn; circuit breaker giúp ngừng gọi dependency đang lỗi; load shedding giúp từ chối sớm công việc không còn khả năng hoàn tất trong ngân sách. Ba cơ chế bổ sung cho nhau.

Khi dependency có slow-call rate cao, breaker có thể mở trước khi mọi request timeout. Khi remaining budget quá thấp, service có thể fast-fail thay vì bắt đầu một lời gọi chắc chắn không kịp hoàn tất. Điều này bảo vệ connection pool và thread cho request còn khả năng thành công.

## 6. Cancellation và công việc sau khi deadline hết

Hết deadline ở caller không có nghĩa mọi công việc ở downstream tự dừng. Hệ thống cần cơ chế cancellation xuyên suốt và cách xử lý side effect đã bắt đầu.

### 6.1. Truyền cancellation

Khi request cha bị hủy hoặc deadline hết:

- Hủy lời gọi RPC/HTTP đang chờ nếu client library hỗ trợ.
- Hủy query hoặc statement nếu driver hỗ trợ và việc hủy an toàn.
- Dừng xử lý CPU-bound tại checkpoint có thể kiểm tra.
- Không nhận thêm công việc mới cho request đã hết hạn.
- Giải phóng connection, thread, semaphore và tài nguyên tạm.
- Ghi nhận cancellation reason để phân biệt client disconnect, deadline exceeded và lỗi dependency.

Cancellation là tín hiệu hợp tác. Một tác vụ CPU-bound hoặc thư viện không hỗ trợ hủy có thể tiếp tục chạy; cần giới hạn tài nguyên và kiểm tra cancellation định kỳ.

### 6.2. Side effect và kết quả chưa rõ

Nếu caller timeout trong khi provider đang ghi dữ liệu, thao tác có thể đã commit dù response chưa đến. Không được giả định cancellation đã rollback giao dịch ở hệ thống từ xa.

Với thao tác ghi:

- Dùng idempotency key hoặc operation ID ổn định.
- Truy vấn trạng thái theo correlation ID trước khi gửi lại.
- Đối soát giao dịch đã commit, đang xử lý và chưa rõ kết quả.
- Dùng transaction boundary và outbox phù hợp nếu phát sự kiện sau commit.
- Không đánh dấu thất bại nghiệp vụ nếu kết quả thực tế vẫn chưa xác định.

Ví dụ, request giữ hàng hết deadline sau khi Inventory Service đã tạo reservation nhưng response bị mất. Retry không có idempotency có thể tạo hai reservation. Consumer cần truy vấn hoặc gửi lại cùng khóa idempotency để nhận lại kết quả cũ.

### 6.3. Cleanup cũng cần ngân sách

Sau khi một thao tác con timeout, service có thể cần hủy query, đóng stream, trả connection về pool hoặc ghi trạng thái lỗi. Dành một khoảng cleanup hữu hạn. Cleanup không nên kéo dài vô hạn và không nên vượt qua deadline nghiệp vụ mà không có lý do được định nghĩa.

Nếu việc ghi audit hoặc reconciliation cần tiếp tục sau request, đưa nó vào một công việc bền vững riêng thay vì giữ request mở. Phân biệt công việc bắt buộc trước response với công việc hậu xử lý có thể chạy bất đồng bộ.

## 7. Deadline trong message queue và hệ thống bất đồng bộ

Queue tạo thêm thời gian chờ trước khi worker bắt đầu xử lý. Nếu chỉ tính execution timeout, một message có thể được xử lý khi đã quá cũ.

### 7.1. Ghi deadline vào message envelope

Message có thể chứa:

```json
{
  "messageId": "msg-123",
  "operationId": "op-456",
  "createdAt": "2026-12-10T10:00:00Z",
  "expiresAt": "2026-12-10T10:05:00Z",
  "traceId": "trace-789",
  "payload": {}
}
```

Ví dụ này minh họa metadata; không đưa dữ liệu nhạy cảm vào message chỉ để phục vụ deadline. `expiresAt` là hạn của operation, không nhất thiết là hạn của request đã tạo message.

### 7.2. Kiểm tra khi dequeue

Worker cần kiểm tra hạn trước khi bắt đầu và trước mỗi bước tốn kém. Nếu message đã quá hạn, áp dụng chính sách nghiệp vụ: bỏ qua, dead-letter, bù hoặc chuyển xử lý thủ công. Ghi rõ lý do và tuổi message.

Queue visibility timeout, consumer processing timeout và business deadline là các giới hạn khác nhau. Visibility timeout điều khiển khi nào message có thể được giao lại; nó không thay thế deadline nghiệp vụ. Nếu worker xử lý lâu hơn visibility timeout, message có thể bị giao cho worker khác và tạo xử lý đồng thời.

### 7.3. Retry và dead-letter

Khi worker thất bại, retry cần tôn trọng `expiresAt`. Không tiếp tục thử lại một message đã hết hạn nếu hành động không còn giá trị. Nếu cần xử lý bù sau deadline, chuyển sang workflow bù với deadline mới và trạng thái riêng.

Dead-letter queue cần lưu message ID, operation ID, số lần thử, lỗi cuối, thời điểm hết hạn và nguồn phát. Không đưa secret hoặc payload nhạy cảm vào dead-letter log nếu không cần thiết.

## 8. Kiểm thử deadline propagation

Kiểm thử phải chứng minh thời hạn được giữ xuyên suốt call chain, không bị reset, và tài nguyên được giải phóng khi hết hạn. Cần kiểm tra cả đường thành công, đường chậm, đường lỗi và kết quả chưa rõ.

### 8.1. Ma trận kịch bản

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh |
|---|---|---|
| Dependency chậm | Thêm delay tăng dần ở provider thử nghiệm | Timeout con bị giới hạn bởi remaining budget |
| Nhiều tầng tuần tự | Làm chậm từng bước trong call chain | Tổng thời gian không vượt deadline cha ngoài sai số đã định |
| Fan-out song song | Một nhánh nhanh, một nhánh chậm hoặc treo | Nhánh không còn cần thiết được cancel; quorum xử lý đúng |
| Gateway tiêu tốn budget | Thêm delay trước khi forward | Downstream nhận ngân sách đã giảm, không nhận lại timeout đầy đủ |
| Deadline đã hết | Gửi request có deadline quá khứ | Service fast-fail và không gọi dependency |
| Clock skew | Mô phỏng lệch đồng hồ giữa các node thử nghiệm | Request không nhận thêm thời gian giả; duration dùng monotonic clock |
| Retry/backoff | Provider trả lỗi tạm thời và delay | Retry chỉ xảy ra khi còn đủ budget và retry budget |
| Retry nhiều tầng | Bật retry ở caller và SDK thử nghiệm | Số lần gọi thực tế không vượt chính sách tổng |
| Client disconnect | Đóng kết nối khi downstream đang xử lý | Cancellation truyền xuống; tài nguyên được giải phóng |
| Query chậm | Tạo query/lock wait có kiểm soát | Query bị hủy hoặc kết thúc theo timeout; connection không bị giữ vô hạn |
| Message quá hạn | Để message nằm trong queue qua `expiresAt` | Worker không chạy side effect đã hết giá trị |
| Queue visibility timeout | Làm worker lâu hơn visibility timeout | Không tạo xử lý đồng thời hoặc tác động trùng |
| Side effect đã commit | Provider commit rồi làm mất response | Caller timeout nhưng reconciliation/idempotency xác định được kết quả |
| Cleanup chậm | Giữ tài nguyên tạm sau cancellation | Cleanup hữu hạn, đo được và không gây rò rỉ tài nguyên |

### 8.2. Kịch bản ví dụ: API đặt hàng gọi ba dependency

Giả sử API đặt hàng có deadline tổng 1.2 giây. Nó kiểm tra khách hàng, giữ hàng tồn kho và tạo yêu cầu thanh toán. Mỗi lời gọi tiêu tốn thời gian khác nhau.

1. Ghi baseline p50/p95/p99 của API và từng dependency; ghi timeout hiện tại, connection pool và tỷ lệ retry.
2. Gửi request với deadline 1.2 giây qua gateway; xác minh gateway chuyển tiếp deadline hoặc remaining budget theo hợp đồng.
3. Làm chậm Customer Service 250 ms và Inventory Service 350 ms; xác minh Payment Service chỉ nhận phần ngân sách còn lại sau khi trừ thời gian đã tiêu tốn và response margin.
4. Làm Payment Service chậm vượt ngân sách còn lại; xác minh request kết thúc đúng hạn, cancellation truyền xuống và không giữ worker vô hạn.
5. Cho Inventory Service commit reservation rồi làm mất response; xác minh cùng operation ID được dùng khi truy vấn hoặc retry và không tạo reservation trùng.
6. Chạy biến thể có retry ở SDK; đo số lần gọi thực tế ở provider và xác minh tổng retry không vượt budget.
7. Đối soát order, reservation và payment sau timeout; xác minh trạng thái pending/failed chỉ được công bố khi có bằng chứng tương ứng.
8. Gỡ fault, xác minh pool, queue, breaker và latency trở lại baseline; lưu thời điểm phục hồi và kết quả.

Tiêu chí đạt: tổng thời gian request nằm trong deadline đã định (có tính sai số đo), không có lời gọi mới khi budget không đủ, cancellation giải phóng tài nguyên, retry không khuếch đại tải và dữ liệu nghiệp vụ được đối soát đúng.

### 8.3. Kiểm tra công thức budget bằng ví dụ

Giả sử request còn 420 ms. Service cần giữ 70 ms để xử lý kết quả và trả response. Dependency có local cap 500 ms. Timeout tối đa có thể cấp cho dependency là:

\[
T_{dep} = \min(500, 420 - 70) = 350\text{ ms}
\]

Nếu thời gian backoff dự kiến là 100 ms và một lần thử cần tối thiểu 300 ms, retry không phù hợp vì tổng 400 ms vượt phần ngân sách có thể dùng sau khi giữ margin. Service nên dừng retry, trả trạng thái theo hợp đồng hoặc chuyển công việc sang workflow bất đồng bộ nếu nghiệp vụ cho phép.

## 9. SLI/SLO cho deadline và timeout

Chỉ đo tỷ lệ request thành công là chưa đủ. Cần biết request có hoàn tất trong deadline, bao nhiêu request bị downstream xử lý sau khi caller đã timeout và tài nguyên có được giải phóng hay không.

Các SLI hữu ích:

- Tỷ lệ request hoàn tất trước deadline theo operation.
- Tỷ lệ deadline exceeded ở gateway, service và dependency.
- Phân bố remaining budget khi request tới từng tầng.
- Số lời gọi downstream bắt đầu khi budget không đủ hoặc đã hết.
- Tỷ lệ cancellation được xác nhận và thời gian từ cancellation đến khi tài nguyên được giải phóng.
- Số retry trung bình/tối đa trên một operation và tỷ lệ retry sau khi không còn đủ budget.
- Số query, RPC hoặc job tiếp tục chạy sau khi caller đã hết hạn.
- Queue age, số message hết hạn và thời gian xử lý message hợp lệ.
- Tỷ lệ side effect trùng hoặc giao dịch cần reconciliation sau timeout.

SLO nên được định nghĩa theo capability. Ví dụ, 99% request tra cứu phải hoàn tất trong deadline 800 ms; 99.9% thao tác ghi phải có kết quả xác định hoặc trạng thái pending được trả trong deadline API; mọi thao tác ghi không rõ kết quả phải có thể truy vấn bằng operation ID. Con số cụ thể phải lấy từ yêu cầu sản phẩm và baseline, không dùng ví dụ minh họa làm mặc định.

Không gắn deadline hoặc trace ID có cardinality cao vào metric label. Dùng histogram và phân loại theo service, operation, dependency, region hoặc phiên bản. Trace có thể chứa deadline và remaining budget để điều tra từng request.

## 10. RTO, RPO và bằng chứng phục hồi

Deadline của request thường tính bằng mili giây hoặc giây; RTO/RPO mô tả phục hồi sau sự cố ở cấp dịch vụ và dữ liệu. Hai loại thời hạn có liên quan nhưng không thay thế nhau.

**RTO** là thời gian tối đa chấp nhận để khôi phục dịch vụ về mức hoạt động đã định nghĩa. Khi dependency timeout kéo dài hoặc provider mất kết nối, đo thời gian phát hiện, mở breaker, chuyển sang dependency dự phòng, drain backlog và xác minh service hoạt động ổn định.

**RPO** là lượng dữ liệu tối đa có thể mất được chấp nhận. Với thao tác đã timeout, caller có thể không biết provider đã commit hay chưa. Cần đối chiếu operation ID, transaction log, outbox/inbox và dữ liệu authoritative để xác định trạng thái cuối. Một request timeout không được tính đơn giản là giao dịch thất bại nếu side effect đã commit.

Bằng chứng phục hồi cần lưu:

- Deadline gốc, timeout từng tầng và remaining budget tại các điểm quan trọng.
- Trace ID, operation ID, idempotency key và timestamp/monotonic duration phù hợp.
- Log timeout, cancellation, retry, breaker và số lần gọi thực tế tại provider.
- Trạng thái query, transaction, message và side effect chưa rõ.
- Kết quả reconciliation trước và sau khi dependency phục hồi.
- Thời điểm provider phục hồi, queue drain, breaker đóng lại và SLI ổn định.
- RTO/RPO thực tế so với mục tiêu và ngoại lệ được phê duyệt.

Một bài kiểm thử đạt khi request tuân thủ deadline, downstream dừng công việc không còn hữu ích, tài nguyên được giải phóng, dữ liệu có kết quả xác định hoặc trạng thái pending có thể truy vết, và dịch vụ trở lại mức hoạt động đã định nghĩa trong RTO/RPO.

## 11. Lỗi thiết kế thường gặp

- **Đặt lại timeout đầy đủ ở mỗi tầng:** tổng thời gian vượt deadline ban đầu.
- **Chỉ truyền timeout mà không truyền context:** proxy hoặc service trung gian không biết ngân sách đã tiêu tốn.
- **Dùng wall clock để đo duration:** clock adjustment làm remaining budget sai.
- **Không tính thời gian queue/pool/handshake:** timeout chỉ áp dụng cho phần thực thi query hoặc response.
- **Retry khi không đủ thời gian:** request tạo thêm tải nhưng không thể hoàn tất trước deadline.
- **Retry nhiều tầng không có budget chung:** số lần gọi tăng theo cấp số nhân.
- **Không truyền cancellation:** caller đã timeout nhưng downstream vẫn chiếm thread, connection và CPU.
- **Coi timeout là rollback:** side effect có thể đã commit dù response bị mất.
- **Dùng request deadline cho workflow dài:** công việc bất đồng bộ bị hết hạn sai hoặc bị giữ tài nguyên quá lâu.
- **Không phân biệt deadline và visibility timeout:** message có thể được giao lại trong khi worker cũ vẫn chạy.
- **Không đo remaining budget:** chỉ thấy request timeout cuối cùng, khó xác định tầng nào tiêu tốn thời gian.

## 12. Quy trình thực hành tổng hợp

Trước khi triển khai deadline propagation:

1. Vẽ call chain, queue và các dependency; xác định deadline của request và deadline nghiệp vụ.
2. Đo baseline latency theo từng tầng, queue wait, pool wait, handshake và processing time.
3. Xác định timeout cap, response margin, retry budget và điều kiện không bắt đầu lời gọi mới.
4. Chọn cơ chế truyền deadline phù hợp giao thức; kiểm tra semantics qua gateway, proxy và service mesh.
5. Xác định cancellation, idempotency, reconciliation và xử lý message hết hạn.

Trong kiểm thử:

1. Tiêm latency, timeout, queue delay và lỗi dependency theo từng tầng.
2. Xác minh remaining budget giảm đúng, không bị reset và được truyền tới downstream.
3. Kiểm tra retry/backoff, breaker, load shedding và cancellation.
4. Kiểm tra side effect đã commit nhưng response bị mất; đối soát bằng operation ID.
5. Đo request duration, deadline exceeded, tài nguyên còn giữ và số lần gọi thực tế.

Sau kiểm thử:

1. Gỡ fault và xác minh connection, pool, queue và breaker phục hồi.
2. Đối soát dữ liệu, message và các operation chưa rõ kết quả.
3. So sánh SLI/SLO và RTO/RPO thực tế với mục tiêu.
4. Lưu trace, config, experiment ID, kết quả và giới hạn của phép đo.
5. Cập nhật runbook và cảnh báo khi remaining budget thấp hoặc downstream tiếp tục xử lý sau deadline.

Deadline propagation đáng tin cậy khi mọi tầng cùng tôn trọng một giới hạn thời gian, mỗi dependency chỉ nhận phần ngân sách còn lại, retry có ích và nằm trong giới hạn, cancellation giải phóng tài nguyên, còn các side effect chưa rõ được xác minh bằng dữ liệu. Đây là cơ chế quan trọng để hệ thống giữ được khả năng đáp ứng khi dependency chậm, quá tải hoặc mất kết nối.
