# Đo latency percentile và tránh sai lệch coordinated omission

## Vì sao cần đo latency đúng cách?

Load test không chỉ cần biết hệ thống xử lý được bao nhiêu request mỗi giây. Cần biết người gọi phải chờ bao lâu, đặc biệt ở phần đuôi phân phối khi một số request chậm hơn rất nhiều so với phần lớn request. Một benchmark báo p99 thấp nhưng bỏ sót các request lẽ ra phải được gửi trong lúc hệ thống bị nghẽn có thể tạo cảm giác an toàn sai.

Bài học này trình bày cách tính và diễn giải latency percentile, cách lưu phân phối bằng histogram, cách chọn mô hình phát tải open-loop hoặc closed-loop, và cách tránh coordinated omission. Mục tiêu là tạo phép đo phản ánh thời gian chờ mà client thực sự trải nghiệm dưới một arrival pattern xác định.

## 1. Latency và percentile

### 1.1. Latency là gì?

Latency là thời gian từ một mốc bắt đầu được định nghĩa đến một mốc hoàn tất. Với request-response, cần ghi rõ đang đo:

- Client-observed latency: từ lúc client bắt đầu gửi request đến khi nhận đủ response.
- Scheduled-to-completion latency: từ thời điểm request đáng lẽ được phát theo lịch đến khi nhận response; có thể bao gồm cả generator scheduling lag.
- Queue wait: thời gian request chờ worker, connection hoặc slot.
- Server processing time: thời gian server xử lý sau khi nhận request.
- Dependency latency: thời gian gọi database, HTTP service, broker hoặc filesystem.

Các mốc này trả lời những câu hỏi khác nhau. User-facing SLO thường quan tâm client-observed end-to-end latency. Scheduled-to-completion hữu ích trong open-loop load test vì nó không che đi việc load generator phát request trễ so với lịch.

### 1.2. Percentile là gì?

Percentile p là giá trị mà p phần trăm quan sát nằm bằng hoặc thấp hơn nó, theo quy ước quantile được chọn. Ví dụ p95 = 240 ms nghĩa là khoảng 95% request trong tập mẫu hoàn tất trong 240 ms hoặc ít hơn; khoảng 5% chậm hơn.

| Percentile | Cách đọc | Câu hỏi vận hành |
|---|---|---|
| p50 | Median | Request điển hình mất bao lâu? |
| p90 | 90% mẫu không vượt giá trị này | Phần chậm hơn bắt đầu ở mức nào? |
| p95 | 95% mẫu không vượt giá trị này | Tail latency có đang ảnh hưởng một nhóm đáng kể? |
| p99 | 99% mẫu không vượt giá trị này | 1% request chậm nhất đang ở mức nào? |
| p99.9 | 99.9% mẫu không vượt giá trị này | Tail rất xa có đang vi phạm deadline/SLO? |

Percentile luôn gắn với một tập mẫu, endpoint/operation, workload, thời gian và môi trường cụ thể. p99 của endpoint login trong 5 phút cao điểm không thể thay cho p99 của toàn service trong 24 giờ.

### 1.3. Cách tính nearest-rank đơn giản

Với N giá trị latency đã sắp xếp tăng dần, nearest-rank percentile p có rank:

    rank = ceil(p * N)

Trong đó p viết dưới dạng tỷ lệ từ 0 đến 1; rank được đánh số từ 1. Giá trị ở vị trí rank là percentile theo nearest-rank method. Các thư viện có thể dùng interpolation hoặc estimator khác, vì vậy hai công cụ có thể cho kết quả hơi khác dù cùng dữ liệu.

Ví dụ 10 request có latency đã sắp xếp là:

    10, 12, 14, 15, 16, 18, 20, 25, 40, 100 ms

p90 có rank ceil(0.90 * 10) = 9, nên p90 = 40 ms. p99 có rank ceil(0.99 * 10) = 10, nên p99 = 100 ms. Với mẫu rất nhỏ, percentile tail gần như chỉ phản ánh một vài điểm cuối; không nên dùng 10 request để đưa ra kết luận về p99 production.

### 1.4. p50 tốt không có nghĩa tail tốt

Giả sử 99 request mất 20 ms và một request mất 2 giây. Median vẫn gần 20 ms, trong khi request chậm nhất ảnh hưởng nghiêm trọng đến caller tương ứng. Nếu request đó giữ connection, worker hoặc lock lâu, nó còn có thể làm tăng latency cho những request khác.

Vì vậy dashboard nên hiển thị ít nhất p50, p95, p99 cùng throughput và error rate. Với hệ thống có deadline nghiêm ngặt hoặc nhiều fan-out, p99.9 có thể hữu ích nếu có đủ mẫu và histogram đủ độ phân giải.

### 1.5. Max không thay thế percentile

Maximum phụ thuộc mạnh vào số lượng mẫu và thường bị một outlier đơn lẻ chi phối. Khi traffic tăng, khả năng quan sát một giá trị cực đoan cũng tăng dù phân phối cơ bản không đổi. Dùng max như một tín hiệu bổ sung, không dùng nó làm đại diện ổn định cho tail latency.

### 1.6. Cỡ mẫu quyết định độ tin cậy của tail

Percentile cao chỉ đáng tin khi có đủ quan sát ở phần đuôi. Số mẫu dự kiến nằm phía trên percentile p là:

    tailSamples = N * (1 - p)

Ở p99, 10.000 request chỉ có khoảng 100 mẫu nằm trong 1% tail. Ở p99.9, 10.000 request chỉ có khoảng 10 mẫu nằm trong 0.1% tail. Muốn có khoảng 1.000 quan sát trong 0.1% tail cần xấp xỉ 1.000.000 request.

| Số request | Số mẫu kỳ vọng trên p99 | Số mẫu kỳ vọng trên p99.9 |
|---:|---:|---:|
| 1.000 | 10 | 1 |
| 10.000 | 100 | 10 |
| 100.000 | 1.000 | 100 |
| 1.000.000 | 10.000 | 1.000 |

Đây là phép tính kỳ vọng, không phải bảo đảm confidence interval. Với traffic ít, percentile tail có thể nhảy mạnh giữa các cửa sổ. Kéo dài thời gian test hoặc tăng số request có kiểm soát; không diễn giải p99.99 từ một mẫu nhỏ.

## 2. Histogram và lưu phân phối latency

### 2.1. Vì sao cần histogram?

Nếu chỉ lưu average hoặc percentile đã tính, không thể khôi phục chính xác phân phối gốc để tính lại percentile khi thay đổi cửa sổ hoặc gộp nhiều instance. Histogram giữ số lượng quan sát theo các bucket hoặc bins, cho phép ước lượng quantile và so sánh phân phối.

Một histogram cần có:

- Bucket boundaries hoặc cấu trúc bins phù hợp với range latency.
- Count trong từng bucket/bin.
- Tổng số quan sát và có thể cả sum để tính mean.
- Độ phân giải đủ tốt quanh ngưỡng SLO và vùng tail quan tâm.

### 2.2. Chọn bucket phù hợp

Với histogram bucket dạng cumulative, mỗi bucket thường biểu diễn số quan sát có latency nhỏ hơn hoặc bằng upper bound. Bucket nên dày hơn ở vùng có thay đổi quan trọng, ví dụ quanh 100 ms, 250 ms, 500 ms và 1 s nếu đó là các mốc SLO.

Bucket quá rộng làm quantile bị lượng tử hóa thô; bucket quá dày làm tăng cardinality, memory và chi phí telemetry. Chọn boundaries từ latency distribution thực tế và các threshold cần vận hành.

### 2.3. HDR Histogram và độ phân giải

HDR Histogram lưu latency trên range lớn với độ chính xác có kiểm soát, phù hợp cho benchmark cần nhìn p99/p99.9. Cần cấu hình highest trackable value, lowest discernible value và significant digits phù hợp với đơn vị đo.

Ví dụ nếu latency được ghi bằng microsecond, range phải chứa được timeout và outlier hợp lệ. Nếu highest trackable value quá thấp, mẫu vượt range có thể bị từ chối hoặc không được biểu diễn đúng tùy API; không để timeout 30 giây bị cắt mất khi histogram chỉ theo dõi đến 5 giây.

Có thể lấy count và percentile từ HdrHistogram sau khi ghi mẫu:

    long sampleCount = histogram.getTotalCount();
    long p99Micros = histogram.getValueAtPercentile(99.0);
    long p999Micros = histogram.getValueAtPercentile(99.9);

Kết quả trả về theo cùng unit đã dùng khi record. Luôn báo sampleCount cạnh percentile để người đọc đánh giá độ tin cậy của tail.

### 2.4. Merge histogram, không average percentile

Giả sử instance A có 10.000 request và p99 100 ms, instance B có 100 request và p99 2 giây. Trung bình hai p99 thành 1.05 giây không phải p99 của toàn hệ thống. Nó bỏ qua số lượng mẫu và hình dạng phân phối của từng instance.

Để có percentile tổng:

1. Thu histogram/bucket counts của từng instance với cùng đơn vị và cấu trúc tương thích.
2. Cộng số lượng theo bucket hoặc merge histogram theo API của thư viện.
3. Tính percentile từ phân phối đã gộp.

Không cộng trực tiếp histogram có unit, boundaries hoặc range khác nhau. Nếu phải chuyển đổi, chuẩn hóa trước khi merge và ghi rõ sai số.

### 2.5. Giữ phân phối theo operation và status

Không gộp mọi endpoint vào một histogram nếu latency profile khác nhau. Tách theo operation/route có cardinality giới hạn, workload class hoặc dependency. Cũng theo dõi success và failure; request timeout không được bỏ khỏi báo cáo chỉ vì không có response thành công.

## 3. Coordinated omission

### 3.1. Định nghĩa

Coordinated omission xảy ra khi load generator chỉ gửi request tiếp theo sau khi request trước hoàn tất hoặc sau khi một worker rảnh. Khi service chậm, chính load generator cũng chậm phát request. Những arrival đáng lẽ xuất hiện trong lúc service đang bận không được tạo ra và do đó không có latency sample tương ứng.

Kết quả là benchmark có thể báo latency thấp hơn trải nghiệm của client trong môi trường có arrival rate độc lập với response time. Đây là sai lệch do cách phát tải phối hợp với trạng thái hệ thống.

### 3.2. Ví dụ một virtual user closed-loop

Giả sử một client gửi request, đợi response rồi mới gửi request tiếp theo. Khi server bình thường mất 10 ms, client có thể phát khoảng 100 request/giây. Nếu server bị pause 1 giây, client chỉ gửi một request trong giây đó rồi chờ. Trong thời gian server pause, các arrival tiếp theo bị bỏ qua.

Nếu workload thực tế là 100 request/giây từ nhiều người dùng độc lập, khoảng 100 request đáng lẽ được phát trong giây pause. Những request này có thể phải chờ sau khi server phục hồi, nhưng closed-loop generator không tạo chúng nên không đo được queueing latency tương ứng.

### 3.3. Vì sao gọi là coordinated?

Load generator và system under test cùng bị điều khiển bởi tiến độ response: service chậm làm generator chậm phát request. Sự thiếu hụt mẫu xảy ra đồng bộ với lúc latency xấu nhất, nên histogram bỏ mất chính khoảng thời gian cần đo.

### 3.4. Tác động lên kết quả

Coordinated omission có thể:

- Làm p95/p99/p99.9 thấp hơn latency mà fixed-arrival workload sẽ trải nghiệm.
- Che khuất queue buildup và thời gian chờ sau GC pause, lock contention hoặc dependency stall.
- Làm hệ thống có vẻ đáp ứng được target throughput dù arrival rate thực tế không được duy trì.
- Khiến so sánh hai phiên bản sai nếu một phiên bản có pause dài hoặc latency spike khác nhau.

Nó không có nghĩa mọi closed-loop test đều vô ích. Closed-loop phù hợp để trả lời câu hỏi về một số lượng user đồng thời có think time; sai lệch xuất hiện khi diễn giải kết quả đó như một arrival-rate workload cố định hoặc không xét phần request bị bỏ qua.

### 3.5. Ví dụ timeline

    Thời gian:     0 ms        10 ms        20 ms       ... 1000 ms
    Expected load: req req req req req req req req req ... req
    Closed-loop:   req ---- waiting for response (server stalled) ---- next req

Trong khoảng stall, expected arrival tiếp tục đến theo lịch; closed-loop generator không tạo những request đó. Khi server hoạt động lại, workload thực có backlog còn closed-loop test có thể chỉ có một request đang chờ.

## 4. Chọn mô hình phát tải

### 4.1. Closed-loop workload

Closed-loop thường có số virtual user cố định. Mỗi user gửi request, chờ response, có thể think time, rồi gửi request tiếp theo. Request rate tự giảm khi latency tăng.

Phù hợp khi mô hình thực tế là một nhóm user tương tác với tốc độ phụ thuộc response, ví dụ người dùng chờ trang tải xong rồi mới bấm tiếp. Cần báo cáo cả concurrency, throughput và latency; không suy ra fixed arrival rate từ closed-loop.

### 4.2. Open-loop workload

Open-loop phát request theo arrival schedule độc lập với thời gian response, ví dụ 500 request/giây hoặc Poisson arrivals. Khi server chậm, arrival tiếp tục đến theo lịch và queueing/backlog được thể hiện trong kết quả.

Phù hợp để xác minh service chịu được arrival rate mục tiêu, burst, deadline và saturation point. Phải giới hạn số request outstanding và quy định hành vi khi generator không theo kịp để tránh chính load generator bị cạn tài nguyên.

### 4.3. Constant-rate và Poisson arrival

Constant-rate tạo khoảng cách gần cố định giữa arrival, hữu ích cho capacity test và so sánh có kiểm soát. Poisson arrivals tạo khoảng cách ngẫu nhiên theo phân phối mũ, thường dùng để mô phỏng arrival độc lập hơn trong một số hệ thống.

Chọn phân phối theo production traffic. Không coi Poisson là luôn đúng; traffic thực có thể burst, seasonal, correlated hoặc đến theo batch. Có thể replay arrival trace đã được ẩn danh nếu có dữ liệu đáng tin.

### 4.4. Closed-loop và open-loop có thể dùng bổ sung

Dùng closed-loop để hiểu trải nghiệm một mức concurrency/user population. Dùng open-loop để kiểm tra hệ thống ở arrival rate đã định và quan sát queueing dưới overload. Ghi rõ mô hình trong báo cáo để không so sánh các phép đo có giả định khác nhau.

## 5. Tránh và hiệu chỉnh coordinated omission

### 5.1. Ưu tiên phát tải theo lịch độc lập

Với open-loop generator, xác định scheduled arrival time trước khi gửi. Ghi lại ít nhất:

- Scheduled time: thời điểm request đáng lẽ được phát.
- Actual start time: thời điểm generator thực sự bắt đầu gửi.
- Completion time: thời điểm nhận đủ response hoặc timeout.
- Scheduling lag: actual start trừ scheduled time.
- End-to-end latency: completion trừ scheduled time.

Scheduled-to-completion latency bao gồm cả thời gian generator bị trễ phát request. Nếu chỉ đo completion trừ actual start, generator bị quá tải có thể làm số liệu trông tốt hơn bằng cách âm thầm phát ít request hơn target.

### 5.2. Dùng correction cho closed-loop histogram

Một số histogram library có thể bù coordinated omission bằng cách ghi thêm các giá trị giả định trong khoảng thời gian mà một arrival theo lịch đáng lẽ xuất hiện. Với HdrHistogram Java, API `recordValueWithExpectedInterval(value, expectedIntervalBetweenValueSamples)` hỗ trợ ghi giá trị đo và các giá trị bù theo expected interval.

Ví dụ khái niệm:

    long measuredMicros = elapsedMicros;
    long expectedIntervalMicros = 10_000;

    histogram.recordValueWithExpectedInterval(
            measuredMicros, expectedIntervalMicros);

Nếu request mất 100 ms và workload dự kiến có một arrival mỗi 10 ms, correction thêm các quan sát đại diện cho những arrival bị bỏ qua trong khoảng chờ. Cần kiểm tra đúng API/version và đơn vị thời gian của thư viện đang dùng.

### 5.3. Correction là ước lượng, không phải phát lại request

Histogram correction chỉ điều chỉnh phân phối latency dựa trên giả định expected arrival interval. Nó không thực sự gửi những request đã bị bỏ qua, không tạo queue, không tiêu thụ worker/connection/memory tương ứng và không tái tạo contention do backlog.

Do đó:

- Dùng open-loop load khi cần xác minh capacity ở fixed arrival rate.
- Dùng correction để giảm bias khi phân tích kết quả closed-loop hiện có.
- Ghi rõ histogram raw và corrected; không ghi đè khiến người đọc không biết cách tạo ra số liệu.
- Không dùng correction nếu expected interval không phản ánh workload thực.

### 5.4. Không hiệu chỉnh hai lần

Nếu generator đã đo latency từ scheduled arrival time, giá trị đã bao gồm scheduling delay/queueing trước khi gửi. Không áp dụng thêm coordinated-omission correction như thể dữ liệu là closed-loop raw, vì có thể đếm bù hai lần.

Nếu dùng một công cụ tự động correction, kiểm tra báo cáo xem percentile đang là raw hay corrected và expected interval được lấy từ đâu.

### 5.5. Chọn expected interval cẩn thận

Expected interval phải dựa trên arrival pattern, không phải latency trung bình. Với constant-rate 200 request/giây, interval kỳ vọng khoảng 5 ms. Với Poisson arrival, khoảng cách thực tế biến thiên; correction dựa trên một interval cố định chỉ là xấp xỉ.

Với workload burst hoặc nhiều class có arrival rate khác nhau, nên tách histogram theo class/arrival stream hoặc dùng open-loop schedule tương ứng. Một expected interval chung có thể bù sai.

## 6. Đo thời gian chính xác

### 6.1. Dùng monotonic clock

Trong Java, dùng `System.nanoTime()` để đo duration:

    long start = System.nanoTime();
    Response response = client.execute(request);
    long elapsedNanos = System.nanoTime() - start;

Không dùng `System.currentTimeMillis()` để tính elapsed latency vì wall clock có thể nhảy do NTP, clock adjustment hoặc thay đổi thời gian hệ thống. Có thể dùng wall-clock timestamp để gắn event vào timeline, nhưng duration phải lấy từ monotonic clock.

### 6.2. Giữ đơn vị nhất quán

Chọn một đơn vị chuẩn cho histogram và metric, ví dụ microsecond hoặc nanosecond. Chuyển đổi tại ranh giới ghi nhận và đặt tên metric thể hiện unit. Tránh trộn milliseconds với microseconds khi merge histogram hoặc tính percentile.

Làm tròn quá sớm có thể làm nhiều mẫu latency ngắn thành zero hoặc cùng một bucket. Nếu cần đo dưới millisecond, giữ độ phân giải microsecond/nanosecond trong recorder rồi chỉ format khi hiển thị.

### 6.3. Xác định chính xác điểm bắt đầu và kết thúc

Với HTTP client, quyết định latency kết thúc khi nhận byte đầu tiên hay nhận đủ response body. Với streaming, đo time-to-first-byte và total response duration riêng. Với async operation, đo từ scheduled submission đến completion callback nếu đó là trải nghiệm caller.

Ghi queue wait, connection acquisition, DNS/connect/TLS và server processing riêng khi cần phân tích nguyên nhân. Không cộng các phase nếu chúng overlap hoặc đã nằm trong end-to-end duration.

### 6.4. Timeout và request không hoàn tất

Request timeout không được bỏ khỏi báo cáo như thể nó chưa từng xảy ra. Nếu request timeout sau 2 giây, latency quan sát được ít nhất là 2 giây và outcome là timeout. Báo cáo:

- Latency của request hoàn tất thành công.
- Latency của request thất bại theo từng error class.
- Timeout count/rate và configured timeout.
- Canceled/rejected request count.
- Scheduled arrivals không được phát hoặc bị drop.

Nếu chỉ ghi latency của success, benchmark có thể báo p99 tốt hơn khi request chậm nhất bị timeout và loại khỏi histogram. Có thể ghi timeout duration vào latency histogram và đồng thời giữ outcome counter riêng; mô tả quy ước này trong báo cáo.

### 6.5. Generator scheduling lag

Với open-loop test, đo chênh lệch actual start so với scheduled arrival. Nếu generator CPU, network hoặc thread pool không theo kịp, scheduling lag tăng và target arrival rate không còn được thực hiện đúng.

Báo cáo target arrival rate, achieved arrival rate, scheduling lag percentile, dropped/late arrivals và outstanding request count. Không gọi test là đạt target nếu achieved rate thấp hơn đáng kể mà không giải thích.

## 7. Thiết kế open-loop load generator

### 7.1. Lập lịch arrival độc lập

Generator cần tạo scheduled arrival times theo target rate. Ví dụ constant-rate:

    intervalNanos = 1_000_000_000 / targetRequestsPerSecond
    nextScheduled = monotonicNow()

    while (testIsRunning()) {
        scheduled = nextScheduled
        nextScheduled += intervalNanos
        submitAtScheduledTime(scheduled)
    }

Đây là pseudocode; implementation thực tế cần scheduler chính xác, xử lý drift và không để vòng phát tải bị block bởi response.

### 7.2. Giới hạn in-flight và xử lý overload của generator

Không tạo queue request vô hạn ở load generator. Đặt max in-flight, memory budget và timeout. Khi đã đạt giới hạn, ghi nhận arrival bị bỏ lỡ/rejected cùng scheduled timestamp; không âm thầm dời lịch hoặc giảm target rate.

Nếu generator không đủ capacity, tăng số load-generator worker/host hoặc giảm target rate và ghi rõ giới hạn. Generator phải có headroom CPU, network, socket, ephemeral port và memory để không làm sai kết quả.

### 7.3. Tính achieved arrival rate

Đếm số request thực sự bắt đầu trong cửa sổ, nhưng giữ riêng:

- Scheduled arrivals: số request theo lịch mục tiêu.
- Started arrivals: số request generator thực sự bắt đầu gửi.
- Completed responses: số request có kết quả cuối cùng.
- Rejected/dropped arrivals: số request không được phát vì giới hạn generator hoặc policy.
- In-flight at end: request vẫn đang chạy khi cửa sổ kết thúc.

Không dùng completed response rate làm arrival rate khi hệ thống đang backlog. Throughput hoàn tất có thể thấp hơn arrival rate và khoảng chênh phản ánh backlog tăng.

### 7.4. Closed-loop test cần ghi rõ concurrency và think time

Nếu dùng closed-loop, ghi số virtual user, think-time distribution, connection reuse, pacing policy và concurrency limit. Khi latency tăng, achieved request rate sẽ giảm; đây là thuộc tính của workload model, không phải bằng chứng service chịu được fixed arrival rate.

### 7.5. Open-loop overload và backpressure

Khi arrival rate vượt service capacity, queue sẽ tăng cho tới khi giới hạn được chạm. Test phải định nghĩa hành vi:

- Queue bounded và thời gian chờ tối đa.
- Admission reject hoặc shed load khi hết capacity.
- Request deadline và timeout propagation.
- Retry policy có backoff/jitter hoặc tắt retry trong benchmark.
- Cách đo dropped/rejected request và user-visible error.

Không cho generator retry tức thời mọi request bị reject, vì retry storm làm thay đổi arrival pattern và tạo thêm một workload khác.

## 8. Aggregate percentile trong hệ thống metrics

### 8.1. Histogram có thể aggregate

Với Prometheus-style classic histogram, mỗi bucket là cumulative count theo upper bound. Có thể cộng bucket counts của các instance cùng metric/label dimensions rồi dùng hàm quantile trên histogram tổng để ước lượng percentile. Kết quả vẫn là ước lượng trong phạm vi bucket boundaries.

Không cộng percentile đã tính ở từng instance. Nếu exporter chỉ cung cấp summary quantile như p95/p99 per-process mà không có distribution buckets, không thể merge các quantile đó thành quantile service chính xác.

### 8.2. Histogram bucket và SLO boundary

Nếu SLO yêu cầu 99% request dưới 300 ms, cần bucket boundary tại hoặc gần 300 ms để đếm trực tiếp tỷ lệ đáp ứng SLO. Nếu bucket chỉ có 250 ms và 500 ms, quantile estimate quanh 300 ms sẽ thô.

Native histogram hoặc HDR histogram có thể cung cấp cấu trúc bins khác nhau. Hiểu rõ exporter đang xuất bucket count, native histogram hay summary quantile trước khi viết query.

### 8.3. Không trộn dimensions không tương thích

Khi aggregate, giữ cùng service, operation, status class, region và workload class theo mục đích. Nếu gộp endpoint nhanh với batch endpoint chậm, percentile tổng có thể che mất tail của operation quan trọng. Nếu gộp region có latency mạng khác nhau, cần hiển thị cả global và per-region.

### 8.4. Cửa sổ percentile và traffic volume

Percentile trong cửa sổ 1 phút có thể dao động mạnh khi request volume thấp. Cửa sổ dài ổn định hơn nhưng làm mờ spike ngắn. Hiển thị request count cùng percentile và chỉ phát alert tail khi đủ sample theo policy.

Không lấy trung bình p99 của từng phút để tạo p99 một giờ. Merge histogram/counts trên toàn cửa sổ hoặc tính lại quantile từ raw observations nếu có.

## 9. Quy trình benchmark percentile có thể tái lập

### 9.1. Chuẩn bị workload

Trước khi chạy, xác định:

- Operation/endpoint và request mix theo production traffic.
- Payload size, response size, cache hit/miss và dữ liệu test.
- Arrival model: constant-rate, Poisson, trace replay hoặc closed-loop user population.
- Target arrival rate, concurrency cap, think time và ramp profile.
- Timeout, retry, connection reuse, TLS và protocol version.
- SLO percentile và deadline cần xác minh.

Giữ request mix và dữ liệu nhất quán giữa các phiên bản so sánh. Nếu thay đổi payload hoặc cache state, ghi rõ vì chúng có thể thay đổi CPU, memory, I/O và latency distribution.

### 9.2. Các giai đoạn của bài test

1. **Warm-up:** khởi tạo JIT, connection pool, cache và runtime; không trộn warm-up với steady-state result.
2. **Ramp-up:** tăng arrival rate theo bước hoặc slope đã định để quan sát điểm bắt đầu queue/saturation.
3. **Steady-state:** giữ target arrival rate đủ lâu để thu đủ mẫu và quan sát GC, pool, queue, CPU cùng memory.
4. **Burst:** tạo spike có thời lượng xác định để kiểm tra headroom, queue và recovery.
5. **Soak:** giữ tải ổn định trong thời gian dài để phát hiện memory/resource leak và latency drift.
6. **Cool-down:** dừng arrival mới, chờ in-flight request kết thúc hoặc timeout và quan sát queue/resource trở về baseline.

Không lấy dữ liệu ramp-up, warm-up hoặc cool-down vào percentile steady-state nếu mục tiêu là đo steady-state capacity. Có thể báo cáo riêng các phase đó vì chúng vẫn phản ánh startup và recovery behavior.

### 9.3. Điều kiện môi trường

Ghi lại CPU/memory limit, số replica, instance type, JDK/runtime version, GC, heap size, thread/connection pool size, network path, database/dataset và monitoring overhead. Kiểm tra không có job hoặc test khác tranh tài nguyên trên cùng host.

Đồng bộ cấu hình load generator và server. Nếu generator ở region khác hoặc đi qua proxy/WAF khác production, latency đo được bao gồm network path đó; không so sánh trực tiếp với benchmark chạy cùng host.

### 9.4. Lặp lại và so sánh

Chạy nhiều lần với cùng cấu hình và khoảng nghỉ phù hợp để hệ thống trở về baseline. Báo cáo median của các lần chạy cùng với độ biến thiên; không chỉ chọn lần có p99 đẹp nhất.

Nếu kết quả khác nhau đáng kể, kiểm tra noisy neighbor, GC phase, cache state, database background activity, autoscaling và generator lag. Đừng gộp histogram của các run có workload hoặc cấu hình khác nhau thành một phân phối duy nhất.

## 10. Xác minh resource budget bằng latency distribution

### 10.1. Vẽ đường cong tải

Chạy các mức arrival rate tăng dần và ghi ở mỗi mức:

- Scheduled/achieved arrival rate và completed throughput.
- p50, p95, p99 và p99.9 nếu đủ mẫu.
- Error, timeout, reject và dropped-arrival rate.
- CPU usage/throttling, heap post-GC, RSS/cgroup memory.
- Active worker, queue depth/age, connection pool pending và FD/socket usage.

Điểm saturation thường xuất hiện khi throughput không còn tăng tương ứng với arrival rate, queue/latency tăng nhanh hoặc error/rejection tăng. Không xác định capacity chỉ từ mức CPU hoặc số request hoàn tất.

### 10.2. Capacity phải gắn với latency objective

Một cấu hình chỉ đạt capacity budget nếu duy trì target arrival rate trong thời gian xác định, percentile nằm trong latency SLO, error/timeout nằm trong budget và resource có headroom đủ cho burst/recovery.

Ví dụ một service có thể hoàn tất 2.000 request/giây nhưng p99 tăng từ 180 ms lên 4 giây khi arrival vượt 1.500 request/giây. Throughput cực đại không phải capacity hữu ích nếu deadline/SLO đã bị vi phạm.

### 10.3. Kiểm tra queueing và Little's Law

Trong trạng thái ổn định, Little's Law cho quan hệ:

    AverageInFlight = ArrivalRate * AverageTimeInSystem

Nếu arrival rate là 500 request/giây và average time in system là 200 ms, số request trung bình đang in-flight xấp xỉ 100. Khi latency tăng, in-flight/queue cũng tăng nếu arrival rate không đổi.

Đây là quan hệ trung bình trong hệ thống ổn định, không dùng để suy ra p99 hoặc dự đoán chính xác khi hệ thống đang mất ổn định. Khi backlog tăng liên tục, giả định steady-state không còn đúng.

### 10.4. Tách percentile theo phase và workload class

Báo cáo riêng latency của interactive, background, read/write, cache hit/miss hoặc request class quan trọng. Một workload chậm số lượng lớn có thể làm percentile tổng xấu đi dù operation quan trọng vẫn tốt; ngược lại traffic bulk lớn có thể che tail của interactive nếu chỉ nhìn average hoặc tổng.

### 10.5. Mẫu bảng kết quả theo mức tải

| Target arrivals/s | Achieved arrivals/s | Completed/s | p50 | p95 | p99 | Error/timeout | Resource note |
|---:|---:|---:|---:|---:|---:|---:|---|
| 500 | 500 | 500 | 35 ms | 80 ms | 140 ms | 0.01% | Queue thấp, CPU còn headroom |
| 1.000 | 1.000 | 998 | 42 ms | 110 ms | 260 ms | 0.05% | Pool pending ngắn |
| 1.500 | 1.500 | 1.430 | 70 ms | 450 ms | 1.8 s | 1.2% | Queue tăng, CPU throttling |

Số liệu trên chỉ minh họa cách trình bày. Báo cáo thực tế phải kèm request count, cửa sổ đo, arrival model, histogram raw/corrected và đủ metadata để tái lập.

## 11. Những lỗi đo latency thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ báo cáo average | Che mất tail latency | Báo p50/p95/p99 và count |
| Dùng closed-loop nhưng kết luận fixed arrival capacity | Bỏ sót arrival trong lúc service chậm | Dùng open-loop hoặc nêu rõ workload model |
| Chỉ ghi latency của success | Timeout/error bị loại làm p99 đẹp giả | Ghi outcome và latency failure riêng |
| Average p99 giữa các instance | Không tạo ra p99 tổng hợp đúng | Merge histogram/bucket counts |
| Dùng p99.9 với ít mẫu | Tail estimate không ổn định | Tăng sample size và công bố count |
| Histogram range quá thấp | Timeout/outlier bị overflow hoặc mất | Chọn highest trackable value đủ lớn |
| Bucket quá rộng quanh SLO | Quantile estimate thiếu chính xác | Đặt bucket boundary gần SLO threshold |
| Generator phát không đủ target | Benchmark đánh giá thấp tải | Đo scheduled/started/achieved và lag |
| Chỉ đo từ actual send time | Che scheduling lag của generator | Đo cả scheduled-to-completion |
| Correction và scheduled latency cùng áp dụng | Bù coordinated omission hai lần | Chọn một phương pháp và ghi rõ |
| Trộn warm-up vào steady-state | Percentile không đại diện phase cần đo | Tách histogram theo phase |
| Dùng wall clock để đo duration | Clock adjustment làm sai latency | Dùng monotonic clock |
| Gộp nhiều endpoint/workload class | Che tail của operation quan trọng | Giữ dimensions có ý nghĩa |
| Chỉ xem max | Outlier và sample count làm metric biến động | Dùng percentile và count |

## 12. Checklist review kết quả load test

Trước khi kết luận service đạt latency/resource budget, xác nhận:

1. Latency start/end point có được định nghĩa rõ không?
2. Duration được đo bằng monotonic clock và unit nhất quán không?
3. Có p50/p95/p99/p99.9 phù hợp với sample count không?
4. Có request count và histogram resolution/range đủ cho tail không?
5. Histogram được merge đúng; không average percentile giữa instance/run không?
6. Arrival model là open-loop hay closed-loop và có khớp câu hỏi cần trả lời không?
7. Có phát hiện coordinated omission hoặc ghi rõ correction policy không?
8. Scheduled-to-completion, actual start và generator scheduling lag có được đo không?
9. Target, achieved, completed, dropped và in-flight request counts có đầy đủ không?
10. Timeout, error, rejection và cancellation có nằm trong báo cáo không?
11. Warm-up, ramp, steady-state, burst, soak và cool-down có được tách riêng không?
12. Generator có đủ CPU/network/socket/memory headroom không?
13. Resource metrics và service SLO có được đối chiếu trong cùng cửa sổ không?
14. Cấu hình, dataset, request mix, JDK, replica và runtime limits có được ghi để tái lập không?
15. Kết luận capacity có dựa trên latency SLO và error budget thay vì throughput cực đại không?

## Kết luận

Percentile mô tả phần đuôi của phân phối latency, nhưng chỉ có ý nghĩa khi tập mẫu, cửa sổ, workload và phương pháp quantile được xác định rõ. p99/p99.9 cần đủ sample; histogram phải có range và độ phân giải phù hợp; khi aggregate phải merge bucket counts/histograms thay vì average các percentile.

Coordinated omission xuất hiện khi load generator chờ response rồi mới phát request tiếp, làm bỏ qua arrival đáng lẽ xảy ra trong lúc service bị chậm. Open-loop schedule độc lập giúp đo fixed arrival rate và queueing thực tế; histogram correction có thể giảm bias cho closed-loop data nhưng không tạo lại backlog hay resource contention đã không xảy ra. Không correction hai lần khi latency đã tính từ scheduled arrival time.

Một benchmark đáng tin phải đo bằng monotonic clock, tính cả timeout/error/dropped arrivals, xác minh generator đạt target rate và tách các phase tải. Kết hợp latency percentile với throughput, queueing, CPU, heap/native memory, thread, connection pool và SLO để tìm capacity hữu ích. Capacity chỉ đạt khi hệ thống duy trì target arrival rate trong latency/error budget với đủ headroom và khả năng phục hồi.
