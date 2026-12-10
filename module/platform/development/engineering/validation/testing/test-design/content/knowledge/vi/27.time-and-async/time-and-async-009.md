# Xác định dữ liệu và bằng chứng cần giữ để tái hiện

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case chỉ thực sự hữu ích khi người khác có thể hiểu đầu vào, trạng thái ban đầu, thao tác và kết quả mong đợi. Với lỗi liên quan đến thời gian và xử lý bất đồng bộ, việc tái hiện còn phụ thuộc vào thứ tự sự kiện, độ trễ, lịch chạy, trạng thái hàng đợi, đồng hồ, phiên bản dịch vụ và điều kiện môi trường. Nếu chỉ lưu thông báo lỗi hoặc một ảnh chụp màn hình, nhóm thường không có đủ thông tin để tạo lại tình huống.

Tái hiện (reproduction) là quá trình dựng lại các điều kiện cần thiết để quan sát cùng một lỗi hoặc hành vi. Dữ liệu cần giữ phải đủ để tái tạo đầu vào và trạng thái; bằng chứng cần giữ phải đủ để xác nhận điều gì đã xảy ra, vào thời điểm nào và qua thành phần nào. Hai phần này bổ sung cho nhau: payload giúp chạy lại, còn log, trace, timestamp, event và snapshot giúp xác định lỗi có thực sự lặp lại hay không.

Sau bài học, người học có thể:

- Phân biệt dữ liệu tái hiện với bằng chứng xác nhận lỗi.
- Xác định dữ liệu đầu vào, trạng thái ban đầu và chuỗi thao tác cần lưu.
- Ghi nhận thời gian, múi giờ, clock source, seed và lịch thực thi.
- Thu thập bằng chứng cho queue, event, retry, timeout và race condition.
- Thiết kế gói tái hiện có phiên bản, định danh tương quan và hướng dẫn chạy lại.
- Thu nhỏ trường hợp lỗi mà vẫn giữ điều kiện kích hoạt.
- Phân biệt lỗi tái lập được với flaky behavior và nhiễu môi trường.
- Bảo vệ dữ liệu nhạy cảm khi lưu request, log, snapshot và trace.
- Xác định thời hạn lưu, nơi lưu và khả năng truy cập bằng chứng.
- Liên kết dữ liệu tái hiện với test case, requirement, risk và defect.

## 1. Vì sao cần giữ dữ liệu và bằng chứng?

Một lỗi bất đồng bộ có thể xuất hiện chỉ khi một callback đến sau timeout, hai worker cập nhật cùng bản ghi gần như đồng thời hoặc một message được xử lý lại sau khi consumer đã commit. Khi điều kiện thời gian thay đổi, chạy lại cùng payload có thể không tái hiện lỗi.

Ví dụ:

- Lần đầu, callback thanh toán đến sau khi đơn đã bị hủy.
- Một job retry chạy đúng lúc dữ liệu nguồn vừa được cập nhật.
- Hai request cùng dùng một idempotency key nhưng được xử lý trên hai instance.
- Cache được invalidated trước khi read replica hội tụ.
- Test timeout vì worker xử lý message chậm hơn giới hạn trong một môi trường cụ thể.

Để tái hiện, cần biết không chỉ request mà còn trạng thái ban đầu, lịch sự kiện, thời gian quan sát và phiên bản các thành phần.

### Dữ liệu tái hiện và bằng chứng khác nhau

| Nhóm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Dữ liệu tái hiện | Cần dựng lại điều gì để chạy lại? | Request, fixture, database snapshot, event sequence |
| Điều khiển thực thi | Sự kiện xảy ra theo lịch nào? | Seed, fake clock, delay, barrier, retry schedule |
| Bằng chứng quan sát | Điều gì đã xảy ra trong lần lỗi? | Log, trace, metric, response, queue record |
| Ngữ cảnh môi trường | Chạy trong điều kiện nào? | Commit, image, config, dependency, topology |
| Kết quả tái hiện | Lần chạy lại có cùng lỗi không? | Assertion, output, stack trace, timeline |

Không nên gộp mọi thứ vào một file log lớn. Gói tái hiện cần có cấu trúc để người khác biết dữ liệu nào dùng để chạy, dữ liệu nào chỉ dùng để đối chiếu.

### Mục tiêu lưu giữ

Một gói tốt giúp:

- Chạy lại lỗi mà không cần đoán dữ liệu.
- Xác định chính xác phiên bản và cấu hình.
- So sánh lần lỗi ban đầu với lần tái hiện.
- Thu nhỏ trường hợp để tìm nguyên nhân.
- Chuyển lỗi thành regression test.
- Chia sẻ bằng chứng cho người sửa lỗi mà không làm lộ bí mật.

## 2. Xác định dữ liệu đầu vào cần giữ

Đầu vào cần giữ phụ thuộc mục tiêu. Với API, có thể là request và header; với parser là file gốc; với stateful workflow là chuỗi command; với tác vụ nền là message và metadata.

### Request và payload

Ghi nhận:

- HTTP method hoặc loại command.
- Path, query và phiên bản API.
- Body nguyên bản hoặc bản đã chuẩn hóa nếu chuẩn hóa là một phần của hệ thống.
- Content-Type, encoding và kích thước.
- Header có ý nghĩa như idempotency key, correlation ID, tenant context và version.
- Thông tin xác thực ở dạng an toàn hoặc danh tính giả lập tương đương.

Không lưu access token, cookie phiên hoặc secret ở dạng dùng lại được trong gói chia sẻ. Thay bằng placeholder và hướng dẫn cấp credential thử nghiệm mới.

### File và dữ liệu nhị phân

Với file upload, parser hoặc bộ giải mã, lưu:

- File gốc gây lỗi.
- Kích thước và checksum.
- Định dạng, encoding và metadata quan trọng.
- Cách tạo file nếu không thể lưu file trực tiếp.
- Phiên bản công cụ tạo hoặc chuyển đổi file.

Không chỉ lưu tên file hoặc ảnh chụp nội dung. Hai file cùng tên có thể có byte khác nhau. Checksum giúp xác minh file được tái sử dụng đúng bản.

### Tham số và dữ liệu sinh

Nếu dữ liệu được sinh ngẫu nhiên, lưu:

- Seed.
- Phiên bản generator và cấu hình.
- Kích thước hoặc số lượng phần tử.
- Ràng buộc được áp dụng.
- Payload sau khi shrink.
- Payload đầy đủ trước khi shrink nếu cần đối chiếu.

Seed đơn lẻ không luôn đủ để tái lập nếu thuật toán generator, thứ tự gọi random hoặc phiên bản thư viện thay đổi. Với lỗi quan trọng, giữ cả dữ liệu cụ thể đã gây lỗi.

### Chuỗi thao tác

Với lỗi stateful, lưu chuỗi thao tác theo thứ tự:

~~~text
1. create order ORD-42
2. submit payment with key PAY-42
3. wait for payment timeout
4. cancel order
5. deliver delayed payment callback
6. read order and payment state
~~~

Mỗi bước nên có:

- Thời điểm hoặc điều kiện bắt đầu.
- Đầu vào.
- Kết quả quan sát.
- Định danh request/event.
- Trạng thái sau bước nếu có thể thu thập.

Chuỗi thao tác giúp tái hiện lỗi phụ thuộc thứ tự thay vì chỉ chạy lại request cuối cùng.

## 3. Giữ trạng thái ban đầu và dữ liệu phụ thuộc

Đầu vào giống nhau vẫn có thể cho kết quả khác nếu trạng thái ban đầu khác. Vì vậy, cần mô tả hoặc lưu fixture trước khi kích hoạt lỗi.

### Trạng thái database

Ghi nhận những bản ghi có liên quan:

- ID và quan hệ giữa các thực thể.
- Giá trị các trường quan trọng.
- Version hoặc optimistic lock counter.
- Trạng thái transaction nếu có thể quan sát.
- Các bản ghi outbox, inbox, retry hoặc audit liên quan.
- Thời điểm tạo và cập nhật.

Không nhất thiết lưu toàn bộ database. Ưu tiên snapshot tối thiểu đủ để tái hiện và bảo toàn các quan hệ cần thiết.

### Cache và read model

Với lỗi stale read hoặc cache invalidation, lưu:

- Cache key hoặc namespace đã được làm sạch thông tin nhạy cảm.
- Giá trị hoặc version trước/sau.
- TTL hoặc thời điểm hết hạn.
- Sự kiện invalidation/update.
- Nguồn đọc: primary, replica, cache hay search index.
- Trạng thái hội tụ tại thời điểm assertion.

Nếu cache chứa dữ liệu nhạy cảm, dùng bản giả lập hoặc snapshot đã làm sạch theo chính sách.

### Queue và message

Ghi lại:

- Message ID và correlation ID.
- Payload và schema version.
- Topic/queue hoặc subscription.
- Partition, offset hoặc sequence nếu công nghệ hỗ trợ.
- Số lần delivery.
- Retry count và dead-letter metadata.
- Consumer group và instance xử lý.
- Thời điểm publish, receive, acknowledge và retry.

Message payload giống nhau nhưng offset, thứ tự hoặc số lần giao khác nhau có thể tạo hành vi khác.

### Dịch vụ phụ thuộc

Ghi nhận phản hồi từ dependency có ảnh hưởng:

- Status hoặc response code.
- Body đã làm sạch.
- Timeout hoặc latency.
- Retry-after hoặc mã lỗi.
- Phiên bản endpoint hoặc API.
- Trạng thái sandbox.

Với lỗi phụ thuộc bên ngoài, một fake response hoặc recorded interaction có thể giúp tái hiện ở component test. Cần giữ bằng chứng lần gọi thật riêng nếu lỗi chỉ xảy ra ở provider.

## 4. Ghi nhận thời gian, múi giờ và clock

Thời gian là dữ liệu đầu vào của test, đặc biệt với timeout, expiry, lịch chạy, ngày nghiệp vụ và retry.

### Timestamp cần đủ ngữ cảnh

Khi ghi timestamp, xác định:

- Giá trị thời gian.
- Time zone hoặc offset.
- Clock source.
- Độ chính xác và đơn vị.
- Thời điểm sự kiện xảy ra hay thời điểm hệ thống ghi nhận.

Ưu tiên lưu timestamp theo UTC kèm offset hoặc thông tin timezone khi cần tái hiện quy tắc giờ địa phương. Một chuỗi thời gian không có timezone có thể bị diễn giải khác giữa máy chạy test.

### Phân biệt các loại thời gian

| Loại | Ý nghĩa | Dùng khi |
|---|---|---|
| Wall-clock time | Thời gian lịch mà người dùng nhìn thấy | Hạn thanh toán, ngày nghiệp vụ |
| Monotonic time | Đồng hồ tăng đều, không lùi do chỉnh giờ hệ thống | Đo timeout và duration |
| Event time | Thời điểm sự kiện thực sự xảy ra theo nguồn | Sắp xếp nghiệp vụ |
| Processing time | Thời điểm consumer xử lý sự kiện | Đo độ trễ và retry |
| Ingestion time | Thời điểm hệ thống nhận dữ liệu | Theo dõi pipeline |

Không dùng wall-clock timestamp để đo duration nếu đồng hồ hệ thống có thể bị điều chỉnh. Với timeout, monotonic clock thường phù hợp hơn.

### Fake clock và thời gian có thể điều khiển

Nếu ứng dụng hỗ trợ clock injection, test có thể đặt thời gian:

~~~text
clock.set("2026-12-10T09:00:00Z")
create payment session with expiry = 10 minutes

clock.advance(9 minutes)
assert session is still valid

clock.advance(1 minute)
assert session is expired
~~~

Ghi lại thời điểm ban đầu, bước advance và timezone. Điều này giúp test biên thời gian chạy nhanh và tái lập.

### Thời gian thật và sai lệch đồng hồ

Nếu lỗi phụ thuộc clock thật, ghi:

- UTC timestamp trên các thành phần liên quan.
- NTP hoặc trạng thái đồng bộ thời gian nếu có thể.
- Clock skew ước lượng.
- Time zone và cấu hình locale.
- Container/host nơi timestamp được tạo.

Không giả định các máy có cùng đồng hồ chính xác. Một vài mili giây lệch có thể ảnh hưởng thứ tự sự kiện ở hệ thống phân tán.

## 5. Giữ lịch sự kiện và thứ tự thực thi

Trong xử lý bất đồng bộ, thứ tự thường quan trọng hơn thời gian tuyệt đối. Một lỗi có thể xảy ra khi hai sự kiện hợp lệ đến theo thứ tự khác nhau.

### Event timeline

Tạo timeline gồm:

- Event ID.
- Loại sự kiện.
- Producer.
- Consumer.
- Event time.
- Receive time.
- Processing start/end.
- Retry hoặc redelivery.
- Kết quả xử lý.

Ví dụ:

| Thứ tự | Sự kiện | Thời điểm UTC | Kết quả |
|---:|---|---|---|
| 1 | PaymentRequested | 09:00:00.000 | Đã publish |
| 2 | PaymentTimeout | 09:00:05.000 | Đơn chuyển PENDING_REVIEW |
| 3 | OrderCancelled | 09:00:05.120 | Đã commit |
| 4 | PaymentCaptured callback | 09:00:05.300 | Đến muộn |
| 5 | Reconciliation | 09:00:06.000 | Phát hiện trạng thái không nhất quán |

Timeline cần nêu timestamp được ghi tại producer hay consumer. Không sắp xếp theo log line nếu log từ nhiều máy không có clock đồng bộ hoặc sequence đáng tin cậy.

### Sequence number và offset

Nếu hệ thống có sequence number, partition offset hoặc event version, giữ chúng cùng timestamp. Chúng thường đáng tin cậy hơn timestamp để xác định thứ tự trong cùng một luồng.

### Điều kiện kích hoạt race

Ghi lại:

- Hai hoặc nhiều operation cạnh tranh.
- Barrier hoặc điểm đồng bộ.
- Thứ tự bắt đầu và hoàn tất.
- Lock/version quan sát được.
- Kết quả từng operation.

Nếu lỗi xuất hiện khi hai request cùng đọc version 5 rồi cùng ghi, cần lưu version ban đầu và lịch xen kẽ, không chỉ lưu request body.

## 6. Ghi nhận timeout, retry và backoff

Timeout và retry tạo thêm nhiều lần thực thi, có thể gây side effect trùng hoặc trạng thái không nhất quán.

### Dữ liệu cần giữ

- Timeout cấu hình.
- Thời điểm bắt đầu và kết thúc mỗi attempt.
- Số attempt.
- Delay hoặc backoff giữa các attempt.
- Jitter nếu có.
- Kết quả mỗi attempt.
- Idempotency key.
- Request/event ID cho từng lần gửi.
- Thời điểm client ngừng chờ và thời điểm server hoàn tất.

### Ví dụ timeline retry

~~~text
attempt 1: 10:00:00.000 -> timeout at 10:00:02.000
backoff:   500 ms
attempt 2: 10:00:02.500 -> response received at 10:00:03.100
callback:  10:00:03.250 -> duplicate success notification
~~~

Nếu chỉ lưu response cuối, nhóm có thể bỏ lỡ việc attempt đầu đã thực hiện side effect trước khi client timeout.

### Xác định timeout ở đúng lớp

Một request có thể có:

- Client timeout.
- Gateway timeout.
- Application deadline.
- Database query timeout.
- Queue visibility timeout.
- Consumer processing timeout.

Ghi rõ timeout nào kích hoạt retry. Hai lớp timeout khác nhau có thể tạo ra hai lịch xử lý khác nhau.

### Giữ thông tin idempotency

Với lỗi duplicate, lưu:

- Idempotency key đã làm sạch hoặc thay bằng giá trị giả lập ổn định.
- Scope của key.
- Request fingerprint nếu có.
- Kết quả được lưu cho key.
- Thời hạn hiệu lực.
- Các lần request lặp và kết quả từng lần.

Không thay key bằng một key ngẫu nhiên mới khi tái hiện, vì như vậy có thể loại bỏ chính điều kiện gây lỗi.

## 7. Bằng chứng cần thu thập

Bằng chứng giúp xác nhận lỗi và phân biệt lỗi ứng dụng với lỗi môi trường.

### Log có cấu trúc

Log nên có:

- Timestamp với timezone hoặc UTC.
- Service, instance và environment.
- Request ID, correlation ID và trace ID.
- Entity/resource ID đã được làm sạch.
- Event ID hoặc message ID.
- Attempt/retry count.
- Trạng thái trước/sau khi cần.
- Error code và stack trace.

Log chỉ có câu mô tả tự do mà không có correlation ID thường khó nối các sự kiện giữa nhiều service.

### Distributed trace

Trace có thể cho biết:

- Span nào bắt đầu trước.
- Dependency nào chậm.
- Request đi qua service nào.
- Retry hoặc callback phát sinh ở đâu.
- Thời gian chờ queue và thời gian xử lý.

Giữ trace ID và export trace theo chính sách. Nếu trace bị sampling, ghi rõ sampling configuration; không có trace không đồng nghĩa không có request.

### Metric và resource evidence

Với lỗi treo hoặc timeout, lưu:

- CPU, memory và thread/worker usage.
- Queue depth và oldest message age.
- Request latency và error rate.
- Connection pool usage.
- Retry rate và dead-letter count.
- Database lock/wait hoặc query latency nếu có.

Thu thập khoảng thời gian đủ bao quanh lỗi, gồm baseline trước và sau. Một điểm metric đơn lẻ khó giải thích xu hướng.

### Snapshot trạng thái

Snapshot có thể gồm:

- Bản ghi trước và sau thao tác.
- Version hoặc revision.
- Outbox/inbox record.
- Queue metadata.
- Cache entry/version.
- Job status.

Snapshot phải được đánh dấu thời điểm và nguồn lấy. Một bản dump sau lỗi không cho biết trạng thái trước khi lỗi nếu không có snapshot hoặc audit history.

### Response và side effect

Giữ:

- Request/response đã làm sạch.
- Status code và header có ý nghĩa.
- Bản ghi được tạo/cập nhật.
- Message đã phát.
- Lời gọi dependency.
- Side effect không được phép nếu có.

Một phản hồi HTTP 200 không chứng minh workflow đã hoàn tất; cần đối chiếu trạng thái và sự kiện.

## 8. Xác định gói bằng chứng tối thiểu

Không phải mọi defect đều cần cùng một lượng dữ liệu. Gói tối thiểu phụ thuộc loại lỗi.

| Loại lỗi | Dữ liệu tái hiện tối thiểu | Bằng chứng nên giữ |
|---|---|---|
| Lỗi validation thời gian | Input, timezone, clock và boundary | Response, expected/actual, timestamp |
| Timeout | Request, timeout config, dependency và môi trường | Timeline, trace, latency, log |
| Duplicate message | Payload, message ID, idempotency key và trạng thái ban đầu | Delivery count, consumer log, record count |
| Event đến sai thứ tự | Chuỗi event và sequence/offset | Timeline, event state, final state |
| Race condition | Fixture chung, lịch xen kẽ và concurrency setup | Trace, version/lock, kết quả từng worker |
| Stale read | Giá trị/version nguồn, cache/replica và thời điểm đọc | Read path, version timeline, cache metadata |
| Retry sai | Timeout, backoff, attempt và response từng lần | Attempt log, side effect, key |
| Job chạy sai lịch | Schedule, timezone, clock và job state | Scheduler log, next-run time, execution record |

### Nguyên tắc tối thiểu nhưng đủ

Giữ những dữ liệu có khả năng làm thay đổi kết quả:

- Đầu vào.
- Trạng thái ban đầu.
- Thời gian và lịch thực thi.
- Cấu hình.
- Phiên bản.
- Bằng chứng quan sát.

Không giữ toàn bộ dữ liệu production nếu một fixture nhỏ có thể tái hiện lỗi. Dữ liệu thừa làm tăng rủi ro bảo mật và khiến gói khó sử dụng.

## 9. Tạo gói tái hiện có cấu trúc

Một gói tái hiện nên có manifest để người nhận biết cần file nào, chạy bằng cách nào và so sánh với kết quả nào.

### Cấu trúc gợi ý

~~~text
repro-case/
    manifest.yaml
    README.md
    input/
        request.json
        events.jsonl
        fixture.json
    evidence/
        timeline.csv
        application.log
        trace.json
        metrics.json
        state-before.json
        state-after.json
    expected/
        expected-result.json
    scripts/
        replay-command.txt
~~~

Đây là cấu trúc minh họa. Dự án có thể dùng artifact store hoặc hệ thống defect thay vì một thư mục vật lý, miễn các thành phần được liên kết và version hóa.

### Manifest

Manifest nên ghi:

- Reproduction ID.
- Defect ID.
- Test ID hoặc campaign ID.
- Target service và endpoint.
- Build/commit/image version.
- Environment và cấu hình.
- Timezone và clock mode.
- Seed và generator version.
- Danh sách artifact và checksum.
- Hướng dẫn replay.
- Expected signal.
- Owner và thời hạn lưu.

### Hướng dẫn replay

README nên nêu:

1. Điều kiện tiên quyết.
2. Cách khởi tạo dữ liệu.
3. Cách đặt clock hoặc seed.
4. Cách gửi request hoặc phát event.
5. Cách chờ workflow.
6. Cách kiểm tra expected và failure signal.
7. Cách dọn tài nguyên.

Không ghi secret thật vào command hoặc README. Dùng biến môi trường và credential sandbox được cấp riêng.

## 10. Tái hiện lỗi thời gian bằng clock có thể điều khiển

Nếu lỗi phụ thuộc thời điểm, fake clock giúp loại bỏ sự không ổn định của thời gian thật.

### Ví dụ hết hạn đúng biên

Giả sử session hết hạn sau 15 phút kể từ createdAt:

~~~text
clock.set("2026-12-10T08:00:00Z")
session = createSession(ttl = 15 minutes)

clock.advance(14 minutes 59 seconds)
assert session is valid

clock.advance(1 second)
assert session is expired
~~~

Gói tái hiện cần giữ:

- createdAt.
- TTL.
- Clock source.
- Các bước advance.
- Quy tắc biên dùng lớn hơn hay lớn hơn hoặc bằng.
- Expected trước và tại thời điểm hết hạn.

### Ngày địa phương và daylight saving

Với lịch chạy theo giờ địa phương, lưu:

- IANA timezone nếu hệ thống dùng timezone database.
- Local date/time.
- UTC instant tương ứng.
- Quy tắc daylight saving nếu có.
- Phiên bản timezone database khi cần tái hiện qua thời gian dài.

Một lịch 09:00 theo giờ địa phương không luôn tương ứng cùng UTC offset quanh thời điểm đổi daylight saving.

### Đồng hồ monotonic

Nếu timeout dùng monotonic clock, fake wall clock có thể không điều khiển được timeout. Cần inject đúng clock abstraction hoặc scheduler mà code đang sử dụng. Ghi loại clock trong manifest.

## 11. Tái hiện lỗi bất đồng bộ và race condition

Lỗi race thường không tái hiện bằng cách chạy lại cùng request một lần. Cần kiểm soát sự xen kẽ giữa các thao tác.

### Dùng barrier hoặc latch

Một cách tạo lịch xen kẽ có chủ đích:

~~~text
Worker A: read account version 7
Worker B: read account version 7

barrier: wait until both reads completed

Worker A: update balance and commit
Worker B: update balance and commit

assert expected concurrency behavior
~~~

Gói tái hiện cần ghi:

- Số worker.
- Barrier/latch placement.
- Dữ liệu chung.
- Version trước khi ghi.
- Thứ tự release.
- Kết quả từng worker.

### Ghi nhận lịch scheduler

Nếu dùng scheduler hoặc test runner có khả năng điều khiển, lưu:

- Seed hoặc schedule ID.
- Thứ tự task được chạy.
- Điểm yield hoặc await.
- Delay được chèn.
- Worker/thread identity.

Một seed không bảo đảm tái lập lịch thread trên mọi runtime. Nếu lỗi phụ thuộc race, giữ cả lịch hoặc trace thực thi khi công cụ hỗ trợ.

### Tạo độ trễ có mục tiêu

Chèn delay tại boundary có kiểm soát:

- Trước khi commit.
- Sau khi publish message.
- Trước khi consumer acknowledge.
- Trước callback.
- Trong dependency giả lập.

Không thêm sleep tùy tiện vào production code để tái hiện. Dùng test hook, fake dependency hoặc scheduler được thiết kế cho kiểm thử.

### Giữ điều kiện cạnh tranh

Khi shrink một race case, không được loại bỏ barrier hoặc giảm concurrency theo cách khiến lỗi biến mất. Trường hợp nhỏ nhất phải giữ được quan hệ thời gian cần thiết.

## 12. Tái hiện timeout và flaky test

Flaky test là test có thể cho kết quả khác nhau dù code và đầu vào tưởng như không đổi. Nguyên nhân có thể là race, timing, môi trường, dữ liệu dùng chung hoặc assertion không chờ đúng điều kiện.

### Dữ liệu cần ghi cho flaky test

- Test ID và suite order.
- Run ID, worker/shard ID.
- Seed và thứ tự chạy.
- Thời điểm bắt đầu/kết thúc.
- Timeout từng lớp.
- CPU/memory và tải môi trường.
- Queue depth hoặc dependency latency.
- Retry count.
- Kết quả các lần pass/fail.

### Xác minh tần suất

Chạy lặp có kiểm soát và ghi:

- Tổng số lần chạy.
- Số lần fail.
- Tỷ lệ fail.
- Điều kiện môi trường.
- Seed hoặc schedule của từng lần.

Không chỉ ghi “thỉnh thoảng fail”. Tỷ lệ và điều kiện giúp xác định liệu thay đổi có thực sự cải thiện độ ổn định.

### Không che lỗi bằng cách tăng timeout vô hạn

Tăng timeout có thể làm test pass nhưng che giấu:

- Deadlock.
- Consumer không tiến triển.
- Queue backlog.
- Retry storm.
- Dependency chậm bất thường.

Nếu điều chỉnh timeout, cần dựa trên SLA hoặc giới hạn hợp đồng, ghi lý do và giữ metric để phát hiện suy giảm.

### Phân biệt timeout của test với timeout nghiệp vụ

Test runner timeout có thể chỉ chấm dứt test, trong khi request đã được server tiếp nhận và vẫn tiếp tục xử lý. Gói tái hiện cần ghi cả trạng thái phía client lẫn server để tránh retry tạo thêm side effect.

## 13. Thu nhỏ dữ liệu và giữ nguyên điều kiện gây lỗi

Minimization làm gói tái hiện nhỏ hơn, dễ đọc và nhanh chạy. Nhưng với lỗi thời gian/bất đồng bộ, việc rút gọn phải giữ được thứ tự, trạng thái và quan hệ thời gian quan trọng.

### Những gì có thể thu nhỏ

- Bỏ trường payload không liên quan.
- Giảm số bản ghi fixture.
- Giảm số message.
- Rút ngắn chuỗi sự kiện.
- Giảm số worker nhưng vẫn giữ race.
- Bỏ log hoặc metric không liên quan sau khi xác định timeline cần thiết.
- Giảm khoảng thời gian nếu điều kiện kích hoạt vẫn được giữ.

### Những gì không được làm mất

- Idempotency key gây trùng.
- Version hoặc trạng thái ban đầu.
- Sự kiện đến muộn hoặc sai thứ tự.
- Barrier hoặc điểm đồng bộ tạo race.
- Timeout và attempt gây retry.
- Timezone hoặc clock mode làm thay đổi ngày/giờ.
- Dependency response kích hoạt nhánh lỗi.

### Xác nhận sau khi shrink

Sau mỗi lần thu nhỏ:

1. Chạy lại gói đã thu nhỏ.
2. Xác minh cùng failure signal xuất hiện.
3. So sánh timeline và trạng thái.
4. Lưu phiên bản gốc và phiên bản thu nhỏ.
5. Ghi các điều kiện bắt buộc để tái hiện.

Không thay thế artifact gốc bằng bản shrink nếu chưa xác nhận bản nhỏ vẫn tái hiện cùng lỗi.

## 14. Bảo vệ dữ liệu nhạy cảm và tính toàn vẹn bằng chứng

Gói tái hiện có thể chứa thông tin cá nhân, token, dữ liệu tài chính hoặc cấu hình nội bộ. Việc lưu giữ cần cân bằng giữa khả năng tái hiện và bảo vệ dữ liệu.

### Làm sạch dữ liệu

Trước khi chia sẻ:

- Xóa hoặc thay token, password, cookie và secret.
- Thay email, số điện thoại và địa chỉ thật bằng dữ liệu giả lập.
- Token hóa định danh nhưng giữ quan hệ giữa các bản ghi.
- Loại thông tin cá nhân không cần thiết.
- Kiểm tra cả log, trace, header, file và metadata.

Không xóa tùy tiện các trường cần thiết để tái hiện. Nếu một ID có quan hệ với nhiều bản ghi, dùng ánh xạ ổn định trong toàn gói.

### Giữ nguyên cấu trúc và ngữ nghĩa

Redaction tốt cần bảo toàn:

- Kiểu dữ liệu.
- Quan hệ tham chiếu.
- Độ dài hoặc định dạng có ý nghĩa.
- Tính duy nhất khi là điều kiện lỗi.
- Thứ tự và số lần xuất hiện.

Ví dụ, thay mọi ID bằng cùng một chuỗi có thể vô tình tạo duplicate hoặc loại bỏ quan hệ phân biệt. Dùng mapping nhất quán giữa các file.

### Checksum và tính toàn vẹn

Tạo checksum cho artifact quan trọng:

- Request payload.
- File đầu vào.
- Database snapshot đã làm sạch.
- Event sequence.
- Trace export.

Checksum giúp xác nhận artifact không bị thay đổi khi chuyển giữa hệ thống. Manifest nên ghi thuật toán và giá trị checksum.

### Phân quyền và thời hạn lưu

Xác định:

- Ai được đọc gói tái hiện.
- Nơi lưu được phê duyệt.
- Thời hạn lưu.
- Cách thu hồi hoặc xóa.
- Quy trình chia sẻ ra ngoài nhóm.

Không lưu bằng chứng vô thời hạn nếu không có nhu cầu và chính sách cho phép.

## 15. Từ bằng chứng tới regression test

Sau khi xác nhận nguyên nhân, chuyển trường hợp tái hiện thành test tự động để bảo vệ sửa lỗi.

### Chọn dữ liệu cho regression

Giữ:

- Input nhỏ nhất vẫn tái hiện.
- Trạng thái ban đầu cần thiết.
- Clock hoặc schedule điều khiển.
- Expected result cụ thể.
- Assertion cho failure mode đã sửa.

Không nhất thiết giữ mọi log và metric trong regression test. Các artifact chẩn đoán đầy đủ có thể ở defect evidence bundle.

### Ví dụ duplicate callback

~~~text
given:
    order.status = CANCELLED
    payment state = PENDING
    idempotency key = PAY-42

when:
    deliver PaymentCaptured callback
    deliver the same callback again

then:
    no duplicate capture/refund side effect
    order/payment state follows late-callback policy
    exactly one reconciliation record exists
~~~

Test cần giữ callback payload, key, trạng thái đơn ban đầu và thứ tự delivery. Nếu chính sách xử lý callback đến muộn chưa rõ, phải làm rõ expected trước khi viết regression.

### Regression và exploratory evidence

Regression test giữ hành vi đã xác nhận. Trace, log và timeline đầy đủ vẫn nên lưu trong defect để hỗ trợ điều tra nếu lỗi quay lại.

## 16. Đánh giá khả năng tái lập

Không phải mọi lỗi đều có thể tái hiện 100% trên mọi môi trường. Hãy phân loại mức độ bằng chứng.

| Mức | Mô tả | Bằng chứng |
|---|---|---|
| Deterministic | Cùng gói và cấu hình luôn tái hiện | Nhiều lần chạy cho cùng kết quả |
| Schedule-controlled | Tái hiện khi dùng cùng lịch hoặc barrier | Schedule ID, trace và trạng thái |
| Probabilistic | Chỉ tái hiện với một xác suất nhất định | Số lần chạy, tỷ lệ fail và seed |
| Environment-dependent | Chỉ tái hiện trên cấu hình/tải cụ thể | Image, config, metric và dependency |
| Not yet reproduced | Có bằng chứng lần lỗi ban đầu nhưng replay chưa tái hiện | Original evidence bundle và các lần replay |

Không ghi “fixed” chỉ vì một lần chạy lại pass. Sau khi sửa, chạy lại gói tái hiện, regression test và kiểm tra các nhánh liên quan theo rủi ro.

### So sánh lần lỗi và lần replay

Đối chiếu:

- Input checksum.
- Initial state.
- Build và dependency version.
- Clock và timezone.
- Event order.
- Timeout/retry schedule.
- Failure signal.
- Trạng thái cuối.

Nếu một yếu tố khác nhau, ghi rõ thay đổi trước khi kết luận lỗi không tái hiện.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ lưu screenshot hoặc error message | Không đủ dữ liệu để chạy lại | Giữ input, trạng thái, timeline và môi trường |
| Chỉ lưu seed | Generator đổi phiên bản làm dữ liệu khác | Lưu cả payload cụ thể và generator version |
| Không lưu timezone | Lỗi lịch hoặc expiry khó tái hiện | Ghi UTC, offset và timezone |
| Chỉ lưu timestamp, không có thứ tự | Không biết event nào xảy ra trước | Giữ sequence, offset và timeline |
| Chỉ lưu response cuối | Bỏ sót retry hoặc side effect từ attempt trước | Lưu từng attempt và dependency result |
| Không giữ trạng thái ban đầu | Replay chạy trên dữ liệu khác | Lưu fixture/snapshot tối thiểu |
| Shrink bỏ mất điều kiện race | Lỗi biến mất hoặc đổi nguyên nhân | Giữ barrier, schedule và thứ tự |
| Dùng sleep cố định để tái hiện | Kết quả phụ thuộc tải máy | Dùng clock, latch hoặc scheduler có điều khiển |
| Không lưu version/config | Không biết code nào đã chạy | Ghi commit, image, dependency và config |
| Lưu secret trong artifact | Rò rỉ credential | Redact, cấp credential thử nghiệm và giới hạn quyền |
| Không kiểm tra checksum | Artifact bị thay đổi mà không biết | Ghi checksum trong manifest |
| Kết luận đã sửa sau một lần pass | Lỗi flaky có thể vẫn còn | Chạy lặp và xác minh theo mức tái lập |

## 18. Mẫu gói tái hiện và ma trận truy vết

### Mẫu manifest

~~~yaml
reproductionId: REPRO-ASYNC-001
defectId: DEF-1001
testId: TC-TIME-RETRY-01
target:
  service: payment-worker
  endpoint: callback-handler
build:
  commit: <commit-id>
  image: <image-digest>
environment:
  name: test
  timezone: UTC
  clockMode: controlled
  configVersion: <config-version>
input:
  requestFile: input/callback.json
  fixtureFile: input/state-before.json
  eventFile: input/events.jsonl
  seed: 421337
evidence:
  timeline: evidence/timeline.csv
  logs: evidence/worker.log
  trace: evidence/trace.json
  stateAfter: evidence/state-after.json
expectedSignal: duplicate side effect is detected
replay:
  commandFile: scripts/replay-command.txt
retention:
  owner: <team>
  expiresAt: <retention-date>
~~~

Các giá trị trong manifest là placeholder minh họa. Không ghi secret hoặc dữ liệu cá nhân thật.

### Mẫu evidence checklist

| Nhóm | Artifact | Có cần? | Ghi chú |
|---|---|---|---|
| Input | Request/file/message | Có | Giữ byte hoặc payload đã xác định |
| State | Fixture/snapshot trước lỗi | Có | Tối thiểu nhưng đủ quan hệ |
| Time | UTC, timezone, clock mode | Có với lỗi thời gian | Ghi nguồn clock |
| Schedule | Event order, delay, barrier | Có với lỗi async/race | Lưu sequence và attempt |
| Environment | Commit, image, config | Có | Đủ để xác định phiên bản |
| Observability | Log, trace, metric | Theo loại lỗi | Có correlation ID |
| Outcome | Response, state after, assertion | Có | So sánh expected và actual |
| Integrity | Checksum | Nên có | Cho artifact quan trọng |
| Privacy | Redaction record | Có khi làm sạch | Bảo toàn quan hệ dữ liệu |

### Ma trận truy vết ví dụ

| Requirement / Risk | Test ID | Dữ liệu cần giữ | Bằng chứng cần giữ |
|---|---|---|---|
| RULE-PAY-01: Callback lặp không tạo tác động trùng | TC-TIME-RETRY-01 | Callback payload, idempotency key, trạng thái ban đầu | Delivery count, trace, payment/refund records |
| RULE-EXPIRY-01: Hết hạn đúng biên | TC-TIME-EXPIRY-01 | CreatedAt, TTL, timezone, clock steps | Timeline và trạng thái trước/sau |
| INV-ORDER-01: Callback đến muộn không phá trạng thái hủy | TC-TIME-LATE-01 | Event sequence, order snapshot, payment state | Event timeline, final state và audit |
| INV-CONCURRENCY-01: Không mất cập nhật đồng thời | TC-TIME-RACE-01 | Fixture chung, schedule, version | Trace worker, lock/version và kết quả từng request |
| RULE-QUEUE-01: Retry giữ nguyên correlation | TC-TIME-QUEUE-01 | Message, key, retry policy | Attempt log, offset và consumer state |

Các ID là ví dụ minh họa. Trong dự án, liên kết với mã requirement, risk, defect và test thật.

## 19. Quy trình xác định dữ liệu và bằng chứng cần giữ

1. **Mô tả lỗi:** ghi trigger, expected, actual và tác động.
2. **Xác định mục tiêu:** API, service, job, queue, scheduler hoặc workflow.
3. **Lập dữ liệu tái hiện:** input, trạng thái ban đầu, fixture và quan hệ.
4. **Ghi điều khiển thời gian:** clock, timezone, timeout, delay, seed và lịch sự kiện.
5. **Ghi môi trường:** commit, image, config, dependency và topology.
6. **Thu thập bằng chứng:** log, trace, metric, response, snapshot và side effect.
7. **Tạo manifest:** liệt kê artifact, checksum, hướng dẫn replay và expected signal.
8. **Làm sạch dữ liệu:** redaction secret/PII nhưng giữ cấu trúc và quan hệ cần thiết.
9. **Tái hiện và thu nhỏ:** xác nhận cùng lỗi, shrink mà không mất điều kiện kích hoạt.
10. **Tạo regression:** lưu test tự động và liên kết evidence bundle với defect.
11. **Quản lý lưu trữ:** phân quyền, thời hạn lưu và thu hồi artifact.

## 20. Checklist trước khi đóng gói bằng chứng

- [ ] Có mô tả trigger, expected, actual và tác động.
- [ ] Có input chính xác hoặc artifact gốc với checksum.
- [ ] Có trạng thái ban đầu và dữ liệu phụ thuộc tối thiểu.
- [ ] Có chuỗi thao tác/event theo đúng thứ tự.
- [ ] Có timestamp UTC, timezone và clock source khi liên quan.
- [ ] Có timeout, retry, backoff, attempt và idempotency key.
- [ ] Có seed và phiên bản generator nếu dữ liệu được sinh.
- [ ] Có build, commit, image, dependency và cấu hình.
- [ ] Có correlation ID, trace ID, event ID và request ID.
- [ ] Có log, trace, metric và snapshot phù hợp với loại lỗi.
- [ ] Có response và bằng chứng side effect.
- [ ] Có hướng dẫn replay và expected failure signal.
- [ ] Gói đã được thử chạy lại hoặc ghi rõ chưa tái hiện được.
- [ ] Bản shrink vẫn giữ cùng lỗi và điều kiện kích hoạt.
- [ ] Secret và dữ liệu cá nhân đã được xử lý an toàn.
- [ ] Checksum và metadata bảo đảm tính toàn vẹn artifact.
- [ ] Quyền truy cập và thời hạn lưu đã được xác định.
- [ ] Evidence bundle liên kết với Test ID, Requirement ID, Risk ID và Defect ID.

## Kết luận

Muốn tái hiện lỗi thời gian và bất đồng bộ, cần giữ cả dữ liệu đầu vào, trạng thái ban đầu, lịch sự kiện, clock, cấu hình và bằng chứng quan sát. Payload đơn lẻ thường không đủ để dựng lại timeout, retry, callback đến muộn hoặc race condition. Một gói tái hiện có manifest, timeline, correlation ID, artifact đã làm sạch, checksum và hướng dẫn replay giúp nhóm xác nhận lỗi, thu nhỏ trường hợp và chuyển phát hiện thành regression test có thể duy trì.
