# Đối chiếu khởi động mới với tiến trình đã chạy lâu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hành vi của tiến trình mới khởi động với tiến trình đã phục vụ tải trong thời gian dài.
- Nhận biết ảnh hưởng của warm-up, JIT, cache, connection pool và các trạng thái tạm thời sau restart.
- Phát hiện suy giảm tích lũy như rò rỉ bộ nhớ, tăng thread/file descriptor, backlog, cache phình to hoặc kết nối hết hạn.
- Thiết kế phép so sánh có kiểm soát giữa tiến trình mới và tiến trình đã chạy lâu.
- Đánh giá đồng thời hiệu năng, tính đúng dữ liệu, SLI/SLO và khả năng phục hồi trong các giai đoạn của vòng đời tiến trình.

## 1. Vì sao phải so sánh tiến trình mới với tiến trình chạy lâu

Một bài kiểm thử ngắn thường bắt đầu bằng cách khởi động ứng dụng, gửi một lượng tải rồi đo latency, throughput và tỷ lệ lỗi. Kết quả đó mô tả một giai đoạn rất cụ thể của vòng đời tiến trình. Sau nhiều giờ hoặc nhiều ngày phục vụ, tiến trình có thể có trạng thái khác: mã đã được JIT biên dịch, cache đã được làm nóng, connection pool đã được sử dụng và tái tạo, hàng đợi đã trải qua nhiều chu kỳ, tác vụ định kỳ đã chạy và tài nguyên có thể đã tích lũy.

Vì vậy, cùng một workload có thể tạo ra kết quả khác nhau tùy thời điểm đo. Một tiến trình mới có thể chậm vì cache trống hoặc JIT chưa tối ưu. Một tiến trình đã chạy lâu có thể nhanh hơn nhờ trạng thái đã được làm nóng, nhưng cũng có thể chậm và kém ổn định hơn do rò rỉ tài nguyên, cache tăng không giới hạn, kết nối cũ hoặc tác vụ nền bị dồn lại.

Kiểm thử độ tin cậy cần trả lời hai câu hỏi riêng:

1. **Sau khi khởi động, hệ thống có đạt trạng thái phục vụ ổn định trong thời gian chấp nhận được không?** Đây là câu hỏi về startup, warm-up và khả năng tiếp nhận tải ban đầu.
2. **Sau khi phục vụ liên tục trong thời gian dài, hệ thống có tiếp tục đáp ứng đúng và nằm trong SLO không?** Đây là câu hỏi về suy giảm tích lũy, trạng thái lâu dài và phục hồi.

Không nên dùng kết quả của một giai đoạn để đại diện cho toàn bộ vòng đời. Một dịch vụ có thể đạt p95 tốt sau warm-up nhưng bị rò rỉ bộ nhớ sau 12 giờ; một dịch vụ khác có thể ổn định sau nhiều ngày nhưng gây lỗi timeout trong vài phút đầu sau khi restart.

## 2. Những trạng thái thay đổi theo tuổi của tiến trình

Tuổi của tiến trình là thời gian kể từ khi process được tạo. Nó không đồng nghĩa với tuổi của hệ thống hoặc tuổi của dữ liệu. Một process mới có thể kết nối tới database, cache hoặc broker đã tồn tại lâu; ngược lại, process cũ có thể vừa được chuyển sang node mới hoặc phụ thuộc vừa được restart. Khi thiết kế thử nghiệm, cần ghi rõ trạng thái nào được làm mới và trạng thái nào được giữ lại.

| Thành phần/trạng thái | Tiến trình mới khởi động | Tiến trình đã chạy lâu | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| JIT và runtime | Một số đường mã chưa được biên dịch hoặc tối ưu đầy đủ. | Đường mã thường dùng có thể đã được tối ưu; profile runtime đã tích lũy. | Latency đầu phiên cao hoặc thay đổi theo giai đoạn warm-up. |
| Cache trong bộ nhớ | Cache rỗng hoặc chỉ có một phần dữ liệu. | Cache có dữ liệu nóng, nhưng có thể tăng kích thước hoặc chứa mục cũ. | Cache miss lúc startup; memory growth, stale data hoặc eviction khi chạy lâu. |
| Connection pool | Kết nối được tạo dần theo nhu cầu. | Kết nối được tái sử dụng; một số kết nối có thể cũ hoặc hết hạn. | Connection storm sau restart, stale connection, pool leak hoặc timeout. |
| Heap và garbage collection | Heap còn ít đối tượng ứng dụng; GC profile chưa đại diện cho tải ổn định. | Đối tượng sống lâu, phân bố tuổi và chu kỳ GC đã thay đổi. | Rò rỉ đối tượng, GC pause tăng hoặc heap sau GC tăng dần. |
| Thread và file descriptor | Số luồng và handle ban đầu thường thấp. | Có thể tăng do task, listener, socket hoặc resource không được đóng. | Thread leak, FD leak, cạn giới hạn hệ điều hành. |
| Hàng đợi và tác vụ nền | Backlog ban đầu có thể bằng không. | Job định kỳ, retry và backlog đã trải qua nhiều chu kỳ. | Hàng đợi tích tụ, retry storm, job trùng hoặc bỏ lỡ. |
| DNS, TLS và credential | Cache DNS và kết nối TLS mới được tạo. | DNS cache, session, certificate hoặc credential có thể gần hết hạn. | Địa chỉ cũ, handshake lỗi, token/certificate hết hạn giữa phiên chạy. |
| Trạng thái nghiệp vụ | Process mới chưa có trạng thái local từ request trước. | Có thể giữ session, cache hoặc buffer tạm thời. | Mất trạng thái chưa ghi bền vững khi restart hoặc dữ liệu local không nhất quán. |

Điểm quan trọng là phân biệt **trạng thái local của process** với **trạng thái bền vững bên ngoài process**. Restart có thể xóa cache trong bộ nhớ và thread local, nhưng thường không xóa dữ liệu trong database, broker hoặc object storage. Một bài so sánh chỉ có ý nghĩa khi ghi rõ các trạng thái này.

## 3. Hành vi của tiến trình mới: startup và warm-up

### 3.1 Startup không chỉ là process đã tồn tại

Một tiến trình có thể đã khởi động nhưng chưa sẵn sàng phục vụ đầy đủ. Các bước startup thường gồm đọc cấu hình, khởi tạo dependency injection, mở kết nối, nạp metadata, khôi phục checkpoint, đăng ký consumer và chạy health check. Nếu readiness được bật quá sớm, load balancer có thể gửi traffic khi dependency hoặc cache chưa sẵn sàng.

Hãy phân biệt các mốc:

- **Process start:** hệ điều hành tạo process hoặc container bắt đầu chạy.
- **Application initialized:** ứng dụng đã hoàn thành các bước khởi tạo bắt buộc.
- **Ready:** dịch vụ đáp ứng điều kiện nhận traffic theo hợp đồng readiness.
- **Warm:** các đường xử lý thường dùng đã đạt trạng thái vận hành đại diện, chẳng hạn cache nóng hoặc JIT đã ổn định.

Ready và warm không nhất thiết là cùng một thời điểm. Không nên trì hoãn readiness vô hạn chỉ để cache đầy; thay vào đó, xác định chức năng nào bắt buộc sẵn sàng và chức năng nào có thể warm dần sau khi nhận traffic.

### 3.2 Warm-up có thể ảnh hưởng kết quả đo

Trong runtime có JIT, mã được thực thi nhiều lần có thể được biên dịch tối ưu sau một giai đoạn. Cache cũng cần request thực tế hoặc preload để có dữ liệu. Connection pool có thể mở rộng dần. Vì vậy, latency trong vài phút đầu thường không đại diện cho steady state.

Một bài benchmark nên tách rõ:

1. **Warm-up period:** tạo tải đại diện nhưng không đưa vào cửa sổ đo chính.
2. **Measurement period:** đo khi các chỉ số đã đạt điều kiện ổn định đã định trước.
3. **Cool-down hoặc recovery period:** giảm tải và quan sát hệ thống trở về trạng thái bình thường.

Điều kiện kết thúc warm-up nên dựa trên metric, không chỉ dựa vào một số phút cố định. Ví dụ, p95 và throughput của các cửa sổ liên tiếp không còn biến động lớn, tỷ lệ cache hit ổn định và GC không còn thay đổi mạnh. Ngưỡng cụ thể phải phù hợp với workload và SLO.

### 3.3 Restart có thể tạo ra tải phụ

Khi nhiều instance restart cùng lúc, chúng có thể đồng thời mở kết nối database, nạp cache, đăng ký consumer hoặc thực hiện health check. Hiện tượng này tạo connection storm hoặc cache stampede, làm phụ thuộc quá tải ngay cả khi lưu lượng người dùng chưa tăng.

Kiểm thử cần xem xét:

- Khởi động đồng thời và khởi động lần lượt theo rolling deployment.
- Readiness/liveness probe có phản ánh đúng trạng thái ứng dụng không.
- Có giới hạn tốc độ tạo kết nối, retry có backoff và jitter không.
- Cache có preload hoặc single-flight để tránh nhiều request cùng nạp một dữ liệu không.
- Hệ thống có duy trì đủ capacity khi một phần instance đang khởi động không.

## 4. Hành vi của tiến trình đã chạy lâu

### 4.1 Suy giảm tài nguyên tích lũy

Một số lỗi chỉ xuất hiện sau nhiều chu kỳ xử lý:

- Đối tượng không còn cần thiết vẫn được tham chiếu, làm heap sau GC tăng dần.
- Thread, timer, executor hoặc listener được tạo nhưng không được dừng.
- File descriptor, socket hoặc database connection không được đóng hoặc trả về pool.
- Cache tăng cardinality theo người dùng hoặc khóa mà không có eviction phù hợp.
- Hàng đợi retry và tác vụ nền tích tụ nhanh hơn khả năng xử lý.
- Log buffer, metric label hoặc trace exporter giữ quá nhiều dữ liệu trong bộ nhớ.

Để phát hiện, hãy quan sát xu hướng theo thời gian, không chỉ một giá trị tại cuối bài test. Ví dụ, RSS tăng đều có thể do workload tăng; cần so sánh với tải, heap sau GC, native memory và số connection để xác định nguyên nhân. Heap tăng trong lúc tải tăng chưa đủ chứng minh rò rỉ; dấu hiệu mạnh hơn là heap sau GC hoặc số đối tượng sống tăng liên tục khi tải đã ổn định.

### 4.2 Trạng thái và phụ thuộc hết hạn

Process chạy lâu có thể giữ các thông tin tạm thời lâu hơn dự kiến: DNS cache, connection pool, credential, token, TLS session hoặc metadata cấu hình. Một hệ thống có thể hoạt động tốt trong giờ đầu rồi lỗi khi certificate hoặc token hết hạn, DNS thay đổi, hoặc pool giữ kết nối đã bị server đóng.

Kiểm thử chạy dài hạn nên bao phủ ít nhất một chu kỳ hết hạn quan trọng nếu điều đó nằm trong phạm vi bài test. Nếu không thể chờ đến chu kỳ thật, có thể dùng môi trường thử nghiệm với thời hạn ngắn hơn hoặc mô phỏng phản hồi hết hạn, nhưng phải ghi rõ đó là mô phỏng.

### 4.3 Tác vụ định kỳ và chu kỳ nghiệp vụ

Một số lỗi chỉ lộ ra khi scheduler chạy qua nhiều chu kỳ: job bị chạy trùng, checkpoint không cập nhật, retry tăng dần, tác vụ dọn dẹp xóa nhầm dữ liệu hoặc lịch chạy bị lệch khi đổi múi giờ. Cần kiểm tra kết quả của nhiều chu kỳ và đối soát dữ liệu sau mỗi giai đoạn.

Nếu dịch vụ tiêu thụ message, hãy theo dõi consumer lag, số lần redelivery, dead-letter queue và thời gian xử lý backlog. Nếu dịch vụ chạy batch, kiểm tra tính idempotent khi job được retry hoặc process bị restart giữa chừng.

## 5. Ma trận so sánh công bằng

Để so sánh một process mới với process chạy lâu, cần xác định rõ yếu tố nào được giữ cố định. Một thiết kế đơn giản có thể gồm ba trạng thái:

| Trạng thái thử nghiệm | Cách chuẩn bị | Câu hỏi chính |
| --- | --- | --- |
| Fresh start | Khởi động process mới, ghi lại trạng thái dependency và cache bên ngoài. | Startup, readiness và hiệu năng ban đầu ra sao? |
| Warm steady state | Chạy workload đại diện cho đến khi các metric ổn định. | Năng lực phục vụ trong điều kiện bình thường là bao nhiêu? |
| Aged process | Tiếp tục cùng process qua thời gian dài, chu kỳ job và tải đã định. | Có suy giảm, tích lũy tài nguyên hoặc lỗi theo thời gian không? |

Nếu muốn đo tác động riêng của tuổi process, không thay đổi đồng thời phiên bản ứng dụng, cấu hình, loại máy, dữ liệu và tải. Dùng cùng workload profile, payload mix, giới hạn tài nguyên và môi trường. Ghi lại các khác biệt không thể tránh như cache state hoặc số kết nối, vì đó có thể chính là biến đang nghiên cứu.

### 5.1 Không nhầm tuổi process với tuổi cache hoặc tuổi hệ thống

Có thể dùng các lần chạy sau để tách nguyên nhân:

- **Process mới, cache ngoài còn nóng:** restart ứng dụng nhưng giữ Redis hoặc cache dùng chung. Phép thử này tách ảnh hưởng của process khỏi cache bên ngoài.
- **Process mới, cache ngoài lạnh:** làm mới cache dùng chung trong môi trường thử nghiệm rồi khởi động ứng dụng. Phép thử này đo tác động cold cache, nhưng cần kiểm soát rủi ro tải lên nguồn dữ liệu.
- **Process cũ, cache local đã nóng:** tiếp tục dùng process hiện tại sau warm-up.
- **Process cũ sau nhiều chu kỳ:** tiếp tục chạy qua job định kỳ, thời gian hết hạn và các tình huống lỗi đã định.

Không xóa cache hoặc dữ liệu dùng chung trong môi trường đang phục vụ người dùng để tạo trạng thái cold. Các thao tác làm sạch dữ liệu phải nằm trong môi trường thử nghiệm và có phạm vi rõ ràng.

### 5.2 Thứ tự chạy và lặp lại

Nếu luôn chạy fresh trước rồi aged sau, khác biệt có thể đến từ thay đổi môi trường hoặc thời gian trong ngày. Khi có thể, lặp lại phép thử trên các instance tương đương, luân phiên thứ tự chạy hoặc dùng nhiều lần lặp để giảm ảnh hưởng của biến ngoại lai.

Ghi rõ thời điểm, phiên bản, image digest, cấu hình, node, số replica, tải, trạng thái cache và các event trong suốt phép thử. Nếu một instance bị reschedule sang node khác, ghi nhận thay đổi đó trước khi so sánh.

## 6. Chỉ số cần đối chiếu

Không chỉ so sánh CPU và latency trung bình. Hãy chọn metric theo cả hiệu năng, độ tin cậy và tính đúng dữ liệu.

| Nhóm | Metric hoặc bằng chứng | Cách diễn giải |
| --- | --- | --- |
| Khởi động | Process start time, time-to-ready, time-to-first-success | Phân biệt process tồn tại với khả năng hoàn thành giao dịch đúng. |
| Latency | p50, p95, p99, max và timeout theo endpoint/nghiệp vụ | Xác định tail latency và thời điểm suy giảm. |
| Throughput | Arrival rate, completion rate, successful business operations | Đảm bảo request hoàn tất đúng, không chỉ được nhận. |
| Bộ nhớ | Heap used/after GC, RSS, native memory, allocation rate | Phát hiện xu hướng tăng tích lũy và phân biệt heap với memory ngoài heap. |
| Runtime | GC count/pause, thread count, deadlock, file descriptors | Phát hiện áp lực GC, thread leak hoặc cạn handle. |
| Kết nối | Pool active/idle/wait, connection creation, timeout, reset | Tìm pool exhaustion, kết nối cũ hoặc connection storm. |
| Cache | Hit/miss, eviction, size, entry count, stale response | Đánh giá warm-up và tăng trưởng cache theo tuổi process. |
| Hàng đợi | Queue depth, consumer lag, retry, dead-letter, oldest age | Phát hiện backlog và khả năng xử lý sau khi tải giảm. |
| Hạ tầng | CPU throttling, memory pressure, restart, disk/network errors | Phân biệt lỗi ứng dụng với giới hạn nền tảng. |
| Tính đúng | Bản ghi thiếu/trùng, giao dịch sai trạng thái, đối soát sự kiện | Xác nhận chạy lâu không làm sai lệch dữ liệu nghiệp vụ. |

Đánh giá SLI/SLO trên từng giai đoạn. Một process mới có thể tạm thời có latency cao nhưng vẫn đáp ứng time-to-ready đã cam kết; một process cũ có thể có throughput tốt nhưng vi phạm tỷ lệ giao dịch đúng do dữ liệu stale hoặc sự kiện trùng. Cần xem cả kết quả dịch vụ và kết quả nghiệp vụ.

## 7. Quy trình thiết kế bài kiểm thử

1. **Chọn luồng nghiệp vụ đại diện.** Xác định thao tác đọc/ghi, phụ thuộc, dữ liệu và bất biến cần giữ.
2. **Xác định trạng thái cần so sánh.** Ghi rõ process mới, warm steady state hay aged process; chỉ rõ cache, database, broker và dependency được làm mới hay giữ nguyên.
3. **Chốt workload.** Dùng cùng arrival rate hoặc cùng virtual users, payload mix, think time và thời lượng ở các lần so sánh tương ứng.
4. **Ghi baseline ban đầu.** Lưu metric runtime, tài nguyên, latency, throughput, queue depth và trạng thái dữ liệu trước khi bắt đầu.
5. **Warm-up có tiêu chí.** Định nghĩa điều kiện metric ổn định để bắt đầu measurement period; không tùy tiện loại bỏ giai đoạn chậm nếu mục tiêu là đo startup.
6. **Chạy dài hạn.** Giữ tải theo kế hoạch, đi qua các chu kỳ scheduler, cache expiration và connection lifetime cần kiểm tra.
7. **Tiêm lỗi có kiểm soát nếu phù hợp.** Ví dụ làm phụ thuộc timeout, restart một instance hoặc ngắt kết nối trong một cửa sổ xác định; quan sát cả process cũ và process mới sau phục hồi.
8. **Đối soát dữ liệu.** Kiểm tra giao dịch đã xác nhận, sự kiện, retry, bản ghi trùng/thiếu và trạng thái cuối cùng.
9. **So sánh và kết luận.** Đối chiếu các cửa sổ đo tương đương, xác định xu hướng, SLO vi phạm và bằng chứng hỗ trợ giả thuyết.

Đặt điều kiện dừng trước khi chạy, ví dụ tỷ lệ lỗi vượt ngưỡng, memory gần giới hạn, disk sắp đầy, backlog tăng không kiểm soát hoặc dữ liệu nghiệp vụ sai. Nếu chạm điều kiện dừng, ngừng tăng tải hoặc fault injection và thực hiện khôi phục theo runbook.

## 8. Ví dụ: so sánh checkout mới khởi động với checkout chạy 24 giờ

Giả sử dịch vụ checkout chạy trong JVM, sử dụng cache local, connection pool tới database và một scheduler dọn đơn chờ thanh toán.

**Lần chạy fresh:** triển khai một instance mới, giữ nguyên database và broker. Ghi thời gian từ process start đến readiness và giao dịch đầu tiên thành công. Chạy workload đại diện trong giai đoạn warm-up, sau đó đo p95/p99, throughput, cache hit, connection pool và GC.

**Lần chạy aged:** dùng cùng phiên bản và cấu hình, giữ process hoạt động qua 24 giờ với cùng profile tải theo chu kỳ. Bao gồm nhiều lần chạy scheduler và thời điểm credential/connection cần làm mới nếu nằm trong phạm vi thử nghiệm. Ghi metric định kỳ, đặc biệt heap sau GC, RSS, thread count, FD, cache size, pool wait và consumer lag.

**Đối chiếu:**

- Nếu fresh có p99 cao rồi giảm khi cache hit và JIT ổn định, đây có thể là warm-up effect. Kiểm tra time-to-stable và quyết định readiness có cần thay đổi không.
- Nếu aged có heap sau GC tăng qua từng cửa sổ trong khi tải ổn định, kiểm tra object retention và cache cardinality.
- Nếu aged tăng pool wait và connection reset, kiểm tra vòng đời connection, idle timeout, validation và retry.
- Nếu aged có queue depth tăng sau mỗi chu kỳ scheduler, kiểm tra job overlap, tốc độ xử lý và tính idempotent.
- Nếu restart làm lỗi tăng đột ngột trên các instance còn lại, kiểm tra connection storm, cache stampede và capacity dự phòng.
- Sau cùng, đối soát số đơn, trạng thái thanh toán và sự kiện phát ra. Không chấp nhận một kết quả latency tốt nếu dữ liệu bị thiếu hoặc trùng.

Ví dụ bảng kết quả có thể được ghi như sau; số liệu chỉ minh họa cách so sánh:

| Chỉ số | Fresh sau warm-up | Aged sau 24 giờ | Câu hỏi tiếp theo |
| --- | ---: | ---: | --- |
| p95 latency | 180 ms | 260 ms | Queue wait hoặc GC pause có tăng không? |
| p99 latency | 420 ms | 1.100 ms | Có tail latency theo chu kỳ job hoặc pool wait không? |
| Heap sau GC | 1,2 GB | 2,1 GB | Object nào được giữ lại và cache có giới hạn không? |
| Thread count | 95 | 148 | Có executor/listener được tạo lặp lại không? |
| Pool wait p95 | 4 ms | 75 ms | Kết nối có stale hoặc không được trả về pool không? |
| Giao dịch sai/trùng | 0 | 3 | Retry, scheduler hoặc xử lý sự kiện có vi phạm idempotency không? |

Chênh lệch chỉ là tín hiệu để điều tra. Cần nhiều lần chạy hoặc nhiều cửa sổ tương đương trước khi kết luận quan hệ nhân quả.

## 9. Phục hồi và tác động của restart

Restart là một biện pháp vận hành thường dùng, nhưng không tự động chứng minh lỗi đã được giải quyết. Restart có thể giải phóng tài nguyên local bị rò rỉ và tạm thời làm metric đẹp hơn. Nếu nguyên nhân vẫn còn, vấn đề sẽ tái xuất hiện sau một khoảng thời gian hoặc sau một số chu kỳ công việc.

Trong kiểm thử, hãy quan sát:

- Thời gian từ khi restart đến khi instance sẵn sàng và hoàn tất giao dịch đúng.
- Số request lỗi trong giai đoạn chuyển đổi và khả năng phân phối traffic sang instance còn khỏe.
- Kết nối, cache preload, consumer rebalance và backlog sau khi instance trở lại.
- Yêu cầu đang xử lý tại thời điểm restart có bị mất, xử lý trùng hoặc chuyển trạng thái không rõ ràng không.
- Tài nguyên có trở về mức bình thường sau restart và có tiếp tục tăng theo tuổi process không.

Nếu restart giải quyết tạm thời tình trạng cạn tài nguyên, hãy đo thời gian đến khi triệu chứng tái xuất hiện. Chu kỳ tái phát là bằng chứng quan trọng để đánh giá tốc độ tích lũy và đặt lịch cảnh báo, nhưng không thay thế việc tìm nguyên nhân gốc.

## 10. Những lỗi thường gặp khi đối chiếu

| Lỗi | Vì sao làm sai kết luận | Cách khắc phục |
| --- | --- | --- |
| So sánh fresh chưa warm-up với aged steady state | Trộn startup effect với tác động của tuổi process. | Báo cáo riêng startup, warm-up và steady-state; so sánh các cửa sổ tương đương. |
| Restart cả cache/database nhưng gọi đó là process mới | Nhiều trạng thái bị thay đổi cùng lúc nên không biết nguyên nhân đến từ đâu. | Ghi và kiểm soát riêng process state, cache state và persistent state. |
| Chỉ nhìn heap hiện tại | Heap có thể dao động theo GC và workload. | Theo dõi heap sau GC, allocation, RSS và xu hướng qua nhiều cửa sổ. |
| Dừng soak test trước chu kỳ job hoặc hết hạn quan trọng | Bỏ lỡ lỗi chỉ xuất hiện theo thời gian. | Chọn thời lượng bao phủ các chu kỳ liên quan hoặc mô phỏng có ghi rõ. |
| Dùng restart để che triệu chứng | Tài nguyên được giải phóng tạm thời nhưng lỗi tích lũy vẫn còn. | Đo thời gian tái phát và tìm resource/object giữ lại. |
| Chỉ so sánh latency trung bình | Tail latency, lỗi hiếm và sai lệch dữ liệu có thể bị che khuất. | So sánh p95/p99, tỷ lệ lỗi, queue, resource và kết quả nghiệp vụ. |
| Bỏ qua tải phụ sau restart | Connection storm hoặc cache stampede có thể gây sự cố mới. | Kiểm tra rolling restart, giới hạn retry và capacity dự phòng. |

## 11. Checklist trước khi chấp nhận kết quả

- [ ] Đã định nghĩa rõ process age và trạng thái của cache, database, broker, node cùng dependency.
- [ ] Đã tách mốc process start, application initialized, ready và warm.
- [ ] Warm-up và measurement period có tiêu chí bắt đầu/kết thúc rõ ràng.
- [ ] Workload, payload mix, tài nguyên và phiên bản được giữ tương đương giữa các lần so sánh.
- [ ] Đã theo dõi xu hướng heap sau GC, RSS, GC pause, thread, FD, connection pool, cache và queue.
- [ ] Thời lượng chạy bao phủ các chu kỳ job, retry hoặc hết hạn cần kiểm tra.
- [ ] Đã đánh giá connection storm, cache stampede và khả năng phục vụ khi restart.
- [ ] Đã kiểm tra giao dịch đang xử lý, dữ liệu bền vững và sự kiện sau restart.
- [ ] SLI/SLO được đánh giá riêng ở startup, steady state và aged process.
- [ ] Kết luận dựa trên nhiều cửa sổ đo tương đương và có bằng chứng tái hiện.

## Kết luận

Tiến trình mới thường chịu ảnh hưởng của startup, cache lạnh, JIT và việc tạo kết nối; tiến trình chạy lâu có thể hưởng lợi từ trạng thái đã warm nhưng cũng có nguy cơ tích lũy tài nguyên, dữ liệu cũ và lỗi theo chu kỳ. So sánh đáng tin cậy cần tách tuổi process khỏi trạng thái cache và dependency, giữ workload tương đương, đo xu hướng qua thời gian và xác minh dữ liệu nghiệp vụ sau restart. Nhờ vậy, kiểm thử có thể phát hiện cả vấn đề lúc khởi động lẫn suy giảm chỉ xuất hiện sau thời gian phục vụ dài.
