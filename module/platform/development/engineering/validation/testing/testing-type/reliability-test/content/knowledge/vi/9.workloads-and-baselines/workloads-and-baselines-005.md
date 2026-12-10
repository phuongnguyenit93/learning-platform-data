# Kiểm tra bộ phát tải không trở thành nút thắt

*Chương: Workload và baseline*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần tạo được tải có thể kiểm soát để quan sát SLI/SLO, hành vi chạy dài hạn, khả năng chịu lỗi dependency, quá tải, failover và phục hồi dữ liệu. Bộ phát tải (load generator) là một phần của thí nghiệm: nó tạo request hoặc message, đo thời gian phản hồi và thu thập kết quả. Nếu chính bộ phát tải cạn CPU, bộ nhớ, network, socket hoặc năng lực lập lịch, lượng tải đến dịch vụ sẽ thấp hơn cấu hình và số liệu latency có thể sai lệch.

Vì vậy, trước khi kết luận dịch vụ đạt throughput, chịu được peak hoặc có thể phục hồi dưới tải, nhóm phải chứng minh rằng bộ phát tải đủ năng lực cho workload đã định. Bài học này tập trung vào cách nhận biết generator bottleneck, phân biệt nó với giới hạn của hệ thống được kiểm thử, kiểm tra offered load so với achieved load, chọn mô hình phát tải và thu thập bằng chứng ở cả hai phía.

## 1. Bộ phát tải nằm ở đâu trong thí nghiệm?

Một bài kiểm thử tải có ít nhất ba phần:

1. **Bộ điều khiển thí nghiệm:** cấu hình kịch bản, khởi động và dừng các worker, phân phối tải, gắn run ID và lưu kết quả.
2. **Bộ phát tải:** tạo request/message, quản lý kết nối, mã hóa/giải mã payload, đo latency và ghi nhận kết quả.
3. **Hệ thống được kiểm thử (system under test, SUT):** gateway, service, database, broker và dependency tham gia xử lý nghiệp vụ.

~~~mermaid
flowchart LR
    A["Test controller<br/>run ID / schedule"] --> B["Load generators"]
    B --> C["Network / gateway"]
    C --> D["Service under test"]
    D --> E["Dependencies"]
    D --> F["Metrics / logs / traces"]
    B --> G["Client-side metrics"]
    F --> H["Comparison"]
    G --> H
~~~

Khi SUT chậm, generator có thể phải giữ nhiều request đang chờ hơn, dùng thêm bộ nhớ và connection. Khi response lớn, generator còn phải nhận byte, giải mã, parse và có thể xác minh nội dung. Khi chạy HTTPS, TLS handshake và mã hóa/giải mã cũng tiêu tốn CPU. Vì vậy, generator không chỉ phát request; nó còn thực hiện một phần công việc có thể trở thành giới hạn trước SUT.

Một bài test chỉ đáng tin khi lượng tải được tạo ra, lượng tải SUT nhận và lượng công việc SUT hoàn tất được phân biệt rõ. Con số cấu hình 1.000 request/giây không chứng minh rằng 1.000 request/giây đã thực sự đến dịch vụ.

## 2. Phân biệt generator bottleneck và SUT bottleneck

**Generator bottleneck** xảy ra khi một hoặc nhiều tài nguyên của bộ phát tải giới hạn tốc độ tạo hoặc đo request. **SUT bottleneck** xảy ra khi năng lực xử lý của hệ thống đích là yếu tố giới hạn. Hai hiện tượng có thể xuất hiện đồng thời: SUT chậm làm số request đang chờ ở generator tăng, rồi generator cũng cạn tài nguyên.

### 2.1. Dấu hiệu ở bộ phát tải

Các tín hiệu cần theo dõi:

- CPU của generator cao hoặc thường xuyên bị throttling.
- Bộ nhớ, heap hoặc garbage collection tăng theo thời gian.
- Event loop, worker thread hoặc scheduler bị nghẽn.
- Số socket, file descriptor hoặc ephemeral port tiến gần giới hạn.
- Connection pool phía client hết slot hoặc thời gian chờ connection tăng.
- Network transmit/receive tiến gần giới hạn NIC hoặc băng thông.
- TLS handshake, DNS lookup hoặc connection establishment tăng bất thường.
- Queue nội bộ của generator tích tụ; request được lên lịch nhưng chưa được gửi.
- Bộ ghi log, serializer, parser hoặc assertion chiếm nhiều CPU/I/O.
- Worker mất heartbeat, trễ nhịp phát hoặc không theo kịp lịch.
- Tỷ lệ request bị drop ở client tăng dù SUT chưa báo saturation.

CPU thấp không loại trừ generator bottleneck. Một generator có thể bị giới hạn bởi băng thông, số socket, ephemeral port, lock contention, event loop hoặc một dependency mà chính nó gọi. Cần xem nhiều tín hiệu cùng lúc.

### 2.2. Dấu hiệu ở SUT

Các tín hiệu thường thấy ở phía đích:

- CPU, memory, disk I/O hoặc network của service/host tăng.
- Thread pool, connection pool hoặc worker pool phía SUT bão hòa.
- Queue phía SUT tăng, consumer lag tăng hoặc oldest message age kéo dài.
- Dependency latency và timeout tăng.
- Server-side p95/p99 tăng cùng error rate.
- Autoscaling tăng replica nhưng capacity không đủ hoặc scale quá chậm.
- Throughput hoàn tất không tăng dù lượng request được nhận tăng.
- Log hoặc trace cho thấy thời gian xử lý tập trung ở một thành phần.

Không kết luận SUT bị nghẽn chỉ vì client thấy latency cao. Thời gian client đo có thể bao gồm thời gian chờ được phát, DNS, TCP/TLS, truyền payload, xử lý response và chờ trong queue nội bộ của generator. Hãy đối chiếu với thời gian server ghi nhận.

### 2.3. Bảng phân biệt nhanh

| Quan sát | Có thể là generator bottleneck | Có thể là SUT bottleneck |
|---|---|---|
| CPU generator | Cao, throttling hoặc worker không theo kịp | Có thể bình thường |
| CPU SUT | Có thể còn dư | Cao hoặc bị throttling |
| Request được lên lịch | Tăng nhưng start/send bị trễ | Có thể được phát đúng lịch |
| Request SUT nhận | Thấp hơn offered load | Gần offered load nhưng xử lý không kịp |
| Queue ở generator | Tăng | Có thể tăng do response chậm |
| Queue ở SUT | Có thể không tăng nếu request chưa đến | Thường tăng nếu service tiếp nhận nhưng chưa xử lý kịp |
| Client latency | Có thể tăng do chờ ở client | Tăng cùng server-side latency |
| Server-side latency | Bình thường hoặc ít biến động | Tăng rõ rệt |
| Scale thêm generator | Throughput đạt được tăng | Thường không cải thiện nếu SUT là giới hạn |
| Scale SUT | Ít tác động nếu generator vẫn nghẽn | Có thể tăng throughput hoặc giảm latency |

Đây là dấu hiệu chẩn đoán, không phải quy tắc tuyệt đối. Ví dụ, SUT chậm có thể làm generator giữ nhiều connection và tăng CPU khi parse response; cả hai phía đều có thể bão hòa. Cần dùng timeline và metric hai phía để xác định điểm bắt đầu.

## 3. Đo offered load, achieved load và kết quả hoàn tất

Ba khái niệm này phải được ghi riêng:

- **Offered load:** lượng request/message mà kịch bản dự định đưa vào hệ thống trong một khoảng thời gian.
- **Achieved load:** lượng request/message mà generator thực sự phát được hoặc SUT thực sự tiếp nhận được, tùy mốc đo.
- **Completed throughput:** lượng request/message được xử lý hoàn tất theo tiêu chí nghiệp vụ trong một khoảng thời gian.

Trong một hệ thống ổn định, các giá trị này có thể gần nhau. Khi có quá tải, lỗi hoặc generator bottleneck, chúng có thể khác đáng kể.

### 3.1. Theo dõi vòng đời request

Một bộ đếm hữu ích nên phân biệt:

1. Scheduled: request đến hạn theo lịch phát.
2. Started: worker thực sự bắt đầu xử lý request.
3. Sent: request đã được gửi qua client/network.
4. Received: SUT hoặc gateway xác nhận đã nhận.
5. Completed: có kết quả cuối cùng theo tiêu chí đo.
6. Failed: request kết thúc với lỗi.
7. Timed out: vượt deadline.
8. Dropped/skipped: request không được phát hoặc bị bỏ theo chính sách của generator.
9. Queued: request đang chờ tài nguyên phía generator hoặc phía SUT.

Không phải công cụ nào cũng cung cấp tất cả các bộ đếm. Nếu chỉ có sent và completed, hãy ghi giới hạn đó. Không gộp request chưa được gửi vào nhóm lỗi SUT.

### 3.2. Ví dụ về sai lệch giữa tải cấu hình và tải thực tế

Giả sử kịch bản đặt 800 request/giây trong 10 phút. Theo kế hoạch, số request dự kiến là 480.000. Kết quả thu được:

| Điểm đo | Số lượng trong 10 phút | Tốc độ trung bình |
|---|---:|---:|
| Scheduled | 480.000 | 800 request/giây |
| Started | 420.000 | 700 request/giây |
| Sent | 414.000 | 690 request/giây |
| SUT received | 410.000 | 683,3 request/giây |
| Completed | 390.000 | 650 request/giây |
| Failed hoặc timeout sau khi gửi | 20.000 | 33,3 request/giây |
| Chưa được gửi hoặc bị bỏ | 66.000 | 110 request/giây |

Trong ví dụ này, SUT chỉ nhận khoảng 683 request/giây dù cấu hình 800. Phần chênh lệch lớn xuất hiện trước khi request được gửi. Nếu chỉ báo cáo 650 request/giây hoàn tất, nhóm có thể nhầm giới hạn của generator với giới hạn của SUT.

Cần phân tích phần chưa được gửi: worker có thiếu CPU, connection hay socket không; request có bị xếp hàng trong generator; hay scheduler không thể duy trì tốc độ đến. Đồng thời, 20.000 request lỗi sau khi gửi vẫn cần được phân loại theo response, timeout và server-side telemetry.

### 3.3. Định nghĩa mẫu số nhất quán

Tỷ lệ lỗi cần nêu rõ mẫu số. Có thể có các tỷ lệ khác nhau:

- Tỷ lệ lỗi trên request đã được SUT tiếp nhận.
- Tỷ lệ lỗi trên request đã gửi từ generator.
- Tỷ lệ request không được phát đúng lịch.
- Tỷ lệ transaction nghiệp vụ không hoàn tất.

Không dùng một tỷ lệ duy nhất cho mọi mục tiêu. Ví dụ, SLI của API có thể tính trên request hợp lệ đã tới gateway; còn tính hợp lệ của bài load test cần xét thêm số request được lên lịch nhưng generator không phát được.

## 4. Chọn mô hình tải phù hợp và tránh coordinated omission

Mô hình phát tải quyết định request được lên lịch như thế nào khi hệ thống chậm.

### 4.1. Open workload

Open workload tạo request theo tốc độ đến đã định, tương đối độc lập với thời gian phản hồi trước đó. Ví dụ, generator cố gắng phát 500 request/giây ngay cả khi response bắt đầu chậm.

Phù hợp khi cần kiểm tra:

- SUT có xử lý được một arrival rate xác định không?
- Khi latency tăng, queue và error rate thay đổi ra sao?
- Hệ thống phản ứng thế nào với burst hoặc peak?
- Circuit breaker, backpressure và admission control có hoạt động không?

Open workload giúp giữ offered load ổn định, nhưng generator phải đủ năng lực để duy trì lịch. Nếu worker không phát kịp, cần đo scheduled-versus-started lag và dropped request.

### 4.2. Closed workload

Closed workload dùng số lượng client hoặc virtual user cố định. Mỗi client thường gửi request tiếp theo sau khi request trước hoàn tất, có thể kèm think time.

Phù hợp khi cần mô phỏng hành vi người dùng hoặc số phiên đồng thời cố định. Khi SUT chậm, mỗi client chờ lâu hơn nên tốc độ request tổng có thể giảm.

Closed workload không sai; nó trả lời một câu hỏi khác. Nếu mục tiêu là mô phỏng một tập người dùng có hành vi tuần tự, mô hình này có thể phù hợp. Nếu mục tiêu là giữ tốc độ request đến không đổi trong khi hệ thống chậm, cần open workload hoặc một mô hình arrival-rate tương đương.

### 4.3. Coordinated omission

**Coordinated omission** xảy ra khi bộ phát tải chỉ gửi request tiếp theo sau khi request trước hoàn tất, khiến khoảng thời gian hệ thống chậm lại cũng là khoảng thời gian generator không tạo request mới. Các request lẽ ra phải đến trong khoảng đó không xuất hiện trong mẫu latency.

Ví dụ, một client gửi một request mỗi giây. Khi SUT bị treo 10 giây, client chờ response rồi mới gửi request tiếp theo. Báo cáo có thể chỉ có một request mất 10 giây, trong khi hệ thống đáng lẽ đã phải nhận thêm khoảng 10 request trong thời gian đó. Phân bố latency có thể đánh giá thấp mức độ ảnh hưởng của sự cố đối với arrival rate cố định.

Cách xử lý:

- Chọn open workload nếu câu hỏi yêu cầu tốc độ đến không phụ thuộc response.
- Nếu dùng closed workload, ghi rõ mô hình và diễn giải kết quả theo số client cố định.
- Dùng công cụ hoặc histogram hỗ trợ hiệu chỉnh coordinated omission khi phù hợp.
- Lưu thời điểm request được lên lịch và thời điểm thực sự bắt đầu.
- Báo cả latency theo request đã phát và khoảng trễ phát sinh so với lịch.
- Không dùng một closed workload để kết luận SUT chịu được arrival rate cố định cao hơn tốc độ thực tế đã tạo ra.

## 5. Những tài nguyên có thể làm generator trở thành nút thắt

### 5.1. CPU và lập lịch

CPU của generator được dùng cho tạo request, TLS, serialize/deserialize, parse response, assertion, ghi log và thống kê. Một kịch bản có response JSON lớn hoặc nhiều assertion có thể tiêu tốn CPU phía client đáng kể.

Theo dõi:

- CPU tổng và CPU theo process/worker.
- CPU throttling nếu chạy trong container.
- Run queue và context switch.
- Event-loop lag hoặc scheduler delay.
- Worker busy/idle và số tác vụ chờ.
- Garbage collection và thời gian pause.
- Thời gian parse/serialize hoặc assertion nếu công cụ cung cấp.

Nếu CPU tăng cùng lúc với scheduled-to-start lag, generator có thể không theo kịp. Tuy nhiên, CPU cao không tự chứng minh generator là nút thắt; hãy xác minh bằng achieved load, NIC, worker queue và kết quả khi scale thêm generator.

### 5.2. Bộ nhớ và garbage collection

Mỗi request đang chờ có thể giữ connection, buffer, response body, metadata và trace context. Khi latency tăng, số request in-flight có thể tăng, kéo theo memory pressure. Nếu generator lưu toàn bộ response hoặc log chi tiết vào bộ nhớ, mức tiêu thụ có thể tăng theo số request.

Theo dõi:

- Working set, heap và memory limit.
- Số request in-flight và kích thước response.
- Allocation rate và GC pause.
- Queue nội bộ và buffer.
- OOM, restart hoặc memory growth qua thời gian.

Không giữ response body lớn nếu mục tiêu chỉ cần status, latency và một vài trường xác minh. Nếu phải kiểm tra nội dung, dùng assertion tối thiểu hoặc lấy mẫu có chủ đích, đồng thời ghi rõ tỷ lệ request được kiểm tra đầy đủ.

### 5.3. Network và băng thông

Generator cần truyền request và nhận response. Với response lớn, network receive có thể là giới hạn trước CPU. Một ước lượng payload đơn giản:

Payload bandwidth xấp xỉ request rate × (kích thước request + kích thước response).

Ví dụ, 500 request/giây, mỗi request 2 KB và mỗi response 10 KB:

- Tổng payload mỗi request: khoảng 12 KB.
- Tổng payload mỗi giây: khoảng 6 MB/s.
- Tương đương khoảng 48 Mbit/s trước khi tính overhead giao thức, TLS, retransmission và các luồng khác.

Đây chỉ là ước lượng sơ bộ. Hãy đo NIC throughput, packet drop, retransmission, RTT và network queue thực tế. Nếu generator và SUT cùng nằm trong một host hoặc network segment dùng chung, lưu lượng nội bộ cũng có thể ảnh hưởng tài nguyên của cả hai.

### 5.4. Socket, ephemeral port và file descriptor

Mở quá nhiều kết nối ngắn hạn có thể làm cạn ephemeral port, file descriptor hoặc giới hạn socket. TIME_WAIT và connection churn có thể trở thành vấn đề khi generator tạo kết nối mới liên tục.

Theo dõi:

- Số connection đang mở và connection mới mỗi giây.
- Số socket theo trạng thái.
- File descriptor usage.
- Ephemeral port range và lỗi bind/connect.
- Connection pool wait và keep-alive reuse.
- DNS lookup và TLS handshake rate.

Nếu bài test mục tiêu mô phỏng client tái sử dụng kết nối, hãy bật keep-alive phù hợp. Nếu mục tiêu là kiểm tra chi phí connection establishment, hãy tạo kịch bản riêng và ghi rõ đây là biến thử nghiệm.

### 5.5. TLS, DNS và xử lý response

TLS handshake, certificate validation, DNS resolution, gzip decompression, JSON parsing và response validation đều có chi phí ở phía generator.

Hãy xác định bài test cần đo điều gì:

- Nếu đo latency đầu-cuối của người dùng, chi phí TLS và DNS có thể là một phần hợp lệ của kết quả.
- Nếu đo năng lực xử lý của service sau khi kết nối đã thiết lập, nên chuẩn hóa connection reuse và tách chi phí thiết lập kết nối.
- Nếu response lớn, đo cả byte nhận và thời gian parse.
- Nếu test cần xác minh payload, không bỏ assertion để làm generator nhẹ hơn mà không ghi rõ thay đổi đó.

Không được so sánh hai lần chạy với cấu hình TLS, keep-alive, compression hoặc response validation khác nhau mà không coi đó là biến độc lập.

### 5.6. Ghi log, tracing và thống kê

Ghi một log chi tiết cho mỗi request có thể tạo I/O và CPU đáng kể. Tracing với sampling 100% hoặc export đồng bộ cũng có thể làm generator chậm. Báo cáo percentile có thể tiêu tốn bộ nhớ nếu công cụ giữ dữ liệu thô quá lâu.

Biện pháp:

- Dùng metric tổng hợp cho mọi request và log chi tiết cho lỗi hoặc mẫu đại diện.
- Ghi log bất đồng bộ hoặc theo batch nếu công cụ hỗ trợ.
- Cấu hình sampling rõ ràng và giữ cùng tỷ lệ giữa các lần chạy.
- Theo dõi disk I/O và queue của log exporter.
- Đảm bảo công cụ không ghi toàn bộ response body ngoài nhu cầu.
- Tách chi phí đo lường khỏi workload nếu có thể, nhưng vẫn ghi rõ cách làm.

## 6. Ước lượng năng lực generator trước khi chạy

Không nên chọn số generator chỉ theo kinh nghiệm hoặc theo số lượng máy có sẵn. Hãy ước lượng tài nguyên dựa trên workload và xác minh bằng một lần calibration.

### 6.1. Ước lượng concurrency

Trong trạng thái tương đối ổn định, định luật Little cho phép ước lượng số request in-flight:

Concurrency trung bình ≈ arrival rate × response time trung bình.

Ví dụ, nếu generator phát 400 request/giây và thời gian phản hồi trung bình là 0,25 giây:

Concurrency trung bình ≈ 400 × 0,25 = 100 request đang in-flight.

Nếu latency tăng lên 1 giây trong treatment, số request in-flight có thể tăng xấp xỉ 400 ở cùng arrival rate. Generator phải có đủ connection, memory và worker để giữ tải đó. Công thức là ước lượng trong điều kiện tương đối ổn định; khi queue tăng hoặc traffic biến động nhanh, cần đo concurrency thực tế.

### 6.2. Ước lượng network

Tính tổng request bytes và response bytes theo request mix. Cộng thêm overhead giao thức, TLS, retransmission và lưu lượng telemetry. So sánh với năng lực NIC và network path, có dự phòng cho burst.

Nếu response có kích thước phân bố rộng, không chỉ dùng kích thước trung bình. Một tỷ lệ nhỏ response rất lớn có thể làm memory và network receive tăng đột biến.

### 6.3. Calibration theo từng mức tải

Chạy thử theo các bước tăng dần, ví dụ 10%, 25%, 50%, 75% và 100% mức tải mục tiêu. Ở mỗi mức, ghi:

- Offered rate và achieved rate.
- Scheduled-to-start lag.
- Sent, received và completed throughput.
- CPU, memory, network, sockets và worker queue.
- Client-side latency và server-side latency.
- Error, timeout và dropped request.

Mục tiêu là tìm vùng generator có thể duy trì workload với headroom đủ lớn. Không có một ngưỡng CPU hoặc memory duy nhất áp dụng cho mọi công cụ; mức an toàn phụ thuộc khả năng burst, thời lượng, GC, network và biến động workload. Hãy xác định ngưỡng vận hành cho chính môi trường thử nghiệm và kiểm chứng bằng số liệu.

### 6.4. Dự phòng năng lực

Generator không nên chạy sát giới hạn trong control run vì treatment có thể làm response chậm hơn, tăng in-flight request và tăng chi phí xử lý response. Cần có headroom cho:

- Tăng latency và số request đang chờ.
- Response body lớn hơn hoặc nhiều lỗi hơn.
- TLS reconnect và retry.
- Tác vụ thống kê, log và export.
- Burst ngắn hoặc biến động request mix.

Nếu cần nhiều generator, chia đều workload và ghi cấu hình từng worker. Một worker yếu hoặc mất kết nối có thể tạo ra một phần tải thấp hơn dự kiến dù tổng cấu hình vẫn đúng.

## 7. Phân phối tải qua nhiều generator

Khi một máy không đủ năng lực, có thể chạy nhiều generator độc lập. Cần bảo đảm tổng offered load, lịch phát và dữ liệu được phân phối đúng.

### 7.1. Phân chia tốc độ

Nếu mục tiêu tổng là 1.000 request/giây và có 4 generator, có thể phân bổ 250 request/giây mỗi máy. Nhưng tổng thực tế phải dựa trên số liệu từng máy, không chỉ phép chia cấu hình.

Ghi:

- Generator ID và host.
- Target rate từng worker.
- Actual started/sent/completed rate.
- CPU, memory, network và socket từng worker.
- Worker heartbeat và thời điểm bắt đầu/kết thúc.
- Request ID range hoặc seed để tránh trùng dữ liệu.

### 7.2. Đồng bộ bắt đầu và lịch phát

Nếu các generator bắt đầu lệch nhau, tổng tải có thể tăng dần thay vì tạo đúng burst đã thiết kế. Cần có cơ chế barrier hoặc lịch bắt đầu chung, đồng thời đo độ lệch thực tế.

Dùng timestamp UTC để đối chiếu giữa máy. Với đo duration trong cùng một máy, ưu tiên clock monotonic. Nếu clock skew đáng kể, không ghép time series từ nhiều generator mà không hiệu chỉnh hoặc ghi độ bất định.

### 7.3. Tránh coordinator trở thành bottleneck

Một controller trung tâm có thể trở thành điểm nghẽn khi liên tục gửi lệnh, phân phối payload hoặc nhận kết quả từng request. Ưu tiên để worker tự thực thi lịch đã nhận và gửi metric tổng hợp theo batch. Theo dõi CPU, network, queue và heartbeat của controller.

Không nên truyền toàn bộ response qua controller nếu worker có thể tổng hợp cục bộ. Điều đó giảm tải điều phối và giúp dữ liệu đo ít bị ảnh hưởng bởi kênh thu thập.

### 7.4. Kiểm tra phân phối không đồng đều

Một số generator có thể nhận workload nặng hơn do phân bố dữ liệu, tenant hoặc payload. Hãy so sánh achieved rate và tài nguyên theo worker. Nếu một worker bị bão hòa trong khi các worker khác còn dư, tổng tải sẽ bị giới hạn bởi worker yếu hoặc cách phân phối.

Phân phối request theo hash, round-robin hoặc theo shard tùy mục tiêu. Ghi thuật toán và seed để tái lập. Nếu kiểm thử hot key, sự không đồng đều có thể là một phần của workload cần mô phỏng, không phải lỗi phân phối.

## 8. Đo latency đúng ở cả client và server

### 8.1. Client-side latency

Client-side latency thường đo từ lúc client bắt đầu request đến khi nhận đủ response theo định nghĩa của công cụ. Nó có thể bao gồm:

- Chờ worker hoặc connection pool.
- DNS, TCP và TLS nếu cần thiết lập mới.
- Thời gian gửi request.
- Thời gian truyền và xử lý tại SUT.
- Thời gian truyền response.
- Giải nén, parse hoặc xác minh response nếu công cụ tính vào thời gian.

Cần ghi rõ mốc bắt đầu và kết thúc. Nếu thời gian chờ nội bộ generator không được tính, báo cáo có thể bỏ qua phần trễ trước khi request thực sự được gửi.

### 8.2. Server-side latency

Server-side latency được đo tại gateway hoặc service theo mốc xử lý nội bộ. Nó thường loại trừ một phần thời gian client-side như DNS hoặc thời gian xếp hàng ở generator.

So sánh client và server:

- Client latency tăng, server latency ổn định: kiểm tra generator queue, network, DNS, TLS hoặc response transfer.
- Cả hai tăng tương tự: SUT hoặc dependency có thể đang chậm.
- Server nhận ít request hơn offered rate: kiểm tra generator, network và gateway ingress.
- Server hoàn tất ít hơn số request nhận: kiểm tra xử lý nội bộ, queue và dependency.

Hai phép đo không nhất thiết bằng nhau vì khác mốc và phạm vi. Cần dùng trace hoặc request ID để ghép các quan sát tương ứng.

### 8.3. Ghi thời điểm scheduled và actual start

Với open workload, lưu thời điểm request dự kiến được phát và thời điểm thực sự bắt đầu gửi. Chênh lệch này là schedule lag.

Nếu schedule lag tăng dần, generator đang không theo kịp arrival schedule hoặc scheduler bị trễ. Khi đó latency tính từ actual start có thể vẫn đẹp, nhưng trải nghiệm theo lịch đến đã xấu đi.

Báo cáo nên lưu cả:

- Scheduled-to-start delay.
- Client request duration.
- Server processing duration.
- End-to-end business completion time.

Không cộng hoặc so sánh các thời lượng này nếu chúng có điểm bắt đầu/kết thúc khác nhau mà không giải thích.

## 9. Quy trình xác minh generator không phải nút thắt

### Bước 1: Xác định workload và tiêu chí

Ghi target arrival rate, request mix, payload, response size, concurrency, duration, mô hình open/closed và các SLI cần đo. Xác định trước mức sai lệch offered-versus-achieved chấp nhận được.

### Bước 2: Kiểm tra máy phát và công cụ

Xác minh CPU, memory, network, socket, file descriptor, connection pool, event loop, log và telemetry. Ghi phiên bản công cụ, runtime, cấu hình worker và giới hạn hệ điều hành/container.

### Bước 3: Chạy calibration thấp

Bắt đầu ở mức tải thấp để xác nhận request đúng, response đúng, dữ liệu có thể đối soát và metric hai phía được thu thập. Tăng dần tải và quan sát thời điểm generator bắt đầu có schedule lag hoặc tài nguyên tiến gần giới hạn.

### Bước 4: Kiểm tra đường đi và chi phí client

Xác định DNS, TLS, keep-alive, compression, response parsing và assertion có thuộc phạm vi đo không. Chuẩn hóa cấu hình giữa các lần chạy. Nếu cần tách riêng chi phí generator, tạo benchmark client hoặc endpoint thử phù hợp và ghi rõ giới hạn của benchmark đó.

### Bước 5: Chạy control run

Không inject fault mục tiêu. Duy trì workload theo kế hoạch và ghi offered, started, sent, SUT received, completed, failed và dropped. Theo dõi cả generator lẫn SUT trong cùng cửa sổ thời gian.

### Bước 6: Kiểm tra headroom và tính ổn định

Xác nhận generator không bị saturation, schedule lag không tăng không kiểm soát, network còn dư địa và worker không mất heartbeat. Nếu chạy soak, theo dõi memory, GC, socket và log queue theo thời gian.

### Bước 7: Chạy thử với nhiều generator nếu cần

Tăng số worker và phân chia tổng tải. So sánh tổng achieved rate, SUT resource và latency. Nếu thêm generator làm achieved load tăng đáng kể trong khi SUT chưa bão hòa, generator đơn có thể đã là giới hạn.

### Bước 8: Đối chiếu sau lần chạy

Kiểm tra số request theo từng giai đoạn, client/server latency, error, dropped, dữ liệu và queue. Phân loại lần chạy là valid, invalid hoặc inconclusive. Không dùng kết quả invalid để kết luận năng lực SUT.

## 10. Chẩn đoán qua các mẫu số liệu

| Mẫu quan sát | Khả năng cần điều tra | Bước xác minh |
|---|---|---|
| Scheduled rate cao, started rate thấp; CPU generator cao | Generator không lập lịch hoặc tạo request kịp | Profile worker, giảm chi phí parse/log, scale generator |
| Started rate đủ nhưng sent rate thấp; connection wait cao | Connection pool, socket hoặc network client | Kiểm tra pool, ephemeral port, DNS và connection reuse |
| Sent rate đủ, SUT received thấp | Network path, gateway ingress hoặc cách đo sent/received | Ghép request ID, kiểm tra packet/ingress metrics |
| SUT received gần offered, completed thấp; server latency tăng | SUT hoặc dependency bão hòa | Kiểm tra queue, CPU, pool và dependency |
| Client latency cao, server latency bình thường | Generator queue, network, TLS hoặc response transfer | So sánh schedule lag và trace |
| Thêm generator làm throughput tăng, SUT còn dư tài nguyên | Generator trước đó là giới hạn | Lặp lại với tổng tải và cấu hình cố định |
| Thêm generator không tăng throughput, SUT saturation cao | SUT có thể là giới hạn | Scale hoặc tối ưu SUT trong thí nghiệm riêng |
| Generator network bão hòa, CPU thấp | NIC hoặc network path là giới hạn | Đo byte rate, packet drop và phân bố response |
| Memory generator tăng theo thời gian, GC pause tăng | Buffer/response/log tích lũy | Profile allocation, giới hạn lưu response và kiểm tra leak |
| Latency report đẹp nhưng scheduled-to-start lag tăng | Latency bị đo từ actual send, bỏ qua delay trước đó | Báo schedule lag và kiểm tra coordinated omission |

Mỗi mẫu chỉ gợi ý hướng điều tra. Xác nhận bằng dữ liệu tương ứng và tránh thay đổi đồng thời nhiều yếu tố trong lúc chẩn đoán.

## 11. Tiêu chí chấp nhận một lần load test

Một lần chạy có thể đánh giá SUT khi generator đã chứng minh đủ năng lực và telemetry đầy đủ.

Các tiêu chí nên xác định trước:

- Achieved arrival rate nằm trong sai số cho phép so với offered load.
- Scheduled-to-start lag nằm trong giới hạn đã định.
- Số request dropped/skipped do generator bằng 0 hoặc nằm trong ngưỡng có giải thích.
- Generator không bị CPU, memory, network, socket hoặc worker saturation.
- Tất cả worker duy trì heartbeat và hoàn tất cửa sổ chạy.
- SUT received rate được đo hoặc có phương pháp đối chiếu đáng tin cậy.
- Client-side và server-side latency có định nghĩa rõ.
- Tỷ lệ sampling và metric collection nhất quán.
- Request mix, payload và dữ liệu đúng kế hoạch.
- Kết quả giao dịch được đối soát.
- Không có sự kiện nền làm mất tính hợp lệ của lần chạy.

Nếu generator không đạt tiêu chí, kết quả nên được đánh dấu invalid hoặc inconclusive cho mục tiêu đo năng lực SUT. Dữ liệu vẫn có thể hữu ích để chẩn đoán generator, nhưng không nên diễn giải thành giới hạn của dịch vụ.

### 11.1. Ví dụ tiêu chí định lượng

Giả sử mục tiêu là 600 request/giây trong cửa sổ steady-state. Nhóm có thể đặt tiêu chí minh họa:

| Chỉ số | Tiêu chí ví dụ |
|---|---|
| Achieved start rate | Ít nhất 99% offered rate trong cửa sổ đo |
| Schedule lag p99 | Không vượt 20 ms |
| Dropped trước khi gửi | 0 |
| Generator CPU | Dưới ngưỡng vận hành đã calibration |
| Generator network | Không vượt 70% capacity đã xác minh |
| Worker availability | Tất cả worker hoạt động trong cửa sổ đo |
| SUT received rate | Sai lệch được giải thích và đối chiếu với ingress |
| Data reconciliation | Không thiếu/trùng ngoài tiêu chí nghiệp vụ |

Các ngưỡng chỉ minh họa, không phải chuẩn chung. Chọn ngưỡng theo công cụ, môi trường, burst profile và độ chính xác cần thiết. Đặc biệt, không dùng một giới hạn CPU cố định cho mọi generator.

## 12. Mẫu cấu hình và báo cáo generator

Mẫu YAML dưới đây giúp ghi rõ năng lực và số liệu của bộ phát tải. Thay placeholder bằng giá trị thực:

~~~yaml
load_test:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  scenario: "<workload-scenario>"
  model: "open | closed"
  duration: "<steady-state duration>"

workload:
  offered_rate_per_second: "<target>"
  concurrency_target: "<target>"
  request_mix: "<business-flow ratios>"
  request_bytes_profile: "<size distribution>"
  response_bytes_profile: "<size distribution>"
  connection_policy: "<keep-alive or connection-per-request>"
  tls: "<enabled and handshake policy>"
  think_time: "<if applicable>"

generators:
  - id: "generator-1"
    host: "<host-id>"
    worker_count: "<count>"
    cpu_limit: "<limit>"
    memory_limit: "<limit>"
    network_capacity: "<verified capacity>"
    target_rate_per_second: "<assigned rate>"

generator_observation:
  scheduled_requests: "<count>"
  started_requests: "<count>"
  sent_requests: "<count>"
  dropped_requests: "<count>"
  schedule_lag_p99: "<duration>"
  cpu_peak: "<value>"
  memory_peak: "<value>"
  network_tx_rx: "<bytes per second>"
  open_connections_peak: "<count>"
  file_descriptors_peak: "<count>"
  worker_heartbeat_gaps: "<count>"

sut_observation:
  received_requests: "<count>"
  completed_requests: "<count>"
  server_latency_p95_p99: "<values>"
  error_rate: "<value>"
  queue_depth_peak: "<value>"
  dependency_latency: "<summary>"

assessment:
  generator_capacity_valid: "pass | fail | inconclusive"
  offered_vs_achieved_deviation: "<value>"
  sut_result_valid: "pass | fail | inconclusive"
  limitations: ["<known evidence gaps>"]
~~~

Mỗi generator cần có record riêng nếu worker khác nhau về host, giới hạn hoặc workload. Tổng rate phải được tính từ số liệu thực tế của từng worker; không chỉ cộng các target rate.

## 13. Những sai lầm thường gặp

- **Chỉ nhìn CPU SUT:** bỏ qua generator đã cạn network hoặc socket. Thu thập metric hai phía.
- **Tin vào target rate:** cấu hình 1.000 request/giây không chứng minh đã phát đủ. So sánh scheduled, started, sent, received và completed.
- **Chỉ nhìn latency client:** không biết thời gian nằm ở generator, network hay SUT. Ghép client metric với server metric và trace.
- **Dùng closed workload cho arrival rate cố định:** tốc độ request giảm khi SUT chậm, có thể che giấu tail latency. Chọn mô hình theo câu hỏi và ghi coordinated omission.
- **Không đo schedule lag:** latency tính từ lúc gửi có thể đẹp dù request đã chờ lâu trước đó. Lưu scheduled-to-start delay.
- **Ghi log mọi response:** generator tiêu tốn CPU, memory và disk để ghi dữ liệu. Dùng metric tổng hợp và log chi tiết có chọn lọc.
- **Bỏ qua response size:** client nhận và parse response lớn có thể là giới hạn. Ghi byte rate và chi phí xử lý response.
- **Tạo quá nhiều connection ngắn hạn:** làm cạn socket hoặc ephemeral port. Chuẩn hóa keep-alive hoặc thiết kế riêng bài test connection churn.
- **Scale generator nhưng không ghi phân bổ:** một worker có thể gánh phần lớn tải. Theo dõi achieved rate và tài nguyên theo worker.
- **Để controller trung tâm xử lý từng response:** controller trở thành bottleneck. Tổng hợp tại worker và gửi batch khi phù hợp.
- **Không kiểm tra dữ liệu:** throughput cao nhưng giao dịch sai hoặc trùng. Đối soát kết quả nghiệp vụ.
- **Dùng lần chạy generator-invalid để đánh giá SUT:** kết luận năng lực sai. Đánh dấu invalid/inconclusive và chạy lại sau calibration.

## 14. Checklist trước khi công nhận kết quả

- [ ] Mục tiêu tải, request mix, payload và mô hình open/closed được ghi rõ.
- [ ] Offered load và các mốc scheduled, started, sent, received, completed được phân biệt.
- [ ] Generator có đủ CPU, memory, network, socket, file descriptor và worker capacity.
- [ ] Schedule lag và dropped request được đo.
- [ ] TLS, DNS, keep-alive, compression và response parsing được chuẩn hóa.
- [ ] Client-side latency và server-side latency có định nghĩa riêng.
- [ ] Coordinated omission được xem xét phù hợp với mô hình tải.
- [ ] Máy phát tải không trở thành nút thắt trong calibration.
- [ ] Nhiều generator được phân phối và đồng bộ đúng nếu có.
- [ ] Controller và telemetry pipeline không giới hạn thí nghiệm.
- [ ] Metric hai phía có cùng run ID và cửa sổ thời gian.
- [ ] Dữ liệu và giao dịch được đối soát sau lần chạy.
- [ ] Tiêu chí valid/invalid/inconclusive được xác định trước.
- [ ] Artifact và cấu hình đủ để tái lập lần chạy.

Một kết quả load test chỉ đáng tin khi generator tạo được đúng workload đã định và SUT nhận, xử lý lượng tải đó trong điều kiện quan sát được. Bằng cách đo offered load, achieved load, schedule lag, tài nguyên generator và latency hai phía; kiểm tra coordinated omission; calibration và scale worker có kiểm soát; nhóm có thể phân biệt giới hạn của bộ phát tải với giới hạn của dịch vụ. Điều đó giúp các kết luận về throughput, SLI/SLO, fault injection và khả năng chịu lỗi phản ánh đúng hành vi của hệ thống được kiểm thử.
